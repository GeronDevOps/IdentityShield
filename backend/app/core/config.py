import os
from dataclasses import dataclass
from urllib.parse import urlsplit

from sqlalchemy import URL, make_url


def database_url() -> URL:
    explicit_url = os.getenv("IDENTITYSHIELD_DATABASE_URL")
    if explicit_url:
        url = make_url(explicit_url)
        if url.drivername != "postgresql+psycopg":
            raise ValueError("Se requiere PostgreSQL con psycopg.")
        return url
    return URL.create(
        "postgresql+psycopg",
        username=os.environ["PGUSER"],
        password=os.environ["PGPASSWORD"],
        host=os.environ["PGHOST"],
        port=int(os.getenv("PGPORT", "5432")),
        database=os.getenv("PGDATABASE", "identityshield"),
    )


@dataclass(frozen=True, slots=True)
class Settings:
    origin: str

    def __post_init__(self) -> None:
        parts = urlsplit(self.origin)
        if parts.hostname not in {"localhost", "127.0.0.1"} or parts.scheme not in {"http", "https"}:
            raise ValueError("Se requiere un origen HTTP(S) de loopback.")
        authority = parts.hostname + (f":{parts.port}" if parts.port is not None else "")
        if self.origin != f"{parts.scheme}://{authority}":
            raise ValueError("El origen debe contener solamente esquema, host y puerto opcional.")

    @property
    def secure_cookie(self) -> bool:
        return self.origin.startswith("https://")
