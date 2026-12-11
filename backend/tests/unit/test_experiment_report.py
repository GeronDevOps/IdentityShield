import csv
from datetime import UTC, datetime
from pathlib import Path

import pytest
from pydantic import ValidationError

from app.experiments.records import Authentication, Classification, Navigation, Run
from app.experiments.report import build_report, manifests
from app.experiments.statistics import (
    authentication_summary,
    latency,
    navigation_outcome,
    summarize,
)

NOW = datetime(2026, 12, 5, 0, 45, tzinfo=UTC)
STAMP = {"started_at": NOW, "finished_at": NOW}


def navigation(variant: str, *, browser: str, requests: int, pair: int = 1) -> Navigation:
    return Navigation(case_id=f"e2-{variant.lower()}-{pair}", variant=variant, route="riesgo", pair=pair,
                      browser=browser, http_status=200, rules_before=int(variant == "B"),
                      server_before=4, server_after=4 + requests, case_requests=requests,
                      duration_ms=8 if variant == "A" else 12, **STAMP)


def make_run(experiment: str, rows: list) -> Run:
    return Run(protocol="phase6-v1", experiment=experiment, dataset_kind="fixture" if experiment == "E1" else "lab",
               task="url" if experiment == "E1" else None, versions={"test": "unit"},
               dataset_hash="a" * 64, configuration_hash="b" * 64, rows=rows, **STAMP)


def test_t17_counts_only_dual_navigation_evidence_and_computes_paired_latency(tmp_path: Path) -> None:
    allowed = navigation("A", browser="neutral", requests=1)
    blocked = navigation("B", browser="warning", requests=0)
    assert navigation_outcome(blocked.model_copy(update={"http_status": None})) == "blocked"
    assert navigation_outcome(blocked.model_copy(update={"http_status": 500})) == "unconfirmed"
    warning_only = navigation("B", browser="warning", requests=1, pair=2)
    assert navigation_outcome(warning_only) == "unconfirmed"
    assert navigation_outcome(navigation("B", browser="unknown", requests=0)) == "unconfirmed"
    run = make_run("E2", [allowed, blocked, warning_only])
    result = summarize(run)
    assert result["A"]["riesgo"]["prevention"] == {"count": 0, "n": 1, "rate": 0.0}
    assert result["B"]["riesgo"]["prevention"] == {"count": 1, "n": 2, "rate": 0.5}
    assert result["B"]["riesgo"]["warnings_observed"] == 2
    assert result["B"]["legitimo"]["legitimate_block"]["rate"] is None
    assert result["paired_B_minus_A"]["riesgo"]["p95_ms"] == 4
    source = tmp_path / "source.json"
    source.write_text(run.model_dump_json(), encoding="utf-8")
    output = tmp_path / "output"
    report = build_report([source], output, evidence_root=tmp_path)
    assert report["runs"][0]["metrics"] == result
    with (output / "E2-lab.csv").open(encoding="utf-8") as exported:
        assert [item["actual"] for item in csv.DictReader(exported)] == ["allowed", "blocked", "unconfirmed"]
    assert (output / "raw-E2-lab.json").read_bytes() == source.read_bytes()
    assert "N/D" in (output / "report.md").read_text(encoding="utf-8")
    assert len(list(manifests(run, "c" * 64, None))) == 2


def test_t17_counts_abstentions_and_validates_the_same_holdout() -> None:
    rows = [
        Classification(case_id="sample", variant=variant, group="0" * 24, expected="phishing",
                       actual="abstain", duration_ms=0, **STAMP)
        for variant in ("heuristic", "ml", "hybrid")
    ]
    result = summarize(make_run("E1", rows))
    assert result["hybrid"]["sensitivity"] is None
    assert result["hybrid"]["sensitivity_conservative"] == 0
    assert result["hybrid"]["coverage"] == 0
    with pytest.raises(ValidationError, match="mismas muestras"):
        make_run("E1", rows[:2])


def test_t17_e3_zero_baseline_and_unpaired_outcomes() -> None:
    rows = [
        Authentication(case_id=case, variant=variant, pair=pair, actual="denied", http_status=401,
                       duration_ms=0, **STAMP)
        for case, variant, pair in (("first", "password-A", 1), ("second", "password-B", 1))
    ]
    assert authentication_summary(rows)["password_comparison"] == {
        "difference_pp": 0.0, "relative_reduction_pct": None,
    }
    assert authentication_summary(rows[:1])["password_comparison"]["difference_pp"] is None
    assert authentication_summary([])["origin-B"]["rate"] is None
    assert latency([]) == {"n": 0, "p50_ms": None, "p95_ms": None}
