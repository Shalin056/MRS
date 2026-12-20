# MRS: Movie Recommendation System

A website that helps anyone find their next favourite movie, with no sign-up and no technical knowledge needed:

- **Find similar movies:** type a movie you enjoyed and pick what you want to see:
  *Best picks* (a blend of everything), *Similar story & cast*, or *Fans also liked*.
- **Picks for you:** add a few movies you love and get suggestions that fit all of them.
- **Top rated:** the best-loved movies of all time, by genre.

Behind the scenes those are content-based, item-based collaborative and hybrid
recommenders (see [docs/architecture.md](docs/architecture.md)); the site itself
only uses everyday words.

Built with React, Node/Express and Python/FastAPI, on the
[TMDB 5000](https://www.kaggle.com/datasets/tmdb/tmdb-movie-metadata) and
[MovieLens](https://grouplens.org/datasets/movielens/) datasets.

## Architecture

```mermaid
flowchart LR
    B["React client<br/>:5173"] -->|"/api/v1"| G["API gateway<br/>Node / Express :4000"]
    G --> M["Recommendation service<br/>Python / FastAPI :8000"]
    G --> T[["TMDB<br/>(posters)"]]
    A[("Model artifacts<br/>ml-service/artifacts")] --> M
    P["Data pipeline"] --> A
    R[("Raw datasets<br/>data/raw")] --> P
```

| Part | What it does |
|---|---|
| [`client/`](client) | React single-page app (the green theme from the original project, now responsive). |
| [`api-gateway/`](api-gateway) | The only public API: validation, caching, rate limiting, security headers, request tracing, poster lookups. |
| [`ml-service/`](ml-service) | Loads the models once and answers recommendation queries in milliseconds. |
| [`ml-service/pipeline/`](ml-service/pipeline) | Rebuilds the models from the raw datasets. |

The design choices (caching, graceful degradation, scaling, trade-offs) are explained in
**[docs/architecture.md](docs/architecture.md)**. Endpoints are listed in **[docs/api.md](docs/api.md)**.

## Quick start

You need **Python 3.11+** and **Node.js 20+**.

```powershell
git clone https://github.com/Shalin056/MRS.git
cd MRS
copy .env.example .env      # then put your TMDB API key in .env (optional, enables posters)
npm run setup               # installs Python and Node dependencies
npm run dev                 # starts all three services
```

Open <http://localhost:5173>.

The trained model files are in the repo, so you **don't** need to download any dataset to run the app.

A TMDB key is free at <https://www.themoviedb.org/settings/api>. Without one, everything
works but movies show a placeholder instead of a poster.

### With Docker

```powershell
docker compose up --build
```

Open <http://localhost:8080>. Docker Compose reads `TMDB_API_KEY` from `.env`.

## Running the tests

```powershell
npm test
```

This runs the recommendation-service tests (pytest), the gateway tests (node:test with supertest)
and the client tests (Vitest with Testing Library). The same checks run on GitHub Actions for every push.

## Rebuilding the models

Only needed if you change the pipeline or the data. Download the datasets as described in
[data/README.md](data/README.md), then:

```powershell
npm run build:data
```

## Project structure

```
MRS/
├── client/                 React app (Vite)
│   └── src/
│       ├── api/            REST client
│       ├── components/     SearchBox, MovieCard, MovieDetails, Pagination, ...
│       ├── views/          Find similar / Picks for you / Top rated
│       ├── hooks/          useAsync, useDebounce
│       └── styles/         theme.css
├── api-gateway/            Node / Express public API
│   └── src/
│       ├── routes/         /api/v1 routes + validation schemas
│       ├── clients/        recommendation-service client (cache, retry, timeout)
│       ├── services/       TMDB poster lookups
│       └── middleware/     validation, error handling
├── ml-service/             Python / FastAPI recommendation service
│   ├── app/                API, schemas, engine, recommenders
│   ├── pipeline/           offline model building
│   ├── artifacts/          built models (~10 MB)
│   └── tests/
├── notebooks/              original research notebooks (2023)
├── data/                   raw datasets go here (git-ignored)
├── docs/                   architecture and API docs
├── docker-compose.yml
└── .github/workflows/      CI
```

## Configuration

All settings are environment variables. [`.env.example`](.env.example) lists them with their defaults.
The most useful ones:

| Variable | Default | Purpose |
|---|---|---|
| `TMDB_API_KEY` | *(empty)* | Enables posters |
| `HYBRID_CONTENT_WEIGHT` | `0.5` | Share of the content score in hybrid results |
| `CACHE_TTL_SECONDS` | `600` | How long the gateway caches recommendation responses |
| `RATE_LIMIT_MAX` | `120` | Requests per IP per minute |

## History

MRS started in 2023 as a college mini-project at CGPIT, Uka Tarsadia University: a content-based
recommender in Jupyter, then a React and Node website calling Python scripts, then a collaborative-filtering
prototype. Version 2 brings those pieces together into one structured, tested system. The original
research notebooks are kept in [`notebooks/`](notebooks). The table at the end of
[docs/architecture.md](docs/architecture.md#what-changed-from-the-original-project) lists what changed.

## Data credits

This product uses the TMDB API but is not endorsed or certified by TMDB.
Ratings data: F. Maxwell Harper and Joseph A. Konstan, *The MovieLens Datasets: History and Context*,
ACM TiiS 5(4), 2015.
