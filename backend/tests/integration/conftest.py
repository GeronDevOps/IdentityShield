import os
from collections.abc import Iterator
from uuid import uuid4

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import Engine, create_engine, text

from app.core.config import database_url


@pytest.fixture
def postgres(migration_config: Config) -> Iterator[Engine]:
    if os.getenv("IDENTITYSHIELD_PG_TEST") != "1":
        pytest.skip("PostgreSQL de laboratorio no habilitado")
    url = database_url()
    if url.host not in {"db", "127.0.0.1", "localhost"} or url.database not in {
        "identityshield", "identityshield_test",
    }:
        pytest.fail("Seleccione una base PostgreSQL dedicada al laboratorio")
    schema = "test_" + uuid4().hex
    owner = create_engine(url, hide_parameters=True, connect_args={"connect_timeout": 10})
    with owner.begin() as connection:
        connection.execute(text(f"CREATE SCHEMA {schema}"))
    engine = create_engine(url, hide_parameters=True, connect_args={
        "connect_timeout": 10, "options": f"-c search_path={schema} -c timezone=UTC",
    })
    try:
        with engine.connect() as connection:
            migration_config.attributes["connection"] = connection
            command.upgrade(migration_config, "head")
        yield engine
    finally:
        engine.dispose()
        with owner.begin() as connection:
            connection.execute(text(f"DROP SCHEMA {schema} CASCADE"))
        owner.dispose()
