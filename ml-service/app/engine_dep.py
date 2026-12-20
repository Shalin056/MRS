"""Gives each route the recommendation engine.

A route writes `engine = Depends(get_engine)` and FastAPI calls this function
for it. Tests can then swap in a different engine without changing the routes.
"""

from fastapi import Request

from .services.engine import RecommendationEngine


def get_engine(request: Request) -> RecommendationEngine:
    """The engine loaded at start-up (see main.py)."""
    return request.app.state.engine
