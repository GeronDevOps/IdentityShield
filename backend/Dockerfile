FROM python:3.12-slim AS base
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_DISABLE_PIP_VERSION_CHECK=1
RUN groupadd -r identityshield && useradd -r -g identityshield identityshield
COPY app app
COPY alembic.ini pyproject.toml ./
COPY alembic alembic

FROM base AS tests
COPY requirements-test.lock ./
RUN python -m pip install --no-cache-dir --require-hashes -r requirements-test.lock
COPY tests tests
USER identityshield
CMD ["python", "-m", "pytest", "-q", "-p", "no:cacheprovider"]

FROM base AS runtime
COPY requirements.lock ./
RUN python -m pip install --no-cache-dir --require-hashes -r requirements.lock
USER identityshield
CMD ["python", "-m", "uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "1", "--no-access-log", "--no-proxy-headers"]
