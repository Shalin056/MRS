"""The shape of every reply the service sends.

FastAPI checks each reply against these, and lists them on the docs page
(http://localhost:8000/docs).
"""

from __future__ import annotations

from enum import StrEnum

from pydantic import BaseModel, Field


class Strategy(StrEnum):
    """The three ways to find similar movies (names used in the web address)."""

    content = "content"  # story & cast
    collaborative = "collaborative"  # fans also liked
    hybrid = "hybrid"  # best picks: both together


class CastMember(BaseModel):
    name: str
    character: str = ""


class MovieSummary(BaseModel):
    tmdb_id: int
    title: str
    release_year: int | None = None
    genres: list[str] = []
    vote_average: float | None = None
    poster_url: str | None = Field(None, description="Poster image (TMDB, 500 px wide), or null if there is none")


class MovieDetails(MovieSummary):
    overview: str
    tagline: str = ""
    runtime: int | None = None
    original_language: str
    cast: list[CastMember] = []
    directors: list[str] = []
    writers: list[str] = []
    production_companies: list[str] = []
    keywords: list[str] = []
    vote_count: int | None = None
    rating_mean: float | None = Field(None, description="Mean MovieLens rating (0.5-5)")
    rating_count: int | None = Field(None, description="Number of MovieLens ratings")
    backdrop_url: str | None = Field(None, description="Wide background image (TMDB, 1280 px), or null")


class ScoredMovie(MovieSummary):
    score: float = Field(..., description="Strategy-specific relevance score (higher is better)")


class Page(BaseModel):
    page: int
    page_size: int
    total: int
    has_next: bool


class RecommendationResponse(BaseModel):
    strategy: str
    source: MovieSummary | None = None
    sources: list[MovieSummary] = Field([], description="The favourite movies, for /recommendations/for-movies")
    ignored_ids: list[int] = Field([], description="Favourite ids that are not in the catalog and were skipped")
    fallback: str | None = Field(None, description="Set when a different strategy had to be used")
    results: list[ScoredMovie]
    pagination: Page


class SearchResponse(BaseModel):
    query: str
    results: list[MovieSummary]
    suggestions: list[str] = Field([], description="'Did you mean' titles when nothing matched")


class UserProfile(BaseModel):
    user_id: int
    ratings_count: int
    favourites: list[ScoredMovie]


class HealthResponse(BaseModel):
    status: str
    version: str
    models: dict
