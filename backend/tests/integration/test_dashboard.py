import csv
from datetime import UTC, datetime, timedelta
from hashlib import sha256
from io import StringIO
from pathlib import Path
from uuid import uuid4

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import Engine, select, text
from sqlalchemy.orm import Session

from app.auth.passwords import PASSWORDS
from app.auth.sessions import issue_session
from app.core.config import Settings
from app.core.http import COOKIE_NAME
from app.main import create_app
from app.models.records import SessionRecord, User
from app.schemas.dashboard import ExperimentManifest
from app.services.event_retention import prune_lab_events
from app.services.lab_evidence import RunnerReport, import_confirmed_blocks, import_experiment

pytestmark = pytest.mark.postgres
ORIGIN = "http://localhost:8080"
EVIDENCE = Path(__file__).resolve().parents[3] / "docs" / "evidence"
REPORT = "fase-3-mv3/T06-T09_Chromium_2026-12-04.json"


@pytest.fixture
def operator(postgres: Engine, fictitious_password: str):
    with Session(postgres) as db, db.begin():
        password_hash = PASSWORDS.hash(fictitious_password)
        db.add_all([
            User(username="audit_lab", password_hash=password_hash, auth_mode="password", role="admin", active=True),
            User(username="employee_lab", password_hash=password_hash, auth_mode="password", role="user", active=True),
        ])
    with TestClient(create_app(Settings(ORIGIN), lambda: postgres), base_url=ORIGIN) as client:
        response = client.post("/api/v1/auth/login", headers={"Origin": ORIGIN},
                               json={"username": "audit_lab", "password": fictitious_password})
        assert response.status_code == 200
        yield client, {"Origin": ORIGIN, "X-CSRF-Token": response.json()["csrf_token"]}


def test_dashboard_aggregates_filters_events_and_exports(postgres: Engine, operator) -> None:
    client, headers = operator
    for sample in ("http://u:p@nubaluna-login.example:8081/login/path?q=query#fragment", "https://agenda.example"):
        assert client.post("/api/v1/analysis/url", headers=headers, json={"url": sample}).status_code == 201
    report = RunnerReport.model_validate_json((EVIDENCE / REPORT).read_bytes())
    with Session(postgres) as db, db.begin():
        assert import_confirmed_blocks(db, report, REPORT) == 2
        assert import_confirmed_blocks(db, report, REPORT) == 0
        # Un reporte de instalación nunca incrementa el indicador de bloqueo.
        db.execute(text("""
            INSERT INTO security_events (id, correlation_id, timestamp, kind, severity, source, result, metadata)
            VALUES (gen_random_uuid(), gen_random_uuid(), now(), 'policy_installed', 'bajo',
                    'extension', 'client_reported', '{"policy_version":"extension-lab-1.0.0"}')
        """))
    response = client.get("/api/v1/dashboard/overview")
    assert response.status_code == 200, response.text
    data = response.json()
    with postgres.connect() as db:
        expected = db.execute(text("""
            SELECT (SELECT count(*) FROM analyses),
                   (SELECT count(*) FROM analyses WHERE risk_level = 'alto'),
                   count(*) FILTER (WHERE kind = 'alert'),
                   count(*) FILTER (WHERE kind = 'block_confirmed' AND source = 'runner'
                                    AND result = 'confirmed' AND evidence_ref IS NOT NULL),
                   count(*) FILTER (WHERE kind = 'session_revoked') FROM security_events
        """)).one()
    assert tuple(data[key] for key in ("total", "high_risk", "alerts", "confirmed_blocks", "revoked_sessions")) == expected
    assert expected == (2, 1, 1, 2, 0)
    assert sum(data["categories"].values()) == 2
    day = report.utc.date().isoformat()
    filters = {"source": "runner", "mode": "prevencion", "severity": "alto", "dataset": "lab",
               "start": day, "end": day}
    filtered = client.get("/api/v1/dashboard/overview", params=filters).json()
    assert filtered["total"] == 0 and filtered["confirmed_blocks"] == 2
    assert filtered["daily"] == [{"day": day, "analyses": 0, "alerts": 0, "confirmed_blocks": 2, "revoked_sessions": 0}]
    first = client.get("/api/v1/events", params={**filters, "limit": 1}).json()
    second = client.get("/api/v1/events", params={**filters, "limit": 1, "offset": first["next_offset"]}).json()
    assert first["items"][0]["id"] != second["items"][0]["id"] and second["next_offset"] is None
    block = client.get("/api/v1/events/" + first["items"][0]["id"]).json()
    assert block["evidence_status"] == "confirmado" and block["evidence_ref"].startswith(REPORT)
    installed = client.get("/api/v1/events", params={"source": "extension", "mode": "prevencion"}).json()["items"]
    assert installed[0]["evidence_status"] == "reportado" and installed[0]["policy_version"] == "extension-lab-1.0.0"
    assert client.get(f"/api/v1/events/{uuid4()}").status_code == 404
    assert client.get("/api/v1/events?limit=101").status_code == 422
    assert client.get("/api/v1/dashboard/overview?start=2026-04-12&end=2026-01-01").status_code == 422
    assert client.get("/api/v1/dashboard/overview?unknown=1").status_code == 422
    assert client.post("/api/v1/dashboard/metrics/export/csv", json=filters,
                       headers={"Origin": ORIGIN}).status_code == 403
    response = client.post("/api/v1/dashboard/metrics/export/csv", json=filters, headers=headers)
    assert response.status_code == 200 and response.headers["cache-control"] == "no-store"
    csv_rows = list(csv.DictReader(StringIO(response.text)))
    assert {"metric": "confirmed_blocks", "group": "total", "value": "2"} in csv_rows
    exported = client.post("/api/v1/dashboard/analyses/export/json", json={"severity": "alto"}, headers=headers)
    assert [row["redacted_input"] for row in exported.json()] == ["http://nubaluna-login.example:8081"]
    assert "message_details" not in exported.text and "#fragment" not in exported.text
    assert client.post("/api/v1/events/export/json", json=filters, headers=headers).json() == [
        first["items"][0], second["items"][0],
    ]
    audit = client.get("/api/v1/audit").json()["items"]
    assert {item["channel"] for item in audit if item["action"] == "export_created"} == {"metrics", "analyses", "events"}


def test_dashboard_roles_and_passive_polling(postgres: Engine, operator) -> None:
    client, _ = operator
    with Session(postgres) as db, db.begin():
        employee = db.scalar(select(User).where(User.role == "user"))
        employee_cookie = issue_session(db, employee, None)
    with postgres.connect() as db:
        statement = text("""
            SELECT last_seen_at FROM sessions JOIN users ON users.id = sessions.user_id WHERE users.role = 'admin'
        """)
        last_seen = db.scalar(statement)
        assert client.get("/api/v1/dashboard/overview").status_code == 200
        assert db.scalar(statement) == last_seen
    admin_session = client.cookies.get(COOKIE_NAME)
    client.cookies.clear()
    protected = (
        "/dashboard/overview", "/dashboard/analyses", "/events", f"/events/{uuid4()}", "/audit", "/experiments",
        f"/experiments/{uuid4()}/results", "/dashboard/extension/policy", "/admin/portal/identities",
        "/dashboard/portal/sessions",
    )
    for endpoint in protected:
        assert client.get(f"/api/v1{endpoint}").status_code == 401
    client.cookies.set(COOKIE_NAME, employee_cookie)
    for endpoint in protected:
        assert client.get(f"/api/v1{endpoint}").status_code == 403
    assert client.post("/api/v1/events/export/json", json={}, headers={"Origin": ORIGIN}).status_code == 403
    client.cookies.clear()
    client.cookies.set(COOKIE_NAME, admin_session)
    assert client.get("/api/v1/admin/portal/identities").json()["items"] == [{
        "username": "employee_lab", "active": True, "auth_mode": "password", "passkey_registered": False,
    }]
    assert len(client.get("/api/v1/dashboard/portal/sessions?limit=1").json()["items"]) == 1


def test_experiment_registry_exports_and_migration(postgres: Engine, operator, migration_config: Config) -> None:
    client, headers = operator
    with postgres.connect() as connection:
        migration_config.attributes["connection"] = connection
        command.downgrade(migration_config, "0004_portal_webauthn")
        command.upgrade(migration_config, "head")
    assert client.get("/api/v1/audit").json()["items"]
    assert client.get("/api/v1/experiments").json()["items"] == []
    now = datetime.now(UTC)
    manifest = ExperimentManifest(
        id=uuid4(), protocol_version="fixture-t16", experiment="E1", scenario="fixture-aceptacion",
        dataset_kind="fixture", dataset_hash=sha256(b"fixture").hexdigest(),
        configuration_hash=sha256(b"config").hexdigest(), versions={"runner": "test"},
        started_at=now, finished_at=now + timedelta(seconds=1), status="completed",
        results=[{"case_id": f"fixture-{index}", "expected": "legitimate", "actual": "legitimate",
                  "started_at": now, "finished_at": now, "outcome": "pass"} for index in range(2)],
    )
    checksum = sha256(manifest.model_dump_json().encode()).hexdigest()
    with Session(postgres) as db, db.begin():
        assert import_experiment(db, manifest, checksum, EVIDENCE) == 2
    with Session(postgres) as db, db.begin():
        assert import_experiment(db, manifest, checksum, EVIDENCE) == 0
    with pytest.raises(ValueError, match="otro manifiesto"), Session(postgres) as db, db.begin():
        import_experiment(db, manifest, "0" * 64, EVIDENCE)
    postgres.dispose()
    registered = client.get("/api/v1/experiments?experiment=E1")
    assert registered.status_code == 200
    run = registered.json()["items"][0]
    assert run["cases"] == 2 and run["dataset_kind"] == "fixture" and run["manifest_hash"] == checksum
    result_path = f"/api/v1/experiments/{manifest.id}"
    assert client.get(result_path + "/results?limit=1").json()["next_offset"] == 1
    csv_response = client.post(result_path + "/export/csv", json={}, headers=headers)
    assert csv_response.status_code == 200
    assert len(list(csv.DictReader(StringIO(csv_response.text)))) == 2
    exported = client.post(result_path + "/export/json", json={}, headers=headers).json()
    assert exported["run"] == run and len(exported["items"]) == 2
    with Session(postgres) as db:
        assert db.scalar(select(SessionRecord.id)) is not None


def test_evidence_requires_both_signals_and_retention_preserves_protected_rows(postgres: Engine) -> None:
    report = RunnerReport.model_validate_json((EVIDENCE / REPORT).read_bytes())
    case = next(item for item in report.cases if item["scenario"] == "prevencion-riesgo")
    invalid = report.model_copy(update={"cases": [{**case, "server_after": case["server_before"] + 1}]})
    with pytest.raises(ValueError, match="contador"), Session(postgres) as db, db.begin():
        import_confirmed_blocks(db, invalid, REPORT)
    cutoff = datetime.now(UTC) - timedelta(days=30)
    with Session(postgres) as db:
        db.execute(text("""
            INSERT INTO security_events (id, correlation_id, timestamp, kind, severity, source, result, evidence_ref)
            SELECT gen_random_uuid(), gen_random_uuid(), now() - interval '40 days', 'analysis', 'bajo',
                   source, 'registered', reference
            FROM (VALUES ('manual', NULL), ('extension', 'redacted-evidence'), ('auth', NULL)) AS x(source, reference)
        """))
        assert prune_lab_events(db, cutoff, apply=False) == 1
        assert prune_lab_events(db, cutoff, apply=True) == 1
        assert prune_lab_events(db, cutoff, apply=False) == 0
        assert db.execute(text("SELECT source FROM security_events ORDER BY source")).scalars().all() == [
            "auth", "extension",
        ]
        db.rollback()
