"""Dependency injection: routes ask for the engine instead of importing a global."""

from fastapi import Request

from .services.engine import RecommendationEngine


def get_engine(request: Request) -> RecommendationEngine:
    return request.app.state.engine
