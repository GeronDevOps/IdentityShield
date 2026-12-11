from dataclasses import asdict
from datetime import UTC, datetime
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException
from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert

from app.auth.extension_clients import LabClient
from app.auth.sessions import Database
from app.core.http import require_json_content
from app.core.limits import RollingLimit
from app.detection.heuristic import assess, assess_reasons
from app.detection.policy import HEURISTIC_VERSION
from app.detection.url_parser import parse_url
from app.models.records import Policy, SecurityEvent
from app.schemas.extension import ExtensionEventInput, ExtensionPolicy, HostAssessment, HostInput
from app.services.analysis_store import UnavailablePolicy, validated_policy


def get_lab_policy(db: Database) -> ExtensionPolicy:
    policy = db.scalar(select(Policy).where(
        Policy.scope == "extension_lab", Policy.mode == "navigation", Policy.enabled.is_(True),
    ))
    if policy is None:
        raise UnavailablePolicy
    try:
        return ExtensionPolicy.model_validate({**policy.rules, "version": policy.version})
    except ValidationError:
        raise UnavailablePolicy from None


def extension_router() -> APIRouter:
    limit = RollingLimit(60)
    router = APIRouter(prefix="/extension", tags=["extension"], dependencies=[Depends(limit)])

    @router.get("/policy")
    def policy(client: LabClient, db: Database) -> ExtensionPolicy:
        return get_lab_policy(db)

    @router.post("/analysis/host", dependencies=[Depends(require_json_content)])
    def analyze_host(body: HostInput, client: LabClient, db: Database) -> HostAssessment:
        heuristics, _ = validated_policy(db)
        features = parse_url(f"https://{body.host}")
        signals = assess(features, heuristics).reasons
        reason_codes_excluded = {"plain_http", "custom_port", "userinfo", "long_url"}
        decision = assess_reasons([signal for signal in signals if signal.code not in reason_codes_excluded],
                                  heuristics)
        result = HostAssessment(
            host=body.host, risk_score=decision.score or 0, risk_level=decision.level,
            reasons=[asdict(reason) for reason in decision.reasons], heuristic_version=HEURISTIC_VERSION,
            policy_version=heuristics.version,
        )
        db.add(SecurityEvent(
            extension_client_id=client.id, correlation_id=uuid4(), timestamp=datetime.now(UTC),
            kind="analysis", severity=result.risk_level, source="extension", result="host_analyzed",
            event_metadata=result.model_dump(),
        ))
        db.commit()
        return result

    @router.post("/events", status_code=204, dependencies=[Depends(require_json_content)])
    def event(body: ExtensionEventInput, client: LabClient, db: Database) -> None:
        known_version = db.scalar(select(Policy.id).where(
            Policy.scope == "extension_lab", Policy.mode == "navigation", Policy.version == body.policy_version,
        ))
        if known_version is None:
            raise HTTPException(422)
        db.execute(insert(SecurityEvent).values(
            extension_client_id=client.id, client_event_id=body.event_id, correlation_id=uuid4(),
            timestamp=datetime.now(UTC), kind=body.kind, severity="bajo", source="extension",
            result="client_reported", event_metadata={"policy_version": body.policy_version, "rule_id": body.rule_id},
        ).on_conflict_do_nothing(index_elements=[SecurityEvent.extension_client_id, SecurityEvent.client_event_id]))
        db.commit()

    return router
