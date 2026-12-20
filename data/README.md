# Data

The app runs straight from the small pre-built model files in
[`ml-service/artifacts/`](../ml-service/artifacts) (about 10 MB, committed to the repo).
You only need the raw datasets below if you want to **rebuild** those files,
for example after changing the pipeline.

Raw data lives in `data/raw/`, which is git-ignored (the ratings file alone is 900+ MB).

## 1. TMDB 5000 Movie Dataset

Movie metadata: overview, genres, keywords, cast, crew, studios, runtime, votes.

- Source: <https://www.kaggle.com/datasets/tmdb/tmdb-movie-metadata>
- Put these two files in `data/raw/tmdb/`:
  - `tmdb_5000_movies.csv`
  - `tmdb_5000_credits.csv`

## 2. MovieLens (ml-latest)

User ratings used for collaborative filtering and popularity.

- Source: <https://grouplens.org/datasets/movielens/latest/> (the full "ml-latest" zip)
- Put these files in `data/raw/movielens/`:
  - `ratings.csv`
  - `links.csv`
  - `movies.csv`

Please respect the MovieLens and TMDB terms of use (non-commercial use, attribution).

## Rebuild

```powershell
npm run build:data
```

or, from `ml-service/`:

```powershell
python -m pipeline.build_content        # catalog.parquet, content_vectors.npz   (~5 s)
python -m pipeline.build_collaborative  # ratings_matrix.npz, popularity.parquet (~1 min)
```

What each step does, and why, is documented at the top of each pipeline file and in
[docs/architecture.md](../docs/architecture.md#data-pipeline).
