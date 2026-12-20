"""HTTP routes. Thin layer: validate input, call the engine, shape the output."""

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


def _page_params(request: Request, page: int, page_size: int | None) -> tuple[int, int]:
    settings = request.app.state.settings
    size = page_size or settings.default_page_size
    return page, min(size, settings.max_page_size)


def _paginate(engine: RecommendationEngine, ranked: Ranked, page: int, size: int) -> tuple[list, dict]:
    start = (page - 1) * size
    chunk = ranked[start : start + size]
    results = [{**engine.catalog.summary(row), "score": score} for row, score in chunk]
    meta = {"page": page, "page_size": size, "total": len(ranked), "has_next": start + size < len(ranked)}
    return results, meta


PageQ = Query(1, ge=1, le=100, description="1-based page number")
SizeQ = Query(None, ge=1, le=50, description="Results per page")


@router.get("/health", response_model=HealthResponse, tags=["system"])
def health(engine: RecommendationEngine = Depends(get_engine)):
    return {"status": "ok", "version": __version__, "models": engine.health()}


@router.get("/genres", response_model=list[str], tags=["movies"])
def genres(engine: RecommendationEngine = Depends(get_engine)):
    return engine.catalog.genres


@router.get("/movies/search", response_model=SearchResponse, tags=["movies"])
def search_movies(
    q: str = Query(..., min_length=1, max_length=100, description="Part of a movie title"),
    limit: int = Query(10, ge=1, le=25),
    engine: RecommendationEngine = Depends(get_engine),
):
    rows, suggestions = engine.catalog.search(q, limit)
    return {"query": q, "results": [engine.catalog.summary(r) for r in rows], "suggestions": suggestions}


@router.get("/movies/{tmdb_id}", response_model=MovieDetails, tags=["movies"])
def movie_details(tmdb_id: int, engine: RecommendationEngine = Depends(get_engine)):
    return engine.catalog.details(tmdb_id)


@router.get("/recommendations/popular", response_model=RecommendationResponse, tags=["recommendations"])
def popular(
    request: Request,
    genre: str | None = Query(None, max_length=40),
    page: int = PageQ,
    page_size: int | None = SizeQ,
    engine: RecommendationEngine = Depends(get_engine),
):
    if genre and genre.lower() not in {g.lower() for g in engine.catalog.genres}:
        raise UnknownGenre(genre)
    page, size = _page_params(request, page, page_size)
    results, meta = _paginate(engine, engine.popular(genre), page, size)
    return {"strategy": "popular", "results": results, "pagination": meta}


MAX_FAVOURITES = 10


@router.get("/recommendations/for-movies", response_model=RecommendationResponse, tags=["recommendations"])
def for_favourite_movies(
    request: Request,
    ids: str = Query(
        ..., pattern=r"^\d+(,\d+){0,%d}$" % (MAX_FAVOURITES - 1),
        description=f"Comma-separated TMDB ids of up to {MAX_FAVOURITES} movies the person loves",
    ),
    page: int = PageQ,
    page_size: int | None = SizeQ,
    engine: RecommendationEngine = Depends(get_engine),
):
    tmdb_ids = [int(i) for i in ids.split(",")]
    page, size = _page_params(request, page, page_size)
    rec, ignored = engine.for_movies(tmdb_ids)
    results, meta = _paginate(engine, rec.ranked, page, size)
    sources = [engine.catalog.summary(engine.catalog.row_of(t)) for t in dict.fromkeys(tmdb_ids) if t not in ignored]
    return {
        "strategy": "favourites", "sources": sources, "ignored_ids": ignored,
        "fallback": rec.fallback, "results": results, "pagination": meta,
    }


@router.get(
    "/recommendations/{strategy}/{tmdb_id}", response_model=RecommendationResponse, tags=["recommendations"]
)
def similar_movies(
    request: Request,
    strategy: Strategy,
    tmdb_id: int,
    page: int = PageQ,
    page_size: int | None = SizeQ,
    engine: RecommendationEngine = Depends(get_engine),
):
    page, size = _page_params(request, page, page_size)
    rec = engine.similar(strategy, tmdb_id)
    results, meta = _paginate(engine, rec.ranked, page, size)
    return {
        "strategy": strategy.value,
        "source": engine.catalog.summary(rec.source_row),
        "fallback": rec.fallback,
        "results": results,
        "pagination": meta,
    }


@router.get("/users/sample", response_model=list[int], tags=["users"])
def sample_users(limit: int = Query(8, ge=1, le=50), engine: RecommendationEngine = Depends(get_engine)):
    return engine.collab.sample_users(limit)


@router.get("/users/{user_id}", response_model=UserProfile, tags=["users"])
def user_profile(user_id: int, engine: RecommendationEngine = Depends(get_engine)):
    profile = engine.user_profile(user_id)
    if profile is None:
        raise UserNotFound(user_id)
    profile["favourites"] = [{**engine.catalog.summary(r), "score": s} for r, s in profile["favourites"]]
    return profile


@router.get("/users/{user_id}/recommendations", response_model=RecommendationResponse, tags=["users"])
def recommendations_for_user(
    request: Request,
    user_id: int,
    page: int = PageQ,
    page_size: int | None = SizeQ,
    engine: RecommendationEngine = Depends(get_engine),
):
    page, size = _page_params(request, page, page_size)
    rec = engine.for_user(user_id)
    results, meta = _paginate(engine, rec.ranked, page, size)
    return {"strategy": "personalised", "fallback": rec.fallback, "results": results, "pagination": meta}
