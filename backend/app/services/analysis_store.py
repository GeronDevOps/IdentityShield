from dataclasses import asdict
from datetime import UTC, datetime
from time import perf_counter_ns
from uuid import UUID, uuid4

from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.detection.fusion import FUSION_VERSION, Decision
from app.detection.heuristic import Assessment
from app.detection.models import ModelCard, ModelRegistry, Prediction, Task
from app.detection.policy import URLPolicy
from app.models.records import Analysis, ModelVersion, SecurityEvent, User
from app.repositories.analyses import current_policy
from app.schemas.api import MessageDetails, ModelView


class UnavailablePolicy(Exception):
    pass


def validated_policy(db: Session) -> tuple[URLPolicy, UUID]:
    stored_policy = current_policy(db)
    if stored_policy is None:
        raise UnavailablePolicy
    try:
        policy = URLPolicy.model_validate({
            "version": stored_policy.version,
            "thresholds": stored_policy.thresholds,
            "rules": stored_policy.rules,
        })
    except ValidationError:
        raise UnavailablePolicy from None
    return policy, stored_policy.id


def model_view(prediction: Prediction, decision: Decision) -> ModelView:
    return ModelView(
        model_version=prediction.version, model_dataset=prediction.model_dataset,
        ml_status=prediction.status, ml_label=prediction.label, ml_score_type=prediction.score_type,
        ml_score=prediction.score, ml_disagreement=decision.disagreement,
    )


def register_model(db: Session, card: ModelCard) -> UUID:
    row = db.execute(select(ModelVersion.id, ModelVersion.artifact_hash).where(
        ModelVersion.version == card.version,
    )).one_or_none()
    if row is None:
        inserted = db.scalar(insert(ModelVersion).values(
            task=card.task, version=card.version, artifact_hash=card.artifact_sha256,
            feature_version=card.feature_version, trained_at=card.trained_at,
            model_metadata={"algorithm": card.algorithm, "dataset_kind": card.dataset_kind,
                            "dataset_sha256": card.dataset_sha256},
        ).on_conflict_do_nothing(index_elements=[ModelVersion.version]).returning(ModelVersion.id))
        if inserted is not None:
            return inserted
        row = db.execute(select(ModelVersion.id, ModelVersion.artifact_hash).where(
            ModelVersion.version == card.version,
        )).one()
    if row.artifact_hash != card.artifact_sha256:
        raise UnavailablePolicy
    return row.id


def store_analysis(db: Session, user: User, *, kind: Task, policy: URLPolicy, policy_id: UUID,
                   baseline: Assessment, prediction: Prediction, decision: Decision,
                   heuristic_version: str, started: int, origin: str | None = None,
                   details: MessageDetails | None = None, models: ModelRegistry) -> Analysis:
    loaded = models.models.get(kind)
    model_id = None
    if loaded is not None and prediction.status in {"evaluado", "abstencion"}:
        model_id = register_model(db, loaded.card)
    url_model = models.models.get("url")
    if url_model is not None and details is not None and any(
        url.ml_status in {"evaluado", "abstencion"} for url in details.urls
    ):
        register_model(db, url_model.card)
    result = Analysis(
        id=uuid4(), user_id=user.id, policy_id=policy_id, timestamp=datetime.now(UTC),
        kind=kind, input_scope="full_url" if kind == "url" else "message", redacted_input=origin,
        risk_score=baseline.score, risk_level=decision.level, verdict=decision.verdict,
        reasons=[asdict(reason) for reason in baseline.reasons], recommended_action=decision.action,
        heuristic_version=heuristic_version, fusion_version=FUSION_VERSION,
        policy_version=policy.version, latency_ms=round((perf_counter_ns() - started) / 1e6, 3),
        source="manual", dataset_kind="manual", evidence_status="analisis_registrado",
        message_details=details.model_dump() if details is not None else None,
        model_version_id=model_id,
        **model_view(prediction, decision).model_dump(),
    )
    db.add(result)
    db.flush()
    db.add(SecurityEvent(
        analysis_id=result.id, actor_id=user.id, correlation_id=result.id, timestamp=result.timestamp,
        kind="analysis", severity=result.risk_level, source=result.source, result="registered",
    ))
    if result.risk_level == "alto":
        db.add(SecurityEvent(
            analysis_id=result.id, actor_id=user.id, correlation_id=result.id, timestamp=result.timestamp,
            kind="alert", severity=result.risk_level, source=result.source, result="high_risk",
        ))
    db.commit()
    return result
