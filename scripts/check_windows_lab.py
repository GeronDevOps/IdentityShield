"""Verify the running Windows lab and print a report without credentials."""

import argparse
import json
import sys
from http.cookiejar import CookieJar
from urllib.error import HTTPError, URLError
from urllib.request import HTTPCookieProcessor, ProxyHandler, Request, build_opener
from uuid import UUID

import psycopg
from scripts.windows_lab import ADMIN, DATABASE, ORIGIN, PG_PORT, ROOT, RUNTIME, credentials, db_env, run

API = ORIGIN + "/api/v1"
EXTENSION_ORIGIN = "chrome-extension://lfnpgefhclgbmaohidcoehoochpdimnm"


def http_client():
    return build_opener(ProxyHandler({}), HTTPCookieProcessor(CookieJar()))


def check(client, url: str, expected: int, *, body: dict | None = None, headers: dict | None = None,
          method: str | None = None):
    request = Request(url, data=json.dumps(body).encode() if body is not None else None,
                      headers={"Origin": ORIGIN, "Content-Type": "application/json", **(headers or {})},
                      method=method)
    try:
        response = client.open(request, timeout=20)
    except HTTPError as error:
        response = error
    with response:
        if response.code != expected:
            raise ValueError(f"{url}: llegó HTTP {response.code}, se esperaba {expected}.")
        if response.headers.get_content_type() == "application/json":
            return json.load(response)
        return response.read()


def check_db(values: dict) -> dict:
    with psycopg.connect(host="127.0.0.1", port=PG_PORT, user=RUNTIME, password=values["runtime"],
                         dbname=DATABASE, connect_timeout=10) as connection:
        version, address, revision, url, message, observations, account_b_keys = connection.execute("""
            SELECT current_setting('server_version'), host(inet_server_addr()),
                   (SELECT version_num FROM alembic_version),
                   count(*) FILTER (WHERE kind = 'url' AND model_version_id IS NOT NULL),
                   count(*) FILTER (WHERE kind = 'message' AND model_version_id IS NOT NULL),
                   (SELECT count(*) FROM experiment_results),
                   (SELECT count(*) FROM passkey_credentials AS p JOIN users AS u ON p.user_id = u.id
                    WHERE u.username = 'cuenta_b')
            FROM analyses
        """).fetchone()
        if address != "127.0.0.1":
            raise ValueError("PostgreSQL no respondió desde la interfaz esperada.")
    return {"postgresql": version, "db_listen_address": address, "alembic": revision,
            "persisted_ml_analyses": {"url": url, "message": message}, "experiment_observations": observations,
            "account_b_passkeys": account_b_keys}


def check_extension(values: dict) -> dict:
    code = """
import json, sys
from uuid import UUID
from sqlalchemy.orm import Session
from app.auth.extension_clients import issue_client, revoke_client
from app.core.database import get_engine
with Session(get_engine()) as db:
    if sys.argv[1] == 'issue':
        client, token = issue_client(db, 'smoke_lab')
        print(json.dumps([str(client), token]))
    else:
        if not revoke_client(db, UUID(sys.argv[2])):
            raise SystemExit(1)
    db.commit()
"""
    command = [sys.executable, "-c", code]
    kwargs = {"cwd": ROOT / "backend", "env": db_env(values, owner=True)}
    client_id, token = json.loads(run([*command, "issue"], name="token temporal de verificación", capture=True,
                                      **kwargs))
    client = http_client()
    headers = {"Authorization": f"Bearer {token}", "Origin": EXTENSION_ORIGIN}
    try:
        policy = check(client, API + "/extension/policy", 200, headers=headers)
        result = check(client, API + "/extension/analysis/host", 200,
                       headers=headers, body={"host": "127.0.0.1"})
        if result["host"] != "127.0.0.1":
            raise ValueError("La API de extensión devolvió otro host.")
    finally:
        run([*command, "revoke", str(UUID(client_id))], name="revocación del token temporal", **kwargs)
    check(client, API + "/extension/policy", 401, headers=headers)
    return {"policy_http": 200, "policy_version": policy["version"], "host_http": 200, "revoked_http": 401}


def check_app(values: dict) -> dict:
    admin = http_client()
    portal = http_client()
    check(admin, ORIGIN + "/", 200)
    check(portal, ORIGIN + "/portal", 200)
    check(admin, API + "/openapi.json", 200)
    check(admin, API + "/auth/me", 401)
    session = check(admin, API + "/auth/login", 200, body={"username": ADMIN, "password": values["admin"]})
    headers = {"X-CSRF-Token": session["csrf_token"]}
    analyses = {}
    try:
        for kind, sample in {
            "url": {"url": "https://nubaluna.example/"},
            "message": {"text": "Aviso ficticio de laboratorio. Consulta https://nubaluna.example/."},
        }.items():
            item = check(admin, API + f"/analysis/{kind}", 201, body=sample, headers=headers)
            if item["model_dataset"] != "fixture" or item["ml_status"] not in {"evaluado", "abstencion"}:
                raise ValueError(f"La inferencia fixture no está disponible para {kind}.")
            analyses[kind] = {key: item[key] for key in ("id", "model_version", "model_dataset", "ml_status")}
        check(admin, API + "/dashboard/overview", 200)
    finally:
        check(admin, API + "/auth/logout", 204, method="POST", headers=headers)
    check(admin, API + "/auth/me", 401)

    check(portal, API + "/portal/auth/login", 401, body={"username": "cuenta_b", "password": values["a"]})
    user = check(portal, API + "/portal/auth/login", 200, body={"username": "cuenta_a", "password": values["a"]})
    try:
        check(portal, API + "/portal/workspace", 200)
    finally:
        check(portal, API + "/portal/auth/logout", 204, method="POST", headers={"X-CSRF-Token": user["csrf_token"]})
    check(portal, API + "/portal/workspace", 401)
    return {"openapi_http": 200, "dashboard_http": 200, "unauthenticated_http": 401,
            "account_a_http": 200, "account_b_password_http": 401, "portal_after_logout_http": 401,
            "analysis_http": 201, "analyses": analyses}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--read-only", action="store_true", help="Comprueba el arranque y consulta los conteos.")
    args = parser.parse_args()
    try:
        values = credentials()
        client = http_client()
        endpoints = {"api": "http://127.0.0.1:8000/api/v1/health", "proxy": API + "/ready",
                     "neutral": "http://127.0.0.1:8081/evidence"}
        for url in endpoints.values():
            check(client, url, 200)
        report = {"http": dict.fromkeys(endpoints, 200)}
        if not args.read_only:
            report["app"] = check_app(values)
            report["extension_api"] = check_extension(values)
        report["database"] = check_db(values)
        print(json.dumps(report, indent=2))
    except (OSError, RuntimeError, ValueError, URLError, psycopg.Error) as error:
        print(str(error) if isinstance(error, (RuntimeError, ValueError)) else type(error).__name__)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
