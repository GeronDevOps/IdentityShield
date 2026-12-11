import argparse
import json
import re
from hashlib import sha256
from hmac import compare_digest
from pathlib import Path
from typing import Annotated, Literal
from uuid import NAMESPACE_URL, uuid5

from pydantic import AwareDatetime, BaseModel, Field, StringConstraints
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.config import database_url
from app.core.database import get_engine
from app.models.records import ExperimentResult, ExperimentRun, SecurityEvent
from app.schemas.dashboard import ExperimentManifest, Reference

EVIDENCE_ROOT = Path("docs/evidence")
EXPECTED_WARNING = r"^chrome-extension://[a-p]{32}/warning/index\.html$"
RUNNER_SCENARIOS = {"prevencion-riesgo", "api-caida-riesgo"}
MAX_EVIDENCE_BYTES = 8 * 1024 * 1024


class RunnerCase(BaseModel):
    scenario: Literal["prevencion-riesgo", "api-caida-riesgo"]
    case: Annotated[str, StringConstraints(pattern=r"^[A-Za-z0-9-]{1,72}$")]
    route: Literal["/riesgo"]
    browser_url: Annotated[str, StringConstraints(pattern=EXPECTED_WARNING)]
    http_status: Literal[200]
    server_before: int = Field(ge=0, strict=True)
    server_after: int = Field(ge=0, strict=True)
    case_requests: Literal[0]
    outcome: Literal["redireccion_previa_confirmada"]


class RunnerReport(BaseModel):
    utc: AwareDatetime
    engine: Literal["Playwright Chromium"]
    run: Annotated[str, StringConstraints(pattern=r"^[0-9a-f]{8}$")]
    cases: Annotated[list[dict], Field(min_length=1, max_length=200)]


def read_evidence(root: Path, reference: str, expected_hash: str) -> bytes:
    if not re.fullmatch(r"[0-9a-f]{64}", expected_hash):
        raise ValueError("El SHA-256 debe tener formato hexadecimal en minúsculas.")
    path = resolve_evidence(root, reference)
    if path.suffix.lower() != ".json" or path.stat().st_size > MAX_EVIDENCE_BYTES:
        raise ValueError("El registro debe ser un JSON local dentro del límite.")
    raw = path.read_bytes()
    if not compare_digest(sha256(raw).hexdigest(), expected_hash):
        raise ValueError("El SHA-256 no coincide con el registro.")
    return raw


def resolve_evidence(root: Path, reference: str) -> Path:
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._/-]{0,119}", reference):
        raise ValueError("Referencia de evidencia inválida.")
    base = root.resolve(strict=True)
    path = (base / reference).resolve(strict=True)
    if ".." in Path(reference).parts or not path.is_relative_to(base) or not path.is_file():
        raise ValueError("Referencia de evidencia fuera del directorio autorizado.")
    return path


def import_experiment(db: Session, manifest: ExperimentManifest, manifest_hash: str, root: Path) -> int:
    for reference in {item.evidence_ref for item in manifest.results if item.evidence_ref}:
        resolve_evidence(root, reference)
    values = manifest.model_dump(exclude={"results"})
    inserted = db.scalar(insert(ExperimentRun).values(
        **values, manifest_hash=manifest_hash,
    ).on_conflict_do_nothing(index_elements=[ExperimentRun.id]).returning(ExperimentRun.id))
    if inserted is None:
        if db.get(ExperimentRun, manifest.id).manifest_hash != manifest_hash:
            raise ValueError("El identificador pertenece a otro manifiesto.")
        return 0
    db.add_all(ExperimentResult(run_id=manifest.id, **item.model_dump()) for item in manifest.results)
    return len(manifest.results)


def import_confirmed_blocks(db: Session, report: RunnerReport, reference: Reference) -> int:
    selected = [RunnerCase.model_validate(item) for item in report.cases if item.get("scenario") in RUNNER_SCENARIOS]
    if len(selected) != len({item.case for item in selected}):
        raise ValueError("Hay casos de navegación repetidos.")
    inserted = 0
    for item in selected:
        if item.server_before != item.server_after or item.case != f"r-{report.run}-{item.scenario}":
            raise ValueError("El navegador y el contador no confirman el caso.")
        evidence = f"{reference}#{item.case}"
        if len(evidence) > 120:
            raise ValueError("Referencia de evento demasiado larga.")
        event_id = uuid5(NAMESPACE_URL, f"identityshield/extension/{item.case}")
        created = db.scalar(insert(SecurityEvent).values(
            id=event_id, correlation_id=event_id, timestamp=report.utc, kind="block_confirmed",
            severity="alto", source="runner", result="confirmed", evidence_ref=evidence,
        ).on_conflict_do_nothing(index_elements=[SecurityEvent.id]).returning(SecurityEvent.id))
        inserted += int(created is not None)
    return inserted


def main() -> None:
    parser = argparse.ArgumentParser(description="Registra evidencia local autorizada con el rol propietario.")
    parser.add_argument("kind", choices=["extension", "experiment"])
    parser.add_argument("reference", help="Ruta relativa a docs/evidence.")
    parser.add_argument("sha256")
    args = parser.parse_args()
    try:
        if database_url().host not in {"db", "localhost", "127.0.0.1"}:
            raise ValueError("Se requiere PostgreSQL de laboratorio.")
        raw = read_evidence(EVIDENCE_ROOT, args.reference, args.sha256)
        with Session(get_engine()) as db, db.begin():
            count = (import_confirmed_blocks(db, RunnerReport.model_validate_json(raw), args.reference)
                     if args.kind == "extension" else import_experiment(
                         db, ExperimentManifest.model_validate_json(raw), args.sha256, EVIDENCE_ROOT))
    except (KeyError, OSError, ValueError, SQLAlchemyError):
        parser.exit(1, "Evidencia rechazada. Revisa el esquema, la ruta, el hash y la conexión local.\n")
    print(json.dumps({"inserted": count}))


if __name__ == "__main__":
    main()
