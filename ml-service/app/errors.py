"""The errors the service can report, and how each becomes a web reply.

Code raises one of the errors below (e.g. `raise MovieNotFound(42)`); the
handlers at the bottom turn it into a reply with the right status code.
Every error reply has the same shape:
    {"error": {"code": "MOVIE_NOT_FOUND", "message": "..."}}
"""

from __future__ import annotations

import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

log = logging.getLogger("mrs.errors")


class AppError(Exception):
    """Base for every expected error: has an HTTP status, a short code and a message."""

    status_code = 400
    code = "BAD_REQUEST"

    def __init__(self, message: str):
        super().__init__(message)
        self.message = message


class MovieNotFound(AppError):
    status_code = 404
    code = "MOVIE_NOT_FOUND"

    def __init__(self, tmdb_id: int):
        super().__init__(f"No movie with id {tmdb_id} in the catalog.")


class NotEnoughRatings(AppError):
    """The movie exists but the collaborative model has no ratings for it."""

    status_code = 404
    code = "NOT_ENOUGH_RATINGS"

    def __init__(self, title: str):
        super().__init__(
            f"'{title}' does not have enough user ratings for collaborative filtering. "
            "Try the content-based or hybrid recommendations instead."
        )


class UserNotFound(AppError):
    status_code = 404
    code = "USER_NOT_FOUND"

    def __init__(self, user_id: int):
        super().__init__(f"User {user_id} is not in the MovieLens ratings data.")


class UnknownGenre(AppError):
    status_code = 400
    code = "UNKNOWN_GENRE"

    def __init__(self, genre: str):
        super().__init__(f"Unknown genre '{genre}'.")


def _body(code: str, message: str, details=None) -> dict:
    """The JSON of an error reply."""
    error = {"code": code, "message": message}
    if details:
        error["details"] = details
    return {"error": error}


def register_error_handlers(app: FastAPI) -> None:
    """Tell FastAPI how to reply to each kind of error."""

    @app.exception_handler(AppError)
    async def _app_error(_: Request, exc: AppError):
        return JSONResponse(status_code=exc.status_code, content=_body(exc.code, exc.message))

    @app.exception_handler(StarletteHTTPException)
    async def _http_error(_: Request, exc: StarletteHTTPException):
        # e.g. unknown routes: keep the same error shape as everything else.
        code = "NOT_FOUND" if exc.status_code == 404 else "HTTP_ERROR"
        return JSONResponse(status_code=exc.status_code, content=_body(code, str(exc.detail)))

    @app.exception_handler(Exception)
    async def _unexpected(request: Request, exc: Exception):
        # A bug, not bad input: log the details, never leak them to the client.
        log.exception("Unhandled error on %s %s", request.method, request.url.path)
        return JSONResponse(status_code=500, content=_body("INTERNAL_ERROR", "Something went wrong."))

    @app.exception_handler(RequestValidationError)
    async def _validation_error(_: Request, exc: RequestValidationError):
        # One entry per bad field, e.g. {"field": "page", "message": "Input should be greater than or equal to 1"}
        details = []
        for problem in exc.errors():
            field = ".".join(str(part) for part in problem["loc"][1:])  # loc is e.g. ("query", "page")
            details.append({"field": field, "message": problem["msg"]})
        # 400, matching the gateway (FastAPI's default would be 422).
        return JSONResponse(status_code=400, content=_body("VALIDATION_ERROR", "Invalid request.", details))
