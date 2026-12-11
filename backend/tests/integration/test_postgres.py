from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import Engine, func, select, text
from sqlalchemy.orm import Session

from app.auth.extension_clients import issue_client, revoke_client
from app.auth.passwords import PASSWORDS
from app.auth.sessions import issue_session, token_hash
from app.core.config import Settings
from app.core.extension_scope import EXTENSION_ORIGIN
from app.core.http import COOKIE_NAME
from app.main import create_app
from app.models.records import Analysis, ExtensionClient, Policy, SecurityEvent, SessionRecord, User

pytestmark = pytest.mark.postgres
ORIGIN = "http://localhost:8080"


@pytest.fixture
def admin(postgres: Engine, fictitious_password: str) -> str:
    with Session(postgres) as db:
        db.add(User(username="admin_lab", password_hash=PASSWORDS.hash(fictitious_password),
                    auth_mode="password", role="admin", active=True))
        db.commit()
    return "admin_lab"


def get_client(postgres: Engine, origin: str = ORIGIN) -> TestClient:
    return TestClient(create_app(Settings(origin), lambda: postgres), base_url=origin)


def login(client: TestClient, username: str, password: str) -> dict[str, str]:
    origin = str(client.base_url).rstrip("/")
    response = client.post("/api/v1/auth/login", json={"username": username, "password": password},
                           headers={"Origin": origin})
    assert response.status_code == 200
    cookie = response.headers["set-cookie"].lower()
    assert "httponly" in cookie and "samesite=strict" in cookie
    assert ("; secure" in cookie) == origin.startswith("https:")
    token = client.cookies.get(COOKIE_NAME)
    assert token not in response.text
    return {"Origin": origin, "X-CSRF-Token": response.json()["csrf_token"]}


def test_migrate_and_persist_redacted_result_across_application_restart(
    postgres: Engine, admin: str, fictitious_password: str, migration_config: Config,
) -> None:
    with get_client(postgres) as client:
        assert client.get("/api/v1/ready").status_code == 200
        assert client.get("/api/v1/analysis/url").status_code == 401
        headers = login(client, admin, fictitious_password)
        response = client.post("/api/v1/analysis/url", headers=headers, json={
            "url": "http://nombre:privada@nubaluna-login.example:8081/login/privado?q=reservado#oculto",
        })
        assert response.status_code == 201, response.text
        result = response.json()
        token = client.cookies.get(COOKIE_NAME)
        assert result["risk_level"] == "alto"
        assert result["evidence_status"] == "analisis_registrado"
        assert result["redacted_input"] == "http://nubaluna-login.example:8081"
        assert all(secret not in response.text for secret in ("privada", "privado", "reservado", "oculto"))

    postgres.dispose()
    with postgres.connect() as connection:
        migration_config.attributes["connection"] = connection
        command.upgrade(migration_config, "head")
    with get_client(postgres) as restarted:
        restarted.cookies.set(COOKIE_NAME, token)
        assert restarted.get("/api/v1/auth/me").status_code == 200
        assert restarted.get("/api/v1/analysis/url?limit=1").json() == {"items": [result], "next_offset": None}
        assert restarted.get("/api/v1/dashboard/summary").json() == {"total": 1, "high_risk": 1}
    with Session(postgres) as db:
        event = db.scalar(select(SecurityEvent).where(SecurityEvent.kind == "analysis"))
        assert str(event.correlation_id) == str(event.analysis_id) == result["id"]
        assert db.scalar(select(SessionRecord.token_hash)) == token_hash(token)
        assert db.scalar(select(Policy.version).where(Policy.scope == "full_url")) == result["policy_version"]


def test_transaction_rolls_back_if_event_write_fails(postgres: Engine, admin: str, fictitious_password: str) -> None:
    with postgres.begin() as connection:
        connection.execute(text("ALTER TABLE security_events ADD CHECK (kind <> 'analysis')"))
    with get_client(postgres) as client:
        headers = login(client, admin, fictitious_password)
        response = client.post("/api/v1/analysis/url", json={"url": "https://caso.example"}, headers=headers)
        assert response.status_code == 503
        assert "caso.example" not in response.text and "INSERT" not in response.text
    with Session(postgres) as db:
        assert db.scalar(select(func.count(Analysis.id))) == 0
        assert db.scalar(select(func.count(SecurityEvent.id)).where(SecurityEvent.kind == "analysis")) == 0


def test_rbac_csrf_validation_session_rotation_and_revocation(
    postgres: Engine, admin: str, fictitious_password: str,
) -> None:
    with Session(postgres) as db:
        user = User(username="reader_lab", password_hash=PASSWORDS.hash(fictitious_password),
                    auth_mode="password", role="user", active=True)
        db.add(user)
        db.flush()
        nonadmin = issue_session(db, user, None)
        db.add(User(username="passkey_lab", password_hash=None, auth_mode="passkey_only", role="admin", active=True))
        db.commit()
    with get_client(postgres) as client:
        for username in ("reader_lab", "passkey_lab", "missing_lab"):
            denial = client.post("/api/v1/auth/login", headers={"Origin": ORIGIN},
                                 json={"username": username, "password": fictitious_password})
            assert denial.status_code == 401
            assert denial.json() == {"detail": "Autenticación requerida o credenciales inválidas."}
        client.cookies.set(COOKIE_NAME, nonadmin)
        assert client.get("/api/v1/analysis/url").status_code == 403
        client.cookies.clear()
        headers = login(client, admin, fictitious_password)
        first_token = client.cookies.get(COOKIE_NAME)
        body = {"url": "https://nubaluna.example/?token=ficticio"}
        assert client.post("/api/v1/analysis/url", json=body, headers={"Origin": ORIGIN}).status_code == 403
        assert client.post("/api/v1/analysis/url", json=body, headers={**headers, "Origin": "http://127.0.0.1:8081"}).status_code == 403
        invalid = client.post("/api/v1/analysis/url", json={"url": "javascript:<marca>"}, headers=headers)
        assert invalid.status_code == 422 and "<marca>" not in invalid.text
        headers = login(client, admin, fictitious_password)
        second_token = client.cookies.get(COOKIE_NAME)
        assert second_token != first_token
        assert client.post("/api/v1/auth/logout", headers=headers).status_code == 204
        assert client.get("/api/v1/auth/me").status_code == 401
        for previous in (first_token, second_token):
            client.cookies.clear()
            client.cookies.set(COOKIE_NAME, previous)
            assert client.get("/api/v1/auth/me").status_code == 401


def test_session_expiration_and_https_cookie(postgres: Engine, admin: str, fictitious_password: str) -> None:
    origin = "https://localhost:8080"
    with get_client(postgres, origin) as client:
        login(client, admin, fictitious_password)
        with Session(postgres) as db:
            record = db.scalar(select(SessionRecord))
            record.last_seen_at = datetime.now(UTC) - timedelta(minutes=31)
            db.commit()
        assert client.get("/api/v1/auth/me").status_code == 401


def test_message_api_persists_one_redacted_event_per_message(
    postgres: Engine, admin: str, fictitious_password: str,
) -> None:
    with get_client(postgres) as client:
        target = "/api/v1/analysis/message"
        assert client.post(target, json={"text": "Hola, comunidad"}, headers={"Origin": ORIGIN}).status_code == 401
        headers = login(client, admin, fictitious_password)
        assert client.post(target, json={"text": "Hola, comunidad"}, headers={"Origin": ORIGIN}).status_code == 403
        for text_input in ("", "   \t", "á" * 10001):
            assert client.post(target, json={"text": text_input}, headers=headers).status_code == 422

        legitimate = client.post(target, json={"text": "La biblioteca abrirá mañana después de la reunión 📚."}, headers=headers)
        assert legitimate.status_code == 201
        assert legitimate.json()["risk_level"] == "bajo"
        assert legitimate.json()["ml_status"] == "no_disponible"

        urgent = client.post(target, json={"text": "Comparte tu contraseña urgente o se suspenderá la cuenta."}, headers=headers)
        assert urgent.status_code == 201
        assert urgent.json()["risk_level"] == "alto" and urgent.json()["message_details"]["urls"] == []

        raw = ("Texto_privado <fixture-tag> 📚 "
               "[nubaluna.example](https://fixture:claveprivada@otro.example/rutaprivada?q=valorprivado#fragmentoprivado) "
               "https://destino.example/mapa https://mal_host.example")
        with_links = client.post(target, json={"text": raw}, headers=headers)
        assert with_links.status_code == 201, with_links.text
        result = with_links.json()
        assert result["redacted_input"] is None and result["input_scope"] == "message"
        assert {row["redacted_input"] for row in result["message_details"]["urls"]} == {
            "https://otro.example", "https://destino.example",
        }
        assert result["message_details"]["invalid_links"] == 1
        assert "domain_mismatch" in {reason["code"] for reason in result["reasons"]}
        private = ("Texto_privado", "<fixture-tag>", "claveprivada", "rutaprivada", "valorprivado", "fragmentoprivado")
        assert all(secret not in with_links.text for secret in private)

        oversized_on_phase1 = client.post(target, json={"text": "📚" * 10000}, headers=headers)
        assert oversized_on_phase1.status_code == 201
        assert oversized_on_phase1.json()["risk_level"] == "indeterminado"
        history = client.get("/api/v1/analysis/history")
        assert len(history.json()["items"]) == 4 and result in history.json()["items"]
        assert all(secret not in history.text for secret in private)
        assert client.get("/api/v1/analysis/url").json()["items"] == []
        assert client.get("/api/v1/dashboard/summary").json()["total"] == 4
    with Session(postgres) as db:
        assert db.scalar(select(func.count(Analysis.id))) == 4
        assert db.scalar(select(func.count(SecurityEvent.id)).where(SecurityEvent.kind == "analysis")) == 4
        assert all(row.redacted_input is None for row in db.scalars(select(Analysis)))


def test_migration_preserves_phase1_records(postgres: Engine, admin: str, migration_config: Config) -> None:
    with postgres.connect() as connection:
        migration_config.attributes["connection"] = connection
        command.downgrade(migration_config, "0001_phase1")
        connection.execute(text("""
            INSERT INTO analyses(id, user_id, policy_id, timestamp, kind, input_scope, redacted_input,
                                 risk_score, risk_level, verdict, reasons, recommended_action, heuristic_version,
                                 policy_version, latency_ms, source, dataset_kind, evidence_status)
              SELECT gen_random_uuid(), users.id, policies.id, now(), 'url', 'full_url', 'https://archivo.example',
                     0, 'bajo', 'estimacion_heuristica', '[]', 'permitir', 'url-1.0.0', policies.version,
                     1.0, 'manual', 'manual', 'analisis_registrado'
              FROM users CROSS JOIN policies WHERE users.username = :username
        """), {"username": admin})
        connection.commit()
        command.upgrade(migration_config, "head")
    with Session(postgres) as db:
        stored = db.scalar(select(Analysis))
        assert stored.redacted_input == "https://archivo.example"
        assert stored.ml_status == "no_evaluado" and stored.model_version is None


def test_extension_policy_token_scope_and_host_analysis(postgres: Engine) -> None:
    with Session(postgres) as db:
        client_id, token = issue_client(db, "extension_test")
        db.commit()
    headers = {"Authorization": f"Bearer {token}", "Origin": EXTENSION_ORIGIN}
    with get_client(postgres) as test:
        policy_url = "/api/v1/extension/policy"
        assert test.get(policy_url).status_code == 401
        assert test.get(policy_url, headers={**headers, "Origin": ORIGIN}).status_code == 403
        response = test.get(policy_url, headers=headers)
        assert response.status_code == 200
        assert response.headers["access-control-allow-origin"] == EXTENSION_ORIGIN
        assert response.json()["rules"] == [{
            "id": 1001, "origin": "http://127.0.0.1:8081", "path": "/riesgo", "action": "redirect_warning",
        }]
        assert test.get("/api/v1/auth/me", headers=headers).status_code == 401
        assert test.get("/api/v1/dashboard/summary", headers=headers).status_code == 401
        analysis = "/api/v1/extension/analysis/host"
        assert test.post(analysis, json={"host": "otro.example"}, headers=headers).status_code == 422
        assert test.post(analysis, json={"host": "127.0.0.1", "path": "/privado"}, headers=headers).status_code == 422
        allowed = test.post(analysis, json={"host": "127.0.0.1"}, headers=headers)
        assert allowed.status_code == 200
        assert allowed.json()["input_scope"] == "host_only"
        assert token not in allowed.text
        assert allowed.json()["risk_score"] == 22
        assert {reason["code"] for reason in allowed.json()["reasons"]} == {"ip_literal"}
        with Session(postgres) as db:
            assert db.scalar(select(ExtensionClient.token_hash)) == token_hash(token)
            assert revoke_client(db, client_id)
            db.commit()
        assert test.get(policy_url, headers=headers).status_code == 401
        with Session(postgres) as db:
            assert db.scalar(select(SecurityEvent.kind).where(SecurityEvent.extension_client_id == client_id)) == "analysis"
            assert db.scalar(select(func.count(Analysis.id))) == 0


def test_extension_event_idempotency_and_unverified_source(postgres: Engine) -> None:
    with Session(postgres) as db:
        _, token = issue_client(db, "event_test")
        db.commit()
    headers = {"Authorization": f"Bearer {token}", "Origin": EXTENSION_ORIGIN}
    payload = {"kind": "policy_installed", "event_id": str(uuid4()),
               "rule_id": 1001, "policy_version": "extension-lab-1.0.0"}
    with get_client(postgres) as test:
        target = "/api/v1/extension/events"
        assert test.post(target, json=payload, headers=headers).status_code == 204
        assert test.post(target, json=payload, headers=headers).status_code == 204
        assert test.post(target, json={**payload, "kind": "block_confirmed"}, headers=headers).status_code == 422
        assert test.post(target, json={**payload, "url": "https://texto.example"}, headers=headers).status_code == 422
        assert test.post(target, json={**payload, "policy_version": "extension-lab-9.0.0"}, headers=headers).status_code == 422
    with Session(postgres) as db:
        assert db.scalar(select(func.count(SecurityEvent.id))) == 1
        row = db.scalar(select(SecurityEvent))
        assert row.kind == "policy_installed" and row.result == "client_reported"
        assert row.evidence_ref is None and row.actor_id is None
        assert row.event_metadata == {"rule_id": 1001, "policy_version": "extension-lab-1.0.0"}
