"""The movie catalog: finding a movie by id, searching by title, and turning a
movie into the JSON the API sends back."""

from __future__ import annotations

import difflib
import math
import re
import unicodedata

import numpy as np
import pandas as pd

from ..errors import MovieNotFound


def normalize_title(text: str) -> str:
    """Make titles easy to compare: lower-case, no accents, punctuation becomes a space.

    'Amélie!' -> 'amelie', and both 'WALL·E' and 'Wall-E' -> 'wall e'.
    Letters of every alphabet are kept, so '千と千尋の神隠し' stays searchable.
    """
    text = unicodedata.normalize("NFKC", text)
    # Split letters from their accents ("é" -> "e" + "´"), then drop the accents.
    without_accents = "".join(ch for ch in unicodedata.normalize("NFKD", text) if not unicodedata.combining(ch))
    text = re.sub(r"[\W_]+", " ", without_accents.casefold())  # anything not a letter or digit -> space
    return re.sub(r"\s+", " ", text).strip()


def plain_value(value):
    """Turn a pandas/numpy value into a plain Python one (missing values become None),
    so it can be sent as JSON."""
    if value is None or value is pd.NA or value is pd.NaT:
        return None
    if isinstance(value, float) and math.isnan(value):
        return None
    if isinstance(value, np.generic):
        return value.item()
    return value


def match_rank(title: str, query: str) -> int | None:
    """How well a (normalized) title matches the search, 0 = best, None = no match."""
    if not title:
        return None
    if title == query:
        return 0  # exactly the title
    if title.startswith(query):
        return 1  # the title starts with it
    if f" {query}" in f" {title}":
        return 2  # one of the words starts with it
    if query in title:
        return 3  # it appears somewhere
    return None


class Catalog:
    """The table of movies (one row per movie), plus quick look-ups.

    The rows are in the same order as the story & cast model, so "row 5" means
    the same movie everywhere.
    """

    def __init__(
        self,
        frame: pd.DataFrame,
        popularity: pd.DataFrame | None = None,
        image_base_url: str = "https://image.tmdb.org/t/p",
    ):
        self.frame = frame.reset_index(drop=True)
        self.ids = self.frame["tmdb_id"].to_numpy()
        self._image_base = image_base_url.rstrip("/")
        self._row_of_id = {int(tmdb_id): row for row, tmdb_id in enumerate(self.ids)}
        self.genres = sorted({genre for genres in self.frame["genres"] for genre in genres})

        # Titles prepared for searching.
        self._search_titles = [normalize_title(title) for title in self.frame["title"]]
        self._search_originals = self._original_titles()
        # How many votes each movie has: in search, the better-known movie wins a tie.
        self._vote_counts = self.frame["vote_count"].fillna(0).astype(float).to_numpy()

        # MovieLens average rating and number of ratings, by TMDB id.
        self._fan_ratings = {}
        if popularity is not None:
            for movie in popularity.itertuples(index=False):
                count = plain_value(movie.rating_count)
                if count:  # movies newer than the MovieLens data have no ratings
                    self._fan_ratings[int(movie.tmdb_id)] = (float(movie.rating_mean), int(count))

    def _original_titles(self) -> list[str]:
        """Original-language titles prepared for searching ("Le Fabuleux Destin
        d'Amélie Poulain"), or "" when it is the same as the English title."""
        if "original_title" not in self.frame:
            return [""] * len(self.frame)
        originals = []
        for original, english in zip(self.frame["original_title"], self._search_titles, strict=True):
            original = normalize_title(str(original or ""))
            originals.append("" if original == english else original)
        return originals

    def __len__(self) -> int:
        return len(self.frame)

    # ---- look-up --------------------------------------------------------
    def row_of(self, tmdb_id: int) -> int:
        """The catalog row of a movie. Raises MovieNotFound if it isn't in the catalog."""
        if int(tmdb_id) not in self._row_of_id:
            raise MovieNotFound(tmdb_id)
        return self._row_of_id[int(tmdb_id)]

    def has(self, tmdb_id: int) -> bool:
        """Whether a movie is in the catalog."""
        return int(tmdb_id) in self._row_of_id

    def _image_url(self, size: str, path) -> str | None:
        """Full TMDB image address, e.g. https://image.tmdb.org/t/p/w500/abc.jpg (None if no image)."""
        path = plain_value(path)
        if not path:
            return None
        return f"{self._image_base}/{size}{path}"

    def summary(self, row: int) -> dict:
        """The short form of a movie, used in every list."""
        movie = self.frame.iloc[row]
        return {
            "tmdb_id": int(movie["tmdb_id"]),
            "title": movie["title"],
            "release_year": plain_value(movie["release_year"]),
            "genres": list(movie["genres"]),
            "vote_average": plain_value(movie["vote_average"]),
            "poster_url": self._image_url("w500", movie.get("poster_path")),
        }

    def details(self, tmdb_id: int) -> dict:
        """Everything about one movie, for the details pop-up. Raises MovieNotFound."""
        row = self.row_of(tmdb_id)
        movie = self.frame.iloc[row]
        rating_mean, rating_count = self._fan_ratings.get(int(tmdb_id), (None, None))
        runtime = plain_value(movie["runtime"])
        return {
            **self.summary(row),
            "overview": movie["overview"],
            "tagline": movie["tagline"],
            "runtime": int(runtime) if runtime else None,
            "original_language": movie["original_language"],
            "cast": [dict(person) for person in movie["cast"]],
            "directors": list(movie["directors"]),
            "writers": list(movie["writers"]),
            "production_companies": list(movie["production_companies"]),
            "keywords": list(movie["keywords"]),
            "vote_count": plain_value(movie["vote_count"]),
            "rating_mean": round(rating_mean, 2) if rating_mean is not None else None,
            "rating_count": rating_count,
            "backdrop_url": self._image_url("w1280", movie.get("backdrop_path")),
        }

    # ---- search ---------------------------------------------------------
    def search(self, text: str, limit: int = 10) -> tuple[list[int], list[str]]:
        """Find movies by title. Returns (matching rows, "did you mean" titles).

        Best matches first (see match_rank); among equal matches, the movie
        with more votes comes first, so 'Avatar' beats obscure titles.
        "Did you mean" titles are only given when nothing matched.
        """
        query = normalize_title(text)
        if not query:
            return [], []

        matches = []  # (rank, minus vote count, row): sorting puts the best first
        for row in range(len(self.frame)):
            # A movie matches if its English or its original title matches; the better match counts.
            ranks = []
            for title in (self._search_titles[row], self._search_originals[row]):
                rank = match_rank(title, query)
                if rank is not None:
                    ranks.append(rank)
            if ranks:
                matches.append((min(ranks), -self._vote_counts[row], row))
        matches.sort()
        rows = [row for _rank, _votes, row in matches[:limit]]
        if rows:
            return rows, []

        # Nothing matched: suggest up to 5 titles that are spelled almost the same.
        close_titles = difflib.get_close_matches(query, self._search_titles, n=5, cutoff=0.6)
        suggestions = [self.frame.iloc[self._search_titles.index(title)]["title"] for title in close_titles]
        return [], suggestions
