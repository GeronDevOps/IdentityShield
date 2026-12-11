from dataclasses import asdict
from time import perf_counter_ns

from sqlalchemy.orm import Session

from app.detection.fusion import Decision, combine
from app.detection.heuristic import Assessment, Reason, assess_reasons
from app.detection.message_text import MESSAGE_VERSION, analyze_message_text, normalized_message
from app.detection.model_features import message_input
from app.detection.models import ModelRegistry, Prediction
from app.detection.policy import URLPolicy
from app.models.records import Analysis, User
from app.schemas.api import LinkedURLView, MessageDetails
from app.services.analysis_store import model_view, store_analysis, validated_policy
from app.services.url_analysis import evaluate_url


def evaluate_message(raw: str, policy: URLPolicy,
                     models: ModelRegistry) -> tuple[Assessment, Prediction, Decision, MessageDetails]:
    text = normalized_message(raw)
    signals = analyze_message_text(text)
    sample = message_input(text)
    urls: list[LinkedURLView] = []
    embedded_warning = False
    for link in signals.links:
        baseline, prediction, decision = evaluate_url(link.raw, link.features, policy, models)
        urls.append(LinkedURLView(
            redacted_input=link.features.redacted_input, risk_score=baseline.score or 0,
            risk_level=decision.level, recommended_action=decision.action,
            reasons=[asdict(reason) for reason in baseline.reasons],
            **model_view(prediction, decision).model_dump(),
        ))
        embedded_warning |= baseline.level == "bajo" and decision.level == "medio"

    strongest = max((url.risk_score for url in urls), default=0)
    reasons = signals.reasons
    if strongest:
        reasons.append(Reason("embedded_url_risk", "Se incorporó el puntaje heurístico mayor de las URLs.", strongest))
    if embedded_warning:
        reasons.append(Reason("embedded_model_warning", "Una URL recibió una recomendación de advertencia del modelo.", 0))
    if signals.invalid_links or signals.links_limited:
        reasons.append(Reason("incomplete_links", "Algunos candidatos de URL quedaron sin evaluar.", 0))
    if not sample.eligible and not urls and not any(reason.points for reason in reasons):
        baseline = Assessment(None, "indeterminado", "advertir", reasons)
    else:
        baseline = assess_reasons(reasons, policy)

    prediction = models.predict("message", sample)
    decision = combine(baseline, prediction, embedded_warning=embedded_warning)
    return baseline, prediction, decision, MessageDetails(
        urls=urls, invalid_links=signals.invalid_links, links_limited=signals.links_limited,
    )


def analyze_message(db: Session, user: User, raw: str, models: ModelRegistry) -> Analysis:
    started = perf_counter_ns()
    policy, policy_id = validated_policy(db)
    baseline, prediction, decision, details = evaluate_message(raw, policy, models)
    return store_analysis(
        db, user, kind="message", policy=policy, policy_id=policy_id, baseline=baseline,
        prediction=prediction, decision=decision, heuristic_version=MESSAGE_VERSION, started=started,
        details=details,
        models=models,
    )
