"""Suggestions from what fans rated (MovieLens ratings).

Two ideas live here:

* "Fans also liked" (similar movies): two movies are similar when the same
  people rated them alike. We measure this with *cosine similarity* between
  the two movies' ratings: 1 = rated exactly alike, 0 = nothing in common.

  Each rating is first measured against that person's own average: someone
  who gives everything 4 stars "meant" nothing special by a 4, but a 5 from
  them is real praise. Without this, blockbusters that everyone rated look
  similar to everything (fans of Titanic and The Notebook got The Matrix and
  Gladiator instead of romances).

* "Personal picks" (for one MovieLens user): add up the "movie links" of every
  movie the person loved. The links are learned once by
  pipeline/build_movie_links.py (see that file for how).
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import scipy.sparse as sp

LOVED_FROM_STARS = 3.5  # same threshold the movie links were learned with


def centre_on_each_persons_average(ratings_by_person: sp.csc_matrix) -> sp.csc_matrix:
    """Subtract each person's average rating from their ratings.

    A 5 from someone who averages 3 becomes +2 (loved it); a 3 from someone
    who averages 4 becomes -1 (didn't like it much). Movies a person didn't
    rate are left out (they stay "not rated", not "average").
    """
    centred = ratings_by_person.copy()
    for person in range(centred.shape[1]):
        start, end = centred.indptr[person], centred.indptr[person + 1]  # where this person's ratings are stored
        if end > start:
            centred.data[start:end] -= centred.data[start:end].mean()
    return centred


class CollaborativeRecommender:
    """Holds the ratings table (one row per movie, one column per person)
    and the movie links, and answers questions about them.

    "Model order" means the order of the rows of the ratings table; see
    `item_tmdb_ids` for which movie each row is.
    """

    def __init__(
        self,
        ratings: sp.csr_matrix,
        item_tmdb_ids: np.ndarray,
        user_ids: np.ndarray,
        movie_links: sp.csr_matrix | None = None,
    ):
        # `ratings`: row = movie, column = person, value = stars (0 = not rated).
        self.item_tmdb_ids = item_tmdb_ids
        self.user_ids = user_ids
        # The ratings stored by person, so "everything person X rated" is fast.
        self.ratings_by_person = ratings.tocsc().astype(np.float32)
        # The ratings measured against each person's own average, stored by movie.
        self.centred_ratings = centre_on_each_persons_average(self.ratings_by_person).tocsr()
        # The "length" of each movie's centred ratings, needed for cosine similarity.
        squares = self.centred_ratings.multiply(self.centred_ratings)
        self.movie_lengths = np.sqrt(np.asarray(squares.sum(axis=1)).ravel())
        self.movie_lengths[self.movie_lengths == 0] = 1  # everyone rated it exactly average: similar to nothing
        # movie_links[a, b] = how much loving movie a suggests movie b (may be None in small tests).
        self.movie_links = movie_links

        # Look-up tables: TMDB id -> row, MovieLens user id -> column.
        self._row_of_movie = {int(tmdb_id): row for row, tmdb_id in enumerate(item_tmdb_ids)}
        self._column_of_user = {int(user_id): column for column, user_id in enumerate(user_ids)}

    @classmethod
    def load(cls, ratings_path: Path, links_path: Path | None = None) -> CollaborativeRecommender:
        """Load the files made by pipeline/build_collaborative.py and
        build_movie_links.py. Without the links file, only "fans also liked" works."""
        saved = np.load(ratings_path)
        stars = saved["data"].astype(np.float32) / 2  # saved as half-stars (one byte each)
        ratings = sp.csr_matrix(
            (stars, saved["indices"].astype(np.int32), saved["indptr"]), shape=tuple(saved["shape"])
        )
        links = sp.load_npz(links_path).tocsr() if links_path else None
        return cls(ratings, saved["item_tmdb_ids"], saved["user_ids"], links)

    # ---- sizes ---------------------------------------------------------
    @property
    def n_items(self) -> int:
        """Number of movies in the model."""
        return self.ratings_by_person.shape[0]

    @property
    def n_users(self) -> int:
        """Number of people in the model."""
        return self.ratings_by_person.shape[1]

    def has_item(self, tmdb_id: int) -> bool:
        """Whether the movie has enough ratings to be in the model."""
        return int(tmdb_id) in self._row_of_movie

    def has_user(self, user_id: int) -> bool:
        """Whether this MovieLens user id is in the model."""
        return int(user_id) in self._column_of_user

    # ---- "Fans also liked" ---------------------------------------------
    def item_similarities(self, tmdb_id: int) -> np.ndarray:
        """Cosine similarity of one movie to every movie in the model (model order).

        cosine(a, b) = (sum over people of stars_a * stars_b) / (length_a * length_b)
        """
        row = self._row_of_movie[int(tmdb_id)]
        ratings = self.centred_ratings
        overlap = (ratings @ ratings[row].T).toarray().ravel()  # the "sum over people" part
        return overlap / (self.movie_lengths * self.movie_lengths[row])

    # ---- "Personal picks" ----------------------------------------------
    def user_ratings(self, user_id: int) -> tuple[np.ndarray, np.ndarray]:
        """(movie rows in model order, star ratings) for one person."""
        column = self.ratings_by_person[:, self._column_of_user[int(user_id)]]
        return column.indices, column.data

    def user_scores(self, user_id: int) -> np.ndarray:
        """How much this person should like every movie (model order).

        Adds up the links of every movie they loved. Movies they already
        rated get -infinity, so they are never suggested.
        """
        if self.movie_links is None:
            raise RuntimeError("Personal picks need the movie links file (python -m pipeline.build_movie_links).")
        rated_movies, stars = self.user_ratings(user_id)
        loved_movies = rated_movies[stars >= LOVED_FROM_STARS]
        scores = np.zeros(self.n_items)
        if len(loved_movies) > 0:
            scores = np.asarray(self.movie_links[loved_movies].sum(axis=0)).ravel()
        scores[rated_movies] = -np.inf
        return scores

    def sample_users(self, limit: int) -> list[int]:
        """People with a typical (close to the median) number of ratings, for demos."""
        ratings_per_person = np.diff(self.ratings_by_person.indptr)
        distance_from_typical = np.abs(ratings_per_person - np.median(ratings_per_person))
        most_typical = np.argsort(distance_from_typical)[:limit]
        return [int(self.user_ids[column]) for column in most_typical]
