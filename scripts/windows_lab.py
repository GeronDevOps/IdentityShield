"""Start and stop the persistent Windows loopback lab without Docker."""

import argparse
import ctypes
import json
import os
import secrets
import shutil
import socket
import subprocess
import sys
from contextlib import contextmanager
from ctypes import wintypes
from pathlib import Path
from tempfile import NamedTemporaryFile
from time import monotonic, sleep
from uuid import uuid4
from urllib.error import HTTPError, URLError
from urllib.request import ProxyHandler, build_opener

import psycopg
from psycopg import sql
from verify_phase1_windows import BACKEND, FRONTEND, OWNER, ROOT, RUNTIME, wait_for_status

STATE = ROOT / ".cache" / "windows-lab"
DATA = STATE / "postgres"
DATABASE = "identityshield"
PG_PORT = 55433
PG_BIN = ROOT / ".cache" / "postgresql" / "pgsql" / "bin"
VAULT = STATE / "credentials.dpapi"
STATUS = STATE / "status.json"
STOP = STATE / "stop-request"
ORIGIN = "http://localhost:8080"
SERVICES = {
    "api": "http://127.0.0.1:8000/api/v1/ready",
    "web": f"{ORIGIN}/api/v1/ready",
    "neutral": "http://127.0.0.1:8081/evidence",
}
ADMIN = "admin_lab"


class Blob(ctypes.Structure):
    _fields_ = [("size", wintypes.DWORD), ("data", ctypes.c_void_p)]


def dpapi(payload: bytes, *, protect: bool) -> bytes:
    source = ctypes.create_string_buffer(payload)
    incoming = Blob(len(payload), ctypes.addressof(source))
    outgoing = Blob()
    crypt = ctypes.WinDLL("crypt32", use_last_error=True)
    operation = crypt.CryptProtectData if protect else crypt.CryptUnprotectData
    operation.argtypes = [ctypes.POINTER(Blob), ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p,
                          ctypes.c_void_p, wintypes.DWORD, ctypes.POINTER(Blob)]
    operation.restype = wintypes.BOOL
    if not operation(ctypes.byref(incoming), None, None, None, None, 1, ctypes.byref(outgoing)):
        raise RuntimeError("Windows no pudo acceder al almacén DPAPI del usuario.")
    free = ctypes.windll.kernel32.LocalFree
    free.argtypes = [ctypes.c_void_p]
    free.restype = ctypes.c_void_p
    try:
        return ctypes.string_at(outgoing.data, outgoing.size)
    finally:
        free(outgoing.data)


def atomic_write(path: Path, payload: bytes) -> None:
    with NamedTemporaryFile(dir=STATE, delete=False) as handle:
        temporary = Path(handle.name)
        handle.write(payload)
    try:
        temporary.replace(path)
    finally:
        temporary.unlink(missing_ok=True)


def save_vault(values: dict) -> None:
    atomic_write(VAULT, dpapi(json.dumps(values).encode(), protect=True))


def credentials(*, create: bool = False) -> dict:
    if VAULT.exists():
        return json.loads(dpapi(VAULT.read_bytes(), protect=False))
    if not create or DATA.exists():
        raise RuntimeError("Faltan las credenciales DPAPI del laboratorio. Se conservaron los datos.")
    values = {name: secrets.token_urlsafe(32) for name in ("owner", "runtime", "admin", "a")}
    save_vault(values)
    return values


def clean_env() -> dict[str, str]:
    excluded = ("PG", "IDENTITYSHIELD_", "OTEL_")
    return {key: value for key, value in os.environ.items()
            if not key.upper().startswith(excluded) and key.upper() != "PYTHONPATH"}


def db_env(values: dict, *, owner: bool = False) -> dict[str, str]:
    return dict(clean_env(), PGHOST="127.0.0.1", PGPORT=str(PG_PORT), PGDATABASE=DATABASE,
                PGUSER=OWNER if owner else RUNTIME, PGPASSWORD=values["owner" if owner else "runtime"],
                IDENTITYSHIELD_ORIGIN=ORIGIN)


def run(command: list, *, name: str, cwd: Path = ROOT, env: dict | None = None,
        input_text: str | None = None, capture: bool = False) -> str:
    # Keep credential-bearing output in memory. Operation failures expose only the stage and exit code.
    result = subprocess.run(command, cwd=cwd, env=env if env is not None else clean_env(),
                            input=input_text, stdin=subprocess.DEVNULL if input_text is None else None,
                            stdout=subprocess.PIPE if capture else subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                            encoding="utf-8", errors="replace", timeout=240,
                            creationflags=subprocess.CREATE_NO_WINDOW)
    if result.returncode:
        raise RuntimeError(f"{name} terminó con código {result.returncode}.")
    return result.stdout if capture else ""


def pg_control(action: str, *options: str | Path) -> list:
    return [PG_BIN / "pg_ctl.exe", "-D", DATA, "-w", "-t", "45", *options, action]


def provision_database(values: dict) -> None:
    fields = dict(host="127.0.0.1", port=PG_PORT, user=OWNER, password=values["owner"],
                  autocommit=True, connect_timeout=5)
    with psycopg.connect(dbname="postgres", **fields) as connection:
        if connection.execute("SELECT 1 FROM pg_database WHERE datname = %s", (DATABASE,)).fetchone() is None:
            connection.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(DATABASE)))
        if connection.execute("SELECT 1 FROM pg_roles WHERE rolname = %s", (RUNTIME,)).fetchone() is None:
            connection.execute(sql.SQL(
                "CREATE ROLE {} LOGIN PASSWORD {} NOSUPERUSER NOCREATEDB NOCREATEROLE"
            ).format(sql.Identifier(RUNTIME), sql.Literal(values["runtime"])))
    with psycopg.connect(dbname=DATABASE, **fields) as connection:
        connection.execute("REVOKE ALL ON DATABASE identityshield FROM PUBLIC")
        connection.execute("REVOKE ALL ON SCHEMA public FROM PUBLIC")
        connection.execute("GRANT CONNECT ON DATABASE identityshield TO identityshield_api")
        connection.execute("GRANT USAGE ON SCHEMA public TO identityshield_api")


def init_db(values: dict) -> None:
    if (DATA / "PG_VERSION").is_file():
        return
    if DATA.exists():
        raise RuntimeError("El directorio PostgreSQL existente requiere revisión. Los archivos se conservaron.")
    with NamedTemporaryFile(dir=STATE, delete=False, mode="w", encoding="ascii") as handle:
        password_file = Path(handle.name)
        handle.write(values["owner"] + "\n")
    try:
        run([PG_BIN / "initdb.exe", "-D", DATA, "-U", OWNER, "--auth=scram-sha-256",
             "--pwfile", password_file, "--encoding=UTF8", "--locale=C"], name="initdb")
    finally:
        password_file.unlink(missing_ok=True)


def initialize_accounts(values: dict) -> None:
    code = """
import json, sys
from sqlalchemy.orm import Session
from app.auth.lab_accounts import provision
from app.auth.provision import create_admin
from app.core.database import get_engine
data = json.load(sys.stdin)
create_admin('admin_lab', data['admin'])
with Session(get_engine()) as db:
    provision(db, initial_password=data['a'])
    db.commit()
"""
    run([sys.executable, "-c", code], name="provisión de cuentas ficticias", cwd=BACKEND,
        env=db_env(values, owner=True), input_text=json.dumps({key: values[key] for key in ("admin", "a")}))


def model_env(values: dict) -> dict[str, str]:
    if "models" not in values:
        folder = f"models-{uuid4().hex}"
        hashes = {}
        for task in ("url", "message"):
            output = STATE / folder / task
            fixtures = ROOT / "ml" / "datasets" / "fixtures"
            run([sys.executable, "-m", "ml.src.train", "--task", task, "--dataset", fixtures / f"{task}.csv",
                 "--manifest", fixtures / f"{task}.json", "--config", ROOT / "ml" / "configs" / "train.json",
                 "--seed", "1729", "--output", output], name=f"entrenamiento fixture {task}",
                env=dict(clean_env(), PYTHONPATH=str(BACKEND)))
            hashes[task] = (output / "model_card.sha256").read_text(encoding="ascii").strip()
        values["models"] = {"folder": folder, "hashes": hashes}
        save_vault(values)
    model = values["models"]
    return dict(IDENTITYSHIELD_MODELS_DIR=str(STATE / model["folder"]), IDENTITYSHIELD_ALLOW_FIXTURE_MODELS="1",
                IDENTITYSHIELD_URL_CARD_SHA256=model["hashes"]["url"],
                IDENTITYSHIELD_MESSAGE_CARD_SHA256=model["hashes"]["message"])


@contextmanager
def lab_lock(filename: str = "supervisor.lock"):
    import msvcrt

    with (STATE / filename).open("a+b") as handle:
        handle.seek(0)
        try:
            msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
        except OSError:
            yield False
        else:
            try:
                yield True
            finally:
                msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, 1)


def assert_ports() -> None:
    for port in (PG_PORT, 8000, 8080, 8081):
        with socket.socket() as probe:
            probe.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
            try:
                probe.bind(("127.0.0.1", port))
            except OSError:
                raise RuntimeError(f"El puerto local {port} está ocupado.") from None


def update_status(run_id: str, phase: str, detail: str = "") -> None:
    atomic_write(STATUS, json.dumps({"run": run_id, "phase": phase, "detail": detail}).encode())


def current_status() -> dict:
    return json.loads(STATUS.read_bytes()) if STATUS.is_file() else {}


def launch(name: str, command: list, cwd: Path, env: dict) -> subprocess.Popen:
    with (STATE / f"{name}.log").open("ab") as log:
        return subprocess.Popen(command, cwd=cwd, env=env, stdin=subprocess.DEVNULL,
                                stdout=log, stderr=subprocess.STDOUT, creationflags=subprocess.CREATE_NO_WINDOW)


def stop_child(process: subprocess.Popen) -> None:
    if process.poll() is None:
        taskkill = Path(os.environ["SystemRoot"]) / "System32" / "taskkill.exe"
        run([taskkill, "/PID", str(process.pid), "/T", "/F"], name=f"detención del proceso {process.pid}")
        process.wait(timeout=10)


def wait_for_lab_status(url: str, expected: int = 200, timeout: float = 90) -> None:
    """Wait for a loopback service and retain safe, actionable diagnostics."""
    opener = build_opener(ProxyHandler({}))
    deadline = monotonic() + timeout
    last = "sin respuesta"
    last_http = None
    while monotonic() < deadline:
        try:
            with opener.open(url, timeout=min(5, max(0.1, deadline - monotonic()))) as response:
                if response.status == expected:
                    return
                last_http = response.status
                last = f"HTTP {response.status}"
        except HTTPError as error:
            with error:
                if error.code == expected:
                    return
                last_http = error.code
                last = f"HTTP {error.code}"
        except (URLError, TimeoutError, ConnectionError, OSError) as error:
            reason = error.reason if isinstance(error, URLError) else error
            last = type(reason).__name__
        sleep(0.2)
    detail = f"último intento: {last}"
    if last_http is not None:
        detail += f"; última respuesta HTTP: {last_http}"
    if url == SERVICES["api"]:
        try:
            with opener.open("http://127.0.0.1:8000/api/v1/health", timeout=3) as response:
                detail += f"; /health: HTTP {response.status}"
        except HTTPError as error:
            with error:
                detail += f"; /health: HTTP {error.code}"
        except (URLError, TimeoutError, ConnectionError, OSError) as error:
            reason = error.reason if isinstance(error, URLError) else error
            detail += f"; /health: {type(reason).__name__}"
    raise RuntimeError(f"No se obtuvo HTTP {expected} en {url} tras {timeout:g} s ({detail}).")


def supervise(run_id: str) -> int:
    with lab_lock() as acquired:
        if not acquired:
            return 1
        stage = "comprobación de requisitos"
        update_status(run_id, "starting", stage)
        failure = ""
        pg_attempted = False
        children = []
        try:
            node = shutil.which("node")
            vite = FRONTEND / "node_modules" / "vite" / "bin" / "vite.js"
            tsc = FRONTEND / "node_modules" / "typescript" / "bin" / "tsc"
            if not node or not vite.is_file() or not tsc.is_file():
                raise RuntimeError("Se requieren Node y las dependencias frontend del lockfile.")
            if not all((PG_BIN / name).is_file() for name in ("initdb.exe", "pg_ctl.exe", "postgres.exe")):
                raise RuntimeError("Faltan los binarios portátiles PostgreSQL en .cache/postgresql/pgsql/bin.")
            assert_ports()
            stage = "configuración, entrenamiento local y compilación"
            update_status(run_id, "starting", stage)
            values = credentials(create=True)
            models = model_env(values)
            run([node, tsc, "--noEmit"], name="TypeScript", cwd=FRONTEND)
            run([node, vite, "build"], name="Vite build", cwd=FRONTEND)
            stage = "PostgreSQL y migraciones"
            update_status(run_id, "starting", stage)
            init_db(values)
            pg_attempted = True
            run(pg_control("start", "-l", STATE / "postgres.log", "-o",
                           f"-h 127.0.0.1 -p {PG_PORT} -c log_min_error_statement=panic"),
                name="arranque de PostgreSQL")
            provision_database(values)
            run([sys.executable, "-m", "alembic", "upgrade", "head"], name="Alembic", cwd=BACKEND,
                env=db_env(values, owner=True))
            initialize_accounts(values)
            stage = "API, frontend y sitio neutro"
            update_status(run_id, "starting", stage)
            children.append(launch("api", [sys.executable, "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1",
                                           "--port", "8000", "--no-access-log", "--no-proxy-headers"],
                                   BACKEND, dict(db_env(values), **models)))
            children.append(launch("web", [node, vite, "preview"], FRONTEND, clean_env()))
            children.append(launch("neutral", [sys.executable, ROOT / "lab" / "neutral-site" / "server.py"],
                                   ROOT, clean_env()))
            for url in SERVICES.values():
                wait_for_lab_status(url)
            update_status(run_id, "running")
            while not STOP.is_file() or STOP.read_text(encoding="ascii") != run_id:
                if any(process.poll() is not None for process in children):
                    raise RuntimeError("Un servicio del laboratorio terminó inesperadamente.")
                sleep(0.4)
        except (OSError, RuntimeError, psycopg.Error, subprocess.SubprocessError, ValueError) as error:
            detail = str(error) if isinstance(error, RuntimeError) else type(error).__name__
            failure = f"{stage}. {detail}"
        finally:
            update_status(run_id, "stopping", failure)
            for process in reversed(children):
                try:
                    stop_child(process)
                except (OSError, RuntimeError, subprocess.SubprocessError):
                    failure += " No se pudo detener un servicio web del laboratorio."
            if pg_attempted:
                status = subprocess.run(pg_control("status"), capture_output=True, timeout=15,
                                        creationflags=subprocess.CREATE_NO_WINDOW, env=clean_env())
                if status.returncode == 0:
                    try:
                        run(pg_control("stop", "-m", "fast"), name="detención de PostgreSQL")
                    except (OSError, RuntimeError, subprocess.SubprocessError):
                        failure += " No se pudo detener PostgreSQL."
            update_status(run_id, "failed" if failure else "stopped", failure.strip())
        return int(bool(failure))


def start() -> None:
    with lab_lock("startup.lock") as starting:
        if not starting:
            raise RuntimeError("Ya hay un arranque en curso.")
        with lab_lock() as available:
            pass
        if not available:
            status_report()
            return
        start_supervisor()


def start_supervisor() -> None:
    run_id = uuid4().hex
    command = [sys.executable, __file__, "supervise", run_id]
    options = dict(cwd=ROOT, env=clean_env(), stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                   stderr=subprocess.DEVNULL)
    flags = subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP
    try:
        process = subprocess.Popen(command, **options, creationflags=flags | subprocess.CREATE_BREAKAWAY_FROM_JOB)
    except PermissionError:
        process = subprocess.Popen(command, **options, creationflags=flags)
    deadline = monotonic() + 720
    while monotonic() < deadline and process.poll() is None:
        status = current_status()
        if status.get("run") == run_id and status.get("phase") == "running":
            status_report()
            return
        sleep(0.25)
    status = current_status()
    detail = status.get("detail") if status.get("run") == run_id else None
    raise RuntimeError(detail or "El supervisor no confirmó el arranque. Consulta el estado y los logs.")


def status_report() -> None:
    status = current_status()
    with lab_lock() as acquired:
        phase = status.get("phase", "stopped")
        if acquired and phase in {"starting", "running", "stopping"}:
            raise RuntimeError("El supervisor no está activo. Usa el comando de detención para revisar PostgreSQL.")
        print(f"Estado: {phase}. {status.get('detail', '')}".rstrip())
        if phase == "running":
            for url in SERVICES.values():
                wait_for_status(url, 200)
            print("API, PostgreSQL (readiness), proxy frontend y sitio neutro responden por loopback.")
        elif phase == "failed":
            raise RuntimeError("La última operación del laboratorio falló.")


def stop() -> None:
    with lab_lock() as acquired:
        status = current_status()
        if acquired:
            if (DATA / "PG_VERSION").is_file():
                state = subprocess.run(pg_control("status"), capture_output=True, timeout=15,
                                       creationflags=subprocess.CREATE_NO_WINDOW, env=clean_env())
                if state.returncode == 0:
                    run(pg_control("stop", "-m", "fast"), name="detención de PostgreSQL")
            update_status(status.get("run", ""), "stopped")
            print("Laboratorio detenido. Los datos se conservan.")
            return
        if not status.get("run"):
            raise RuntimeError("El supervisor está inicializando. Repite la detención en unos segundos.")
        atomic_write(STOP, status["run"].encode("ascii"))
    deadline = monotonic() + 80
    while monotonic() < deadline:
        with lab_lock() as acquired:
            if acquired:
                status = current_status()
                if status.get("phase") != "stopped":
                    raise RuntimeError(status.get("detail") or "La detención no fue confirmada.")
                print("Laboratorio detenido. Los datos se conservan.")
                return
        sleep(0.25)
    raise RuntimeError("El supervisor todavía está completando la operación. Consulta el estado.")


def operator_command(action: str, argument: str | None) -> None:
    if not sys.stdout.isatty() or not sys.stdin.isatty():
        raise RuntimeError("Usa una terminal interactiva local. Las credenciales no se escriben en un pipeline.")
    values = credentials()
    if action == "access":
        print(f"{ADMIN}: {values['admin']}\ncuenta_a: {values['a']}")
        return
    status_report()
    if current_status().get("phase") != "running":
        raise RuntimeError("Inicia el laboratorio antes de solicitar acceso.")
    if action == "enrollment":
        details = json.loads(run([sys.executable, "-m", "app.auth.lab_accounts", "--renew-enrollment"],
                                 name="enrolamiento de cuenta_b", cwd=BACKEND, env=db_env(values, owner=True),
                                 capture=True))
        if details["bootstrap"]:
            print(f"cuenta_b (código de un solo uso, 15 minutos): {details['bootstrap']}")
        else:
            print("cuenta_b ya tiene una passkey registrada.")
    else:
        operation = "issue" if action == "issue-extension" else "revoke"
        print(run([sys.executable, "-m", "app.auth.extension_clients", operation, argument],
                  name="credencial de extensión", cwd=BACKEND, env=db_env(values, owner=True), capture=True).strip())


def import_report(directory: Path) -> None:
    code = """
import sys
from pathlib import Path
from app.experiments.report import register_report
root = Path('docs/evidence')
report = root / sys.argv[1]
if not any((report / 'manifests').glob('*.json')):
    raise SystemExit(1)
print(register_report(report, root))
"""
    result = run([sys.executable, "-c", code, str(directory)], name="importación de resultados redactados",
                 env=dict(db_env(credentials(), owner=True), PYTHONPATH=str(BACKEND)), capture=True)
    print(f"Observaciones incorporadas al catálogo: {int(result)}.")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    for action in ("start", "stop", "status", "access", "enrollment"):
        commands.add_parser(action)
    commands.add_parser("issue-extension").add_argument("argument")
    commands.add_parser("revoke-extension").add_argument("argument")
    commands.add_parser("import-report").add_argument("directory", type=Path)
    commands.add_parser("supervise").add_argument("run_id")
    args = parser.parse_args()
    if os.name != "nt":
        parser.error("Usa Docker Compose en la instalación de Linux.")
    if STATE.resolve() != STATE:
        parser.error("El directorio de estado no puede ser un enlace a otra ubicación.")
    STATE.mkdir(parents=True, exist_ok=True)
    try:
        if args.action == "supervise":
            return supervise(args.run_id)
        if args.action == "import-report":
            import_report(args.directory)
            return 0
        commands_by_action = {"start": start, "stop": stop, "status": status_report}
        if args.action in commands_by_action:
            commands_by_action[args.action]()
        else:
            operator_command(args.action, getattr(args, "argument", None))
    except (OSError, RuntimeError, subprocess.SubprocessError, ValueError) as error:
        detail = str(error) if isinstance(error, RuntimeError) else type(error).__name__
        print(detail, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
