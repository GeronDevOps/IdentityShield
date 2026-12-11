from dataclasses import dataclass
from typing import Literal

from app.detection.heuristic import Assessment
from app.detection.models import Prediction
from app.detection.policy import RecommendedAction, RiskLevel

FUSION_VERSION = "hybrid-1.0.0"


@dataclass(frozen=True, slots=True)
class Decision:
    level: RiskLevel
    action: RecommendedAction
    verdict: Literal["estimacion_heuristica", "estimacion_hibrida"]
    disagreement: bool | None


def combine(baseline: Assessment, prediction: Prediction, *, embedded_warning: bool = False) -> Decision:
    disagreement = (
        (prediction.label == "phishing") != (baseline.level in {"medio", "alto"})
        if prediction.label is not None and baseline.level != "indeterminado" else None
    )
    # Fixture predictions support smoke tests and cannot affect recommendations.
    active = prediction.label is not None and prediction.model_dataset == "authorized"
    if baseline.level == "bajo" and (embedded_warning or (active and prediction.label == "phishing")):
        return Decision("medio", "advertir", "estimacion_hibrida", disagreement)
    return Decision(baseline.level, baseline.action,
                    "estimacion_hibrida" if active or embedded_warning else "estimacion_heuristica", disagreement)
