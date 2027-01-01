"""SHIELD local service. Start it with `python -m backend.manage serve`."""

from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from starlette.middleware.trustedhost import TrustedHostMiddleware

from backend.advice import ranking
from backend.biometrics.face import FaceReader
from backend.config import Settings
from backend.database.engine import Database
from backend.errors import error_response, install_error_handlers
from backend.policy import engine
from backend.routes import audit, credentials, health, issuer, policy as policy_routes, students, verification
from backend.schemas.common import ErrorBody
from backend.services.issuer_auth import IssuerSessions


def create_app(settings: Settings | None = None) -> FastAPI:
    """Raises PolicyError if the policy is not proved, so the service cannot start."""
    settings = settings or Settings()
    policy = engine.load(settings.policy_path)
    database = Database(settings.database_path)

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        yield
        database.engine.dispose()

    # The interactive docs pages load scripts from a CDN, so they are turned off.
    app = FastAPI(
        title="SHIELD local register",
        version=health.VERSION,
        lifespan=lifespan,
        docs_url=None,
        redoc_url=None,
        responses={"4XX": {"model": ErrorBody}, "5XX": {"model": ErrorBody}},
    )
    app.state.settings = settings
    app.state.database = database
    app.state.policy = policy
    app.state.estimates = ranking.load()  # None if unusable: advice is optional
    app.state.face_reader = FaceReader(settings.face_models_path)
    app.state.issuer_sessions = IssuerSessions(settings)
    install_error_handlers(app)

    @app.middleware("http")
    async def guard_requests(
        request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        # CORS stops other sites reading replies but not sending requests,
        # so requests from other origins are refused outright.
        origin = request.headers.get("origin")
        if origin is not None and origin not in settings.allowed_origins:
            return error_response(403, "origin_not_allowed", "This website may not use the service.")
        if request.method in {"POST", "PUT", "PATCH"}:
            length = request.headers.get("content-length")
            if length is None and "transfer-encoding" in request.headers:
                return error_response(411, "length_required", "Send a Content-Length header.")
            if length is not None and int(length) > settings.max_body_bytes:
                return error_response(413, "request_too_large", "The request is too large.")
        response = await call_next(request)
        response.headers["Cache-Control"] = "no-store"
        response.headers["X-Content-Type-Options"] = "nosniff"
        return response

    app.add_middleware(
        CORSMiddleware,
        allow_origins=list(settings.allowed_origins),
        allow_methods=["GET", "POST", "PUT", "DELETE"],
        allow_headers=["Authorization", "Content-Type"],
    )
    # Outermost: refuses other host names, which blocks DNS rebinding.
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=list(settings.allowed_hosts))

    for module in (health, issuer, students, credentials, verification, policy_routes, audit):
        app.include_router(module.router)
    return app
