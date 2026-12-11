"""Test the local stack with verified PostgreSQL binaries and no Docker daemon."""

import argparse
import json
import os
import secrets
import shutil
import socket
import subprocess
import sys
from pathlib import Path
from time import monotonic, sleep
from urllib.error import HTTPError, URLError
from urllib.request import ProxyHandler, build_opener
from uuid import uuid4

import psycopg
from psycopg import sql

ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / "backend"
FRONTEND = ROOT / "frontend"
PG_PORT = 55432
OWNER = "identityshield_owner"
RUNTIME = "identityshield_api"
DATABASE = "identityshield_test"


def assert_ports_available(extension_lab: bool) -> None:
    for port in (PG_PORT, 8000, 8080, *((8081,) if extension_lab else ())):
        with socket.socket() as probe:
            probe.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
            probe.bind(("127.0.0.1", port))


def wait_for_status(url: str, expected: int) -> None:
    opener = build_opener(ProxyHandler({}))
    deadline = monotonic() + 20
    while monotonic() < deadline:
        try:
            with opener.open(url, timeout=5) as response:
                if response.status == expected:
                    return
        except HTTPError as error:
            if error.code == expected:
                return
        except (URLError, TimeoutError, ConnectionError):
            pass
        sleep(0.2)
    raise RuntimeError(f"No se obtuvo HTTP {expected} en {url}")


def database_env(user: str, password: str) -> dict[str, str]:
    env = os.environ.copy()
    env.pop("IDENTITYSHIELD_DATABASE_URL", None)
    env.update(PGHOST="127.0.0.1", PGPORT=str(PG_PORT), PGDATABASE=DATABASE, PGUSER=user,
               PGPASSWORD=password, IDENTITYSHIELD_ORIGIN="http://localhost:8080")
    return env


def provision_database(owner_password: str, api_password: str) -> None:
    with psycopg.connect(host="127.0.0.1", port=PG_PORT, user=OWNER, dbname="postgres",
                         password=owner_password, autocommit=True, connect_timeout=5) as connection:
        connection.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(DATABASE)))
        connection.execute(sql.SQL(
            "CREATE ROLE identityshield_api LOGIN PASSWORD {} NOSUPERUSER NOCREATEDB NOCREATEROLE"
        ).format(sql.Literal(api_password)))
    with psycopg.connect(host="127.0.0.1", port=PG_PORT, user=OWNER, dbname=DATABASE,
                         password=owner_password, autocommit=True, connect_timeout=5) as connection:
        connection.execute("REVOKE ALL ON DATABASE identityshield_test FROM PUBLIC")
        connection.execute("REVOKE ALL ON SCHEMA public FROM PUBLIC")
        connection.execute("GRANT CONNECT ON DATABASE identityshield_test TO identityshield_api")
        connection.execute("GRANT USAGE ON SCHEMA public TO identityshield_api")


def stop_process(process: subprocess.Popen) -> None:
    if process.poll() is None:
        process.terminate()
        process.wait(timeout=10)


def verify_extension_lab(run: Path, browser_cache: Path, owner_env: dict[str, str],
                         api: subprocess.Popen) -> None:
    wait_for_status("http://127.0.0.1:8081/evidence", 200)
    issued = subprocess.run(
        [sys.executable, "-m", "app.auth.extension_clients", "issue", "chromium_lab"],
        cwd=BACKEND, env=owner_env, check=True, capture_output=True, text=True,
    )
    token = issued.stdout.strip().splitlines()[-1]
    command = ["node", "node_modules/@playwright/test/cli.js", "test", "extension.spec.ts"]
    process = subprocess.Popen(command, cwd=FRONTEND, env={
        **os.environ, "PLAYWRIGHT_BROWSERS_PATH": str(browser_cache),
        "IDENTITYSHIELD_EXTENSION_TEST_TOKEN": token, "IDENTITYSHIELD_EXTENSION_TEST_CONTROL": str(run),
    })
    requested = False
    deadline = monotonic() + 105
    try:
        while process.poll() is None and monotonic() < deadline:
            if not requested and (run / "request-api-stop").exists():
                stop_process(api)
                requested = True
                print("API de prueba detenida. El servidor neutro sigue activo.", flush=True)
            sleep(0.15)
        if process.poll() != 0 or not requested:
            raise RuntimeError("Playwright no completó la prueba integral de la extensión.")
    finally:
        stop_process(process)

    with psycopg.connect(host="127.0.0.1", port=PG_PORT, user=OWNER, dbname=DATABASE,
                         password=owner_env["PGPASSWORD"], connect_timeout=5) as connection:
        rows = connection.execute("""
            SELECT kind, result, count(*) FROM security_events WHERE source = 'extension'
            GROUP BY kind, result ORDER BY kind, result
        """).fetchall()
    expected = [("analysis", "host_analyzed", 1), ("policy_installed", "client_reported", 2),
                ("policy_removed", "client_reported", 1)]
    if rows != expected:
        raise RuntimeError(f"Eventos de laboratorio distintos de lo esperado: {rows}")
    print("PostgreSQL: un análisis de host, dos instalaciones y una retirada reportadas. "
          "Los bloqueos confirmados se documentan en el runner, no en la telemetría.", flush=True)


def verify_dashboard_lab(run: Path, browser_cache: Path, owner_env: dict[str, str],
                         admin_password: str, pg_ctl: list, pg_log: Path) -> None:
    reference = "fase-3-mv3/T06-T09_Chromium_2026-12-04.json"
    checksum = "7acaaf71b1e0a44bb5c1501e657b9b942405ad787de5e256731bc8b813e9483b"
    importer = [
        sys.executable, "-m", "app.services.lab_evidence", "extension", reference, checksum,
    ]
    import_env = {**owner_env, "PYTHONPATH": str(BACKEND)}
    for count in (2, 0):
        loaded = subprocess.run(importer, cwd=ROOT, env=import_env, check=True, capture_output=True, text=True)
        if json.loads(loaded.stdout) != {"inserted": count}:
            raise RuntimeError("Importación de evidencia previa incorrecta.")
    print("Verificada la importación idempotente de dos bloqueos observados en T07 y T09.", flush=True)

    command = ["node", "node_modules/@playwright/test/cli.js", "test", "dashboard.spec.ts"]
    process = subprocess.Popen(command, cwd=FRONTEND, env={
        **os.environ, "PLAYWRIGHT_BROWSERS_PATH": str(browser_cache), "IDENTITYSHIELD_E2E_USERNAME": "admin_lab",
        "IDENTITYSHIELD_E2E_PASSWORD": admin_password, "IDENTITYSHIELD_DASHBOARD_TEST_CONTROL": str(run),
    })
    stopped = resumed = False
    deadline = monotonic() + 170
    try:
        while process.poll() is None and monotonic() < deadline:
            if not stopped and (run / "request-database-stop").exists():
                subprocess.run([*pg_ctl, "-m", "fast", "stop"], check=True)
                stopped = True
            if stopped and not resumed and (run / "request-database-start").exists():
                subprocess.run([*pg_ctl, "-l", pg_log, "start"], check=True,
                               creationflags=subprocess.CREATE_NO_WINDOW)
                resumed = True
            sleep(0.15)
        if process.poll() != 0 or not resumed:
            raise RuntimeError("Playwright no completó la prueba de dashboard y reinicio.")
    finally:
        stop_process(process)
    observed = json.loads((run / "dashboard-observed.json").read_text(encoding="utf-8"))
    with psycopg.connect(host="127.0.0.1", port=PG_PORT, user=OWNER, dbname=DATABASE,
                         password=owner_env["PGPASSWORD"], connect_timeout=5) as connection:
        totals = connection.execute("""
            SELECT (SELECT count(*) FROM analyses) AS total,
                   (SELECT count(*) FROM analyses WHERE risk_level = 'alto') AS high_risk,
                   count(*) FILTER (WHERE kind = 'alert') AS alerts,
                   count(*) FILTER (WHERE kind = 'block_confirmed' AND source = 'runner'
                        AND result = 'confirmed' AND evidence_ref IS NOT NULL) AS confirmed_blocks,
                   count(*) FILTER (WHERE kind = 'session_revoked') AS revoked_sessions
            FROM security_events
        """)
        direct = dict(zip((item.name for item in totals.description), totals.fetchone(), strict=True))
        api_grants = connection.execute("""
            SELECT has_table_privilege('identityshield_api', 'experiment_runs', 'SELECT'),
                   has_table_privilege('identityshield_api', 'experiment_runs', 'INSERT'),
                   has_table_privilege('identityshield_api', 'security_events', 'DELETE')
        """).fetchone()
    if direct != observed["metrics"] or api_grants != (True, False, False):
        raise RuntimeError(f"El dashboard no coincide con PostgreSQL o hay permisos inesperados: {direct}, {api_grants}")
    observed["postgres_after_restart"] = direct
    observed["runtime_privileges"] = {"experiment_select": True, "experiment_insert": False, "event_delete": False}
    (run / "T14-T16-verification.json").write_text(json.dumps(observed, indent=2) + "\n", encoding="utf-8")
    print(f"PostgreSQL coincide con las cifras del navegador y del CSV: {direct}", flush=True)


def verify_experimental_lab(run: Path, browser_cache: Path, owner_env: dict[str, str], admin_password: str,
                            pg_version: str, e1: list[Path],
                            output: Path, evidence_root: Path) -> None:
    wait_for_status("http://127.0.0.1:8081/evidence", 200)
    account_setup = subprocess.run([sys.executable, "-m", "app.auth.lab_accounts"], cwd=BACKEND, env=owner_env,
                                   check=True, capture_output=True, text=True)
    accounts = json.loads(account_setup.stdout)
    extension_setup = subprocess.run(
        [sys.executable, "-m", "app.auth.extension_clients", "issue", "experiment_lab"],
        cwd=BACKEND, env=owner_env, check=True, capture_output=True, text=True,
    )
    shell = shutil.which("pwsh") or shutil.which("powershell")
    sampler = None
    if shell:
        # The Windows venv launcher may have a different PID from the worker serving requests.
        api_pid = int((run / "api-worker.pid").read_text(encoding="ascii"))
        with (run / "api-sampler.log").open("wb") as log:
            sampler = subprocess.Popen([
                shell, "-NoProfile", "-NonInteractive", "-File", str(ROOT / "scripts" / "sample_lab_api.ps1"),
                "-ApiProcessId", str(api_pid), "-RunDirectory", str(run),
            ], stdout=log, stderr=subprocess.STDOUT, creationflags=subprocess.CREATE_NO_WINDOW)
    try:
        subprocess.run(["node", "node_modules/@playwright/test/cli.js", "test",
                        "experimentIdentity.spec.ts", "experimentNavigation.spec.ts"], cwd=FRONTEND, check=True, env={
            **os.environ, "PLAYWRIGHT_BROWSERS_PATH": str(browser_cache), "IDENTITYSHIELD_PHASE6_OUTPUT": str(run),
            "IDENTITYSHIELD_PHASE6_POSTGRES": pg_version, "IDENTITYSHIELD_PHASE6_ADMIN": admin_password,
            "IDENTITYSHIELD_PHASE6_PASSWORD": accounts["password"],
            "IDENTITYSHIELD_PHASE6_BOOTSTRAP": accounts["bootstrap"],
            "IDENTITYSHIELD_PHASE6_EXTENSION": extension_setup.stdout.strip().splitlines()[-1],
        })
    finally:
        if sampler:
            stop_process(sampler)
    sources = [*e1, run / "E2.json", run / "E3.json"]
    command = [sys.executable, "-m", "app.experiments.report", "--output", str(output), "--latency",
               str(run / "latency.json"), "--evidence-root", str(evidence_root), "--register"]
    runtime_samples = run / "api-process-samples.json"
    if runtime_samples.is_file():
        command.extend(("--api-samples", str(runtime_samples)))
    for source in sources:
        command.extend(("--input", str(source)))
    subprocess.run(command, cwd=ROOT, env={**owner_env, "PYTHONPATH": str(BACKEND)}, check=True)
    for image in run.glob("T17_*.png"):
        shutil.copyfile(image, output / image.name)
    report = json.loads((output / "metrics.json").read_text(encoding="utf-8"))
    expected: dict[tuple[str, str], int] = {}
    for item in report["runs"]:
        key = item["experiment"], item["dataset_kind"]
        expected[key] = expected.get(key, 0) + item["rows"]
    with psycopg.connect(host="127.0.0.1", port=PG_PORT, user=OWNER, dbname=DATABASE,
                         password=owner_env["PGPASSWORD"], connect_timeout=5) as connection:
        actual = {
            (experiment, kind): count for experiment, kind, count in connection.execute("""
                SELECT experiment, dataset_kind, count(*) FROM experiment_runs AS r
                JOIN experiment_results AS c ON r.id = c.run_id GROUP BY experiment, dataset_kind
            """)
        }
    if actual != expected:
        raise RuntimeError("El informe y los registros de PostgreSQL difieren.")
    print(f"PostgreSQL confirmó {sum(actual.values())} observaciones del informe T17: {actual}.", flush=True)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--postgres-bin", type=Path, required=True)
    parser.add_argument("--browser-cache", type=Path, required=True)
    parser.add_argument("--ml-smoke-root", type=Path, help="Directory of trusted fixture models from the local CLI.")
    parser.add_argument("--skip-backend-suite", action="store_true",
                        help="Ejecuta solo el recorrido de navegador cuando Pytest ya se verificó en esta regresión.")
    scenario = parser.add_mutually_exclusive_group()
    scenario.add_argument("--extension-lab", action="store_true", help="Verifica T06–T09 con Chromium y API real.")
    scenario.add_argument("--iam-lab", action="store_true", help="Verifica las cuentas A/B y WebAuthn en Chromium.")
    scenario.add_argument("--dashboard-lab", action="store_true", help="Verifica T14–T16 y reinicio de PostgreSQL.")
    scenario.add_argument("--experimental-lab", action="store_true", help="Ejecuta E2/E3, latencia y registro de T17.")
    parser.add_argument("--e1-input", action="append", type=Path, default=[], help="Registro E1 redactado, repetible.")
    parser.add_argument("--experiment-output", type=Path, help="Nuevo directorio de informe en docs/evidence.")
    args = parser.parse_args()
    if args.skip_backend_suite and not (args.extension_lab or args.iam_lab or args.dashboard_lab
                                        or args.experimental_lab):
        parser.error("--skip-backend-suite requiere un recorrido de navegador explícito.")
    if os.name != "nt":
        parser.error("Usa Compose en Linux.")
    bin_dir = args.postgres_bin.resolve(strict=True)
    browser_cache = args.browser_cache.resolve(strict=True)
    evidence_root = (ROOT / "docs" / "evidence").resolve()
    if args.experimental_lab:
        if args.experiment_output is None:
            parser.error("--experimental-lab requiere --experiment-output.")
        output = args.experiment_output.resolve()
        if output == evidence_root or not output.is_relative_to(evidence_root) or output.exists():
            parser.error("Selecciona un nuevo directorio bajo docs/evidence.")
    elif args.e1_input or args.experiment_output:
        parser.error("Los registros E1 y el informe requieren --experimental-lab.")
    phase = ("phase6" if args.experimental_lab else "phase5" if args.dashboard_lab
             else "phase4" if args.iam_lab else "phase3" if args.extension_lab else "phase1")
    run = ROOT / ".cache" / f"{phase}-{uuid4().hex}"
    run.mkdir(parents=True)
    use_neutral = args.extension_lab or args.iam_lab or args.experimental_lab
    assert_ports_available(use_neutral)

    owner_password, api_password, admin_password = (secrets.token_urlsafe(32) for _ in range(3))
    owner_env = database_env(OWNER, owner_password)
    api_env = database_env(RUNTIME, api_password)
    api_env.pop("IDENTITYSHIELD_MODELS_DIR", None)
    api_env.pop("IDENTITYSHIELD_URL_CARD_SHA256", None)
    api_env.pop("IDENTITYSHIELD_MESSAGE_CARD_SHA256", None)
    api_env.pop("IDENTITYSHIELD_ALLOW_FIXTURE_MODELS", None)
    if args.ml_smoke_root:
        models = args.ml_smoke_root.resolve(strict=True)
        api_env.update(IDENTITYSHIELD_MODELS_DIR=str(models), IDENTITYSHIELD_ALLOW_FIXTURE_MODELS="1")
        for task in ("url", "message"):
            api_env[f"IDENTITYSHIELD_{task.upper()}_CARD_SHA256"] = (
                models / task / "model_card.sha256"
            ).read_text(encoding="ascii").strip()
    pwfile = run / "init-password"
    pwfile.write_text(owner_password + "\n", encoding="ascii")
    data = run / "data"
    try:
        subprocess.run([
            bin_dir / "initdb.exe", "-D", data, "-U", OWNER, "--auth=scram-sha-256",
            "--pwfile", pwfile, "--encoding=UTF8", "--locale=C",
        ], check=True)
    finally:
        pwfile.unlink(missing_ok=True)

    with (data / "postgresql.conf").open("a", encoding="ascii") as config:
        config.write(f"\nlisten_addresses = '127.0.0.1'\nport = {PG_PORT}\nlog_min_error_statement = panic\n")
    pg_ctl = [bin_dir / "pg_ctl.exe", "-D", data, "-w", "-t", "20"]
    pg_log = run / "postgres.log"
    processes: list[subprocess.Popen] = []
    try:
        subprocess.run([*pg_ctl, "-l", pg_log, "start"], check=True, creationflags=subprocess.CREATE_NO_WINDOW)
        provision_database(owner_password, api_password)
        subprocess.run([sys.executable, "-m", "alembic", "upgrade", "head"], cwd=BACKEND, env=owner_env, check=True)
        provision = (
            "import os\n"
            "from app.auth.provision import create_admin\n"
            "assert create_admin('admin_lab', os.environ['IDENTITYSHIELD_SEED_PASSWORD'])\n"
        )
        subprocess.run([sys.executable, "-c", provision], cwd=BACKEND, check=True,
                       env={**owner_env, "IDENTITYSHIELD_SEED_PASSWORD": admin_password})
        if not args.skip_backend_suite:
            subprocess.run([sys.executable, "-m", "pytest", "-q", "--tb=line", "--durations=5"], cwd=BACKEND,
                           check=True, env={**owner_env, "IDENTITYSHIELD_PG_TEST": "1"})
        api_command = [sys.executable, "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1",
                       "--no-access-log", "--no-proxy-headers"]
        if args.experimental_lab:
            api_code = (
                "import os, sys\n"
                "from pathlib import Path\n"
                "import uvicorn\n"
                "Path(sys.argv[1]).write_text(str(os.getpid()), encoding='ascii')\n"
                "uvicorn.run('app.main:app', host='127.0.0.1', access_log=False, proxy_headers=False)\n"
            )
            api_command = [sys.executable, "-c", api_code, str(run / "api-worker.pid")]
        jobs = [
            ("api", api_command, BACKEND, api_env),
            ("web", ["node", "node_modules/vite/bin/vite.js", "preview"], FRONTEND, os.environ),
        ]
        if use_neutral:
            jobs.append(("neutral", [sys.executable, str(ROOT / "lab" / "neutral-site" / "server.py")], ROOT, os.environ))
        for name, command, cwd, env in jobs:
            with (run / f"{name}.log").open("wb") as log:
                processes.append(subprocess.Popen(command, cwd=cwd, env=env, stdout=log,
                                                   stderr=subprocess.STDOUT, creationflags=subprocess.CREATE_NO_WINDOW))
        readiness = "http://127.0.0.1:8080/api/v1/ready"
        wait_for_status(readiness, 200)
        if args.experimental_lab:
            pg_version = subprocess.check_output([bin_dir / "postgres.exe", "--version"], text=True).strip().split()[-1]
            verify_experimental_lab(run, browser_cache, owner_env, admin_password, pg_version,
                                    [item.resolve(strict=True) for item in args.e1_input], output, evidence_root)
            return
        if args.dashboard_lab:
            verify_dashboard_lab(run, browser_cache, owner_env, admin_password, pg_ctl, pg_log)
            return
        if args.extension_lab:
            verify_extension_lab(run, browser_cache, owner_env, processes[0])
            return
        if args.iam_lab:
            wait_for_status("http://127.0.0.1:8081/evidence", 200)
            fixtures = subprocess.run([sys.executable, "-m", "app.auth.lab_accounts"], cwd=BACKEND,
                                      env=owner_env, check=True, capture_output=True, text=True)
            access = json.loads(fixtures.stdout)
            with psycopg.connect(host="127.0.0.1", port=PG_PORT, user=OWNER, dbname=DATABASE,
                                 password=owner_password, connect_timeout=5) as connection:
                connection.execute("INSERT INTO users (id, username, auth_mode, role, active) VALUES "
                                   "(gen_random_uuid(), 'cuenta_control', 'passkey_only', 'user', true)")
            subprocess.run(["node", "node_modules/@playwright/test/cli.js", "test", "iam.spec.ts", "analysis.spec.ts"],
                           cwd=FRONTEND, check=True, env={
                               **os.environ, "PLAYWRIGHT_BROWSERS_PATH": str(browser_cache),
                               "IDENTITYSHIELD_E2E": "1", "IDENTITYSHIELD_E2E_USERNAME": "admin_lab",
                               "IDENTITYSHIELD_E2E_PASSWORD": admin_password,
                               "IDENTITYSHIELD_E2E_EXPECT_FIXTURE": "1" if args.ml_smoke_root else "0",
                               "IDENTITYSHIELD_IAM_E2E": "1", "IDENTITYSHIELD_IAM_FIXTURE_PASSWORD": access["password"],
                               "IDENTITYSHIELD_IAM_FIXTURE_BOOTSTRAP": access["bootstrap"],
                           })
            with psycopg.connect(host="127.0.0.1", port=PG_PORT, user=OWNER, dbname=DATABASE,
                                 password=owner_password, connect_timeout=5) as connection:
                credential = connection.execute("""
                    SELECT u.password_hash IS NULL, c.sign_count > 0, b.consumed_at IS NOT NULL
                    FROM users u JOIN passkey_credentials c ON c.user_id = u.id
                                 JOIN passkey_enrollments b ON b.user_id = u.id
                    WHERE u.username = 'cuenta_b'
                """).fetchone()
                retained = connection.execute("""
                    SELECT count(*) FROM webauthn_challenges WHERE consumed_at IS NOT NULL AND state::jsonb <> '{}'::jsonb
                """).fetchone()[0]
            if credential != (True, True, True) or retained:
                raise RuntimeError("La verificación de persistencia de la passkey o la limpieza de retos falló.")
            print("PostgreSQL verificó la passkey de B sin hash de contraseña, el contador actualizado, "
                  "el código consumido y la limpieza de los retos usados.", flush=True)
            return
        subprocess.run(["node", "node_modules/@playwright/test/cli.js", "test"], cwd=FRONTEND, check=True, env={
            **os.environ, "PLAYWRIGHT_BROWSERS_PATH": str(browser_cache), "IDENTITYSHIELD_E2E": "1",
            "IDENTITYSHIELD_E2E_USERNAME": "admin_lab", "IDENTITYSHIELD_E2E_PASSWORD": admin_password,
            "IDENTITYSHIELD_E2E_EXPECT_FIXTURE": "1" if args.ml_smoke_root else "0",
        })
        subprocess.run([*pg_ctl, "-m", "fast", "stop"], check=True)
        wait_for_status(readiness, 503)
        wait_for_status("http://127.0.0.1:8080/api/v1/health", 200)
        print("PostgreSQL detenido: readiness 503, health 200.", flush=True)
        subprocess.run([*pg_ctl, "-l", pg_log, "start"], check=True, creationflags=subprocess.CREATE_NO_WINDOW)
        wait_for_status(readiness, 200)
        with psycopg.connect(host="127.0.0.1", port=PG_PORT, user=OWNER, dbname=DATABASE,
                             password=owner_password, connect_timeout=5) as connection:
            counts = connection.execute("SELECT (SELECT count(*) FROM analyses), "
                                        "(SELECT count(*) FROM security_events WHERE kind = 'analysis')").fetchone()
            if args.ml_smoke_root:
                model_counts = connection.execute(
                    "SELECT (SELECT count(*) FROM model_versions), "
                    "(SELECT count(*) FROM analyses WHERE model_version_id IS NOT NULL)"
                ).fetchone()
                if model_counts != (2, 2):
                    raise RuntimeError(f"Modelos y decisiones vinculados después del reinicio: {model_counts}")
                print("Persisten dos versiones de modelo y dos análisis vinculados.", flush=True)
        if counts != (2, 2):
            raise RuntimeError(f"Recuento después del reinicio: {counts}")
        print("PostgreSQL reiniciado: readiness 200, dos análisis y dos eventos persistidos.", flush=True)
    finally:
        for process in reversed(processes):
            stop_process(process)
        if (data / "postmaster.pid").exists():
            subprocess.run([*pg_ctl, "-m", "fast", "stop"], check=True)
        print(f"Diagnóstico local: {run.relative_to(ROOT)}", flush=True)


if __name__ == "__main__":
    main()
