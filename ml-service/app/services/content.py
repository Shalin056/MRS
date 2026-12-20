"""Content-based filtering: movies whose tags (plot, genres, keywords, cast,
director, studios) look most alike, measured by cosine similarity of their
TF-IDF vectors."""

from __future__ import annotations

import numpy as np
import scipy.sparse as sp
from sklearn.preprocessing import normalize


class ContentRecommender:
    """Story & cast similarity from the TF-IDF vectors made by pipeline/build_content.py."""

    def __init__(self, vectors: sp.csr_matrix):
        # L2-normalised rows: a dot product between two rows *is* their cosine
        # similarity. One sparse mat-vec per query (a few ms) instead of storing
        # a dense movie x movie matrix (10,287 x 10,287 float32 = ~420 MB).
        self._unit = normalize(vectors.tocsr().astype(np.float32), norm="l2", axis=1)

    @property
    def size(self) -> int:
        """Number of movies (rows) in the model."""
        return self._unit.shape[0]

    def similarities(self, row: int) -> np.ndarray:
        """Cosine similarity of catalog row `row` to every catalog row."""
        return (self._unit @ self._unit[row].T).toarray().ravel()
