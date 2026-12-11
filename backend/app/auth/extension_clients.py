import argparse
import re
from datetime import UTC, datetime, timedelta
from secrets import token_urlsafe
from typing import Annotated
from uuid import UUID

from fastapi import Depends, HTTPException, Request
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.auth.sessions import Database, token_hash
from app.core.database import get_engine
from app.core.extension_scope import EXTENSION_ORIGIN
from app.models.records import ExtensionClient

ACCESS_TTL = timedelta(hours=8)
BEARER = re.compile(r"(?i:Bearer) ([A-Za-z0-9_-]{43})")
CLIENT_LABEL = re.compile(r"[a-z][a-z0-9_-]{2,31}")


def issue_client(db: Session, label: str) -> tuple[UUID, str]:
    if not CLIENT_LABEL.fullmatch(label):
        raise ValueError("Etiqueta inválida para el cliente de laboratorio.")
    token = token_urlsafe(32)
    now = datetime.now(UTC)
    record = ExtensionClient(label=label, token_hash=token_hash(token), created_at=now,
                             expires_at=now + ACCESS_TTL)
    db.add(record)
    db.flush()
    return record.id, token


def revoke_client(db: Session, client_id: UUID) -> bool:
    return db.scalar(update(ExtensionClient).where(
        ExtensionClient.id == client_id, ExtensionClient.revoked_at.is_(None),
    ).values(revoked_at=datetime.now(UTC)).returning(ExtensionClient.id)) is not None


def require_extension_client(request: Request, db: Database) -> ExtensionClient:
    origins = request.headers.getlist("origin")
    if origins and origins != [EXTENSION_ORIGIN]:
        raise HTTPException(403)
    headers = request.headers.getlist("authorization")
    match = BEARER.fullmatch(headers[0]) if len(headers) == 1 else None
    if not match:
        raise HTTPException(401)
    client = db.scalar(select(ExtensionClient).where(
        ExtensionClient.token_hash == token_hash(match[1]), ExtensionClient.revoked_at.is_(None),
        ExtensionClient.expires_at > datetime.now(UTC),
    ))
    if client is None:
        raise HTTPException(401)
    return client


LabClient = Annotated[ExtensionClient, Depends(require_extension_client)]


def main() -> None:
    parser = argparse.ArgumentParser(description="Gestiona credenciales del cliente MV3 de laboratorio.")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("issue").add_argument("label")
    commands.add_parser("revoke").add_argument("client_id", type=UUID)
    args = parser.parse_args()
    with Session(get_engine()) as db:
        if args.command == "issue":
            if not CLIENT_LABEL.fullmatch(args.label):
                parser.error("Usa una etiqueta ficticia de 3 a 32 caracteres ASCII en minúsculas.")
            client_id, token = issue_client(db, args.label)
            db.commit()
            print(f"Cliente {client_id} (vigencia de 8 horas). Copia el token al popup una sola vez.")
            print(token)
        else:
            revoked = revoke_client(db, args.client_id)
            db.commit()
            print("Cliente revocado." if revoked else "El cliente ya estaba revocado o no existe.")


if __name__ == "__main__":
    main()
