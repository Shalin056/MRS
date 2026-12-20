# Architecture

The design of MRS for developers, in brief. Every point here is explained
step by step, with examples, in the [Handbook](HANDBOOK.md); setup is in the
[README](../README.md), endpoints in [api.md](api.md), and unusual situations
in [EDGE_CASES.md](EDGE_CASES.md).

## Overview

An **offline** pipeline turns raw data into compact model files; an **online**
set of three stateless services serves requests.

```mermaid
flowchart LR
    subgraph Offline["Offline (when the data is refreshed)"]
        TMDB[["TMDB API"]] --> F["fetch_tmdb"] --> S[("movies.jsonl<br/>10,424 movies")]
        S --> BC["build_content"]
        ML[("MovieLens 32M<br/>32 M ratings")] --> BCO["build_collaborative"]
        BC --> ART[("artifacts/ (24 MB)<br/>catalog, TF-IDF vectors,<br/>ratings matrix, popularity,<br/>manifest")]
        BCO --> ART
        BC -. "catalog ids" .-> BCO
    end

    subgraph Online["Online"]
        B["Browser<br/>React"] -->|"/api/v1/*"| GW["API gateway<br/>Node / Express"]
        GW -->|"internal REST + x-request-id"| MS["Recommendation service<br/>Python / FastAPI"]
        B -. "poster images" .-> IMG[["image.tmdb.org"]]
    end

    ART -->|"loaded once at startup"| MS
```

## Components

| Component | Tech | Responsibility | Does **not** do |
|---|---|---|---|
| **client** | React 19, Vite | UI in everyday words: search, three tabs, details dialog, friendly errors | Any recommendation logic; it only calls `/api/v1` |
| **api-gateway** | Node 22, Express 5, zod, helmet, pino | Public API: validation, response cache with in-flight de-duplication, rate limiting, security headers, CORS, request ids, error normalisation | Recommendation maths; calling TMDB |
| **ml-service** | Python 3.12, FastAPI, NumPy/SciPy, pandas | Models in memory; search, details, content / collaborative / hybrid / favourites / personalised / popular rankings | Talk to the internet or the browser directly |
| **pipeline** | pandas, scikit-learn, NLTK, urllib | `fetch_tmdb` (resumable, rate-limit aware), `build_content`, `build_collaborative`, with a provenance manifest | Run at request time |

## Data

| | Movie details | Ratings |
|---|---|---|
| Source | TMDB API snapshot, 19 Dec 2026 | MovieLens 32M (frozen benchmark; ratings to Oct 2023) |
| Selection | Top 10,000 by vote count (≥100 votes) + top 300 per year 2015-2026 (≥30 votes), no adult titles | Users with >500 ratings; movies with ≥50 of their ratings |
| After cleaning | 10,287 released feature films (≥40 min, dated, with overview) | 7,658 movies × 10,773 users, 9,298,431 ratings (half-stars as uint8) |

Joined on TMDB id through MovieLens `links.csv`. Raw data is git-ignored; the
artifacts are committed so the app runs without any download or key.

## Algorithms

All similarities are cosine similarities on L2-normalised sparse vectors, so a
query is one sparse matrix-vector product over the whole catalog.

| Method (name on the site) | How |
|---|---|
| **Content** (*Similar story & cast*) | TF-IDF (5,000 terms, English stop words, sublinear tf) over stemmed tags: overview, genres, keywords, top-5 cast, directors, studios. Multi-word names are joined into single tokens. TF-IDF replaced raw counts in v2.1, which cut the worst "hub" from 7.5% to under 1% of top-10 lists. |
| **Collaborative, item-based** (*Fans also liked*) | Each movie is its vector of user ratings, centred on each user's mean (adjusted cosine), so blockbusters rated by everyone don't look similar to everything. `NOT_ENOUGH_RATINGS` for movies outside the matrix. |
| **Hybrid** (*Best picks*) | Each score vector divided by its maximum, then `collab + w·content`, w = 0.5. Chosen by the offline test plus genre sense checks; it replaced a 50/50 percentile-rank average (19.0% → 45.6% P@10). Falls back to content (`fallback: "content"`) for unrated movies. |
| **Favourites** (*My memoir*) | Mean content score over all favourites, mean collaborative score over the rated ones, combined as above; the favourites are excluded. Unknown ids are skipped and returned as `ignored_ids`. |
| **Personalised** (API only) | EASE (Steck 2019) on binarised "loved" (≥ 3.5★) ratings, λ = 8,000, top-200 weights per item kept sparse (`movie_links.npz`, built by `pipeline/build_movie_links.py`). Score = sum of the rows of the user's loved movies; rated movies excluded; unknown users or users with nothing loved fall back to popular. |
| **Popular** (*Top rated*) | IMDb weighted rating over TMDB votes, `v/(v+m)·R + m/(v+m)·C`, m = 1,000, C = 6.99 (catalog mean), so 2024-26 films rank too. MovieLens mean/count kept for display. |

## Design decisions

- **Offline/online split.** 900 MB of raw data is processed once (~1 min
  build after a 6-minute download); the service loads 33 MB in about 1 s and
  uses ~460 MB of memory (under the 512 MB of free hosting tiers).
- **Similarity on demand, not precomputed.** An all-pairs matrix would be
  ~420 MB; one row costs milliseconds. This also keeps artifacts small enough for Git.
- **No pickles.** Parquet and `.npz` are portable across versions and can't execute code on load.
- **Models loaded once per process** (FastAPI lifespan), checked at startup
  with a clear message if any file is missing.
- **Gateway in front of the model service:** a single security boundary
  (validation, rate limit, helmet, CORS), I/O concerns in Node and CPU work in
  Python, each side scaled and deployed independently.
- **Images by URL, not by API.** Poster and backdrop paths are stored in the
  catalog and turned into `image.tmdb.org` URLs by the service, so no request
  ever waits on TMDB and the running system needs no API key.
- **Caching at three layers:**

  | Layer | What | Policy |
  |---|---|---|
  | ml-service | Ranked lists per (method, movie / favourites / user) | LRU, 2,048 entries; paging never recomputes |
  | api-gateway | ml-service responses | LRU, 1,000 entries, 10-min TTL; failures never cached; identical concurrent requests share one upstream call |
  | browser / nginx | Hashed JS/CSS bundles | `Cache-Control: public, immutable`, 1 year |

- **Graceful degradation.** Unrated movie → content fallback; unknown user →
  popular; vanished favourites → skipped and reported; ml-service down → one
  retry, then 503 and `/health` "degraded"; slow → 504 after 5 s; non-JSON or
  5xx → 502.
- **One error shape** everywhere: `{"error": {"code", "message", "details?"}}`;
  unexpected errors become a generic 500 with the request id, details only in logs.
  The client maps codes to plain sentences.
- **Observability.** `x-request-id` is generated or propagated by the gateway,
  forwarded, logged by both services with timings, and returned. An incoming
  id is reused only if it matches `[A-Za-z0-9_.:-]{1,128}`; anything else is
  replaced, so callers can't flood or garble the logs. `/health` on
  both services drives the Docker health checks.
- **Stateless services.** No sessions; favourites live in the browser's
  `localStorage`. Any number of replicas can run behind a load balancer.
- **Versioned API** under `/api/v1`.
- **12-factor configuration.** Environment variables with defaults
  (`.env.example`), validated at startup (type and range); secrets only in a
  git-ignored `.env`.
- **Code quality.** Ruff (`ml-service/ruff.toml`) and ESLint
  (`api-gateway/eslint.config.js`) run in CI before the tests. Exceptions are
  deliberate and commented: FastAPI's `Depends()` defaults, and domain errors
  named `MovieNotFound` rather than `MovieNotFoundError`.
- **Reproducibility.** Frozen ratings release, stable sort orders, and
  `manifest.json` / `snapshot.json` recording sources, parameters and counts.

## Scaling further

| Pressure | Next step |
|---|---|
| Millions of movies | Approximate nearest-neighbour index (FAISS / Annoy) built by the pipeline |
| Several gateway replicas | Shared Redis for the response cache and rate-limit counters |
| Heavy traffic | Replicate the stateless services behind a load balancer; CDN for the client |
| Live ratings | Database for new ratings and a scheduled (or incremental) rebuild |
| Accounts | Authentication at the gateway; favourites stored server-side |
| Fresher data | Scheduled `fetch_tmdb` + `build_all` |

## Testing

227 tests: pipeline 18 (pytest, synthetic data and a fake TMDB), ml-service 99
(pytest + FastAPI TestClient on the real artifacts, plus a 150-person accuracy
guard), gateway 71 (node:test +
supertest with a fake upstream), client 39 (Vitest + Testing Library + jsdom).
Static checks: Ruff, ESLint, mypy, and TypeScript in `checkJs` mode
(`jsconfig.json`). GitHub Actions runs all of them, builds the client, then
starts the stack with `docker compose up --wait` and runs 4 Playwright tests
in Chromium against it. Each
edge-case id in [EDGE_CASES.md](EDGE_CASES.md) appears in its test's name.

## Offline evaluation

`pipeline/evaluate.py` (`npm run eval`) is a hold-out test: for 1,000 sampled
users, 20% of ratings are hidden and also removed from the item-item model
and from the EASE training data;
up to 10 remaining 4★+ movies are the seed favourites; candidates exclude
everything the user kept rated. It runs the engine's own favourites scoring
(`memoir_scores` + `blend`) with the item-item similarity table
precomputed once (identical cosines, ~1 min total).

| Method | P@10 | Coverage |
|---|---|---|
| Personalised (EASE) | 68.2% | 5.8% |
| Item-based CF (adjusted cosine) | 46.0% | 8.8% |
| Hybrid w = 0.5 (site default) | 45.6% | 9.9% |
| Most-rated baseline | 39.0% | 0.8% |
| Weighted-rating popular | 19.7% | 0.4% |
| Content TF-IDF | 5.6% | 31.7% |
| Random | 0.7% | |

Precision is flat up to w ≈ 0.5 and falls after; coverage rises with w.
EASE on the memoir (a few favourites) scored lower than adjusted cosine and
made less genre-coherent lists, so it is used for personal picks only.
Known biases: only rated items can be hits (content has 77% judgeable
suggestions; everything after October 2023 is unjudgeable), popularity bias
of heavy raters, and no measure of similarity, novelty or serendipity.
Results are written to `artifacts/evaluation.json`.
