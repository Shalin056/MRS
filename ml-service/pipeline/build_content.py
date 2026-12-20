"""Build the movie catalog and the content-based model from the TMDB 5000 dataset.

Steps (same idea as the original research notebook, cleaned up):
  1. Join tmdb_5000_movies.csv with tmdb_5000_credits.csv on the movie id.
  2. Parse the JSON columns (genres, keywords, cast, crew, companies).
  3. Build a "tags" document per movie:
       overview + genres + keywords + top-5 cast + director(s) + production companies
     Multi-word names are collapsed ("Sam Worthington" -> "SamWorthington") so
     they act as a single token, then everything is lower-cased and stemmed.
  4. Vectorise the tags with a bag-of-words CountVectorizer (5,000 features).

Outputs (in ml-service/artifacts/):
  catalog.parquet       one row per movie with the fields the UI displays
  content_vectors.npz   sparse (movies x 5000) term-count matrix, row-aligned
                        with the catalog. Cosine similarity is computed on
                        demand, so the 185 MB all-pairs matrix is never stored.

Run:  python -m pipeline.build_content
"""

from __future__ import annotations

import json
import logging

import numpy as np
import pandas as pd
import scipy.sparse as sp
from nltk.stem.porter import PorterStemmer
from sklearn.feature_extraction.text import CountVectorizer

from . import paths
from .manifest import update_manifest

log = logging.getLogger("pipeline.content")

MAX_FEATURES = 5000
TOP_CAST_FOR_TAGS = 5
TOP_CAST_FOR_DISPLAY = 10


def _names(raw: str) -> list[str]:
    return [item["name"] for item in json.loads(raw)]


def _cast(raw: str) -> list[dict]:
    people = sorted(json.loads(raw), key=lambda p: p.get("order", 0))
    return [{"name": p["name"], "character": p.get("character") or ""} for p in people]


def _crew_by_job(raw: str, jobs: set[str]) -> list[str]:
    seen: list[str] = []
    for person in json.loads(raw):
        if person.get("job") in jobs and person["name"] not in seen:
            seen.append(person["name"])
    return seen


def _squash(values: list[str]) -> list[str]:
    """'Science Fiction' -> 'ScienceFiction' so a name is one token."""
    return [v.replace(" ", "") for v in values]


def load_tmdb() -> pd.DataFrame:
    movies = pd.read_csv(paths.TMDB_DIR / "tmdb_5000_movies.csv")
    credits = pd.read_csv(paths.TMDB_DIR / "tmdb_5000_credits.csv")
    credits = credits.drop(columns=["title"])
    # Join on the id (the original notebook joined on title, which pairs
    # different films that happen to share a name).
    df = movies.merge(credits, left_on="id", right_on="movie_id", how="inner")
    df = df.dropna(subset=["overview"]).reset_index(drop=True)
    log.info("TMDB movies after join/cleaning: %d", len(df))
    return df


def build_catalog(df: pd.DataFrame) -> pd.DataFrame:
    # This copy of the CSV stores dates as DD-MM-YYYY (it was re-saved in a
    # spreadsheet); accept that and ISO dates alike.
    release = pd.to_datetime(df["release_date"], errors="coerce", format="mixed", dayfirst=True)
    cast = df["cast"].apply(_cast)
    catalog = pd.DataFrame(
        {
            "tmdb_id": df["id"].astype("int64"),
            "title": df["title"].astype(str),
            "overview": df["overview"].astype(str),
            "tagline": df["tagline"].fillna("").astype(str),
            "genres": df["genres"].apply(_names),
            "keywords": df["keywords"].apply(_names),
            "cast": cast.apply(lambda c: c[:TOP_CAST_FOR_DISPLAY]),
            "directors": df["crew"].apply(lambda c: _crew_by_job(c, {"Director"})),
            "writers": df["crew"].apply(lambda c: _crew_by_job(c, {"Screenplay", "Writer"})),
            "production_companies": df["production_companies"].apply(_names),
            "original_language": df["original_language"].astype(str),
            "runtime": pd.to_numeric(df["runtime"], errors="coerce"),
            "release_year": release.dt.year.astype("Int64"),
            "vote_average": pd.to_numeric(df["vote_average"], errors="coerce"),
            "vote_count": pd.to_numeric(df["vote_count"], errors="coerce").astype("Int64"),
        }
    )
    # Keep the top-5 cast names separately for the tags document.
    catalog["_tag_cast"] = cast.apply(lambda c: [p["name"] for p in c[:TOP_CAST_FOR_TAGS]])
    return catalog


def build_tags(catalog: pd.DataFrame) -> pd.Series:
    stemmer = PorterStemmer()

    def doc(row) -> str:
        tokens = (
            row["overview"].split()
            + _squash(row["genres"])
            + _squash(row["keywords"])
            + _squash(row["_tag_cast"])
            + _squash(row["directors"])
            + _squash(row["production_companies"])
        )
        return " ".join(stemmer.stem(t.lower()) for t in tokens)

    return catalog.apply(doc, axis=1)


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    paths.ARTIFACTS_DIR.mkdir(parents=True, exist_ok=True)

    catalog = build_catalog(load_tmdb())
    tags = build_tags(catalog)

    vectorizer = CountVectorizer(max_features=MAX_FEATURES, stop_words="english")
    vectors = vectorizer.fit_transform(tags).astype(np.float32).tocsr()
    log.info("Content vectors: %s, %d non-zeros", vectors.shape, vectors.nnz)

    catalog = catalog.drop(columns=["_tag_cast"])
    catalog.to_parquet(paths.ARTIFACTS_DIR / paths.CATALOG_FILE, index=False)
    sp.save_npz(paths.ARTIFACTS_DIR / paths.CONTENT_VECTORS_FILE, vectors, compressed=True)

    update_manifest(
        "content",
        {
            "source": "TMDB 5000 (tmdb_5000_movies.csv + tmdb_5000_credits.csv)",
            "movies": int(len(catalog)),
            "features": int(vectors.shape[1]),
            "vectorizer": f"CountVectorizer(max_features={MAX_FEATURES}, stop_words='english') on stemmed tags",
        },
    )
    log.info("Wrote %s and %s", paths.CATALOG_FILE, paths.CONTENT_VECTORS_FILE)


if __name__ == "__main__":
    main()
