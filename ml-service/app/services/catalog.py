"""Movie catalog: id lookup, title search and conversion to API models."""

from __future__ import annotations

import difflib
import math
import re
import unicodedata

import numpy as np
import pandas as pd

from ..errors import MovieNotFound


def normalize_title(text: str) -> str:
    """Lower-case, strip accents, punctuation -> space: 'Amélie!' -> 'amelie',
    'WALL·E' and 'Wall-E' -> 'wall e'. Letters of every script are kept, so
    '千と千尋の神隠し' stays searchable."""
    text = unicodedata.normalize("NFKC", text)
    text = "".join(ch for ch in unicodedata.normalize("NFKD", text) if not unicodedata.combining(ch))
    text = re.sub(r"[\W_]+", " ", text.casefold())
    return re.sub(r"\s+", " ", text).strip()


def _clean(value):
    """Convert pandas/numpy scalars (incl. NA) to plain JSON-friendly values."""
    if value is None or value is pd.NA or value is pd.NaT:
        return None
    if isinstance(value, float) and math.isnan(value):
        return None
    if isinstance(value, np.generic):
        return value.item()
    return value


class Catalog:
    """The movie table plus fast lookups: id -> row, title search, and
    conversion of a row into the JSON the API returns (with image URLs).
    Rows are in the same order as the content vectors.
    """

    def __init__(
        self,
        frame: pd.DataFrame,
        popularity: pd.DataFrame | None = None,
        image_base_url: str = "https://image.tmdb.org/t/p",
    ):
        self.frame = frame.reset_index(drop=True)
        self._image_base = image_base_url.rstrip("/")
        self.ids = self.frame["tmdb_id"].to_numpy()
        self._row_by_id = {int(tmdb_id): i for i, tmdb_id in enumerate(self.ids)}
        self._norm_titles = self.frame["title"].map(normalize_title).tolist()
        # Also match the original-language title ("Le Fabuleux Destin d'Amélie
        # Poulain", "千と千尋の神隠し"); empty when it equals the English title.
        if "original_title" in self.frame:
            originals = self.frame["original_title"]
        else:
            originals = pd.Series([""] * len(self.frame))
        self._norm_originals = [
            "" if (o := normalize_title(str(t or ""))) == n else o
            for t, n in zip(originals, self._norm_titles, strict=True)
        ]
        # Popularity (vote count) breaks ties in search, so 'Avatar' beats obscure matches.
        self._popularity = self.frame["vote_count"].fillna(0).astype(float).to_numpy()

        self._ratings = {}
        if popularity is not None:
            for row in popularity.itertuples(index=False):
                count = _clean(row.rating_count)
                if count:  # movies newer than MovieLens have no fan ratings
                    self._ratings[int(row.tmdb_id)] = (float(row.rating_mean), int(count))

        self.genres = sorted({g for genres in self.frame["genres"] for g in genres})

    def __len__(self) -> int:
        return len(self.frame)

    # ---- lookup ---------------------------------------------------------
    def row_of(self, tmdb_id: int) -> int:
        """Catalog row of a TMDB id; raises MovieNotFound if it isn't in the catalog."""
        try:
            return self._row_by_id[int(tmdb_id)]
        except KeyError:
            raise MovieNotFound(tmdb_id) from None

    def has(self, tmdb_id: int) -> bool:
        """Whether a TMDB id is in the catalog."""
        return int(tmdb_id) in self._row_by_id

    def _image(self, size: str, path) -> str | None:
        path = _clean(path)
        return f"{self._image_base}/{size}{path}" if path else None

    def summary(self, row: int) -> dict:
        """The short form of a movie used in every list (title, year, genres, poster...)."""
        r = self.frame.iloc[row]
        return {
            "tmdb_id": int(r["tmdb_id"]),
            "title": r["title"],
            "release_year": _clean(r["release_year"]),
            "genres": list(r["genres"]),
            "vote_average": _clean(r["vote_average"]),
            "poster_url": self._image("w500", r.get("poster_path")),
        }

    def details(self, tmdb_id: int) -> dict:
        """Everything about one movie for the details pop-up; raises MovieNotFound."""
        row = self.row_of(tmdb_id)
        r = self.frame.iloc[row]
        rating_mean, rating_count = self._ratings.get(int(tmdb_id), (None, None))
        runtime = _clean(r["runtime"])
        return {
            **self.summary(row),
            "overview": r["overview"],
            "tagline": r["tagline"],
            "runtime": int(runtime) if runtime else None,
            "original_language": r["original_language"],
            "cast": [dict(c) for c in r["cast"]],
            "directors": list(r["directors"]),
            "writers": list(r["writers"]),
            "production_companies": list(r["production_companies"]),
            "keywords": list(r["keywords"]),
            "vote_count": _clean(r["vote_count"]),
            "rating_mean": round(rating_mean, 2) if rating_mean is not None else None,
            "rating_count": rating_count,
            "backdrop_url": self._image("w1280", r.get("backdrop_path")),
        }

    # ---- search ---------------------------------------------------------
    def search(self, query: str, limit: int = 10) -> tuple[list[int], list[str]]:
        """Return (matching rows, did-you-mean titles).

        Ranking: exact title > title starts with query > a word starts with
        query > query appears anywhere; ties broken by popularity.
        """
        q = normalize_title(query)
        if not q:
            return [], []

        def rank_of(title: str) -> int | None:
            if not title:
                return None
            if title == q:
                return 0
            if title.startswith(q):
                return 1
            if f" {q}" in f" {title}":
                return 2
            if q in title:
                return 3
            return None

        scored: list[tuple[int, float, int]] = []
        for row, (title, original) in enumerate(zip(self._norm_titles, self._norm_originals, strict=True)):
            ranks = [r for r in (rank_of(title), rank_of(original)) if r is not None]
            if ranks:
                scored.append((min(ranks), -self._popularity[row], row))

        scored.sort()
        rows = [row for _, _, row in scored[:limit]]
        if rows:
            return rows, []

        close = difflib.get_close_matches(q, self._norm_titles, n=5, cutoff=0.6)
        suggestions = [self.frame.iloc[self._norm_titles.index(t)]["title"] for t in close]
        return [], suggestions
