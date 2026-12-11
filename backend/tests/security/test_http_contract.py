from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine
from sqlalchemy.exc import OperationalError

from app.auth.passwords import PASSWORDS, verify_password
from app.auth.sessions import csrf_token, token_hash
from app.core.config import Settings
from app.core.extension_scope import EXTENSION_ORIGIN
from app.core.limits import MAX_BODY_BYTES
from app.main import create_app

ORIGIN = "http://localhost:8080"


@pytest.fixture
def client() -> Iterator[TestClient]:
    def unavailable_engine() -> Engine:
        raise OperationalError("statement fixture", {"redacted": "fake-secret"}, Exception("unavailable"))

    with TestClient(create_app(Settings(ORIGIN), unavailable_engine), base_url=ORIGIN) as test_client:
        yield test_client


def test_crypto_uses_argon2id_and_distinct_token_hashes(fictitious_password: str) -> None:
    encoded = PASSWORDS.hash(fictitious_password)
    assert encoded.startswith("$argon2id$")
    assert verify_password(encoded, fictitious_password)
    assert not verify_password(encoded, "fixture-invalid")
    assert not verify_password(None, fictitious_password)
    assert csrf_token(fictitious_password) != token_hash(fictitious_password)


def test_health_and_database_error(client: TestClient) -> None:
    assert client.get("/api/v1/health").json() == {"status": "ok"}
    response = client.get("/api/v1/ready")
    assert response.status_code == 503
    assert response.headers["cache-control"] == "no-store"
    assert "fake-secret" not in response.text and "statement" not in response.text


def test_fixed_origin_and_host_and_no_cors(client: TestClient) -> None:
    body = {"username": "admin_lab", "password": "ficticia"}
    for headers in ({}, {"Origin": "http://127.0.0.1:8081"}, {"Origin": f"{ORIGIN}.example"}):
        response = client.post("/api/v1/auth/login", json=body, headers=headers)
        assert response.status_code == 403
        assert "access-control-allow-origin" not in response.headers
    assert client.get("/api/v1/health", headers={"Host": "prueba.example"}).status_code == 400
    assert client.post("/api/v1/auth/login", data=body, headers={"Origin": ORIGIN}).status_code == 415


def test_extension_cors_is_scoped_and_credential_free(client: TestClient) -> None:
    headers = {"Origin": EXTENSION_ORIGIN, "Access-Control-Request-Method": "POST",
               "Access-Control-Request-Headers": "authorization,content-type"}
    allowed = client.options("/api/v1/extension/events", headers=headers)
    assert allowed.status_code == 200
    assert allowed.headers["access-control-allow-origin"] == EXTENSION_ORIGIN
    assert "access-control-allow-credentials" not in allowed.headers
    outside = client.options("/api/v1/auth/login", headers=headers)
    assert "access-control-allow-origin" not in outside.headers
    denial = client.options("/api/v1/extension/events", headers={**headers, "Origin": ORIGIN})
    assert denial.status_code == 400 and "access-control-allow-origin" not in denial.headers


def test_body_limit_with_chunked_stream(client: TestClient) -> None:
    def chunks() -> Iterator[bytes]:
        yield b"x" * MAX_BODY_BYTES
        yield b"x"

    response = client.post("/api/v1/auth/login", content=chunks(), headers={
        "Origin": ORIGIN, "Content-Type": "application/json",
    })
    assert response.status_code == 413
    assert "xxx" not in response.text


def test_validation_error_does_not_echo_body(client: TestClient) -> None:
    response = client.post(
        "/api/v1/auth/login", content=b'{"password": "fake-secret"',
        headers={"Origin": ORIGIN, "Content-Type": "application/json"},
    )
    assert response.status_code == 422
    assert "fake-secret" not in response.text


def test_login_has_bounded_rate(client: TestClient) -> None:
    for _ in range(8):
        response = client.post("/api/v1/auth/login", json={"username": "admin_lab", "password": "fixture"}, headers={"Origin": ORIGIN})
        assert response.status_code == 503
    response = client.post("/api/v1/auth/login", json={"username": "admin_lab", "password": "fixture"}, headers={"Origin": ORIGIN})
    assert response.status_code == 429
    assert response.headers["retry-after"] == "60"


@pytest.mark.parametrize("origin", ["https://example.test", "http://localhost:8080/", "http://u@localhost:8080", "http://localhost:abc"])
def test_settings_reject_invalid_origin(origin: str) -> None:
    with pytest.raises(ValueError):
        Settings(origin)
