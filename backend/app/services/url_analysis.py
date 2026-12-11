from time import perf_counter_ns

from sqlalchemy.orm import Session

from app.detection.fusion import Decision, combine
from app.detection.heuristic import Assessment, assess
from app.detection.model_features import url_input
from app.detection.models import ModelRegistry, Prediction
from app.detection.policy import HEURISTIC_VERSION, URLPolicy
from app.detection.url_parser import URLFeatures, parse_url
from app.models.records import Analysis, User
from app.services.analysis_store import store_analysis, validated_policy


def evaluate_url(raw: str, features: URLFeatures, policy: URLPolicy,
                 models: ModelRegistry) -> tuple[Assessment, Prediction, Decision]:
    baseline = assess(features, policy)
    prediction = models.predict("url", url_input(raw, features))
    return baseline, prediction, combine(baseline, prediction)


def analyze_url(db: Session, user: User, raw_url: str, models: ModelRegistry) -> Analysis:
    started = perf_counter_ns()
    features = parse_url(raw_url)
    policy, policy_id = validated_policy(db)
    baseline, prediction, decision = evaluate_url(raw_url, features, policy, models)
    return store_analysis(
        db, user, kind="url", policy=policy, policy_id=policy_id, baseline=baseline,
        prediction=prediction, decision=decision, heuristic_version=HEURISTIC_VERSION,
        started=started, origin=features.redacted_input, models=models,
    )
