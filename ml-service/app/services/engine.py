"""RecommendationEngine: one facade over the catalog and all strategies.

Each strategy produces a ranked list of (catalog row, score) of length
`max_results`; the API pages through it. Ranked lists are memoised in an LRU
cache, so paging through results or repeating a popular query costs nothing.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from functools import lru_cache

import numpy as np
import pandas as pd
import scipy.sparse as sp
from scipy.stats import rankdata

from pipeline import paths

from ..config import Settings
from ..errors import MovieNotFound, NotEnoughRatings
from ..schemas import Strategy
from .catalog import Catalog
from .collaborative import CollaborativeRecommender
from .content import ContentRecommender

log = logging.getLogger("mrs.engine")

Ranked = list[tuple[int, float]]  # (catalog row, score)


@dataclass
class Recommendation:
    """A ranked list of (catalog row, score), plus the movie it was made for
    (if any) and which fallback was used (e.g. "content", "popular"), if any.
    """

    ranked: Ranked
    source_row: int | None = None
    fallback: str | None = None


class RecommendationEngine:
    """The one entry point for every recommendation method (a facade).

    Holds the catalog and both models, maps between their row orders, blends
    their scores, and memoises each ranked list (LRU) so paging is free. The
    API routes and the offline evaluation only use its public methods.
    """

    def __init__(
        self,
        catalog: Catalog,
        content: ContentRecommender,
        collaborative: CollaborativeRecommender,
        popularity: pd.DataFrame,
        settings: Settings,
    ):
        self.catalog = catalog
        self.content = content
        self.collab = collaborative
        self.settings = settings

        # Map collaborative model rows -> catalog rows once.
        self._collab_to_catalog = np.array([catalog.row_of(t) for t in collaborative.item_tmdb_ids])

        pop = popularity[popularity["tmdb_id"].map(catalog.has)]
        self._popular_rows = np.array([catalog.row_of(t) for t in pop["tmdb_id"]])
        self._popular_scores = pop["score"].to_numpy()

        # Per-instance memoisation of the expensive ranking step.
        self._similar = lru_cache(maxsize=settings.cache_size)(self._similar_uncached)
        self._for_user = lru_cache(maxsize=settings.cache_size)(self._for_user_uncached)
        self._for_movies = lru_cache(maxsize=settings.cache_size)(self._for_movies_uncached)

    # ---- construction --------------------------------------------------
    @classmethod
    def from_artifacts(
        cls, settings: Settings, collaborative: CollaborativeRecommender | None = None
    ) -> RecommendationEngine:
        """Load every model from disk. `collaborative` replaces the stored
        ratings model; the offline evaluation passes one with test ratings hidden."""
        d = settings.artifacts_dir
        needed = [paths.CATALOG_FILE, paths.CONTENT_VECTORS_FILE, paths.RATINGS_MATRIX_FILE, paths.POPULARITY_FILE]
        missing = [name for name in needed if not (d / name).exists()]
        if missing:
            raise RuntimeError(
                f"Model files missing in {d}: {', '.join(missing)}. "
                "Rebuild them with `python -m pipeline.build_all` (see data/README.md)."
            )
        log.info("Loading artifacts from %s", d)
        popularity = pd.read_parquet(d / paths.POPULARITY_FILE)
        catalog = Catalog(pd.read_parquet(d / paths.CATALOG_FILE), popularity, settings.image_base_url)
        content = ContentRecommender(sp.load_npz(d / paths.CONTENT_VECTORS_FILE))
        collab = collaborative or CollaborativeRecommender.load(d / paths.RATINGS_MATRIX_FILE)
        log.info(
            "Loaded %d movies (content), %d movies x %d users (collaborative)",
            len(catalog), collab.n_items, collab.n_users,
        )
        return cls(catalog, content, collab, popularity, settings)

    # ---- helpers -------------------------------------------------------
    def _top(self, scores: np.ndarray, exclude: int | None = None) -> Ranked:
        """Indices of the best `max_results` scores, best first."""
        scores = scores.astype(np.float64, copy=True)
        if exclude is not None:
            scores[exclude] = -np.inf
        k = min(self.settings.max_results, len(scores))
        top = np.argpartition(-scores, k - 1)[:k]
        top = top[np.argsort(-scores[top], kind="stable")]
        return [(int(i), round(float(scores[i]), 4)) for i in top if np.isfinite(scores[i]) and scores[i] > 0]

    @staticmethod
    def _percentile(scores: np.ndarray) -> np.ndarray:
        """Each score's rank in the catalog, scaled to 0..1 (1 = most similar).

        Content and collaborative similarities live on different scales
        (content cosines are ~4x smaller) and have very different outliers
        (sequels score near 1.0 on content). Blending ranks instead of raw
        scores gives each method an equal say, so neither drowns out the other.
        """
        # Equal scores share their average rank. Without this, a movie with no
        # usable words (all content scores 0) would get arbitrary, row-order
        # ranks that look like real preferences in the blend.
        ranks = rankdata(scores, method="average") - 1
        return ranks / max(len(scores) - 1, 1)

    def blend(self, content: np.ndarray, collab: np.ndarray, weight: float | None = None) -> np.ndarray:
        """weight * content + (1 - weight) * collab; weight defaults to the setting."""
        w = self.settings.hybrid_content_weight if weight is None else weight
        return w * content + (1 - w) * collab

    def _collab_in_catalog_order(self, tmdb_id: int) -> np.ndarray:
        scores = np.zeros(len(self.catalog), dtype=np.float64)
        scores[self._collab_to_catalog] = self.collab.item_similarities(tmdb_id)
        return scores

    # ---- strategies ----------------------------------------------------
    def _similar_uncached(self, strategy: Strategy, tmdb_id: int) -> Recommendation:
        row = self.catalog.row_of(tmdb_id)  # raises MovieNotFound

        if strategy is Strategy.content:
            return Recommendation(self._top(self.content.similarities(row), exclude=row), row)

        if strategy is Strategy.collaborative:
            if not self.collab.has_item(tmdb_id):
                raise NotEnoughRatings(self.catalog.frame.iloc[row]["title"])
            return Recommendation(self._top(self._collab_in_catalog_order(tmdb_id), exclude=row), row)

        # Hybrid: weighted blend of percentile ranks; falls back to pure
        # content when the movie has no ratings (the "cold start" problem).
        content = self.content.similarities(row)
        if not self.collab.has_item(tmdb_id):
            return Recommendation(self._top(content, exclude=row), row, fallback="content")
        blended = self.blend(self._percentile(content), self._percentile(self._collab_in_catalog_order(tmdb_id)))
        return Recommendation(self._top(blended, exclude=row), row)

    def similar(self, strategy: Strategy, tmdb_id: int) -> Recommendation:
        """Movies like one movie, by strategy (content / collaborative / hybrid), cached."""
        return self._similar(strategy, int(tmdb_id))

    def _for_movies_uncached(self, tmdb_ids: tuple[int, ...]) -> Recommendation:  # ids all in catalog
        """Recommendations for someone who loves *all* of these movies.

        Average each favourite's percentile ranks: content similarity for
        every favourite, collaborative similarity for those with enough
        ratings, then blend like the hybrid. A movie close to *all* the
        favourites beats one that is very close to just one of them.
        Works for anyone, with no account or rating history.
        """
        rows = [self.catalog.row_of(t) for t in tmdb_ids]  # raises MovieNotFound
        content, collab = self.favourite_components(tmdb_ids)
        scores = content if collab is None else self.blend(content, collab)
        scores = scores.astype(np.float64)
        scores[rows] = -np.inf  # don't recommend the favourites themselves
        return Recommendation(self._top(scores), fallback=None if collab is not None else "content")

    def favourite_components(self, tmdb_ids) -> tuple[np.ndarray, np.ndarray | None]:
        """The two halves of "Picks for you", in catalog order, before blending:
        the mean content percentile over all favourites, and the mean
        collaborative percentile over the favourites that have ratings (None if
        none has). Shared with the offline evaluation (pipeline/evaluate.py)."""
        rows = [self.catalog.row_of(t) for t in tmdb_ids]  # raises MovieNotFound
        content = np.mean([self._percentile(self.content.similarities(r)) for r in rows], axis=0)
        rated = [t for t in tmdb_ids if self.collab.has_item(t)]
        if not rated:
            return content, None
        collab = np.mean([self._percentile(self._collab_in_catalog_order(t)) for t in rated], axis=0)
        return content, collab

    def for_movies(self, tmdb_ids: list[int]) -> tuple[Recommendation, list[int]]:
        """Returns (recommendation, ids that were skipped as unknown).

        Unknown ids are skipped rather than failing the whole request: a list
        saved in someone's browser can name a movie that a later data refresh
        dropped. If *none* of the ids is known, MovieNotFound is raised.
        """
        unique = list(dict.fromkeys(int(t) for t in tmdb_ids))
        known = [t for t in unique if self.catalog.has(t)]
        ignored = [t for t in unique if not self.catalog.has(t)]
        if not known:
            raise MovieNotFound(unique[0])
        # Order and duplicates don't change the answer, so normalise the cache key.
        return self._for_movies(tuple(sorted(known))), ignored

    def _for_user_uncached(self, user_id: int) -> Recommendation:
        if not self.collab.has_user(user_id):
            # New/unknown user: nothing to personalise on, so show what is popular.
            return Recommendation(self.popular(), fallback="popular")
        scores = np.full(len(self.catalog), -np.inf)
        scores[self._collab_to_catalog] = self.collab.user_scores(user_id)
        ranked = self._top(scores)
        if not ranked:
            # e.g. someone who gave every movie the same rating: no likes or
            # dislikes to learn from, so every score is 0.
            return Recommendation(self.popular(), fallback="popular")
        return Recommendation(ranked)

    def for_user(self, user_id: int) -> Recommendation:
        """Personal picks for a MovieLens user (Top rated if unknown), cached."""
        return self._for_user(int(user_id))

    def popular(self, genre: str | None = None) -> Ranked:
        """Top rated movies (weighted TMDB votes), optionally only one genre."""
        rows, scores = self._popular_rows, self._popular_scores
        if genre:
            wanted = genre.lower()
            genres = self.catalog.frame["genres"]
            mask = np.array([any(g.lower() == wanted for g in genres.iloc[r]) for r in rows], dtype=bool)
            rows, scores = rows[mask], scores[mask]
        n = self.settings.max_results
        return [(int(r), round(float(s), 4)) for r, s in zip(rows[:n], scores[:n], strict=True)]

    def user_profile(self, user_id: int, limit: int = 10) -> dict | None:
        """A user's rating count and highest-rated movies, or None if unknown."""
        if not self.collab.has_user(user_id):
            return None
        rows, stars = self.collab.user_ratings(user_id)
        best = np.argsort(-stars, kind="stable")[:limit]
        favourites = [(int(self._collab_to_catalog[rows[i]]), float(stars[i])) for i in best]
        return {"user_id": int(user_id), "ratings_count": int(len(rows)), "favourites": favourites}

    def sample_users(self, limit: int) -> list[int]:
        """A few MovieLens user ids with typical histories (for demos and docs)."""
        return self.collab.sample_users(limit)

    @property
    def rated_movie_rows(self) -> np.ndarray:
        """Catalog row of each movie in the ratings model, in the model's own
        order (so ratings_row i is catalog row rated_movie_rows[i]). Read-only."""
        view = self._collab_to_catalog.view()
        view.flags.writeable = False
        return view

    def health(self) -> dict:
        """Size of each loaded model, for /health."""
        return {
            "content": {"movies": self.content.size},
            "collaborative": {"movies": self.collab.n_items, "users": self.collab.n_users},
            "popular": {"movies": int(len(self._popular_rows))},
        }
