"""Collaborative filtering on MovieLens ratings.

* Item-based: two movies are similar when the same users rated them alike
  (cosine similarity between the movies' rating vectors).
* Personalised: for a known user, score every movie by how similar it is to
  the movies they rated, weighted by how much they liked each one (ratings
  centred on the user's own average, so a 3/5 from a harsh rater still counts
  as positive). Because cosine similarity is a dot product of unit vectors,
      score = Unit @ (Unit[rated].T @ centred_ratings)
  which costs two sparse mat-vecs instead of a movie x movie matrix.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import scipy.sparse as sp
from sklearn.preprocessing import normalize


class CollaborativeRecommender:
    """Item-based and personalised scores from a movie x user rating matrix.

    Movies are rows ("model order", see item_tmdb_ids), people are columns.
    """

    def __init__(self, ratings: sp.csr_matrix, item_tmdb_ids: np.ndarray, user_ids: np.ndarray):
        self.ratings = ratings.tocsr().astype(np.float32)  # movies x users, 0.5..5 stars
        self.item_tmdb_ids = item_tmdb_ids
        self.user_ids = user_ids
        self._unit = normalize(self.ratings, norm="l2", axis=1)
        self._item_index = {int(t): i for i, t in enumerate(item_tmdb_ids)}
        self._user_index = {int(u): j for j, u in enumerate(user_ids)}
        # Column view for fast "all ratings by user j".
        self._by_user = self.ratings.tocsc()

    @classmethod
    def load(cls, path: Path) -> CollaborativeRecommender:
        """Load the matrix saved by pipeline/build_collaborative.py (half-stars -> stars)."""
        z = np.load(path)
        matrix = sp.csr_matrix(
            (z["data"].astype(np.float32) / 2.0, z["indices"].astype(np.int32), z["indptr"]),
            shape=tuple(z["shape"]),
        )
        return cls(matrix, z["item_tmdb_ids"], z["user_ids"])

    # ---- sizes ---------------------------------------------------------
    @property
    def n_items(self) -> int:
        """Number of movies in the model."""
        return self.ratings.shape[0]

    @property
    def n_users(self) -> int:
        """Number of people in the model."""
        return self.ratings.shape[1]

    def has_item(self, tmdb_id: int) -> bool:
        """Whether the movie has enough ratings to be in the model."""
        return int(tmdb_id) in self._item_index

    def has_user(self, user_id: int) -> bool:
        """Whether this MovieLens user id is in the model."""
        return int(user_id) in self._user_index

    # ---- item-based ----------------------------------------------------
    def item_similarities(self, tmdb_id: int) -> np.ndarray:
        """Similarity of the movie to every movie in the model (model order)."""
        i = self._item_index[int(tmdb_id)]
        return (self._unit @ self._unit[i].T).toarray().ravel()

    # ---- user-based ----------------------------------------------------
    def user_ratings(self, user_id: int) -> tuple[np.ndarray, np.ndarray]:
        """(movie rows in model order, star ratings) for one user."""
        col = self._by_user[:, self._user_index[int(user_id)]]
        return col.indices, col.data

    def user_scores(self, user_id: int) -> np.ndarray:
        """How much this person should like every movie (model order); movies
        they already rated get -inf so they are never suggested.
        """
        rows, stars = self.user_ratings(user_id)
        centred = stars - stars.mean()
        profile = self._unit[rows].T @ centred  # (users,) dense
        scores = self._unit @ profile
        scores[rows] = -np.inf  # never recommend something already rated
        return np.asarray(scores).ravel()

    def sample_users(self, limit: int) -> list[int]:
        """Users with a typical (median-ish) amount of history, for demos."""
        counts = np.diff(self._by_user.indptr)
        order = np.argsort(np.abs(counts - np.median(counts)))
        return [int(self.user_ids[j]) for j in order[:limit]]
