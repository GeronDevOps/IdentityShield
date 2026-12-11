import argparse
from datetime import UTC, datetime, timedelta

from sqlalchemy import delete, func, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.config import database_url
from app.core.database import get_engine
from app.models.records import SecurityEvent


def eligible_events(cutoff: datetime):
    return (SecurityEvent.timestamp < cutoff, SecurityEvent.evidence_ref.is_(None),
            SecurityEvent.source.in_(("manual", "extension")))


def prune_lab_events(db: Session, cutoff: datetime, *, apply: bool) -> int:
    predicates = eligible_events(cutoff)
    if not apply:
        return db.scalar(select(func.count()).select_from(SecurityEvent).where(*predicates)) or 0
    return db.execute(delete(SecurityEvent).where(*predicates)).rowcount


def main() -> None:
    parser = argparse.ArgumentParser(description="Previsualiza la retención de eventos ordinarios.")
    parser.add_argument("--days", type=int, default=30)
    parser.add_argument("--apply", action="store_true", help="Elimina los eventos elegibles de forma explícita.")
    args = parser.parse_args()
    if not 1 <= args.days <= 3650:
        parser.error("--days debe estar entre 1 y 3650.")
    cutoff = datetime.now(UTC) - timedelta(days=args.days)
    try:
        connection = database_url()
        if connection.host not in {"db", "localhost", "127.0.0.1"} or connection.database not in {
            "identityshield", "identityshield_test",
        }:
            parser.error("Usa la base PostgreSQL dedicada al laboratorio.")
        with Session(get_engine()) as db, db.begin():
            count = prune_lab_events(db, cutoff, apply=args.apply)
    except (KeyError, ValueError, SQLAlchemyError):
        parser.exit(1, "No se pudo completar la operación de retención en el laboratorio.\n")
    print(f"{'eliminados' if args.apply else 'elegibles'}={count} cutoff_utc={cutoff.isoformat()}")


if __name__ == "__main__":
    main()
