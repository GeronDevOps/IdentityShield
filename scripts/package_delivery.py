"""Build and verify the distributable IdentityShield source and evidence archive."""

import argparse
import re
import shutil
import stat
from hashlib import sha256
from pathlib import Path, PurePosixPath, PureWindowsPath
from tempfile import TemporaryDirectory
from zipfile import ZIP_DEFLATED, BadZipFile, ZipFile, ZipInfo

PREFIX = "IdentityShield/"
MANIFEST = "MANIFEST.sha256"
MAX_FILE = 8 * 1024 * 1024
MAX_ARCHIVE_CONTENT = 64 * 1024 * 1024

EXACT = frozenset({
    ".env.example", ".gitattributes", ".gitignore", "AGENTS.md", "PLAN.md", "PROMPT_MAESTRO.md",
    "PROJECT_STATUS.md", "README.md", "REQUIREMENTS.md", "compose.yaml", "compose.lab.yaml", "compose.ml.yaml",
    "backend/.dockerignore", "backend/Dockerfile", "backend/alembic.ini", "backend/pyproject.toml",
    "backend/requirements.lock", "backend/requirements-test.lock",
    "frontend/.dockerignore", "frontend/Dockerfile", "frontend/nginx.conf", "frontend/package.json",
    "frontend/package-lock.json", "frontend/tsconfig.json", "frontend/vite.config.ts",
    "frontend/playwright.config.ts", "frontend/eslint.config.js", "frontend/index.html",
    "extension/manifest.json", "extension/package.json", "extension/protection.js",
    "extension/service-worker.js", "extension/surface.css", "lab/neutral-site/Dockerfile",
    "ml/requirements.lock", "ml/datasets/README.md", "ml/datasets/authorized-template.csv",
    "ml/datasets/fixtures/generate.py", "ml/datasets/fixtures/url.csv", "ml/datasets/fixtures/url.json",
    "ml/datasets/fixtures/message.csv", "ml/datasets/fixtures/message.json",
    "scripts/init_lab.py", "scripts/init_postgres.sh", "scripts/package_delivery.py",
    "scripts/sample_lab_api.ps1", "scripts/test_package_delivery.py", "scripts/verify_phase1_windows.py",
    "scripts/Start-IdentityShield.ps1", "scripts/Stop-IdentityShield.ps1", "scripts/windows_lab.py",
    "scripts/check_windows_lab.py",
})
TREES = {
    "backend/app": {".py"}, "backend/alembic": {".py", ".mako"}, "backend/tests": {".py"},
    "frontend/src": {".ts", ".tsx", ".css"}, "frontend/e2e": {".ts"},
    "extension/popup": {".html", ".js"}, "extension/warning": {".html"},
    "extension/rules": {".js"}, "extension/tests": {".js"},
    "lab/neutral-site": {".py", ".css"}, "lab/scenarios": {".json"},
    "ml/src": {".py"}, "ml/configs": {".json"}, "ml/tests": {".py"},
    "docs/evidence": {".md", ".json", ".csv", ".png", ".sha256"},
    "docs": {".md"},
}
EXCLUDED_PARTS = {
    "__pycache__", "node_modules", "dist", "test-results", "playwright-report", "local", "artifacts",
}
REQUIRED = frozenset({
    ".env.example", "AGENTS.md", "REQUIREMENTS.md", "PLAN.md", "PROJECT_STATUS.md", "README.md",
    "compose.yaml", "backend/requirements.lock", "backend/requirements-test.lock",
    "frontend/package-lock.json", "extension/manifest.json", "ml/requirements.lock",
    "docs/evidence/index.md", "docs/reports/informe-final.md", "docs/reports/guion-sustentacion.md",
    "docs/evidence/fase-6-ensayo/metrics.json", "ml/datasets/fixtures/url.csv",
    "ml/datasets/fixtures/message.csv", "scripts/package_delivery.py",
})
SECRET_MARKERS = re.compile(
    rb"-----BEGIN (?:[A-Z0-9 ]+ )?PRIVATE KEY-----"
    rb"|(?:gh[pousr]_[a-zA-Z0-9]{30,}|github_pat_[a-zA-Z0-9_]{45,}|AKIA[A-Z0-9]{16})"
    rb"|\beyJ[a-zA-Z0-9_-]{15,}\.[a-zA-Z0-9_-]{15,}\.[a-zA-Z0-9_-]{15,}\b",
)
TEMPLATE_SECRET = re.compile(
    r"^[ \t]*[A-Z_][A-Z0-9_]*(?:PASSWORD|TOKEN|SECRET|PRIVATE_KEY)[A-Z0-9_]*[ \t]*=[ \t]*\S",
    re.MULTILINE | re.IGNORECASE,
)


def included(name: str) -> bool:
    if name in EXACT:
        return True
    path = PurePosixPath(name)
    if not re.fullmatch(r"[A-Za-z0-9_./-]+", name) or path.as_posix() != name:
        return False
    if any(part.startswith(".") or part.endswith(".") or part.lower() in EXCLUDED_PARTS
           or PureWindowsPath(part).is_reserved() for part in path.parts):
        return False
    return any(name.startswith(directory + "/") and path.suffix in suffixes
               for directory, suffixes in TREES.items())


def require_payload(name: str, raw: bytes) -> None:
    if len(raw) > MAX_FILE:
        raise ValueError(f"Archivo superior al límite de distribución: {name}")
    if name.endswith(".png"):
        if not raw.startswith(b"\x89PNG\r\n\x1a\n"):
            raise ValueError(f"Captura sin firma PNG: {name}")
        return
    content = raw.decode("utf-8")
    if SECRET_MARKERS.search(raw) or (name == ".env.example" and TEMPLATE_SECRET.search(content)):
        raise ValueError(f"Material sensible en un archivo candidato: {name}")


def source_files(root: Path) -> dict[str, Path]:
    files = {name: root / name for name in EXACT if (root / name).is_file()}
    for directory in TREES:
        folder = root / directory
        if not folder.exists():
            continue
        if folder.is_symlink() or folder.is_junction():
            raise ValueError(f"Directorio de entrega enlazado: {directory}")
        for parent, directories, filenames in folder.walk(follow_symlinks=False):
            directories[:] = [name for name in directories if not name.startswith(".")
                              and name.lower() not in EXCLUDED_PARTS and not (parent / name).is_junction()]
            for filename in filenames:
                path = parent / filename
                name = path.relative_to(root).as_posix()
                if included(name):
                    files[name] = path
    if not REQUIRED <= files.keys():
        raise ValueError(f"Faltan archivos de entrega: {', '.join(sorted(REQUIRED - files.keys()))}")
    for name, path in files.items():
        if path.is_symlink() or path.resolve().relative_to(root).as_posix() != name or not path.is_file():
            raise ValueError(f"Entrada no regular o enlazada: {name}")
    return files


def zip_entry(archive: ZipFile, name: str, data: bytes) -> None:
    info = ZipInfo(PREFIX + name, date_time=(1980, 1, 1, 0, 0, 0))
    info.create_system = 3
    info.external_attr = (stat.S_IFREG | (0o755 if name == "scripts/init_postgres.sh" else 0o644)) << 16
    archive.writestr(info, data, compress_type=ZIP_DEFLATED, compresslevel=9)


def verify_archive(path: Path) -> int:
    with ZipFile(path) as archive:
        entries = archive.infolist()
        names = [entry.filename for entry in entries]
        expected_manifest = PREFIX + MANIFEST
        if (len({name.casefold() for name in names}) != len(names) or expected_manifest not in names
                or sum(entry.file_size for entry in entries) > MAX_ARCHIVE_CONTENT):
            raise ValueError("El ZIP excede el límite o su inventario está incompleto o duplicado.")
        checksums = {}
        for entry in entries:
            label = entry.filename
            name = label.removeprefix(PREFIX)
            if (label != PREFIX + name or entry.file_size > MAX_FILE or entry.is_dir()
                    or stat.S_ISLNK(entry.external_attr >> 16) or entry.flag_bits & 1):
                raise ValueError("El ZIP contiene una entrada incompatible con la entrega.")
            if name == MANIFEST:
                continue
            if not included(name):
                raise ValueError(f"Ruta excluida en el ZIP: {name!r}")
            raw = archive.read(entry)
            require_payload(name, raw)
            checksums[name] = sha256(raw).hexdigest()
        canonical = manifest_bytes(checksums)
        if not REQUIRED <= checksums.keys() or archive.read(expected_manifest) != canonical:
            raise ValueError("El contenido del ZIP difiere del manifiesto o faltan archivos requeridos.")
        return len(checksums)


def manifest_bytes(checksums: dict[str, str]) -> bytes:
    return "".join(f"{checksums[name]}  {name}\n" for name in sorted(checksums)).encode("ascii")


def build_archive(root: Path, output: Path) -> int:
    root = root.resolve(strict=True)
    files = source_files(root)
    output.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=output.parent) as temporary:
        staging = Path(temporary) / "source.zip"
        checksums = {}
        with ZipFile(staging, "x") as archive:
            for name, source in sorted(files.items()):
                with source.open("rb") as stream:
                    raw = stream.read(MAX_FILE + 1)
                require_payload(name, raw)
                checksums[name] = sha256(raw).hexdigest()
                zip_entry(archive, name, raw)
            zip_entry(archive, MANIFEST, manifest_bytes(checksums))
        count = verify_archive(staging)
        with staging.open("rb") as source, output.open("xb") as destination:
            shutil.copyfileobj(source, destination)
    return count


def main() -> None:
    parser = argparse.ArgumentParser(description="Empaqueta y verifica la entrega académica.")
    commands = parser.add_subparsers(dest="action", required=True)
    build = commands.add_parser("build")
    build.add_argument("output", type=Path)
    verify = commands.add_parser("verify")
    verify.add_argument("output", type=Path)
    args = parser.parse_args()
    try:
        if args.action == "build":
            count = build_archive(Path(__file__).resolve().parents[1], args.output)
        else:
            count = verify_archive(args.output)
    except (OSError, ValueError, BadZipFile) as error:
        parser.exit(1, f"Entrega rechazada. {error}\n")
    print(f"ZIP verificado con SHA-256 por archivo. Entradas de contenido: {count}.")


if __name__ == "__main__":
    main()
