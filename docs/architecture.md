# Architecture

This document explains how MRS is put together and why. For setup see the
[README](../README.md); for endpoints see [api.md](api.md).

## Contents

1. [Overview](#overview)
2. [Components](#components)
3. [Request flow](#request-flow)
4. [Recommendation algorithms](#recommendation-algorithms)
5. [Data pipeline](#data-pipeline)
6. [Design decisions](#design-decisions)
7. [Scaling further](#scaling-further)
8. [What changed from the original project](#what-changed-from-the-original-project)

## Overview

MRS is split into an **offline** part, which turns raw datasets into compact
model files, and an **online** part of three services that serve requests.

```mermaid
flowchart LR
    subgraph Offline["Offline (run when data changes)"]
        RAW[("Raw data<br/>TMDB 5000 + MovieLens")] --> PIPE["Data pipeline<br/>ml-service/pipeline"]
        PIPE --> ART[("Model artifacts<br/>~10 MB")]
    end

    subgraph Online["Online (serves users)"]
        B["Browser<br/>React client"] -->|"/api/v1/*"| GW["API gateway<br/>Node / Express"]
        GW -->|"internal REST"| ML["Recommendation service<br/>Python / FastAPI"]
        GW -->|"poster lookups"| TMDB[["TMDB API"]]
    end

    ART -->|"loaded once at startup"| ML
```

## Components

| Component | Tech | Responsibility | Does **not** do |
|---|---|---|---|
| **client** | React 19, Vite | UI: search, three recommendation methods, per-user and popular views, details dialog | Any business logic; it only calls `/api/v1` |
| **api-gateway** | Node 22, Express 5 | Public API, input validation, response caching, rate limiting, security headers, CORS, request ids, poster enrichment, error normalisation | Any recommendation maths |
| **ml-service** | Python 3.12, FastAPI, NumPy/SciPy | Holds the models in memory; search, details, content / collaborative / hybrid / personalised / popular rankings | Talk to the internet, serve the browser directly |
| **pipeline** | pandas, scikit-learn, NLTK | Builds the artifacts from raw CSVs, reproducibly | Run at request time |

Each service has a single responsibility, its own dependencies, tests and
Dockerfile, and is configured only through environment variables.

## Request flow

"Show me movies like *The Dark Knight*, collaborative, page 2":

```mermaid
sequenceDiagram
    participant B as Browser
    participant G as API gateway
    participant M as Recommendation service
    participant T as TMDB

    B->>G: GET /api/v1/recommendations/collaborative/155?page=2
    G->>G: rate limit, validate (zod), assign x-request-id
    alt response cached (10 min TTL)
        G-->>G: cache hit
    else
        G->>M: GET /recommendations/collaborative/155?page=2 (x-request-id)
        M->>M: LRU cache hit? else cosine similarity (~10-60 ms)
        M-->>G: ranked movies + pagination
    end
    par up to 8 at a time, 24 h cache
        G->>T: GET /movie/{id} (poster_path)
    end
    G-->>B: movies + poster_url (or null)
```

## Recommendation algorithms

All similarities are **cosine similarity**. Vectors are L2-normalised once at
startup, so similarity is a plain dot product: one sparse matrix-vector product
scores a movie against the whole catalog in milliseconds.

| Method (name on the website) | Question it answers | How |
|---|---|---|
| **Content-based** (*Similar story & cast*) | "What has a similar story and people?" | Bag-of-words (5,000 terms) over each movie's *tags*: overview, genres, keywords, top-5 cast, director(s) and studios, lower-cased and Porter-stemmed. |
| **Collaborative, item-based** (*Fans also liked*) | "What did people who liked this also like?" | Each movie is a vector of its ratings from 6,155 active MovieLens users. Movies are similar when the same users rated them alike. |
| **Hybrid** (*Best picks*, the default) | Both at once | Turn each method's scores into percentile ranks (0 to 1), then `0.5 * content + 0.5 * collaborative` (weight configurable). Ranks, not raw scores, because collaborative cosines are about 4x larger than content ones and would otherwise drown them out. If the movie has no ratings (cold start) it falls back to content-based and says so. |
| **From favourites** (*Picks for you*) | "What fits all the movies I love?" | Average the hybrid scores of up to 10 chosen movies and drop the movies themselves. Needs no account: the list is kept in the visitor's browser (localStorage). |
| **Personalised** (API only) | "What should *this user* watch?" | Centre the user's ratings on their own mean (likes positive, dislikes negative) and score every movie by its similarity to what they rated: `score = Unit · (Unitᵀ[rated] · centred)`. Already-rated movies are excluded. Unknown users fall back to *Popular*. |
| **Popular** | "What is good in general?" | IMDb-style weighted rating `v/(v+m)·R + m/(v+m)·C` with m = 250, so a film with three 5-star ratings doesn't outrank one with 80,000 ratings averaging 4.4. Optional genre filter. |

## Data pipeline

```mermaid
flowchart TD
    M["tmdb_5000_movies.csv"] --> J["Join on movie id<br/>drop rows without overview"]
    C["tmdb_5000_credits.csv"] --> J
    J --> CAT[("catalog.parquet<br/>4,800 movies, display fields")]
    J --> TAGS["Tags document per movie<br/>stem, stop words"] --> CV["CountVectorizer(5000)"] --> VEC[("content_vectors.npz<br/>sparse 4800 x 5000")]

    R["ratings.csv<br/>33.8 M ratings"] --> L["Link to TMDB ids<br/>(links.csv)"]
    L --> POP[("popularity.parquet<br/>weighted rating")]
    L --> F["Users with &gt; 500 ratings<br/>movies with &ge; 50 of them"] --> RM[("ratings_matrix.npz<br/>sparse 3948 x 6155, uint8")]
    CAT -. "catalog ids" .-> L
```

`artifacts/manifest.json` records the source, parameters, sizes and build time
of every artifact (provenance).

## Design decisions

**Offline / online split.** Expensive, data-heavy work (parsing 900 MB of CSVs,
stemming, vectorising) happens once in the pipeline. The online service only
loads ~10 MB and starts in under a second.

**Compute similarity on demand instead of storing it.** The original project
pickled the full movie-by-movie similarity matrix (185 MB, plus copies) and a
195 MB pandas pivot table. Storing sparse vectors instead and computing one row
of similarities per request costs about 10–60 ms. It also shrinks the artifacts about 40 times,
which is what makes them small enough to live in Git (GitHub rejects files over 100 MB).

**No pickles.** Artifacts are Parquet and NumPy `.npz`: portable across Python
and library versions, and loading them cannot execute code.

**Models loaded once per process.** The original server started a new Python
process per request (PythonShell) and re-read the pickles each time (~3 s per
request). The service now keeps everything in memory (FastAPI lifespan).

**API gateway in front of the model service.**
- *Security boundary:* only the gateway is exposed; it validates every input,
  rate-limits per IP, sets security headers (helmet) and restricts CORS.
- *Separation of concerns:* I/O-bound work (calling TMDB for posters, with
  concurrency limits) lives in Node; CPU-bound maths lives in Python.
- *Independent scaling and deployment* of each side.

**Caching at three layers.**

| Layer | What | Policy |
|---|---|---|
| ml-service | Computed ranked lists (per strategy + movie / user) | In-process LRU, 2,048 entries; paging through results never recomputes |
| api-gateway | Responses from the ml-service | LRU + 10 min TTL, plus in-flight de-duplication of identical concurrent requests |
| api-gateway | TMDB poster URLs | LRU, 24 h TTL; failures cached for 1 h so a broken id isn't retried on every request |
| browser / nginx | Hashed JS/CSS bundles | `Cache-Control: immutable`, 1 year |

**Graceful degradation.**
- No TMDB key, or TMDB down or slow (3 s timeout): movies come back with `poster_url: null`
  and the UI shows a placeholder. Posters are never allowed to fail a request.
- ML service unreachable: gateway retries once, then returns `503` with a clear message;
  `/health` reports `degraded`.
- Movie without ratings: hybrid falls back to content-based (`fallback: "content"`);
  collaborative returns a clear `NOT_ENOUGH_RATINGS` error.
- Unknown user: personalised falls back to popular (`fallback: "popular"`).

**Consistent errors.** Every error, from either service, has the same JSON shape
`{"error": {"code", "message", "details?"}}`, so the client handles them in one place.

**Observability.** The gateway assigns an `x-request-id` (or reuses the caller's),
forwards it to the ml-service and returns it in the response. Both services log
it with method, path, status and latency, so one request can be traced end to end.
Both expose `/health` (used by Docker health checks).

**Stateless services.** No user sessions or writes. Any number of identical
instances can run behind a load balancer.

**Versioned API.** Public routes live under `/api/v1`, so a future incompatible
change can ship as `/api/v2` without breaking existing clients.

**Configuration (12-factor).** All settings come from environment variables with safe
defaults (`.env.example`); secrets are never committed.

## Scaling further

The current design comfortably handles a college-project load on one machine.
If it had to grow:

| Pressure | Next step |
|---|---|
| Many more movies (millions) | Replace the brute-force dot product with an approximate nearest-neighbour index (FAISS / Annoy) built by the pipeline. |
| Many gateway instances | Move the in-memory caches to a shared Redis so instances share hits. |
| Heavy traffic | Run several ml-service replicas (stateless) behind a load balancer; put a CDN in front of the client. |
| Users rating movies live | Add a database (e.g. PostgreSQL) for new ratings and a scheduled pipeline run (or incremental updates) to refresh the model. |
| Accounts | Add authentication at the gateway (JWT / OAuth) and map accounts to rating histories. |

## What changed from the original project

| Original (2023) | Now |
|---|---|
| Three scattered copies, 100+ files, many duplicate pickles (`movie_data1..5`, `similarity1..5`) | One repo, one source of truth, ~10 MB of artifacts |
| Hard-coded `C:/Users/...` paths and `C:/Python311` | Paths relative to the repo, configuration from environment |
| API keys and a MongoDB password in source files | Secrets only in a git-ignored `.env` |
| New Python process + 185 MB pickle load per request (~3 s) | Models loaded once; 10–60 ms per request |
| Exact, case-sensitive title match; silent empty result on a typo | Partial, case/accent-insensitive search with autocomplete and "did you mean" |
| The selected movie appeared in its own recommendations | Excluded |
| TMDB credits joined on *title* (pairs different films with the same name) | Joined on movie id |
| Director never counted in content similarity (crew string was split into single letters) | Directors are part of the tags |
| Collaborative script asked questions on the terminal (`input()`), used undefined variables, `/details` crashed | Item-based, personalised and popular recommendations as API endpoints |
| No tests, no docs, no deployment story | 38 automated tests across three suites, CI, Docker Compose, architecture and API docs |

## Designed for non-technical visitors

The website never shows technical terms. The three methods are named by what a
visitor gets (*Best picks*, *Similar story & cast*, *Fans also liked*) with a
one-line explanation; errors are mapped from codes to friendly sentences in the
client (`client/src/api/client.js`), with a recovery button where possible; the
first screen shows top-rated movies so there is always something to click. The
original "enter your MovieLens user ID" screen was replaced by *Picks for you*,
since visitors don't have a MovieLens ID; the per-user endpoints stay in the API.
A client test checks that words like "collaborative" never appear on the page.
