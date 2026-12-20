# Memoirly

*Your taste, remembered.* (Project code name: MRS, Movie Recommendation System.)

[![CI](https://github.com/Shalin056/MRS/actions/workflows/ci.yml/badge.svg)](https://github.com/Shalin056/MRS/actions/workflows/ci.yml)

A website that helps anyone find their next favourite movie. No sign-up and no
technical knowledge needed.

- **Discover:** type a movie you enjoyed, then choose *Best picks*,
  *Similar story & cast* or *Fans also liked*.
- **My memoir:** add up to 10 movies you love and get suggestions that fit all of them.
- **Top rated:** the best-loved movies of all time, by genre.

The site looks like an old black-and-white film. Colour comes back only where
your taste comes in: the movie you pick and its suggestions appear in colour,
the site takes on that film's main colour, and the whole page warms up as your
memoir grows (full colour at 5 movies).

It knows **10,287 films from 1915 to 2026** (TMDB, December 2026) and learns from
**9.3 million ratings** by 10,773 people (MovieLens 32M).

> **Lost in the folders? Read [START_HERE.md](START_HERE.md) first:** a one-page map
> showing which files matter and how one click travels through the code.
>
> **Want every detail? Read the [Handbook](docs/HANDBOOK.md).** It explains the whole
> project from start to finish in plain language: the data, every step of the
> pipeline, how each recommendation works (with worked examples), every part
> of the code, the system design, how to run it, and its limitations.

| Document | What's in it |
|---|---|
| [START_HERE.md](START_HERE.md) | One-page map of the folders and which files to read |
| [docs/HANDBOOK.md](docs/HANDBOOK.md) | The complete guide, start to finish |
| [docs/EDGE_CASES.md](docs/EDGE_CASES.md) | ~120 unusual situations, what happens in each, and the test that proves it |
| [docs/architecture.md](docs/architecture.md) | Design decisions for developers, in brief |
| [docs/api.md](docs/api.md) | Every API address, with examples |
| [data/README.md](data/README.md) | Where the data comes from and how to rebuild it |

## How it fits together

```mermaid
flowchart LR
    B["Website<br/>React :5173"] -->|"/api/v1"| G["API gateway<br/>Node / Express :4000"]
    G --> M["Recommendation service<br/>Python / FastAPI :8000"]
    A[("Model files<br/>ml-service/artifacts, 24 MB")] -->|"loaded once"| M
    P["Data pipeline<br/>(offline)"] --> A
    T[["TMDB API"]] --> P
    R[("MovieLens 32M")] --> P
    B -. "posters" .-> I[["TMDB image server"]]
```

| Part | Folder | Job |
|---|---|---|
| Website | [`client/`](client) | Pages and clicks, in everyday words. No recommendation logic. |
| API gateway | [`api-gateway/`](api-gateway) | The only public door: checks input, rate-limits, caches, adds security headers and request ids. |
| Recommendation service | [`ml-service/`](ml-service) | Holds the models in memory and does the maths (~0.1 s per new list). |
| Data pipeline | [`ml-service/pipeline/`](ml-service/pipeline) | Downloads movie details from TMDB and builds the model files from them and the ratings. |

## Quick start

You need **Python 3.11+** and **Node.js 20+**.

```powershell
git clone https://github.com/Shalin056/MRS.git
cd MRS
npm run setup     # installs the Python and Node packages
npm run dev       # starts all three services
```

Open <http://localhost:5173>.

The model files are in the repo, so you **don't** need to download any dataset
or get an API key to run the site. Posters load straight from TMDB's image server.

**With Docker:** `docker compose up --build`, then open <http://localhost:8080>.

## Tests

```powershell
npm test
```

**227 automated tests**, also run by GitHub Actions on every push, together with
the linters (`npm run lint`: Ruff for Python, ESLint for the gateway), the type
checkers (mypy for Python, TypeScript for the JavaScript), and 4 real-browser
tests (Playwright) that click through the whole site running in Docker:

| Part | Tests |
|---|---|
| Data pipeline | 18 |
| Recommendation service | 99 |
| API gateway | 71 |
| Website | 39 |
| Real browser (`npm run e2e`, site running) | 4 |

### How good are the suggestions?

`npm run eval` runs a hold-out accuracy test: hide 20% of 1,000 people's
ratings, give each method their remaining favourites, and count how many
hidden 4★+ movies land in its top 10 (precision@10):

| Method | Precision@10 |
|---|---|
| Personal picks (API, from all of a person's ratings) | 68.2% |
| Fans also liked | 46.0% |
| Best picks (site default) | 45.6% |
| Most rated (baseline) | 39.0% |
| Top rated | 19.7% |
| Similar story & cast | 5.6% |
| Random | 0.7% |

Every personalised method clearly beats the baselines. (Before the December
2026 tuning, Best picks scored 19.0% and Personal picks 31.6%.) The test's own
biases are explained in the
[Handbook §28](docs/HANDBOOK.md#28-testing-and-measuring-quality).

## Refreshing the data

Only needed to pick up newer movies. Put a free TMDB key in `.env`
(`TMDB_API_KEY=...`, from <https://www.themoviedb.org/settings/api>), unzip
[MovieLens 32M](https://grouplens.org/datasets/movielens/32m/) into `data/raw/ml-32m/`, then:

```powershell
cd ml-service
python -m pipeline.fetch_tmdb --fresh   # ~7 min: download movie details
python -m pipeline.build_all            # ~1 min: build the model files
```

Details: [Handbook §26](docs/HANDBOOK.md#26-refreshing-the-data).

## Settings

All optional, through environment variables or a `.env` file
([`.env.example`](.env.example) lists them all; the
[Handbook §25](docs/HANDBOOK.md#25-settings) explains each).

| Variable | Default | Purpose |
|---|---|---|
| `HYBRID_CONTENT_WEIGHT` | `0.5` | Weight of "story & cast" in *Best picks* (fans score + this × story score) |
| `CACHE_TTL_SECONDS` | `600` | How long the gateway remembers answers |
| `RATE_LIMIT_MAX` | `120` | Requests per address per minute |
| `TMDB_API_KEY` | *(empty)* | Only for refreshing the data |

## History

MRS began in 2023 as a college mini-project at CGPIT, Uka Tarsadia University:
a content-based recommender in Jupyter, a React and Node website, and a
collaborative-filtering prototype, spread over three copies. Version 2 (2026)
brought them together into one structured, tested system; version 2.1 moved to
current data, TF-IDF and plain-language pages. The original notebooks are in
[`notebooks/`](notebooks); [Part 9 of the Handbook](docs/HANDBOOK.md#part-9--history-and-credits)
compares then and now.

## Credits

Movie details and images from [TMDB](https://www.themoviedb.org/). This product
uses the TMDB API but is not endorsed or certified by TMDB.

Ratings: F. Maxwell Harper and Joseph A. Konstan. 2015. *The MovieLens Datasets:
History and Context.* ACM Transactions on Interactive Intelligent Systems 5(4).
