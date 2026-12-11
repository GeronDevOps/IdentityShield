import re
from dataclasses import dataclass
from hashlib import sha256
from importlib.metadata import version
from math import isfinite
from pathlib import Path
from typing import Annotated, Literal
from warnings import catch_warnings, simplefilter

import numpy as np
import skops.io
from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, FiniteFloat
from sklearn.ensemble import RandomForestClassifier
from sklearn.exceptions import InconsistentVersionWarning
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline
from sklearn.svm import LinearSVC

from app.detection.model_features import FEATURE_VERSIONS, ModelInput

Task = Literal["url", "message"]
ModelLabel = Literal["phishing", "legitimate"]
ModelStatus = Literal["no_evaluado", "no_disponible", "rechazado", "abstencion", "evaluado"]
Algorithm = Literal["logistic", "linear_svm", "random_forest"]
ScoreType = Literal["logit", "margen_svm", "margen_bosque"]
SCORE_TYPES: dict[Algorithm, ScoreType] = {
    "logistic": "logit", "linear_svm": "margen_svm", "random_forest": "margen_bosque",
}
CLASSIFIERS = {"logistic": LogisticRegression, "linear_svm": LinearSVC, "random_forest": RandomForestClassifier}
ARTIFACT = "model.skops"
CARD = "model_card.json"
SHA256 = Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]
MAX_ARTIFACT_BYTES = 32 * 1024 * 1024


def runtime_versions() -> dict[str, str]:
    packages = ("numpy", "scipy", "scikit-learn", "skops", "idna", "tldextract")
    return {package: version(package) for package in packages}


class ModelCard(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    task: Task
    input_scope: Literal["full_url", "message"]
    feature_version: str
    version: Annotated[str, Field(pattern=r"^(url|message)-[0-9a-f]{16}$")]
    algorithm: Algorithm
    threshold: FiniteFloat
    abstention_band: Annotated[FiniteFloat, Field(ge=0, le=1)]
    artifact_sha256: SHA256
    dataset_sha256: SHA256
    trained_at: AwareDatetime
    runtime: dict[str, str]
    training: dict
    evaluation: dict
    dataset_kind: Literal["fixture", "authorized"]


@dataclass(frozen=True, slots=True)
class Prediction:
    status: ModelStatus = "no_disponible"
    version: str | None = None
    label: ModelLabel | None = None
    score_type: ScoreType | None = None
    score: float | None = None
    model_dataset: str | None = None


@dataclass(frozen=True, slots=True)
class LoadedModel:
    pipeline: Pipeline
    card: ModelCard


def model_values(pipeline: Pipeline, algorithm: Algorithm, samples: list[ModelInput]) -> np.ndarray:
    if algorithm == "random_forest":
        inputs = [sample.lexical for sample in samples]
        probabilities = pipeline.predict_proba(inputs)
        return probabilities[:, 1] - probabilities[:, 0]
    return pipeline.decision_function([sample.text for sample in samples])


def model_label(score: float, threshold: float, band: float, eligible: bool) -> ModelLabel | None:
    if not eligible or not isfinite(score) or abs(score - threshold) < band:
        return None
    return "phishing" if score >= threshold else "legitimate"


def file_bytes(path: Path, limit: int) -> bytes:
    if not path.is_file() or path.is_symlink():
        raise ValueError("invalid local model file")
    with path.open("rb") as stream:
        data = stream.read(limit + 1)
    if len(data) > limit:
        raise ValueError("local model file too large")
    return data


def trusted_estimator_types(artifact: bytes, algorithm: Algorithm) -> list[str]:
    reported = set(skops.io.get_untrusted_types(data=artifact))
    allowed = {"sklearn.tree._tree.Tree"} if algorithm == "random_forest" else set()
    if not reported <= allowed:
        raise ValueError("untrusted model types")
    return sorted(reported)


def load_model(directory: Path, task: Task, approved_card: str) -> LoadedModel:
    if not re.fullmatch(r"[0-9a-f]{64}", approved_card) or directory.is_symlink():
        raise ValueError("invalid approval")
    card_bytes = file_bytes(directory / CARD, 256 * 1024)
    if sha256(card_bytes).hexdigest() != approved_card:
        raise ValueError("unapproved card")
    card = ModelCard.model_validate_json(card_bytes)
    scope = "full_url" if task == "url" else "message"
    if (card.task != task or not card.version.startswith(f"{task}-") or card.input_scope != scope
            or card.feature_version != FEATURE_VERSIONS[task] or card.runtime != runtime_versions()
            or (task == "message" and card.algorithm == "random_forest")):
        raise ValueError("incompatible model metadata")
    artifact = file_bytes(directory / ARTIFACT, MAX_ARTIFACT_BYTES)
    if sha256(artifact).hexdigest() != card.artifact_sha256:
        raise ValueError("artifact checksum mismatch")
    trusted = trusted_estimator_types(artifact, card.algorithm)
    with catch_warnings():
        simplefilter("error", InconsistentVersionWarning)
        pipeline = skops.io.loads(artifact, trusted=trusted)
    if type(pipeline) is not Pipeline:
        raise ValueError("incompatible model pipeline")
    steps = pipeline.named_steps
    expected_steps = {"classifier"} if card.algorithm == "random_forest" else {"tfidf", "classifier"}
    if set(steps) != expected_steps or type(steps["classifier"]) is not CLASSIFIERS[card.algorithm]:
        raise ValueError("incompatible model steps")
    if "tfidf" in steps and (type(steps["tfidf"]) is not TfidfVectorizer
                             or steps["tfidf"].analyzer != ("char" if task == "url" else "char_wb")):
        raise ValueError("incompatible text encoder")
    if list(pipeline.classes_) != ["legitimate", "phishing"]:
        raise ValueError("incompatible model classes")
    return LoadedModel(pipeline, card)


class ModelRegistry:
    def __init__(self, root: Path | None = None, approvals: dict[Task, str] | None = None,
                 *, allow_fixtures: bool = False) -> None:
        self.models: dict[Task, LoadedModel] = {}
        self.rejected: set[Task] = set()
        for task, digest in (approvals or {}).items():
            if not digest:
                continue
            try:
                if root is None or root.is_symlink():
                    raise ValueError("invalid model path")
                loaded = load_model(root / task, task, digest)
                if loaded.card.dataset_kind == "fixture" and not allow_fixtures:
                    raise ValueError("fixture model is not approved for this run")
                self.models[task] = loaded
            except Exception:
                # The optional operator-provisioned model must never disable heuristic analysis.
                self.rejected.add(task)

    def predict(self, task: Task, sample: ModelInput) -> Prediction:
        loaded = self.models.get(task)
        if loaded is None:
            return Prediction("rechazado" if task in self.rejected else "no_disponible")
        card = loaded.card
        if not sample.eligible:
            return Prediction("abstencion", card.version, model_dataset=card.dataset_kind)
        try:
            score = float(model_values(loaded.pipeline, card.algorithm, [sample])[0])
        except (ArithmeticError, AttributeError, TypeError, ValueError):
            return Prediction("rechazado", card.version, model_dataset=card.dataset_kind)
        label = model_label(score, card.threshold, card.abstention_band, sample.eligible)
        if not isfinite(score):
            return Prediction("rechazado", card.version, model_dataset=card.dataset_kind)
        status = "evaluado" if label else "abstencion"
        return Prediction(status, card.version, label, SCORE_TYPES[card.algorithm], score, card.dataset_kind)
