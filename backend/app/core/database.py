from collections.abc import Iterator
from functools import lru_cache

from fastapi import Request
from sqlalchemy import Engine, create_engine
from sqlalchemy.orm import Session

from app.core.config import database_url


@lru_cache(maxsize=1)
def get_engine() -> Engine:
    return create_engine(
        database_url(), pool_pre_ping=True, hide_parameters=True,
        connect_args={"connect_timeout": 3, "options": "-c statement_timeout=5000 -c timezone=UTC"},
    )


def get_database(request: Request) -> Iterator[Session]:
    with Session(request.app.state.engine_factory(), expire_on_commit=False) as session:
        yield session
