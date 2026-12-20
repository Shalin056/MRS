"""Suggestions by "story & cast": movies whose descriptions look alike.

Each movie is described by words from its plot, genres, keywords, cast,
director and studios, turned into numbers by pipeline/build_content.py
(TF-IDF: rare, telling words count more than common ones).

Two movies are similar when their numbers point the same way, measured with
*cosine similarity*: 1 = the same words in the same amounts, 0 = no words in
common.
"""

from __future__ import annotations

import numpy as np
import scipy.sparse as sp


class ContentRecommender:
    """Story & cast similarity between catalog movies (catalog order)."""

    def __init__(self, vectors: sp.csr_matrix):
        vectors = vectors.tocsr().astype(np.float32)
        # Divide each movie's numbers by their "length" once, up front. After
        # that, the cosine similarity of two movies is just the sum of their
        # numbers multiplied together, which is very fast to compute.
        lengths = np.sqrt(np.asarray(vectors.multiply(vectors).sum(axis=1)).ravel())
        lengths[lengths == 0] = 1  # a movie with no words stays all zeros (and similar to nothing)
        self.vectors = sp.diags(1 / lengths) @ vectors

    @property
    def size(self) -> int:
        """Number of movies in the model."""
        return self.vectors.shape[0]

    def similarities(self, row: int) -> np.ndarray:
        """Cosine similarity of one catalog movie to every catalog movie."""
        return (self.vectors @ self.vectors[row].T).toarray().ravel()
