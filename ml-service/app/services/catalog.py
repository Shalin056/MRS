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
    'WALL·E' and 'Wall-E' -> 'wall e'."""
    text = "".join(ch for ch in unicodedata.normalize("NFKD", text) if not unicodedata.combining(ch))
    text = re.sub(r"[^a-z0-9 ]+", " ", text.lower())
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
    def __init__(self, frame: pd.DataFrame, popularity: pd.DataFrame | None = None):
        self.frame = frame.reset_index(drop=True)
        self.ids = self.frame["tmdb_id"].to_numpy()
        self._row_by_id = {int(tmdb_id): i for i, tmdb_id in enumerate(self.ids)}
        self._norm_titles = self.frame["title"].map(normalize_title).tolist()
        # Popularity (vote count) breaks ties in search, so 'Avatar' beats obscure matches.
        self._popularity = self.frame["vote_count"].fillna(0).astype(float).to_numpy()

        self._ratings = {}
        if popularity is not None:
            for row in popularity.itertuples(index=False):
                self._ratings[int(row.tmdb_id)] = (float(row.rating_mean), int(row.rating_count))

        self.genres = sorted({g for genres in self.frame["genres"] for g in genres})

    def __len__(self) -> int:
        return len(self.frame)

    # ---- lookup ---------------------------------------------------------
    def row_of(self, tmdb_id: int) -> int:
        try:
            return self._row_by_id[int(tmdb_id)]
        except KeyError:
            raise MovieNotFound(tmdb_id) from None

    def has(self, tmdb_id: int) -> bool:
        return int(tmdb_id) in self._row_by_id

    def summary(self, row: int) -> dict:
        r = self.frame.iloc[row]
        return {
            "tmdb_id": int(r["tmdb_id"]),
            "title": r["title"],
            "release_year": _clean(r["release_year"]),
            "genres": list(r["genres"]),
            "vote_average": _clean(r["vote_average"]),
        }

    def details(self, tmdb_id: int) -> dict:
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

        scored: list[tuple[int, float, int]] = []
        for row, title in enumerate(self._norm_titles):
            if title == q:
                rank = 0
            elif title.startswith(q):
                rank = 1
            elif f" {q}" in f" {title}":
                rank = 2
            elif q in title:
                rank = 3
            else:
                continue
            scored.append((rank, -self._popularity[row], row))

        scored.sort()
        rows = [row for _, _, row in scored[:limit]]
        if rows:
            return rows, []

        close = difflib.get_close_matches(q, self._norm_titles, n=5, cutoff=0.6)
        suggestions = [self.frame.iloc[self._norm_titles.index(t)]["title"] for t in close]
        return [], suggestions
