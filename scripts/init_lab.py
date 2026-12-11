import argparse
from os import O_CREAT, O_EXCL, O_WRONLY, fdopen
from os import open as os_open
from pathlib import Path
from secrets import token_urlsafe


def main() -> None:
    parser = argparse.ArgumentParser(description="Genera configuración o contraseña de laboratorio.")
    parser.add_argument("--admin-password", action="store_true")
    args = parser.parse_args()
    if args.admin_password:
        print(token_urlsafe(32))
        return
    target = Path(__file__).resolve().parents[1] / ".env"
    try:
        descriptor = os_open(target, O_CREAT | O_EXCL | O_WRONLY, 0o600)
    except FileExistsError:
        print(".env ya existe. Se conservó su configuración.")
        return
    with fdopen(descriptor, "w", encoding="utf-8", newline="\n") as handle:
        handle.write("IDENTITYSHIELD_ORIGIN=http://localhost:8080\n")
        handle.write(f"POSTGRES_OWNER_PASSWORD={token_urlsafe(32)}\n")
        handle.write(f"POSTGRES_API_PASSWORD={token_urlsafe(32)}\n")
    print("Configuración local creada en .env.")


if __name__ == "__main__":
    main()
