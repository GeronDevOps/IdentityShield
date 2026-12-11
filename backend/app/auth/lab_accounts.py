import argparse
import json
from datetime import UTC, datetime, timedelta
from secrets import token_urlsafe
from uuid import uuid4

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.auth.audit import audit_auth
from app.auth.passwords import PASSWORDS
from app.auth.sessions import token_hash
from app.core.database import get_engine
from app.models.records import PasskeyCredential, PasskeyEnrollment, User

PASSWORD_ACCOUNT = "cuenta_a"
PASSKEY_ACCOUNT = "cuenta_b"
ENROLLMENT_TTL = timedelta(minutes=15)


def provision(db: Session, *, renew_enrollment: bool = False,
              initial_password: str | None = None) -> dict[str, str | None]:
    password = initial_password if initial_password is not None else token_urlsafe(32)
    password_id = db.scalar(insert(User).values(
        username=PASSWORD_ACCOUNT, role="user", auth_mode="password", active=True,
        password_hash=PASSWORDS.hash(password),
    ).on_conflict_do_nothing(index_elements=[User.username]).returning(User.id))
    db.execute(insert(User).values(
        username=PASSKEY_ACCOUNT, role="user", auth_mode="passkey_only", active=True,
    ).on_conflict_do_nothing(index_elements=[User.username]))
    account_a = db.scalar(select(User).where(User.username == PASSWORD_ACCOUNT))
    account_b = db.scalar(select(User).where(User.username == PASSKEY_ACCOUNT).with_for_update())
    if (account_a is None or account_a.role != "user" or account_a.auth_mode != "password"
            or account_b is None or account_b.role != "user" or account_b.auth_mode != "passkey_only"
            or not account_a.active or not account_b.active):
        raise ValueError("Existe una cuenta incompatible con la fixture de laboratorio.")

    token = None
    grant = db.get(PasskeyEnrollment, account_b.id, with_for_update=True)
    enrolled = db.scalar(select(PasskeyCredential.id).where(PasskeyCredential.user_id == account_b.id))
    now = datetime.now(UTC)
    if enrolled is None and (grant is None or grant.expires_at <= now or renew_enrollment):
        token = token_urlsafe(32)
        if grant is None:
            grant = PasskeyEnrollment(user_id=account_b.id)
            db.add(grant)
        grant.generation = uuid4()
        grant.token_hash = token_hash(token)
        grant.expires_at = now + ENROLLMENT_TTL
        grant.consumed_at = None
        audit_auth(db, "bootstrap_issued", account_b, channel="portal_passkey")

    return {"password_account": PASSWORD_ACCOUNT, "password": password if password_id else None,
            "passkey_account": PASSKEY_ACCOUNT, "bootstrap": token}


def main() -> None:
    parser = argparse.ArgumentParser(description="Aprovisiona las cuentas ficticias A y B del laboratorio.")
    parser.add_argument("--renew-enrollment", action="store_true", help="Renueva el código de B antes de registrar su clave.")
    args = parser.parse_args()
    try:
        with Session(get_engine()) as db:
            result = provision(db, renew_enrollment=args.renew_enrollment)
            db.commit()
    except ValueError as error:
        parser.exit(1, f"{error}\n")
    print(json.dumps(result))


if __name__ == "__main__":
    main()
