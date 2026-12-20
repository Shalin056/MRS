# Research notebooks (2023)

The original exploration notebooks from the first version of the project, kept for reference.
They are **not used by the running app**; the cleaned-up, reproducible versions of the same
steps are in [`ml-service/pipeline/`](../ml-service/pipeline).

| Notebook | What it explores |
|---|---|
| `01_content_based_research.ipynb` | TMDB preprocessing, tags, CountVectorizer and cosine similarity (became `build_content.py`) |
| `02_collaborative_research.ipynb` | MovieLens joins, user and movie thresholds, pivot table, item-based similarity, popularity (became `build_collaborative.py`) |
| `03_hybrid_preprocessing.ipynb` | Early experiments combining TMDB and MovieLens data |

API keys have been removed (`YOUR_TMDB_API_KEY`) and file paths point to `../data/raw/`.
Cell outputs are left as they were in 2023.
