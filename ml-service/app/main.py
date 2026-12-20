"""Application factory.

Models are loaded once at startup (lifespan) and shared by all requests,
instead of starting a new Python process and re-reading pickles per request
as the original Node -> PythonShell setup did.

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
    settings = settings or Settings.from_env()
    logging.basicConfig(level=settings.log_level, format="%(asctime)s %(levelname)s %(name)s: %(message)s")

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
    async def request_logging(request: Request, call_next):
        # Reuse the gateway's request id so one request can be traced across services.
        incoming = request.headers.get("x-request-id", "")
        request_id = incoming if SAFE_REQUEST_ID.fullmatch(incoming) else uuid.uuid4().hex[:12]
        start = time.perf_counter()
        response = await call_next(request)
        elapsed_ms = (time.perf_counter() - start) * 1000
        response.headers["x-request-id"] = request_id
        log.info(
            "%s %s %s %.1fms id=%s", request.method, request.url.path, response.status_code, elapsed_ms, request_id
        )
        return response

    register_error_handlers(app)
    app.include_router(router)
    return app


app = create_app()
