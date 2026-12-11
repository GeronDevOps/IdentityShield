from collections import Counter
from math import ceil
from typing import Literal

from app.experiments.classification import metrics, ratio
from app.experiments.records import (
    Authentication,
    Classification,
    LatencyRun,
    Navigation,
    ProcessSample,
    Run,
)

AUTH_EXPECTED = {
    "password-A": "accepted",
    "password-B": "denied",
    "passkey-B": "accepted",
    "origin-B": "browser-denied",
    "revoked-B": "denied",
}


def latency(values: list[float]) -> dict:
    ordered = sorted(values)
    n = len(ordered)
    return {"n": n, **{
        f"p{int(p * 100)}_ms": round(ordered[ceil(n * p) - 1], 3) if n else None for p in (.50, .95)
    }}


def proportion(successes: int, attempts: int) -> dict:
    return {"count": successes, "n": attempts, "rate": ratio(successes, attempts)}


def navigation_outcome(row: Navigation) -> Literal["blocked", "allowed", "unconfirmed"]:
    if row.server_after - row.server_before == row.case_requests:
        if row.browser == "warning" and row.case_requests == 0 and row.http_status in (None, 200):
            return "blocked"
        if row.browser == "neutral" and row.case_requests == 1 and row.http_status == 200:
            return "allowed"
    return "unconfirmed"


def classification_summary(rows: list[Classification]) -> dict:
    outputs = {}
    for variant in ("heuristic", "ml", "hybrid"):
        selected = [row for row in rows if row.variant == variant]
        expected = [row.expected for row in selected]
        predicted = [None if row.actual == "abstain" else row.actual for row in selected]
        outputs[variant] = metrics(expected, predicted) | {"latency": latency([row.duration_ms for row in selected])}
    return outputs


def navigation_summary(rows: list[Navigation]) -> dict:
    outputs = {}
    for variant in ("A", "B"):
        results = {}
        for route in ("riesgo", "legitimo"):
            selected = [row for row in rows if row.variant == variant and row.route == route]
            counts = Counter(navigation_outcome(row) for row in selected)
            results[route] = {
                "prevention" if route == "riesgo" else "legitimate_block": proportion(counts["blocked"], len(selected)),
                "allowed": counts["allowed"], "warnings_observed": sum(row.browser == "warning" for row in selected),
                "unconfirmed": counts["unconfirmed"],
                "rule_state_mismatches": sum(row.rules_before != int(variant == "B") for row in selected),
                "latency": latency([row.duration_ms for row in selected]),
            }
        outputs[variant] = results
    paired = {}
    for route in ("riesgo", "legitimo"):
        durations = {variant: {row.pair: row.duration_ms for row in rows
                               if row.variant == variant and row.route == route} for variant in ("A", "B")}
        paired[route] = latency([durations["B"][pair] - durations["A"][pair]
                                 for pair in durations["A"].keys() & durations["B"].keys()])
    return outputs | {"paired_B_minus_A": paired}


def authentication_summary(rows: list[Authentication]) -> dict:
    results = {}
    for variant, expected in AUTH_EXPECTED.items():
        selected = [row for row in rows if row.variant == variant]
        # Both password arms measure access granted. The remaining controls measure their expected outcome.
        target = "accepted" if variant.startswith("password-") else expected
        results[variant] = proportion(sum(row.actual == target for row in selected), len(selected)) | {
            "unknown": sum(row.actual == "unknown" for row in selected),
            "latency": latency([row.duration_ms for row in selected]),
        }
    baseline, protected = (results[key] for key in ("password-A", "password-B"))
    paired = (baseline["n"] == protected["n"] and {row.pair for row in rows if row.variant == "password-A"}
              == {row.pair for row in rows if row.variant == "password-B"})
    comparable = paired and not (baseline["unknown"] or protected["unknown"])
    a, b = baseline["rate"], protected["rate"]
    results["password_comparison"] = {
        "difference_pp": (a - b) * 100 if comparable and a is not None and b is not None else None,
        "relative_reduction_pct": (a - b) / a * 100 if comparable and a and b is not None else None,
    }
    return results


def summarize(run: Run) -> dict:
    if run.experiment == "E1":
        rows = [row for row in run.rows if isinstance(row, Classification)]
        return classification_summary(rows)
    if run.experiment == "E2":
        return navigation_summary([row for row in run.rows if isinstance(row, Navigation)])
    return authentication_summary([row for row in run.rows if isinstance(row, Authentication)])


def benchmark(run: LatencyRun) -> dict:
    analysis = latency([row.analysis_ms for row in run.samples if row.analysis_ms is not None])
    total = latency([row.total_ms for row in run.samples])
    errors = sum(row.http_status != 201 for row in run.samples)
    return {
        "warmup": run.warmup, "analysis": analysis, "total": total, "errors": errors,
        "target_p95_ms": run.target_p95_ms,
        "within_target": total["p95_ms"] <= run.target_p95_ms if not errors else None,
    }


def process_metrics(run: LatencyRun, samples: list[ProcessSample]) -> dict | None:
    ordered = sorted(samples, key=lambda item: item.utc)
    earlier = [item for item in ordered if item.utc <= run.started_at]
    later = [item for item in ordered if item.utc >= run.finished_at]
    if not earlier or not later:
        return None
    first, last = earlier[-1], later[0]
    window = (last.utc - first.utc).total_seconds()
    cpu = last.cpu_seconds - first.cpu_seconds
    if window <= 0 or cpu < 0:
        return None
    observed = [item for item in ordered if first.utc <= item.utc <= last.utc]
    return {
        "samples": len(observed), "wall_seconds": round(window, 3), "cpu_seconds": round(cpu, 4),
        "mean_single_core_pct": round(cpu / window * 100, 3),
        "peak_observed_working_set_mib": round(max(item.working_set_bytes for item in observed) / (1024**2), 2),
    }
