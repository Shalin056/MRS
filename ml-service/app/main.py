"""Creates the web service: loads the models, adds request logging, error
handling and the routes from api.py.

The models are loaded once, when the service starts, and shared by every
request. (The original 2023 version started a new Python program and re-read
the model files for every single request.)

Run locally:  uvicorn app.main:app --port 8000
"""

from __future__ import annotations

import logging
import re
import time
import uuid
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request

from . import __version__
from .api import router
from .config import Settings
from .errors import register_error_handlers
from .services.engine import RecommendationEngine

log = logging.getLogger("mrs.http")

# Same rule as the gateway: reuse an incoming request id only if it looks like
# an id; replace anything else (huge values, spaces, quotes) with a fresh one.
SAFE_REQUEST_ID = re.compile(r"[\w.:-]{1,128}", re.ASCII)


def create_app(settings: Settings | None = None, engine: RecommendationEngine | None = None) -> FastAPI:
    """Build the service. Tests pass in their own settings or an already-loaded engine."""
    settings = settings or Settings.from_env()
    logging.basicConfig(level=settings.log_level, format="%(asctime)s %(levelname)s %(name)s: %(message)s")

    # Runs once at start-up: load the models (takes a few seconds).
    @asynccontextmanager
    async def lifespan(app: FastAPI):
        app.state.engine = engine or RecommendationEngine.from_artifacts(settings)
        yield

    app = FastAPI(
        title="MRS Recommendation Service",
        version=__version__,
        description="Content-based, collaborative and hybrid movie recommendations.",
        lifespan=lifespan,
    )
    app.state.settings = settings

    @app.middleware("http")
    async def log_each_request(request: Request, call_next):
        """Write one log line per request: method, path, status, time taken, request id."""
        # Reuse the gateway's request id so one request can be traced across services.
        incoming = request.headers.get("x-request-id", "")
        request_id = incoming if SAFE_REQUEST_ID.fullmatch(incoming) else uuid.uuid4().hex[:12]
        started = time.perf_counter()
        response = await call_next(request)  # handle the request
        elapsed_ms = (time.perf_counter() - started) * 1000
        response.headers["x-request-id"] = request_id
        log.info(
            "%s %s %s %.1fms id=%s", request.method, request.url.path, response.status_code, elapsed_ms, request_id
        )
        return response

    register_error_handlers(app)
    app.include_router(router)
    return app


app = create_app()
