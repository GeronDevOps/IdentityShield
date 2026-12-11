from datetime import UTC, datetime, timedelta
from uuid import UUID

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine, select, update
from sqlalchemy.orm import Session

from app.auth.lab_accounts import PASSKEY_ACCOUNT, PASSWORD_ACCOUNT, provision
from app.auth.passwords import PASSWORDS
from app.auth.sessions import IDLE_TIMEOUT, PORTAL_COOKIE, token_hash
from app.core.config import Settings
from app.core.http import COOKIE_NAME
from app.main import create_app
from app.models.records import (
    PasskeyEnrollment,
    SecurityEvent,
    SessionRecord,
    User,
    WebAuthnChallenge,
)

pytestmark = pytest.mark.postgres
ORIGIN = "http://localhost:8080"
HEADERS = {"Origin": ORIGIN}
PASSWORD_LOGIN = "/api/v1/portal/auth/login"
PASSKEYS = "/api/v1/auth/passkeys"


def client_for(postgres: Engine) -> TestClient:
    return TestClient(create_app(Settings(ORIGIN), lambda: postgres), base_url=ORIGIN)


@pytest.fixture
def accounts(postgres: Engine) -> dict[str, str | None]:
    with Session(postgres) as db:
        fixture = provision(db)
        db.commit()
    return fixture


def sign_in(client: TestClient, password: str, username: str = PASSWORD_ACCOUNT) -> dict:
    result = client.post(PASSWORD_LOGIN, json={"username": username, "password": password}, headers=HEADERS)
    assert result.status_code == 200
    cookie = result.headers["set-cookie"].lower()
    assert "httponly" in cookie and "samesite=strict" in cookie
    assert client.cookies.get(PORTAL_COOKIE) not in result.text
    return result.json()


def test_fixture_has_no_password_fallback_or_plaintext(postgres: Engine, accounts: dict) -> None:
    with Session(postgres) as db:
        user = db.scalar(select(User).where(User.username == PASSWORD_ACCOUNT))
        assert user and PASSWORDS.verify(user.password_hash, accounts["password"])
        protected = db.scalar(select(User).where(User.username == PASSKEY_ACCOUNT))
        assert protected and protected.password_hash is None
        grant = db.get(PasskeyEnrollment, protected.id)
        assert grant.token_hash == token_hash(accounts["bootstrap"])
        assert provision(db)["bootstrap"] is None
        assert provision(db)["password"] is None
    with client_for(postgres) as client:
        accepted = sign_in(client, accounts["password"])
        assert accepted["role"] == "user" and accepted["auth_mode"] == "password"
        for username in (PASSKEY_ACCOUNT, "cuenta_inexistente"):
            denied = client.post(PASSWORD_LOGIN, json={"username": username, "password": accounts["password"]}, headers=HEADERS)
            assert denied.status_code == 401
            assert denied.json() == {"detail": "Autenticación requerida o credenciales inválidas."}
        assert client.get("/api/v1/auth/me").status_code == 401
        client.cookies.set(COOKIE_NAME, client.cookies.get(PORTAL_COOKIE))
        assert client.get("/api/v1/auth/me").status_code == 403


def test_portal_session_revoke_csrf_and_admin_scope(postgres: Engine, accounts: dict, fictitious_password: str) -> None:
    with Session(postgres) as db:
        db.add_all([
            User(username="otro_empleado", password_hash=PASSWORDS.hash(fictitious_password),
                 role="user", auth_mode="password", active=True),
            User(username="admin_portal", password_hash=PASSWORDS.hash(fictitious_password),
                 role="admin", auth_mode="password", active=True),
        ])
        db.commit()
    with client_for(postgres) as first, client_for(postgres) as second, client_for(postgres) as staff:
        assert first.get("/api/v1/portal/workspace").status_code == 401
        identity = sign_in(first, accounts["password"])
        sign_in(second, accounts["password"])
        sign_in(staff, fictitious_password, "otro_empleado")
        sessions = first.get("/api/v1/sessions").json()
        assert len(sessions) == 2
        other_session = next(row["id"] for row in sessions if not row["current"])
        staff_session = staff.get("/api/v1/sessions").json()[0]["id"]
        revoke = f"/api/v1/sessions/{other_session}"
        assert first.delete(revoke, headers=HEADERS).status_code == 403
        headers = {**HEADERS, "X-CSRF-Token": identity["csrf_token"]}
        assert first.delete(revoke, headers={**headers, "Origin": "http://127.0.0.1:8081"}).status_code == 403
        assert first.delete(f"/api/v1/sessions/{staff_session}", headers=headers).status_code == 404
        assert first.get("/api/v1/admin/portal/sessions").status_code == 401
        assert first.delete(revoke, headers=headers).status_code == 204
        assert second.get("/api/v1/portal/workspace").status_code == 401
        assert first.get("/api/v1/portal/workspace").status_code == 200
        current_cookie = first.cookies.get(PORTAL_COOKIE)
        sign_in(first, accounts["password"])
        assert first.cookies.get(PORTAL_COOKIE) != current_cookie
        assert second.get("/api/v1/portal/auth/me", headers={"Cookie": f"{PORTAL_COOKIE}={current_cookie}"}).status_code == 401
        auth = second.post("/api/v1/auth/login", json={"username": "admin_portal", "password": fictitious_password}, headers=HEADERS)
        assert auth.status_code == 200
        admin_headers = {**HEADERS, "X-CSRF-Token": auth.json()["csrf_token"]}
        assert len(second.get("/api/v1/admin/portal/sessions").json()) == 2
        assert second.delete(f"/api/v1/admin/portal/sessions/{staff_session}", headers=admin_headers).status_code == 204
        assert staff.get("/api/v1/portal/auth/me").status_code == 401
        assert second.get("/api/v1/auth/me").status_code == 200
    with Session(postgres) as db:
        events = db.scalars(select(SecurityEvent).where(SecurityEvent.kind == "session_revoked")).all()
        assert {row.event_metadata["channel"] for row in events} >= {"portal_revoke", "admin_revoke", "rotation"}


@pytest.mark.parametrize("expire_idle", [False, True])
def test_existing_portal_session_checks_both_expirations(postgres: Engine, accounts: dict, expire_idle: bool) -> None:
    with client_for(postgres) as client:
        sign_in(client, accounts["password"])
        now = datetime.now(UTC)
        overdue = {"last_seen_at": now - IDLE_TIMEOUT - timedelta(seconds=1)} if expire_idle else {"expires_at": now}
        with Session(postgres) as db:
            db.execute(update(SessionRecord).values(**overdue))
            db.commit()
        assert client.get("/api/v1/portal/auth/me").status_code == 401


def test_webauthn_rejects_expired_and_wrong_operation(postgres: Engine, accounts: dict) -> None:
    with client_for(postgres) as client:
        registration = client.post(f"{PASSKEYS}/register/options", headers=HEADERS,
                                   json={"username": PASSKEY_ACCOUNT, "bootstrap_token": accounts["bootstrap"]})
        assert registration.status_code == 200
        login = client.post(f"{PASSKEYS}/login/options", headers=HEADERS, json={"username": PASSKEY_ACCOUNT})
        assert login.status_code == 200
        flow_id = UUID(login.json()["flow_id"])
        with Session(postgres) as db:
            db.execute(update(WebAuthnChallenge).where(WebAuthnChallenge.id == flow_id)
                       .values(expires_at=datetime.now(UTC) - timedelta(seconds=1)))
            db.commit()
        credential = {"type": "public-key", "id": "AA", "rawId": "AA",
                      "response": {"clientDataJSON": "AA", "authenticatorData": "AA", "signature": "AA"}}
        for challenge in (str(flow_id), registration.json()["flow_id"]):
            rejection = client.post(f"{PASSKEYS}/login/verify", headers=HEADERS,
                                    json={"flow_id": challenge, "credential": credential})
            assert rejection.status_code == 401
            assert PORTAL_COOKIE not in rejection.cookies


def test_portal_password_login_is_rate_limited(postgres: Engine) -> None:
    with client_for(postgres) as client:
        for _ in range(8):
            assert client.post(PASSWORD_LOGIN, json={"username": PASSWORD_ACCOUNT, "password": "fixture"},
                               headers=HEADERS).status_code == 401
        assert client.post(PASSWORD_LOGIN, json={"username": PASSWORD_ACCOUNT, "password": "fixture"},
                           headers=HEADERS).status_code == 429
