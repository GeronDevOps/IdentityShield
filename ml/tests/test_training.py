import csv
import json
from hashlib import sha256
from pathlib import Path

import pytest

from app.detection.model_features import ModelInput
from app.detection.models import ARTIFACT, CARD, ModelRegistry, load_model
from ml.src.datasets import DatasetError, Sample, load_dataset
from ml.src.metrics import metrics
from ml.src.splits import grouped_split
from ml.src.train import TrainingConfig, choose_candidate, train_models

ML = Path(__file__).resolve().parents[1]
FIXTURES = ML / "datasets" / "fixtures"
CONFIG = ML / "configs" / "train.json"


@pytest.fixture(scope="module")
def trained(tmp_path_factory: pytest.TempPathFactory) -> Path:
    root = tmp_path_factory.mktemp("trusted-fixture-models")
    for task in ("url", "message"):
        train_models(task, FIXTURES / f"{task}.csv", FIXTURES / f"{task}.json", CONFIG, 1729, root / task)
    return root


def rewrite_dataset(tmp_path: Path, rows: list[list[str]]) -> tuple[Path, Path]:
    data = tmp_path / "url.csv"
    with data.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(("sample_id", "text", "label", "group_id", "source"))
        writer.writerows(rows)
    manifest = json.loads((FIXTURES / "url.json").read_text(encoding="utf-8"))
    manifest["sha256"] = sha256(data.read_bytes()).hexdigest()
    manifest_file = tmp_path / "url.json"
    manifest_file.write_text(json.dumps(manifest), encoding="utf-8")
    return data, manifest_file


def test_group_split_is_deterministic_and_disjoint() -> None:
    for task in ("url", "message"):
        dataset = load_dataset(FIXTURES / f"{task}.csv", FIXTURES / f"{task}.json", task)
        result = grouped_split(dataset.samples, 1729)
        assert result == grouped_split(dataset.samples, 1729)
        groups = [{sample.group for sample in subset} for subset in (result.train, result.validation, result.test)]
        assert sum(map(len, groups)) == len(set.union(*groups))
        for subset in (result.train, result.validation, result.test):
            assert {sample.label for sample in subset} == {"legitimate", "phishing"}


def test_canonical_dedup_reconciles_all_group_edges(tmp_path: Path) -> None:
    source = "identityshield-fixture"
    rows = [
        ["a", "https://uno.arte.example:443/mapa?q=a", "legitimate", "grupo-a", source],
        ["b", "https://uno.arte.example/mapa#termino", "legitimate", "grupo-b", source],
        ["c", "https://distinto.example/agenda", "legitimate", "grupo-b", source],
        ["d", "https://dos.arte.example/catalogo", "legitimate", "grupo-d", source],
    ]
    data, manifest = rewrite_dataset(tmp_path, rows)
    loaded = load_dataset(data, manifest, "url")
    assert loaded.input_rows == 4 and len(loaded.samples) == 3
    assert len({sample.group for sample in loaded.samples}) == 1
    with pytest.raises(DatasetError, match="tres grupos"):
        grouped_split(loaded.samples, 1729)
    rows[1][2] = "phishing"
    data, manifest = rewrite_dataset(tmp_path, rows)
    with pytest.raises(DatasetError, match="conflicto"):
        load_dataset(data, manifest, "url")
    data.write_bytes(data.read_bytes() + b"\n")
    with pytest.raises(DatasetError, match="SHA-256"):
        load_dataset(data, manifest, "url")


@pytest.mark.parametrize("algorithm", ["logistic", "linear_svm"])
def test_tfidf_fits_only_training_samples(algorithm: str) -> None:
    config = TrainingConfig.model_validate_json(CONFIG.read_bytes())
    train = [Sample("1", ModelInput("aaaa"), "legitimate", "group-a", "meta-not-feature"),
             Sample("2", ModelInput("bbbb"), "phishing", "group-b", "meta-not-feature")]
    validation = [Sample("3", ModelInput("zzzz"), "legitimate", "group-c", "meta-other"),
                  Sample("4", ModelInput("yyyy"), "phishing", "group-d", "meta-other")]
    result = choose_candidate("url", algorithm, train, validation, config, 1729)
    vocabulary = result.pipeline.named_steps["tfidf"].vocabulary_
    assert {"aaaa", "bbbb"} <= set(vocabulary)
    assert not {"zzzz", "yyyy", "meta", "group"} & set(vocabulary)


@pytest.mark.parametrize(("task", "algorithms"), [
    ("url", {"logistic", "linear_svm", "random_forest"}), ("message", {"logistic", "linear_svm"}),
])
def test_training_exports_actual_holdout_and_consistent_inference(trained: Path, task: str,
                                                                  algorithms: set[str]) -> None:
    output = trained / task
    approved = (output / "model_card.sha256").read_text().strip()
    model = load_model(output, task, approved)
    comparison = model.card.evaluation["comparison"]
    assert {row["algorithm"] for row in comparison} == algorithms
    assert sum(row["selected_by_validation"] for row in comparison) == 1
    assert model.card.evaluation["holdout_kind"] == "fixture"
    with (output / "holdout_predictions.csv").open(newline="", encoding="utf-8") as stream:
        rows = list(csv.DictReader(stream))
    for result in comparison:
        cases = [row for row in rows if row["algorithm"] == result["algorithm"]]
        assert cases and all(row["dataset_kind"] == "fixture" for row in cases)
        assert result["test"] == metrics([row["expected"] for row in cases],
                                         [None if row["predicted"] == "N/D" else row["predicted"] for row in cases])
    registry = ModelRegistry(trained, {task: approved}, allow_fixtures=True)
    split = grouped_split(load_dataset(FIXTURES / f"{task}.csv", FIXTURES / f"{task}.json", task).samples, 1729)
    exported = {row["sample"]: row for row in rows if row["algorithm"] == model.card.algorithm}
    for sample in split.test:
        first = registry.predict(task, sample.features)
        assert first == registry.predict(task, sample.features)
        assert first.status in {"evaluado", "abstencion"}
        assert first.model_dataset == "fixture" and first.version == model.card.version
        assert (first.label or "N/D") == exported[sample.case]["predicted"]
        assert first.score == pytest.approx(float(exported[sample.case]["score"]))
    assert registry.predict(task, ModelInput("?", eligible=False)).status == "abstencion"
    assert ModelRegistry(trained, {task: approved}).predict(task, ModelInput("a")).status == "rechazado"
    assert ModelRegistry().predict(task, ModelInput("abc")).status == "no_disponible"


def test_artifact_integrity_is_checked_before_deserialization(trained: Path, tmp_path: Path,
                                                              monkeypatch: pytest.MonkeyPatch) -> None:
    output = tmp_path / "url"
    output.mkdir()
    card = (trained / "url" / CARD).read_bytes()
    (output / CARD).write_bytes(card)
    (output / ARTIFACT).write_bytes(b"invalid model")

    def forbidden(**kwargs: object) -> None:
        pytest.fail("invalid artifact reached the loader")

    monkeypatch.setattr("skops.io.get_untrusted_types", forbidden)
    digest = sha256(card).hexdigest()
    assert ModelRegistry(tmp_path, {"url": digest}, allow_fixtures=True).predict("url", ModelInput("x")).status == "rechazado"
    with pytest.raises(ValueError, match="incompatible"):
        load_model(trained / "url", "message", digest)


def test_missing_denominators_and_abstentions() -> None:
    result = metrics(["phishing", "legitimate"], [None, "legitimate"])
    assert result["sensitivity"] is None and result["precision"] is None
    assert result["sensitivity_conservative"] == 0
    assert result["coverage"] == 0.5
