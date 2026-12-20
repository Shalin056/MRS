"""Single place that knows where raw data lives and where artifacts go."""

from pathlib import Path

SERVICE_DIR = Path(__file__).resolve().parents[1]
REPO_DIR = SERVICE_DIR.parent

RAW_DIR = REPO_DIR / "data" / "raw"
TMDB_DIR = RAW_DIR / "tmdb"
MOVIELENS_DIR = RAW_DIR / "ml-32m"  # MovieLens 32M benchmark (May 2024, frozen)

ARTIFACTS_DIR = SERVICE_DIR / "artifacts"

# Artifact file names (shared by the pipeline and the service).
CATALOG_FILE = "catalog.parquet"
CONTENT_VECTORS_FILE = "content_vectors.npz"
RATINGS_MATRIX_FILE = "ratings_matrix.npz"
MOVIE_LINKS_FILE = "movie_links.npz"
POPULARITY_FILE = "popularity.parquet"
MANIFEST_FILE = "manifest.json"
