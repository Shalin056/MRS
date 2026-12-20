"""Build the movie catalog and the content-based model from the TMDB snapshot.

Input: data/raw/tmdb/movies.jsonl, made by `python -m pipeline.fetch_tmdb`
(one JSON object per movie: details, genres, keywords, cast, crew).

Steps (same idea as the original research notebook, cleaned up):
  1. Load the snapshot and drop movies we can't recommend well: adult
     titles, films that are not released yet (or are dated in the future),
     films with no title or no overview, and short films (under 40 minutes,
     e.g. Pixar shorts: people asking for movies expect feature films).
     A movie id that appears twice keeps its last copy.
  2. Build a "tags" document per movie:
       overview + genres + keywords + top-5 cast + director(s) + production companies
     Multi-word names are collapsed ("Sam Worthington" -> "SamWorthington") so
     they act as a single token, then everything is lower-cased and stemmed.
  3. Vectorise the tags with TF-IDF (5,000 most frequent terms, sublinear
     term frequency). The 2023 project used raw word counts; with 10,000+
     movies that let films full of everyday words ("life", "love", "family")
     look similar to everything: one appeared in 7.5% of all top-10 lists.
     TF-IDF gives rare, telling words more weight and cut that to under 1%.

Outputs (in ml-service/artifacts/):
  catalog.parquet       one row per movie with the fields the website shows,
                        including TMDB poster and backdrop paths
  content_vectors.npz   sparse (movies x 5000) TF-IDF weight matrix, row-aligned
                        with the catalog. Cosine similarity is computed on
                        demand, so the all-pairs matrix is never stored.

Run:  python -m pipeline.build_content
"""

from __future__ import annotations

import datetime as dt
import json
import logging
from pathlib import Path

import numpy as np
import pandas as pd
import scipy.sparse as sp
from nltk.stem.porter import PorterStemmer
from sklearn.feature_extraction.text import TfidfVectorizer

from . import paths
from .manifest import update_manifest

log = logging.getLogger("pipeline.content")

MAX_FEATURES = 5000
MIN_RUNTIME_MINUTES = 40  # shorter = short film (the Academy's definition)
TOP_CAST_FOR_TAGS = 5
TOP_CAST_FOR_DISPLAY = 10

SNAPSHOT_FILE = paths.TMDB_DIR / "movies.jsonl"
SNAPSHOT_META = paths.TMDB_DIR / "snapshot.json"


def _squash(values: list[str]) -> list[str]:
    """'Science Fiction' -> 'ScienceFiction' so a name is one token."""
    return [value.replace(" ", "") for value in values]


def _as_list(value) -> list:
    """The value as a list ([] if it is missing)."""
    return list(value) if isinstance(value, (list, tuple, np.ndarray)) else []


def read_snapshot(path: Path = SNAPSHOT_FILE) -> pd.DataFrame:
    """Read movies.jsonl (one movie per line) into a table, skipping broken lines."""
    if not path.exists():
        raise SystemExit(f"{path} not found. Run `python -m pipeline.fetch_tmdb` first.")
    records = []
    with path.open(encoding="utf-8") as file:
        for line in file:
            line = line.strip()
            if not line:
                continue
            try:
                records.append(json.loads(line))
            except json.JSONDecodeError:
                log.warning("skipping a broken line in %s", path.name)
    return pd.DataFrame.from_records(records)


def clean(movies: pd.DataFrame, today: dt.date | None = None) -> pd.DataFrame:
    """Keep only movies that are fit to recommend (see the top of this file)."""
    today = today or dt.date.today()
    release = pd.to_datetime(movies["release_date"], errors="coerce")
    runtime = pd.to_numeric(movies["runtime"], errors="coerce")
    # Each line is True for the movies that pass that check.
    is_feature_length = ~runtime.between(1, MIN_RUNTIME_MINUTES - 1)  # unknown runtime is kept
    is_not_adult = ~movies["adult"].fillna(False).astype(bool)
    is_released = movies["status"].fillna("").eq("Released") & release.notna() & (release.dt.date <= today)
    has_title = movies["title"].fillna("").str.strip().ne("")
    has_overview = movies["overview"].fillna("").str.strip().ne("")
    keep = is_feature_length & is_not_adult & is_released & has_title & has_overview
    kept = movies[keep].drop_duplicates("id", keep="last").reset_index(drop=True)
    log.info("TMDB movies: %d in snapshot, %d kept", len(movies), len(kept))
    return kept


def build_catalog(movies: pd.DataFrame) -> pd.DataFrame:
    """The table the website reads: one row per movie, only the columns it needs."""
    df = movies  # short name, used in every line below
    release = pd.to_datetime(df["release_date"], errors="coerce")

    def lists(column: str) -> pd.Series:
        return df[column].apply(_as_list)

    def optional_text(column: str) -> pd.Series:
        return df[column].apply(lambda value: value if isinstance(value, str) and value else None)

    cast = lists("cast")
    catalog = pd.DataFrame(
        {
            "tmdb_id": df["id"].astype("int64"),
            "title": df["title"].astype(str).str.strip(),
            "original_title": df["original_title"].fillna("").astype(str).str.strip(),
            "overview": df["overview"].astype(str).str.strip(),
            "tagline": df["tagline"].fillna("").astype(str),
            "genres": lists("genres"),
            "keywords": lists("keywords"),
            "cast": cast.apply(lambda people: people[:TOP_CAST_FOR_DISPLAY]),
            "directors": lists("directors"),
            "writers": lists("writers"),
            "production_companies": lists("production_companies"),
            "original_language": df["original_language"].fillna("").astype(str),
            "runtime": pd.to_numeric(df["runtime"], errors="coerce").where(lambda minutes: minutes > 0),
            "release_year": release.dt.year.astype("Int64"),
            "vote_average": pd.to_numeric(df["vote_average"], errors="coerce"),
            "vote_count": pd.to_numeric(df["vote_count"], errors="coerce").fillna(0).astype("int64"),
            "popularity": pd.to_numeric(df["popularity"], errors="coerce").fillna(0.0),
            "poster_path": optional_text("poster_path"),
            "backdrop_path": optional_text("backdrop_path"),
        }
    )
    # Keep the top-5 cast names separately for the tags document.
    catalog["_tag_cast"] = cast.apply(lambda people: [person["name"] for person in people[:TOP_CAST_FOR_TAGS]])
    # A stable, meaningful row order: most-voted first, ties broken by id.
    catalog = catalog.sort_values(["vote_count", "tmdb_id"], ascending=[False, True], kind="stable")
    return catalog.reset_index(drop=True)


def build_tags(catalog: pd.DataFrame) -> pd.Series:
    """One text per movie: its story, genres, keywords, cast, directors and studios."""
    # A "stemmer" cuts words to their root, so "loved", "loving" and "loves" all become "love".
    stemmer = PorterStemmer()

    def tags_of(row) -> str:
        tokens = (
            row["overview"].split()
            + _squash(row["genres"])
            + _squash(row["keywords"])
            + _squash(row["_tag_cast"])
            + _squash(row["directors"])
            + _squash(row["production_companies"])
        )
        return " ".join(stemmer.stem(word.lower()) for word in tokens)

    return catalog.apply(tags_of, axis=1)


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    paths.ARTIFACTS_DIR.mkdir(parents=True, exist_ok=True)

    catalog = build_catalog(clean(read_snapshot()))
    tags = build_tags(catalog)

    # Turn each text into numbers (see step 3 at the top of this file).
    vectorizer = TfidfVectorizer(max_features=MAX_FEATURES, stop_words="english", sublinear_tf=True)
    vectors = vectorizer.fit_transform(tags).astype(np.float32).tocsr()
    empty = int((vectors.getnnz(axis=1) == 0).sum())
    log.info("Content vectors: %s, %d non-zeros, %d movies with no known words", vectors.shape, vectors.nnz, empty)

    catalog = catalog.drop(columns=["_tag_cast"])
    catalog.to_parquet(paths.ARTIFACTS_DIR / paths.CATALOG_FILE, index=False)
    sp.save_npz(paths.ARTIFACTS_DIR / paths.CONTENT_VECTORS_FILE, vectors, compressed=True)

    update_manifest(
        "content",
        {
            "source": "TMDB API snapshot (data/raw/tmdb/movies.jsonl)",
            "snapshot": json.loads(SNAPSHOT_META.read_text()) if SNAPSHOT_META.exists() else None,
            "movies": int(len(catalog)),
            "newest_year": int(catalog["release_year"].max()),
            "features": int(vectors.shape[1]),
            "vectorizer": (
                f"TfidfVectorizer(max_features={MAX_FEATURES}, stop_words='english', sublinear_tf=True)"
                " on stemmed tags"
            ),
            "min_runtime_minutes": MIN_RUNTIME_MINUTES,
        },
    )
    log.info("Wrote %s and %s", paths.CATALOG_FILE, paths.CONTENT_VECTORS_FILE)


if __name__ == "__main__":
    main()
