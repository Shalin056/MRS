"""Build the collaborative-filtering model and popularity table from MovieLens.

Same method as the original "Collaborative mrs" notebook:
  1. Link MovieLens movies to TMDB ids (links.csv) and keep only movies that
     exist in our TMDB catalog, so every recommendation has details/posters.
  2. Keep "active" users with more than 500 ratings, then movies that at least
     50 of those users rated.
  3. Store the movie x user rating matrix (the original `pt` pivot table).
     The service computes item-item cosine similarity from it on demand.

Also produces the popularity table used by "Top rated" (and for unknown
users). It ranks *every* catalog movie by an IMDb-style weighted rating of its
current TMDB votes:
    score = v/(v+m) * R + m/(v+m) * C
where R = average vote (0-10), v = number of votes, C = average over the
catalog, m = 1,000. TMDB votes are used rather than MovieLens ratings because
MovieLens stops in 2023, so films released since could never rank. The
MovieLens average and count are kept alongside, for the "fans gave it" line.

Storage: instead of a dense pandas pivot table (the 2023 version's was 195 MB
for far fewer movies and users), a sparse matrix stores only the ratings that
exist, each as one byte (rating * 2, as MovieLens uses half stars): 9.3 million
ratings in ~16.5 MB compressed.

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
POPULARITY_MIN_VOTES = 1000


def load_ratings(catalog_ids: set[int]) -> pd.DataFrame:
    """MovieLens ratings (userId, tmdbId, rating) for movies in our catalog.

    links.csv maps MovieLens ids to TMDB ids; if two MovieLens ids point at
    the same TMDB film, only the first is used (a known, tiny loss).
    """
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


def build_popularity(catalog: pd.DataFrame, ratings: pd.DataFrame) -> pd.DataFrame:
    """Every catalog movie's "Top rated" score (weighted TMDB votes, see the
    module docstring) plus its MovieLens mean and count, best first."""
    votes = catalog[["tmdb_id", "vote_average", "vote_count"]].copy()
    votes["vote_average"] = votes["vote_average"].fillna(0.0).astype(float)
    votes["vote_count"] = votes["vote_count"].fillna(0).astype(float)
    voted = votes["vote_count"] > 0
    weighted_sum = (votes.loc[voted, "vote_average"] * votes.loc[voted, "vote_count"]).sum()
    global_mean = float(weighted_sum / votes.loc[voted, "vote_count"].sum())  # C: the catalog's average vote
    # The formula at the top of this file. With few votes the score stays close
    # to the catalog average; with many votes it is close to the movie's own average.
    vote_count, vote_average, m = votes["vote_count"], votes["vote_average"], POPULARITY_MIN_VOTES
    votes["score"] = (vote_count / (vote_count + m)) * vote_average + (m / (vote_count + m)) * global_mean

    fans = ratings.groupby("tmdbId")["rating"].agg(rating_mean="mean", rating_count="count").reset_index()
    fans = fans.rename(columns={"tmdbId": "tmdb_id"})
    table = votes[["tmdb_id", "score"]].merge(fans, on="tmdb_id", how="left")
    table["rating_count"] = table["rating_count"].astype("Int64")
    return table.sort_values(["score", "tmdb_id"], ascending=[False, True], kind="stable").reset_index(drop=True)


def build_matrix(ratings: pd.DataFrame) -> dict:
    """The movie x user rating matrix, as arrays for np.savez.

    One rating per person per movie. MovieLens has no duplicates today, but
    if a pair ever appeared twice (say two MovieLens ids linked to the same
    TMDB film), the sparse-matrix constructor would silently *add* the two
    ratings (4 + 4 stars = 8). So duplicates are dropped explicitly first,
    keeping the last one in the file, and the result is checked.
    """
    ratings = ratings.drop_duplicates(["userId", "tmdbId"], keep="last")
    per_user = ratings.groupby("userId").size()
    active_users = per_user[per_user > MIN_USER_RATINGS].index
    active = ratings[ratings["userId"].isin(active_users)]

    per_movie = active.groupby("tmdbId").size()
    known_movies = per_movie[per_movie >= MIN_MOVIE_RATINGS].index
    final = active[active["tmdbId"].isin(known_movies)]

    item_ids = np.sort(final["tmdbId"].unique()).astype("int64")
    user_ids = np.sort(final["userId"].unique()).astype("int32")
    # Each rating's position in the table: row = which movie, column = which person.
    rows = np.searchsorted(item_ids, final["tmdbId"].to_numpy())
    columns = np.searchsorted(user_ids, final["userId"].to_numpy())
    half_stars = np.rint(final["rating"].to_numpy() * 2).astype(np.uint8)

    # A sparse matrix stores only the ratings that exist (most people rated only a few movies).
    matrix = sp.csr_matrix((half_stars, (rows, columns)), shape=(len(item_ids), len(user_ids)))
    if matrix.nnz != len(final) or matrix.data.max(initial=0) > 10:
        raise ValueError("Rating matrix has merged or out-of-range ratings; check for duplicates.")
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
    catalog = pd.read_parquet(
        paths.ARTIFACTS_DIR / paths.CATALOG_FILE, columns=["tmdb_id", "vote_average", "vote_count"]
    )
    ratings = load_ratings(set(catalog["tmdb_id"].tolist()))

    popularity = build_popularity(catalog, ratings)
    popularity.to_parquet(paths.ARTIFACTS_DIR / paths.POPULARITY_FILE, index=False)

    arrays = build_matrix(ratings)
    np.savez_compressed(paths.ARTIFACTS_DIR / paths.RATINGS_MATRIX_FILE, **arrays)

    update_manifest(
        "collaborative",
        {
            "source": "MovieLens 32M (ratings.csv, links.csv; ratings up to Oct 2023)",
            "min_user_ratings": MIN_USER_RATINGS,
            "min_movie_ratings": MIN_MOVIE_RATINGS,
            "movies": int(arrays["shape"][0]),
            "users": int(arrays["shape"][1]),
            "ratings": int(len(arrays["data"])),
            "popularity": f"weighted TMDB vote average, m={POPULARITY_MIN_VOTES}",
        },
    )
    log.info("Wrote %s and %s", paths.RATINGS_MATRIX_FILE, paths.POPULARITY_FILE)


if __name__ == "__main__":
    main()
