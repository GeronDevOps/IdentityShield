import argparse
import re
from getpass import GetPassWarning, getpass
from warnings import catch_warnings, simplefilter

from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.auth.passwords import PASSWORDS
from app.core.database import get_engine
from app.models.records import User


def create_admin(username: str, password: str) -> bool:
    with Session(get_engine()) as db:
        created_id = db.scalar(insert(User).values(
            username=username, password_hash=PASSWORDS.hash(password), auth_mode="password",
            role="admin", active=True,
        ).on_conflict_do_nothing(index_elements=[User.username]).returning(User.id))
        db.commit()
    return created_id is not None


def main() -> None:
    parser = argparse.ArgumentParser(description="Aprovisionar un administrador ficticio local.")
    parser.add_argument("username")
    args = parser.parse_args()
    if not re.fullmatch(r"[a-z][a-z0-9_-]{2,47}", args.username):
        parser.error("Nombre inválido. Usa 3–48 caracteres ASCII en minúscula.")
    with catch_warnings():
        simplefilter("error", GetPassWarning)
        try:
            password = getpass("Contraseña generada para el laboratorio: ")
        except (GetPassWarning, EOFError):
            parser.error("Se necesita una terminal interactiva con entrada oculta.")
    if not 32 <= len(password) <= 128:
        parser.error("Usa el generador local para una contraseña de 32 a 128 caracteres.")
    created = create_admin(args.username, password)
    print("Administrador creado." if created else "El nombre ya existe. Se conservó su configuración.")


if __name__ == "__main__":
    main()
