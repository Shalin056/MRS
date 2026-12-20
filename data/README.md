# Data

The website runs straight from the small pre-built model files in
[`ml-service/artifacts/`](../ml-service/artifacts), which are committed to the repo.
You only need the raw data below to **rebuild** those files, for example to get
newer movies or after changing the pipeline.

Raw data lives in `data/raw/`, which is git-ignored (the ratings file alone is 877 MB).

## 1. Movie details: TMDB API snapshot

Overview, genres, keywords, cast, crew, studios, runtime, votes and poster
addresses for about 12,000 movies, up to the current year.

- Source: the [TMDB API](https://developer.themoviedb.org/), downloaded by
  [`ml-service/pipeline/fetch_tmdb.py`](../ml-service/pipeline/fetch_tmdb.py).
- Needs a free TMDB API key in `.env` (`TMDB_API_KEY=...`).
- Creates `data/raw/tmdb/movies.jsonl` (one movie per line) and
  `data/raw/tmdb/snapshot.json` (when and how it was downloaded).
- Takes about 10 minutes. If it is interrupted, run it again: it continues
  where it stopped. `--fresh` starts over.

(The 2023 version of this project used the Kaggle "TMDB 5000" file, which ends
in 2017.)

## 2. Ratings: MovieLens 32M

32 million ratings from 200,948 people, collected up to October 2023. Used for
"Fans also liked" (collaborative filtering) and for the "fans gave it" line.

- Source: <https://grouplens.org/datasets/movielens/32m/> (`ml-32m.zip`, 239 MB;
  check it against `ml-32m.zip.md5` from the same page)
- Unzip so that these files are in `data/raw/ml-32m/`:
  - `ratings.csv`
  - `links.csv` (maps MovieLens ids to TMDB ids)

  The other files in the zip (`movies.csv`, `tags.csv`, ...) are not used.

MovieLens 32M is a fixed "benchmark" release that never changes, so anyone
rebuilding gets exactly the same model.

Please respect the MovieLens and TMDB terms of use (non-commercial use, attribution).

## Rebuild

```powershell
cd ml-service
python -m pipeline.fetch_tmdb   # step 0: download movie details (needs the key)
python -m pipeline.build_all    # steps 1-3: rebuild every model file
```

`npm run build:data` from the repo root runs `build_all` (step 0 is separate
because it needs the internet and a key).

What each step does, and why, is explained at the top of each pipeline file and
in the [README](../README.md#7-the-data).
