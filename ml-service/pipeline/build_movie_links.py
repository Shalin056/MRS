"""Learn the "movie links" used by Personal picks.

A movie link is a number that says how strongly loving one movie predicts
loving another. "People who loved Toy Story usually also loved Finding Nemo"
becomes a strong link from Toy Story to Finding Nemo.

The links are learned with a method called EASE (Harald Steck, 2019). It looks
at every movie at the same time, so it learns, for example, that loving *both*
The Lord of the Rings 1 and 2 says more than either one alone.

The steps:
  1. Make a "loved" table: one row per movie, one column per person,
     1 if the person gave the movie 3.5 stars or more, otherwise 0.
  2. Count, for every pair of movies, how many people loved both.
  3. Turn those counts into link strengths by solving one equation (with a
     matrix inverse). SMOOTHING makes the links more cautious, so a link
     backed by only a few people stays weak.
  4. Keep only each movie's 200 strongest links. This cuts the file from
     ~235 MB to ~12 MB with almost no loss in quality.

Measured with the offline accuracy test (pipeline/evaluate.py), these links
roughly double the quality of Personal picks compared with the old method.

Building needs about 2 GB of memory and takes about a minute.

Run:  python -m pipeline.build_movie_links      (needs ratings_matrix.npz first)
"""

from __future__ import annotations

import logging

import numpy as np
import scipy.sparse as sp

from . import paths
from .manifest import update_manifest

log = logging.getLogger("pipeline.movie_links")

LOVED_FROM_STARS = 3.5   # a rating this high counts as "loved"
SMOOTHING = 8000         # bigger = more cautious links (tuned with the accuracy test)
LINKS_PER_MOVIE = 200    # how many links to keep for each movie


def loved_table(ratings: sp.csr_matrix) -> np.ndarray:
    """Step 1: 1 where a person loved a movie, 0 everywhere else.

    `ratings` has one row per movie and one column per person (stars, 0 = not rated).
    """
    loved = ratings.copy()
    loved.data = (loved.data >= LOVED_FROM_STARS).astype(np.float32)
    return loved.toarray()


def learn_links(ratings: sp.csr_matrix) -> sp.csr_matrix:
    """Steps 1 to 4. Returns a movies x movies table where
    links[a, b] = how much loving movie a suggests movie b."""
    loved = loved_table(ratings)

    # Step 2: loved_both[a, b] = number of people who loved both a and b.
    loved_both = (loved @ loved.T).astype(np.float64)
    del loved  # free the memory, it isn't needed any more

    # Step 3: the EASE formula. Add SMOOTHING on the diagonal, invert, then
    # divide each column by minus its diagonal value.
    number_of_movies = loved_both.shape[0]
    loved_both[np.arange(number_of_movies), np.arange(number_of_movies)] += SMOOTHING
    inverse = np.linalg.inv(loved_both)
    del loved_both
    links = inverse / -np.diag(inverse)
    del inverse
    np.fill_diagonal(links, 0)  # a movie never suggests itself

    # Step 4: keep only the strongest links of each movie.
    return keep_strongest(links.astype(np.float32), LINKS_PER_MOVIE)


def keep_strongest(links: np.ndarray, how_many: int) -> sp.csr_matrix:
    """Keep the `how_many` biggest numbers in each row, set the rest to 0."""
    how_many = min(how_many, links.shape[1])
    kept = np.zeros_like(links)
    for movie in range(links.shape[0]):
        row = links[movie]
        strongest = np.argpartition(-row, how_many - 1)[:how_many]  # positions of the biggest values
        kept[movie, strongest] = row[strongest]
    kept[kept < 0] = 0  # negative links ("fans of a tend to dislike b") are not used for suggestions
    return sp.csr_matrix(kept)


def load_ratings_matrix() -> sp.csr_matrix:
    """The ratings saved by build_collaborative.py, in stars."""
    saved = np.load(paths.ARTIFACTS_DIR / paths.RATINGS_MATRIX_FILE)
    stars = saved["data"].astype(np.float32) / 2  # saved as half-stars
    return sp.csr_matrix((stars, saved["indices"], saved["indptr"]), shape=tuple(saved["shape"]))


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    ratings = load_ratings_matrix()
    log.info("Learning movie links for %d movies from %d ratings...", ratings.shape[0], ratings.nnz)
    links = learn_links(ratings)
    sp.save_npz(paths.ARTIFACTS_DIR / paths.MOVIE_LINKS_FILE, links)
    update_manifest(
        "movie_links",
        {
            "method": "EASE (Steck 2019) on loved (>= 3.5 stars) ratings",
            "smoothing": SMOOTHING,
            "links_per_movie": LINKS_PER_MOVIE,
            "links": int(links.nnz),
        },
    )
    log.info("Wrote %s (%d links)", paths.MOVIE_LINKS_FILE, links.nnz)


if __name__ == "__main__":
    main()
