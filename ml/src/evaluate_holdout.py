import argparse
import json
from datetime import UTC, datetime
from hashlib import sha256
from pathlib import Path
from platform import python_version
from time import perf_counter_ns
from typing import Literal

from app.detection.fusion import FUSION_VERSION
from app.detection.message_text import MESSAGE_VERSION, normalized_message
from app.detection.model_features import message_input, url_input
from app.detection.models import CARD, ModelRegistry, Task, file_bytes
from app.detection.policy import HEURISTIC_VERSION, RiskLevel, URLPolicy
from app.detection.url_parser import parse_url
from app.experiments.records import Classification, Run
from app.services.message_analysis import evaluate_message
from app.services.url_analysis import evaluate_url
from ml.src.datasets import DatasetError, Sample, load_dataset
from ml.src.splits import grouped_split
from ml.src.train import partition_metadata

Variant = Literal["heuristic", "ml", "hybrid"]


def classify(level: RiskLevel) -> Literal["phishing", "legitimate", "abstain"]:
    if level == "indeterminado":
        return "abstain"
    return "legitimate" if level == "bajo" else "phishing"


def evaluate(task: Task, variant: Variant, raw: str, policy: URLPolicy, active: ModelRegistry,
             empty: ModelRegistry) -> Literal["phishing", "legitimate", "abstain"]:
    if variant == "ml":
        sample = url_input(raw, parse_url(raw)) if task == "url" else message_input(normalized_message(raw))
        prediction = active.predict(task, sample)
        if prediction.status == "rechazado":
            raise DatasetError("Falló la inferencia con un modelo autorizado para la corrida.")
        return prediction.label or "abstain"
    registry = empty if variant == "heuristic" else active
    if task == "url":
        baseline, prediction, decision = evaluate_url(raw, parse_url(raw), policy, registry)
    else:
        baseline, prediction, decision, _ = evaluate_message(raw, policy, registry)
    if prediction.status == "rechazado":
        raise DatasetError("Falló la inferencia con un modelo autorizado para la corrida.")
    return classify(baseline.level if variant == "heuristic" else decision.level)


def check_partitions(root: Path, groups: dict[str, list[Sample]], training: dict) -> None:
    actual = {name: [{"sample": item.case, "group": item.group, "label": item.label} for item in items]
              for name, items in groups.items()}
    metadata = {name: partition_metadata(items) for name, items in groups.items()}
    saved = json.loads(file_bytes(root / "partitions.json", 16 * 1024 * 1024))
    if actual != saved or metadata != training.get("partitions"):
        raise DatasetError("La partición reproducida difiere de la partición aprobada.")
    by_group = [{item.group for item in items} for items in groups.values()]
    if sum(map(len, by_group)) != len(set.union(*by_group)):
        raise DatasetError("Hay grupos compartidos entre particiones.")


def evaluate_holdout(task: Task, dataset_path: Path, manifest_path: Path, model_root: Path,
                     approved_card: str, policy_path: Path, protocol_path: Path) -> Run:
    dataset = load_dataset(dataset_path, manifest_path, task, retain_input=True)
    trusted = ModelRegistry(model_root, {task: approved_card}, allow_fixtures=dataset.manifest.kind == "fixture")
    if task not in trusted.models:
        raise DatasetError("El modelo local o el hash de la tarjeta no fueron aprobados.")
    card = trusted.models[task].card
    if (card.dataset_sha256 != dataset.manifest.sha256 or card.dataset_kind != dataset.manifest.kind
            or card.training.get("manifest") != dataset.manifest.model_dump()
            or type(card.training.get("seed")) is not int or not 0 <= card.training["seed"] <= 2**32 - 1):
        raise DatasetError("El corpus o su manifiesto no corresponden al modelo.")
    seed = card.training["seed"]
    split = grouped_split(dataset.samples, seed)
    groups = {name: getattr(split, name) for name in ("train", "validation", "test")}
    check_partitions(model_root / task, groups, card.training)
    policy_data = policy_path.read_bytes()
    policy = URLPolicy.model_validate_json(policy_data)
    protocol = json.loads(protocol_path.read_bytes())
    if protocol["protocol"] != "phase6-v1":
        raise DatasetError("Protocolo de evaluación desconocido.")
    config = {
        "policy": sha256(policy_data).hexdigest(), "protocol": protocol, "seed": seed,
        "card": sha256(file_bytes(model_root / task / CARD, 256 * 1024)).hexdigest(),
        "versions": {"heuristic": HEURISTIC_VERSION if task == "url" else MESSAGE_VERSION,
                     "policy": policy.version, "fusion": FUSION_VERSION, "model": card.version,
                     "sklearn": card.runtime["scikit-learn"], "seed": str(seed), "python": python_version()},
    }
    started = datetime.now(UTC)
    empty = ModelRegistry()
    rows: list[Classification] = []
    for variant in ("heuristic", "ml", "hybrid"):
        for sample in split.test:
            assert sample.input_text is not None
            start = datetime.now(UTC)
            clock = perf_counter_ns()
            decision = evaluate(task, variant, sample.input_text, policy, trusted, empty)
            rows.append(Classification(
                case_id=sample.case, variant=variant, group=sample.group, expected=sample.label, actual=decision,
                started_at=start, finished_at=datetime.now(UTC), duration_ms=(perf_counter_ns() - clock) / 1e6,
            ))
    return Run(
        protocol="phase6-v1", experiment="E1", task=task, rows=rows, dataset_hash=dataset.manifest.sha256,
        dataset_kind="fixture" if card.dataset_kind == "fixture" else "holdout",
        configuration_hash=sha256(json.dumps(config, sort_keys=True).encode()).hexdigest(),
        versions=config["versions"], started_at=started, finished_at=datetime.now(UTC),
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="Compara heurística, ML e híbrido en el holdout congelado.")
    parser.add_argument("--task", choices=("url", "message"), required=True)
    parser.add_argument("--dataset", type=Path, required=True)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--model-root", type=Path, required=True)
    parser.add_argument("--card-sha256", required=True)
    parser.add_argument("--policy", type=Path, default=Path("ml/configs/evaluation-policy.json"))
    parser.add_argument("--protocol", type=Path, default=Path("lab/scenarios/phase6.json"))
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    try:
        if args.output.exists() or args.output.is_symlink():
            parser.error("Usa un archivo de salida nuevo.")
        run = evaluate_holdout(args.task, args.dataset, args.manifest, args.model_root,
                               args.card_sha256, args.policy, args.protocol)
        args.output.parent.mkdir(parents=True, exist_ok=True)
        with args.output.open("x", encoding="utf-8", newline="\n") as stream:
            stream.write(run.model_dump_json(indent=2) + "\n")
    except DatasetError as error:
        parser.exit(2, f"{error}\n")
    except (KeyError, OSError, ValueError):
        parser.exit(2, "No se pudo comprobar la configuración o el registro de E1.\n")
    print(f"E1 {run.task} {run.dataset_kind}: {len(run.rows)} decisiones registradas.")


if __name__ == "__main__":
    main()
