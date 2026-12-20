"""The web addresses (routes) the service answers.

Each route only checks its inputs, asks the engine, and puts the answer in
the right shape. All the real work happens in services/engine.py.

Each route's docstring is its description on the interactive docs page
(http://localhost:8000/docs). The gateway validates the same inputs first;
the checks here protect the service when it is called directly.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query, Request

from . import __version__
from .engine_dep import get_engine
from .errors import UnknownGenre, UserNotFound
from .schemas import (
    HealthResponse,
    MovieDetails,
    RecommendationResponse,
    SearchResponse,
    Strategy,
    UserProfile,
)
from .services.engine import Ranked, RecommendationEngine

router = APIRouter()

MAX_FAVOURITES = 10  # the most movies "Picks for you" accepts
PAGE_PARAMETER = Query(1, ge=1, le=100, description="1-based page number")
PAGE_SIZE_PARAMETER = Query(None, ge=1, le=50, description="Results per page (default 10)")


def _page_size(request: Request, page_size: int | None) -> int:
    """The page size asked for, or the default, but never more than the maximum."""
    settings = request.app.state.settings
    size = page_size or settings.default_page_size
    return min(size, settings.max_page_size)


def _one_page(engine: RecommendationEngine, ranked: Ranked, page: int, size: int) -> tuple[list, dict]:
    """Cut one page out of a ranked list. Returns (movies with scores, page information)."""
    start = (page - 1) * size
    on_this_page = ranked[start : start + size]
    movies = [{**engine.catalog.summary(row), "score": score} for row, score in on_this_page]
    page_info = {"page": page, "page_size": size, "total": len(ranked), "has_next": start + size < len(ranked)}
    return movies, page_info


@router.get("/health", response_model=HealthResponse, tags=["system"])
def health(engine: RecommendationEngine = Depends(get_engine)):
    """Liveness check with the size of each loaded model. Used by Docker and the gateway."""
    return {"status": "ok", "version": __version__, "models": engine.health()}


@router.get("/genres", response_model=list[str], tags=["movies"])
def genres(engine: RecommendationEngine = Depends(get_engine)):
    """All genre names in the catalog, alphabetically (for the Top rated filter)."""
    return engine.catalog.genres


@router.get("/movies/search", response_model=SearchResponse, tags=["movies"])
def search_movies(
    q: str = Query(..., min_length=1, max_length=100, description="Part of a movie title"),
    limit: int = Query(10, ge=1, le=25),
    engine: RecommendationEngine = Depends(get_engine),
):
    """Find movies by title, best match first.

    Case, accents and punctuation are ignored, and the original-language title
    is searched too. With no match, `suggestions` holds up to 5 close titles.
    """
    rows, suggestions = engine.catalog.search(q, limit)
    return {"query": q, "results": [engine.catalog.summary(r) for r in rows], "suggestions": suggestions}


@router.get("/movies/{tmdb_id}", response_model=MovieDetails, tags=["movies"])
def movie_details(tmdb_id: int, engine: RecommendationEngine = Depends(get_engine)):
    """Everything about one movie: story, cast, crew, ratings and images. 404 if unknown."""
    return engine.catalog.details(tmdb_id)


@router.get("/recommendations/popular", response_model=RecommendationResponse, tags=["recommendations"])
def popular(
    request: Request,
    genre: str | None = Query(None, max_length=40),
    page: int = PAGE_PARAMETER,
    page_size: int | None = PAGE_SIZE_PARAMETER,
    engine: RecommendationEngine = Depends(get_engine),
):
    """Top rated movies (IMDb-style weighted TMDB votes), optionally for one genre."""
    known_genres = [name.lower() for name in engine.catalog.genres]
    if genre and genre.lower() not in known_genres:
        raise UnknownGenre(genre)
    size = _page_size(request, page_size)
    results, page_info = _one_page(engine, engine.popular(genre), page, size)
    return {"strategy": "popular", "results": results, "pagination": page_info}


@router.get("/recommendations/for-movies", response_model=RecommendationResponse, tags=["recommendations"])
def for_favourite_movies(
    request: Request,
    ids: str = Query(
        ..., pattern=rf"^\d+(,\d+){{0,{MAX_FAVOURITES - 1}}}$",
        description=f"Comma-separated TMDB ids of up to {MAX_FAVOURITES} movies the person loves",
    ),
    page: int = PAGE_PARAMETER,
    page_size: int | None = PAGE_SIZE_PARAMETER,
    engine: RecommendationEngine = Depends(get_engine),
):
    """Suggestions for someone who loves all of these movies ("Picks for you").

    Unknown ids are skipped and listed in `ignored_ids`; 404 only if none is
    known. The favourites themselves are never suggested.
    """
    tmdb_ids = [int(i) for i in ids.split(",")]
    size = _page_size(request, page_size)
    recommendation, ignored = engine.for_movies(tmdb_ids)
    results, page_info = _one_page(engine, recommendation.ranked, page, size)
    # The loved movies themselves (each once, unknown ones left out), shown above the results.
    known_ids = [t for t in dict.fromkeys(tmdb_ids) if t not in ignored]
    sources = [engine.catalog.summary(engine.catalog.row_of(t)) for t in known_ids]
    return {
        "strategy": "favourites", "sources": sources, "ignored_ids": ignored,
        "fallback": recommendation.fallback, "results": results, "pagination": page_info,
    }


@router.get(
    "/recommendations/{strategy}/{tmdb_id}", response_model=RecommendationResponse, tags=["recommendations"]
)
def similar_movies(
    request: Request,
    strategy: Strategy,
    tmdb_id: int,
    page: int = PAGE_PARAMETER,
    page_size: int | None = PAGE_SIZE_PARAMETER,
    engine: RecommendationEngine = Depends(get_engine),
):
    """Movies like one movie: `content` (story & cast), `collaborative` (fans
    also liked) or `hybrid` (both). Hybrid falls back to content for movies
    without ratings and says so in `fallback`."""
    size = _page_size(request, page_size)
    recommendation = engine.similar(strategy, tmdb_id)
    results, page_info = _one_page(engine, recommendation.ranked, page, size)
    source_row = engine.catalog.row_of(tmdb_id)  # the movie the suggestions are for
    return {
        "strategy": strategy.value,
        "source": engine.catalog.summary(source_row),
        "fallback": recommendation.fallback,
        "results": results,
        "pagination": page_info,
    }


@router.get("/users/sample", response_model=list[int], tags=["users"])
def sample_users(limit: int = Query(8, ge=1, le=50), engine: RecommendationEngine = Depends(get_engine)):
    """A few MovieLens user ids with typical histories, for trying the user endpoints."""
    return engine.sample_users(limit)


@router.get("/users/{user_id}", response_model=UserProfile, tags=["users"])
def user_profile(user_id: int, engine: RecommendationEngine = Depends(get_engine)):
    """A MovieLens user's number of ratings and their highest-rated movies. 404 if unknown."""
    profile = engine.user_profile(user_id)
    if profile is None:
        raise UserNotFound(user_id)
    profile["favourites"] = [{**engine.catalog.summary(row), "score": stars} for row, stars in profile["favourites"]]
    return profile


@router.get("/users/{user_id}/recommendations", response_model=RecommendationResponse, tags=["users"])
def recommendations_for_user(
    request: Request,
    user_id: int,
    page: int = PAGE_PARAMETER,
    page_size: int | None = PAGE_SIZE_PARAMETER,
    engine: RecommendationEngine = Depends(get_engine),
):
    """Personal picks for a MovieLens user, from everything they rated.
    Unknown users get Top rated movies, with `fallback: "popular"`."""
    size = _page_size(request, page_size)
    recommendation = engine.for_user(user_id)
    results, page_info = _one_page(engine, recommendation.ranked, page, size)
    return {
        "strategy": "personalised", "fallback": recommendation.fallback,
        "results": results, "pagination": page_info,
    }
