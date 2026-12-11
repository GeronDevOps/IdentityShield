import os
from collections.abc import Callable
from pathlib import Path

from fastapi import FastAPI, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy import Engine
from sqlalchemy.exc import SQLAlchemyError
from starlette.exceptions import HTTPException
from starlette.middleware.trustedhost import TrustedHostMiddleware

from app.api.dashboard_routes import dashboard_router
from app.api.extension_routes import extension_router
from app.api.iam_routes import build_iam_router
from app.api.routes import build_router
from app.core.config import Settings
from app.core.database import get_engine
from app.core.extension_scope import ExtensionCors
from app.core.limits import BodyLimit
from app.detection.message_text import InvalidMessage
from app.detection.models import ModelRegistry
from app.detection.url_parser import InvalidURL
from app.services.analysis_store import UnavailablePolicy

ERRORS = {
    400: "Solicitud inválida.",
    401: "Autenticación requerida o credenciales inválidas.",
    403: "Acceso denegado.",
    404: "Recurso no disponible.",
    405: "Método no permitido.",
    413: "Solicitud demasiado grande.",
    415: "Se requiere un cuerpo JSON.",
    422: "Los datos de entrada no son válidos.",
    429: "Límite temporal alcanzado. Intenta de nuevo en un minuto.",
    503: "El servicio no está listo. Intenta de nuevo más tarde.",
}


def create_app(settings: Settings, engine_factory: Callable[[], Engine] = get_engine,
               models: ModelRegistry | None = None) -> FastAPI:
    app = FastAPI(
        title="IdentityShield", version="0.5.0", docs_url=None, redoc_url=None,
        openapi_url="/api/v1/openapi.json", redirect_slashes=False,
        telemetry={"tracing": False, "metrics": False, "logs": False, "auto_configure": False},
    )
    app.state.settings = settings
    app.state.engine_factory = engine_factory
    app.state.models = models if models is not None else ModelRegistry()
    app.add_middleware(BodyLimit)
    app.add_middleware(ExtensionCors)
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=["localhost", "127.0.0.1"])

    @app.middleware("http")
    async def prevent_caching(request: Request, call_next: Callable) -> Response:
        response = await call_next(request)
        response.headers["Cache-Control"] = "no-store"
        response.headers["X-Content-Type-Options"] = "nosniff"
        return response

    @app.exception_handler(HTTPException)
    async def http_error(request: Request, exc: HTTPException) -> JSONResponse:
        return JSONResponse(
            {"detail": ERRORS.get(exc.status_code, "Solicitud rechazada.")},
            status_code=exc.status_code, headers=exc.headers,
        )

    @app.exception_handler(InvalidURL)
    @app.exception_handler(InvalidMessage)
    @app.exception_handler(RequestValidationError)
    async def invalid_input(request: Request, exc: Exception) -> JSONResponse:
        return JSONResponse({"detail": ERRORS[422]}, status_code=422)

    @app.exception_handler(SQLAlchemyError)
    @app.exception_handler(UnavailablePolicy)
    async def unavailable(request: Request, exc: Exception) -> JSONResponse:
        return JSONResponse({"detail": ERRORS[503]}, status_code=503)

    app.include_router(build_router(), prefix="/api/v1")
    app.include_router(extension_router(), prefix="/api/v1")
    app.include_router(build_iam_router(), prefix="/api/v1")
    app.include_router(dashboard_router(), prefix="/api/v1")
    return app


model_root = os.getenv("IDENTITYSHIELD_MODELS_DIR")
app = create_app(
    Settings(os.getenv("IDENTITYSHIELD_ORIGIN", "http://localhost:8080")),
    models=ModelRegistry(
        Path(model_root) if model_root else None,
        {"url": os.getenv("IDENTITYSHIELD_URL_CARD_SHA256", ""),
         "message": os.getenv("IDENTITYSHIELD_MESSAGE_CARD_SHA256", "")},
        allow_fixtures=os.getenv("IDENTITYSHIELD_ALLOW_FIXTURE_MODELS") == "1",
    ),
)
