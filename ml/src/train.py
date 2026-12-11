import argparse
import json
import tempfile
from collections import Counter
from dataclasses import dataclass
from datetime import UTC, datetime
from hashlib import sha256
from importlib.metadata import version
from pathlib import Path
from platform import python_version
from typing import Annotated

import pandas as pd
import skops.io
from pydantic import BaseModel, ConfigDict, Field, FiniteFloat
from sklearn.ensemble import RandomForestClassifier
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline
from sklearn.svm import LinearSVC

from app.detection.model_features import FEATURE_VERSIONS
from app.detection.models import (
    ARTIFACT,
    CARD,
    MAX_ARTIFACT_BYTES,
    SCORE_TYPES,
    Algorithm,
    ModelCard,
    ModelLabel,
    Task,
    model_label,
    model_values,
    runtime_versions,
    trusted_estimator_types,
)
from ml.src.datasets import DatasetError, Sample, load_dataset
from ml.src.metrics import metrics
from ml.src.splits import grouped_split


class TrainingConfig(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    text_c: Annotated[list[Annotated[FiniteFloat, Field(gt=0, le=100)]], Field(min_length=1, max_length=5)]
    forest_depth: Annotated[list[Annotated[int, Field(ge=2, le=32)]], Field(min_length=1, max_length=5)]
    max_features: Annotated[int, Field(ge=100, le=50_000)]
    thresholds: Annotated[list[Annotated[FiniteFloat, Field(ge=-2, le=2)]], Field(min_length=1, max_length=9)]
    abstention_band: Annotated[FiniteFloat, Field(ge=0, le=1)]


@dataclass(slots=True)
class Candidate:
    algorithm: Algorithm
    parameter: int | float
    pipeline: Pipeline
    threshold: float
    validation: dict

    def rank(self) -> tuple[float, float, float, float]:
        f1 = self.validation["f1_conservative"]
        fpr = self.validation["false_positive_rate"]
        return (f1 if f1 is not None else -1, self.validation["coverage"] or 0,
                -fpr if fpr is not None else -1, -abs(self.threshold))


def build_pipeline(task: Task, algorithm: Algorithm, parameter: int | float,
                   config: TrainingConfig, seed: int) -> Pipeline:
    if algorithm == "random_forest":
        return Pipeline([("classifier", RandomForestClassifier(
            max_depth=int(parameter), n_estimators=100, class_weight="balanced", random_state=seed, n_jobs=1,
        ))])
    if algorithm == "logistic":
        classifier = LogisticRegression(C=float(parameter), class_weight="balanced", max_iter=1500, random_state=seed)
    else:
        classifier = LinearSVC(C=float(parameter), class_weight="balanced", max_iter=5000, random_state=seed)
    vectorizer = TfidfVectorizer(
        analyzer="char" if task == "url" else "char_wb", ngram_range=(2, 5),
        max_features=config.max_features, sublinear_tf=True,
    )
    return Pipeline([("tfidf", vectorizer), ("classifier", classifier)])


def choose_candidate(task: Task, algorithm: Algorithm, train: list[Sample], validation: list[Sample],
                     config: TrainingConfig, seed: int) -> Candidate:
    parameters = config.forest_depth if algorithm == "random_forest" else config.text_c
    trains = [sample for sample in train if sample.features.eligible]
    y_train = [sample.label for sample in trains]
    if len(set(y_train)) != 2:
        raise DatasetError("Entrenamiento sin muestras utilizables de ambas clases.")
    y_validation = [sample.label for sample in validation]
    validation_inputs = [sample.features for sample in validation]
    choices: list[Candidate] = []
    for parameter in parameters:
        pipeline = build_pipeline(task, algorithm, parameter, config, seed)
        inputs = [sample.features.lexical if algorithm == "random_forest" else sample.features.text
                  for sample in trains]
        pipeline.fit(inputs, y_train)
        scores = model_values(pipeline, algorithm, validation_inputs)
        for threshold in config.thresholds:
            decisions = [model_label(float(score), threshold, config.abstention_band, sample.features.eligible)
                         for score, sample in zip(scores, validation, strict=True)]
            choices.append(Candidate(algorithm, parameter, pipeline, threshold, metrics(y_validation, decisions)))
    return max(choices, key=Candidate.rank)


def partition_metadata(samples: list[Sample]) -> dict:
    return {"samples": len(samples), "labels": dict(Counter(sample.label for sample in samples)),
            "sources": dict(Counter(sample.source for sample in samples)),
            "groups": sorted({sample.group for sample in samples})}


def write_json(path: Path, value: dict) -> None:
    with path.open("w", encoding="utf-8", newline="\n") as stream:
        stream.write(json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False, sort_keys=True) + "\n")


def train_models(task: Task, dataset_path: Path, manifest_path: Path, config_path: Path,
                 seed: int, output: Path) -> ModelCard:
    if output.exists() or output.is_symlink():
        raise DatasetError("La carpeta de salida ya existe. Usa una nueva para conservar la evidencia.")
    config = TrainingConfig.model_validate_json(config_path.read_bytes())
    dataset = load_dataset(dataset_path, manifest_path, task)
    split = grouped_split(dataset.samples, seed)
    algorithms: list[Algorithm] = ["logistic", "linear_svm"]
    if task == "url":
        algorithms.append("random_forest")
    finalists = [choose_candidate(task, algorithm, split.train, split.validation, config, seed)
                 for algorithm in algorithms]
    chosen = max(finalists, key=Candidate.rank)

    # Holdout predictions begin only after all hyperparameters, thresholds and the winner are frozen.
    expected = [sample.label for sample in split.test]
    comparison = []
    predictions = []
    for candidate in finalists:
        decisions: list[ModelLabel | None] = []
        scores = model_values(candidate.pipeline, candidate.algorithm, [sample.features for sample in split.test])
        for score, sample in zip(scores, split.test, strict=True):
            label = model_label(float(score), candidate.threshold, config.abstention_band, sample.features.eligible)
            decisions.append(label)
            predictions.append({
                "dataset_kind": dataset.manifest.kind, "sample": sample.case, "group": sample.group,
                "algorithm": candidate.algorithm, "expected": sample.label, "predicted": label,
                "score_type": SCORE_TYPES[candidate.algorithm],
                "score": float(score) if sample.features.eligible else None,
            })
        comparison.append({
            "algorithm": candidate.algorithm, "parameter": candidate.parameter, "threshold": candidate.threshold,
            "selected_by_validation": candidate is chosen, "validation": candidate.validation,
            "test": metrics(expected, decisions),
        })
    metadata = {
        "manifest": dataset.manifest.model_dump(), "seed": seed, "configuration": config.model_dump(),
        "parameter": chosen.parameter, "input_rows": dataset.input_rows,
        "duplicates_removed": dataset.input_rows - len(dataset.samples), "pandas": version("pandas"),
        "python": python_version(),
        "partitions": {name: partition_metadata(getattr(split, name)) for name in ("train", "validation", "test")},
    }
    runtime = runtime_versions()
    artifact = skops.io.dumps(chosen.pipeline)
    if len(artifact) > MAX_ARTIFACT_BYTES:
        raise DatasetError("El modelo generado supera el tamaño permitido.")
    try:
        trusted_estimator_types(artifact, chosen.algorithm)
    except ValueError:
        raise DatasetError("El modelo generado contiene tipos no admitidos.") from None
    artifact_hash = sha256(artifact).hexdigest()
    signature = json.dumps({"training": metadata, "runtime": runtime, "features": FEATURE_VERSIONS[task],
                            "algorithm": chosen.algorithm, "threshold": chosen.threshold,
                            "artifact_sha256": artifact_hash}, sort_keys=True)
    card = ModelCard(
        task=task, input_scope="full_url" if task == "url" else "message", feature_version=FEATURE_VERSIONS[task],
        version=f"{task}-{sha256(signature.encode()).hexdigest()[:16]}", algorithm=chosen.algorithm,
        threshold=chosen.threshold, abstention_band=config.abstention_band,
        artifact_sha256=artifact_hash, dataset_sha256=dataset.manifest.sha256, trained_at=datetime.now(UTC),
        runtime=runtime, training=metadata,
        evaluation={"holdout_kind": dataset.manifest.kind, "comparison": comparison},
        dataset_kind=dataset.manifest.kind,
    )
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=output.parent) as temporary:
        staging = Path(temporary) / "bundle"
        staging.mkdir()
        (staging / ARTIFACT).write_bytes(artifact)
        write_json(staging / CARD, card.model_dump(mode="json"))
        card_digest = sha256((staging / CARD).read_bytes()).hexdigest()
        (staging / "model_card.sha256").write_text(card_digest + "\n", encoding="ascii")
        write_json(staging / "partitions.json", {
            name: [{"sample": sample.case, "group": sample.group, "label": sample.label}
                   for sample in getattr(split, name)] for name in ("train", "validation", "test")
        })
        pd.DataFrame(predictions).to_csv(staging / "holdout_predictions.csv", index=False, na_rep="N/D")
        rows = [{"dataset_kind": dataset.manifest.kind, "partition": part, "algorithm": model["algorithm"],
                 "selected_by_validation": model["selected_by_validation"], **model[part]}
                for model in comparison for part in ("validation", "test")]
        pd.DataFrame(rows).to_csv(staging / "metrics.csv", index=False, na_rep="N/D")
        staging.rename(output)
    return card


def main() -> None:
    parser = argparse.ArgumentParser(description="Entrena y evalúa modelos con CSV estático autorizado o fixtures.")
    parser.add_argument("--task", choices=("url", "message"), required=True)
    parser.add_argument("--dataset", type=Path, required=True)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--config", type=Path, required=True)
    parser.add_argument("--seed", type=int, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if not 0 <= args.seed <= 2**32 - 1:
        parser.error("La semilla debe estar entre 0 y 4294967295.")
    try:
        card = train_models(args.task, args.dataset, args.manifest, args.config, args.seed, args.output)
    except DatasetError as error:
        parser.exit(2, str(error) + "\n")
    except (OSError, ValueError):
        parser.exit(2, "No se pudo validar el manifiesto, leer el CSV o generar el modelo.\n")
    print(f"Tarea: {card.task}. Dataset: {card.dataset_kind}. Selección por validación: {card.algorithm}. Modelo: {card.version}.")


if __name__ == "__main__":
    main()
