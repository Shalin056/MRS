"""The recommendation engine: the one place every suggestion comes from.

It holds the movie catalog and the two models (story & cast, fans) and
answers the website's questions:

  similar(strategy, movie)   "movies like this one"   (Discover)
  for_movies(movies)         "movies for my memoir"   (My memoir)
  for_user(user)             personal picks for a MovieLens user (API only)
  popular(genre)             Top rated

Each answer is a ranked list of (catalog row, score), best first. Answers are
remembered (cached), so paging through results or asking again is instant.

How "Best picks" mixes the two models
-------------------------------------
Both models give every movie a score. Each list of scores is first divided by
its own highest score, so both run from 0 to 1. Then:

    best picks score = fans score + STORY_WEIGHT * story & cast score

STORY_WEIGHT is 0.5 (setting HYBRID_CONTENT_WEIGHT). So what fans loved leads,
and story & cast lifts movies of the same kind. The offline accuracy test
(pipeline/evaluate.py) and genre sense checks chose this: it finds about 2.5
times more of people's hidden favourites than the old way of mixing (which
compared the two models by rank across all 10,000 movies, so obscure
look-alikes crowded out what people actually watch).
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from functools import lru_cache

import numpy as np
import pandas as pd
import scipy.sparse as sp

from pipeline import paths

from ..config import Settings
from ..errors import MovieNotFound, NotEnoughRatings
from ..schemas import Strategy
from .catalog import Catalog
from .collaborative import CollaborativeRecommender
from .content import ContentRecommender

log = logging.getLogger("mrs.engine")

Ranked = list[tuple[int, float]]  # a ranked list of (catalog row, score)


@dataclass
class Recommendation:
    """A ranked list, the movie it was made for (if any), and which backup
    method was used if the normal one couldn't be (e.g. "content", "popular")."""

    ranked: Ranked
    source_row: int | None = None
    fallback: str | None = None


def scale_to_one(scores: np.ndarray) -> np.ndarray:
    """Divide scores by the highest one, so the best is 1. All zeros stay zeros."""
    highest = scores.max()
    if highest <= 0:
        return scores
    return scores / highest


class RecommendationEngine:
    """Every recommendation method in one place. The API routes and the
    offline evaluation only use its public methods (no leading underscore)."""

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

        # The ratings model has its own movie order. Remember, for each of its
        # rows, which catalog row that movie is.
        self._collab_to_catalog = np.array([catalog.row_of(t) for t in collaborative.item_tmdb_ids])

        # Top rated: catalog rows and scores, best first.
        popular = popularity[popularity["tmdb_id"].map(catalog.has)]
        self._popular_rows = np.array([catalog.row_of(t) for t in popular["tmdb_id"]])
        self._popular_scores = popular["score"].to_numpy()

        # Remember recent answers (an "LRU cache": the least recently used are forgotten first).
        self._similar = lru_cache(maxsize=settings.cache_size)(self._similar_uncached)
        self._for_user = lru_cache(maxsize=settings.cache_size)(self._for_user_uncached)
        self._for_movies = lru_cache(maxsize=settings.cache_size)(self._for_movies_uncached)

    @classmethod
    def from_artifacts(
        cls, settings: Settings, collaborative: CollaborativeRecommender | None = None
    ) -> RecommendationEngine:
        """Load every model from the artifacts folder. `collaborative` replaces
        the ratings model; the offline evaluation passes one with test ratings hidden."""
        folder = settings.artifacts_dir
        needed = [
            paths.CATALOG_FILE, paths.CONTENT_VECTORS_FILE, paths.RATINGS_MATRIX_FILE,
            paths.MOVIE_LINKS_FILE, paths.POPULARITY_FILE,
        ]
        missing = [name for name in needed if not (folder / name).exists()]
        if missing:
            raise RuntimeError(
                f"Model files missing in {folder}: {', '.join(missing)}. "
                "Rebuild them with `python -m pipeline.build_all` (see README.md, section 7)."
            )
        log.info("Loading artifacts from %s", folder)
        popularity = pd.read_parquet(folder / paths.POPULARITY_FILE)
        catalog = Catalog(pd.read_parquet(folder / paths.CATALOG_FILE), popularity, settings.image_base_url)
        content = ContentRecommender(sp.load_npz(folder / paths.CONTENT_VECTORS_FILE))
        if collaborative is None:
            collaborative = CollaborativeRecommender.load(
                folder / paths.RATINGS_MATRIX_FILE, folder / paths.MOVIE_LINKS_FILE
            )
        log.info(
            "Loaded %d movies (story & cast), %d movies x %d people (fans)",
            len(catalog), collaborative.n_items, collaborative.n_users,
        )
        return cls(catalog, content, collaborative, popularity, settings)

    # ---- small helpers -------------------------------------------------
    def _top(self, scores: np.ndarray, exclude: int | None = None) -> Ranked:
        """The best `max_results` movies by score, best first.
        Movies with a score of 0 or less are left out (nothing in common)."""
        scores = scores.astype(np.float64, copy=True)
        if exclude is not None:
            scores[exclude] = -np.inf
        how_many = min(self.settings.max_results, len(scores))
        # argpartition finds the best `how_many` quickly (unsorted); then sort just those.
        best = np.argpartition(-scores, how_many - 1)[:how_many]
        best = best[np.argsort(-scores[best], kind="stable")]
        ranked = []
        for row in best:
            if np.isfinite(scores[row]) and scores[row] > 0:
                ranked.append((int(row), round(float(scores[row]), 4)))
        return ranked

    def _fans_scores(self, tmdb_id: int) -> np.ndarray:
        """"Fans also liked" scores for every catalog movie (0 for movies without ratings)."""
        scores = np.zeros(len(self.catalog))
        scores[self._collab_to_catalog] = self.collab.item_similarities(tmdb_id)
        return scores

    def blend(self, story_scores: np.ndarray, fans_scores: np.ndarray, story_weight: float | None = None) -> np.ndarray:
        """Best picks: fans score + story_weight * story & cast score, each scaled to 0..1."""
        if story_weight is None:
            story_weight = self.settings.hybrid_content_weight
        return scale_to_one(fans_scores) + story_weight * scale_to_one(story_scores)

    # ---- Discover: movies like one movie ---------------------------------
    def _similar_uncached(self, strategy: Strategy, tmdb_id: int) -> Recommendation:
        row = self.catalog.row_of(tmdb_id)  # raises MovieNotFound
        has_fans = self.collab.has_item(tmdb_id)

        if strategy is Strategy.content:
            return Recommendation(self._top(self.content.similarities(row), exclude=row), row)

        if strategy is Strategy.collaborative:
            if not has_fans:
                raise NotEnoughRatings(self.catalog.frame.iloc[row]["title"])
            return Recommendation(self._top(self._fans_scores(tmdb_id), exclude=row), row)

        # Best picks. A movie nobody rated yet (e.g. a 2025 film) has no fans
        # scores, so use story & cast alone (the "cold start" case).
        story = self.content.similarities(row)
        if not has_fans:
            return Recommendation(self._top(story, exclude=row), row, fallback="content")
        return Recommendation(self._top(self.blend(story, self._fans_scores(tmdb_id)), exclude=row), row)

    def similar(self, strategy: Strategy, tmdb_id: int) -> Recommendation:
        """Movies like one movie, by strategy (content / collaborative / hybrid)."""
        return self._similar(strategy, int(tmdb_id))

    # ---- My memoir: movies for several loved movies ----------------------
    def memoir_scores(self, tmdb_ids) -> tuple[np.ndarray, np.ndarray | None]:
        """The two ingredients of memoir suggestions, for every catalog movie:
        the average story & cast score over all the loved movies, and the
        average fans score over those that have ratings (None if none has).
        Also used by the offline evaluation."""
        rows = [self.catalog.row_of(t) for t in tmdb_ids]  # raises MovieNotFound
        story = np.mean([self.content.similarities(r) for r in rows], axis=0)
        with_fans = [t for t in tmdb_ids if self.collab.has_item(t)]
        if not with_fans:
            return story, None
        fans = np.mean([self._fans_scores(t) for t in with_fans], axis=0)
        return story, fans

    def _for_movies_uncached(self, tmdb_ids: tuple[int, ...]) -> Recommendation:
        """Suggestions for someone who loves *all* of these movies. Averaging
        means a movie close to all of them beats one very close to just one."""
        story, fans = self.memoir_scores(tmdb_ids)
        if fans is None:
            scores, fallback = story.copy(), "content"
        else:
            scores, fallback = self.blend(story, fans), None
        for tmdb_id in tmdb_ids:
            scores[self.catalog.row_of(tmdb_id)] = -np.inf  # never suggest the loved movies themselves
        return Recommendation(self._top(scores), fallback=fallback)

    def for_movies(self, tmdb_ids: list[int]) -> tuple[Recommendation, list[int]]:
        """Returns (suggestions, ids that were skipped as unknown).

        Unknown ids are skipped instead of failing: a memoir saved in someone's
        browser can name a movie that a later data refresh dropped. If *none*
        of the ids is known, MovieNotFound is raised.
        """
        unique_ids = list(dict.fromkeys(int(t) for t in tmdb_ids))  # drop repeats, keep order
        known = [t for t in unique_ids if self.catalog.has(t)]
        unknown = [t for t in unique_ids if not self.catalog.has(t)]
        if not known:
            raise MovieNotFound(unique_ids[0])
        # Order doesn't change the answer, so sort the ids: one cache entry per set of movies.
        return self._for_movies(tuple(sorted(known))), unknown

    # ---- Personal picks (API only) -------------------------------------
    def _for_user_uncached(self, user_id: int) -> Recommendation:
        if not self.collab.has_user(user_id):
            # Someone we know nothing about: show what is popular.
            return Recommendation(self.popular(), fallback="popular")
        scores = np.full(len(self.catalog), -np.inf)
        scores[self._collab_to_catalog] = self.collab.user_scores(user_id)
        ranked = self._top(scores)
        if not ranked:
            # e.g. someone who never gave 3.5 stars or more: nothing to go on.
            return Recommendation(self.popular(), fallback="popular")
        return Recommendation(ranked)

    def for_user(self, user_id: int) -> Recommendation:
        """Personal picks for a MovieLens user (Top rated if unknown)."""
        return self._for_user(int(user_id))

    def user_profile(self, user_id: int, limit: int = 10) -> dict | None:
        """A user's number of ratings and highest-rated movies, or None if unknown."""
        if not self.collab.has_user(user_id):
            return None
        rows, stars = self.collab.user_ratings(user_id)
        highest_first = np.argsort(-stars, kind="stable")[:limit]
        favourites = [(int(self._collab_to_catalog[rows[i]]), float(stars[i])) for i in highest_first]
        return {"user_id": int(user_id), "ratings_count": int(len(rows)), "favourites": favourites}

    def sample_users(self, limit: int) -> list[int]:
        """A few MovieLens user ids with typical histories (for demos and docs)."""
        return self.collab.sample_users(limit)

    # ---- Top rated -------------------------------------------------------
    def popular(self, genre: str | None = None) -> Ranked:
        """Top rated movies (weighted TMDB votes), optionally only one genre."""
        rows, scores = self._popular_rows, self._popular_scores
        if genre:
            wanted = genre.lower()
            all_genres = self.catalog.frame["genres"]
            in_genre = np.array([any(g.lower() == wanted for g in all_genres.iloc[r]) for r in rows], dtype=bool)
            rows, scores = rows[in_genre], scores[in_genre]
        how_many = self.settings.max_results
        return [(int(r), round(float(s), 4)) for r, s in zip(rows[:how_many], scores[:how_many], strict=True)]

    # ---- information -----------------------------------------------------
    @property
    def rated_movie_rows(self) -> np.ndarray:
        """Catalog row of each movie in the ratings model, in the model's own
        order (ratings row i is catalog row rated_movie_rows[i]). Read-only."""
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
