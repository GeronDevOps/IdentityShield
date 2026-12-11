from pathlib import Path
from uuid import uuid4

import pytest
from alembic.config import Config

from app.detection.policy import URLPolicy


@pytest.fixture
def migration_config() -> Config:
    return Config(str(Path(__file__).resolve().parents[1] / "alembic.ini"))


@pytest.fixture
def policy(migration_config: Config) -> URLPolicy:
    from alembic.script import ScriptDirectory

    seed = ScriptDirectory.from_config(migration_config).get_revision("0001_phase1").module
    return URLPolicy.model_validate({
        "version": "url-policy-1.0.0", "thresholds": seed.THRESHOLDS, "rules": seed.RULES,
    })


@pytest.fixture
def fictitious_password() -> str:
    return uuid4().hex + uuid4().hex
