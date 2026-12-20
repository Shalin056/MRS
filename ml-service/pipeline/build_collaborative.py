"""Build the collaborative-filtering model and popularity table from MovieLens.

Same method as the original "Collaborative mrs" notebook:
  1. Link MovieLens movies to TMDB ids (links.csv) and keep only movies that
     exist in our TMDB catalog, so every recommendation has details/posters.
  2. Keep "active" users with more than 500 ratings, then movies that at least
     50 of those users rated.
  3. Store the movie x user rating matrix (the original `pt` pivot table).
     The service computes item-item cosine similarity from it on demand.

Also produces a popularity table (used for the "Popular" view and for users
with no history) ranked by an IMDb-style weighted rating:
    score = v/(v+m) * R + m/(v+m) * C
where R = mean rating, v = number of ratings, C = global mean, m = 250.

Storage: the 195 MB pandas pivot table becomes a sparse matrix with ratings
stored as uint8 (rating * 2, MovieLens uses half stars) -> a few MB.

Run:  python -m pipeline.build_collaborative     (needs catalog.parquet first)
"""

from __future__ import annotations

import logging

import numpy as np
import pandas as pd
import scipy.sparse as sp

from . import paths
from .manifest import update_manifest

log = logging.getLogger("pipeline.collaborative")

MIN_USER_RATINGS = 500
MIN_MOVIE_RATINGS = 50
POPULARITY_MIN_VOTES = 250


def load_ratings(catalog_ids: set[int]) -> pd.DataFrame:
    links = pd.read_csv(paths.MOVIELENS_DIR / "links.csv", usecols=["movieId", "tmdbId"]).dropna()
    links["tmdbId"] = links["tmdbId"].astype("int64")
    links = links[links["tmdbId"].isin(catalog_ids)].drop_duplicates("tmdbId")

    log.info("Reading ratings.csv (large file, this takes a minute)...")
    ratings = pd.read_csv(
        paths.MOVIELENS_DIR / "ratings.csv",
        usecols=["userId", "movieId", "rating"],
        dtype={"userId": "int32", "movieId": "int32", "rating": "float32"},
        engine="pyarrow",
    )
    log.info("All ratings: %d", len(ratings))
    ratings = ratings.merge(links, on="movieId", how="inner")
    log.info("Ratings for movies in the TMDB catalog: %d", len(ratings))
    return ratings[["userId", "tmdbId", "rating"]]


def build_popularity(ratings: pd.DataFrame) -> pd.DataFrame:
    stats = ratings.groupby("tmdbId")["rating"].agg(rating_mean="mean", rating_count="count").reset_index()
    global_mean = float(ratings["rating"].mean())
    v, r, m = stats["rating_count"], stats["rating_mean"], POPULARITY_MIN_VOTES
    stats["score"] = (v / (v + m)) * r + (m / (v + m)) * global_mean
    stats = stats.rename(columns={"tmdbId": "tmdb_id"}).sort_values("score", ascending=False)
    return stats.reset_index(drop=True)


def build_matrix(ratings: pd.DataFrame) -> dict:
    per_user = ratings.groupby("userId").size()
    active_users = per_user[per_user > MIN_USER_RATINGS].index
    active = ratings[ratings["userId"].isin(active_users)]

    per_movie = active.groupby("tmdbId").size()
    known_movies = per_movie[per_movie >= MIN_MOVIE_RATINGS].index
    final = active[active["tmdbId"].isin(known_movies)]

    item_ids = np.sort(final["tmdbId"].unique()).astype("int64")
    user_ids = np.sort(final["userId"].unique()).astype("int32")
    rows = np.searchsorted(item_ids, final["tmdbId"].to_numpy())
    cols = np.searchsorted(user_ids, final["userId"].to_numpy())
    half_stars = np.rint(final["rating"].to_numpy() * 2).astype(np.uint8)

    matrix = sp.csr_matrix((half_stars, (rows, cols)), shape=(len(item_ids), len(user_ids)))
    matrix.sum_duplicates()
    log.info(
        "Rating matrix: %d movies x %d users, %d ratings (%.1f%% filled)",
        matrix.shape[0], matrix.shape[1], matrix.nnz, 100 * matrix.nnz / (matrix.shape[0] * matrix.shape[1]),
    )
    return {
        "data": matrix.data.astype(np.uint8),
        "indices": matrix.indices.astype(np.uint16 if len(user_ids) < 65536 else np.int32),
        "indptr": matrix.indptr.astype(np.int64),
        "shape": np.array(matrix.shape, dtype=np.int64),
        "item_tmdb_ids": item_ids,
        "user_ids": user_ids,
    }


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    catalog = pd.read_parquet(paths.ARTIFACTS_DIR / paths.CATALOG_FILE, columns=["tmdb_id"])
    ratings = load_ratings(set(catalog["tmdb_id"].tolist()))

    popularity = build_popularity(ratings)
    popularity.to_parquet(paths.ARTIFACTS_DIR / paths.POPULARITY_FILE, index=False)

    arrays = build_matrix(ratings)
    np.savez_compressed(paths.ARTIFACTS_DIR / paths.RATINGS_MATRIX_FILE, **arrays)

    update_manifest(
        "collaborative",
        {
            "source": "MovieLens ml-latest (ratings.csv, links.csv)",
            "min_user_ratings": MIN_USER_RATINGS,
            "min_movie_ratings": MIN_MOVIE_RATINGS,
            "movies": int(arrays["shape"][0]),
            "users": int(arrays["shape"][1]),
            "ratings": int(len(arrays["data"])),
            "popularity_min_votes": POPULARITY_MIN_VOTES,
        },
    )
    log.info("Wrote %s and %s", paths.RATINGS_MATRIX_FILE, paths.POPULARITY_FILE)


if __name__ == "__main__":
    main()
