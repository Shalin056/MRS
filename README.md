# Memoirly

Memoirly is a movie recommendation system. Given one or more movies a visitor
likes, it suggests similar titles by combining movie content (story, genre,
cast) with patterns learned from user ratings. The repository code name is MRS
(Movie Recommendation System).

The catalog holds 10,287 feature films released between 1915 and 2026. The
collaborative model is built from 9.3 million ratings by 10,773 users.

## Contents

1. [Features](#1-features)
2. [Architecture](#2-architecture)
3. [Technology stack](#3-technology-stack)
4. [Getting started](#4-getting-started)
5. [Project structure](#5-project-structure)
6. [Recommendation methods](#6-recommendation-methods)
7. [Data and pipeline](#7-data-and-pipeline)
8. [API reference](#8-api-reference)
9. [Configuration](#9-configuration)
10. [Security and reliability](#10-security-and-reliability)
11. [Testing and code quality](#11-testing-and-code-quality)
12. [Recommendation accuracy](#12-recommendation-accuracy)
13. [Performance](#13-performance)
14. [Troubleshooting](#14-troubleshooting)
15. [Limitations and future work](#15-limitations-and-future-work)
16. [Data sources and attribution](#16-data-sources-and-attribution)
17. [Appendix: edge cases](#appendix-edge-cases)

## 1. Features

| Screen | Address | Description |
|---|---|---|
| **Discover** | `/`, `/movie/{id}` | Suggestions for one movie, in three modes: *Best picks* (default), *Similar story & cast*, *Fans also liked* |
| **My memoir** | `/memoir` | Suggestions that fit up to 10 favourite movies together |
| **Top rated** | `/top-rated` | Highest-rated movies, with an optional genre filter |

- Title search that ignores case, accents and punctuation, covers
  original-language titles, and proposes corrections for misspellings.
- Movie details: story, genres, rating, length, language, cast and crew.
- No account is required. The memoir is stored in the visitor's browser.
- Every screen has its own address, so Back, refresh and shared links work.
  The suggestion mode is part of the address (`?show=story`, `?show=fans`).
- Black-and-white interface in which colour returns with the visitor's choices:
  the selected movie sets the highlight colour, and the memoir warms the whole
  site, reaching full colour at five movies.
- Keyboard navigation, screen-reader labels and support for reduced motion.

## 2. Architecture

The system has an offline part, which prepares the models, and an online part,
which serves requests.

```mermaid
flowchart LR
    subgraph Offline["Offline: data refresh"]
        TMDB[["TMDB API"]] --> FETCH["fetch_tmdb"] --> BUILD["build_content<br/>build_collaborative<br/>build_movie_links"]
        ML32[("MovieLens 32M")] --> BUILD
        BUILD --> ART[("Model files<br/>33 MB")]
    end
    subgraph Online["Online: request handling"]
        B["Website<br/>React"] -->|"/api/v1"| GW["API gateway<br/>Node.js"]
        GW -->|"internal HTTP"| ML["Recommendation service<br/>Python"]
        B -. "poster images" .-> IMG[["TMDB image server"]]
    end
    ART -->|"loaded once at start-up"| ML
```

| Component | Directory | Responsibility |
|---|---|---|
| Website | `client/` | User interface. Contains no recommendation logic. |
| API gateway | `api-gateway/` | Public API: validation, caching, rate limiting, security headers, request ids |
| Recommendation service | `ml-service/app/` | Holds the models in memory; search, details and ranking |
| Data pipeline | `ml-service/pipeline/` | Builds the model files from raw data; never runs during a request |

**Request lifecycle**

1. The website sends a request to `/api/v1`. Vite (development) or nginx
   (Docker) forwards it to the gateway.
2. The gateway assigns a request id, applies the rate limit and validates the input.
3. A cached answer is returned if available. Otherwise the gateway calls the
   recommendation service.
4. The service ranks the catalog, keeps the best 100 results in memory and
   returns the requested page.
5. The website displays the results and loads posters directly from TMDB.

**Design decisions**

| Decision | Reason |
|---|---|
| Separate offline pipeline | Raw data (about 900 MB) is processed once; the service loads 33 MB |
| Similarity computed on demand | A full similarity table would need about 420 MB; one query takes a fraction of a second |
| Gateway in front of the service | One security boundary; each part can be scaled and deployed separately |
| Parquet and `.npz` instead of pickle | Portable between library versions, and loading them cannot execute code |
| Poster addresses stored in the catalog | No request waits for the TMDB API, and the running system needs no API key |
| Stateless services | Any copy can answer any request |

## 3. Technology stack

| Area | Technologies |
|---|---|
| Website | React 19, Vite 8, CSS, nginx |
| API gateway | Node.js, Express 5, zod, lru-cache, helmet, express-rate-limit, pino |
| Recommendation service | Python, FastAPI, Uvicorn, NumPy, SciPy, pandas |
| Data pipeline | pandas, scikit-learn, NLTK, PyArrow |
| Testing | pytest, node:test, supertest, Vitest, Testing Library, Playwright |
| Quality and delivery | Ruff, mypy, ESLint, TypeScript (`checkJs`), Docker, GitHub Actions |

## 4. Getting started

### Prerequisites

- Python 3.11 or newer
- Node.js 20 or newer
- Docker Desktop (only for the container option)

No dataset or API key is needed. The model files are included in the repository.

### Run locally

After cloning the repository, run these commands from its root folder:

```powershell
npm run setup
```

```powershell
npm run dev
```

| Program | Address |
|---|---|
| Website | <http://localhost:5173> |
| API gateway | <http://localhost:4000> |
| Recommendation service | <http://localhost:8000> |

Press Ctrl+C to stop all three.

### Run with Docker

```powershell
docker compose up --build
```

The website is then available at <http://localhost:8080>. Stop it with Ctrl+C,
followed by `docker compose down`.

### Commands

| Command | Purpose |
|---|---|
| `npm test` | Run all unit and integration tests |
| `npm run lint` | Run Ruff and ESLint |
| `npm --prefix api-gateway run typecheck` | Type-check the gateway |
| `npm --prefix client run typecheck` | Type-check the website |
| `python -m mypy` (in `ml-service/`) | Type-check the Python code |
| `npm --prefix client run e2e` | Run the browser tests (the Docker setup must be running) |
| `npm run build:data` | Rebuild the model files |
| `npm run eval` | Measure recommendation accuracy |

## 5. Project structure

```
├── client/                     Website
│   ├── src/
│   │   ├── App.jsx             Page frame, tabs, colour theme
│   │   ├── api/client.js       API calls and visitor-facing error messages
│   │   ├── memoir/             Favourite movies, saved in the browser
│   │   ├── views/              Discover, My memoir, Top rated
│   │   ├── components/         Search box, movie cards, details dialog, results list
│   │   ├── hooks/              Data loading, debouncing, arrow keys
│   │   ├── lib/                Page addresses, poster colours
│   │   ├── styles/theme.css    Visual design
│   │   └── test/               Website tests
│   ├── e2e/                    Browser tests
│   └── nginx.conf              Static hosting and API forwarding in Docker
├── api-gateway/
│   ├── src/
│   │   ├── server.js           Start-up and graceful shutdown
│   │   ├── app.js              Request-handling chain
│   │   ├── config.js           Settings
│   │   ├── routes/v1.js        Public routes and input rules
│   │   ├── clients/mlClient.js Service client: cache, timeout, retry
│   │   ├── middleware/         Validation and error handling
│   │   └── lib/errors.js       Error types
│   └── tests/
├── ml-service/
│   ├── app/
│   │   ├── main.py             Application start-up and request logging
│   │   ├── api.py              Routes
│   │   ├── schemas.py          Response models
│   │   ├── config.py           Settings
│   │   ├── errors.py           Error types and handlers
│   │   ├── engine_dep.py       Supplies the engine to each route
│   │   └── services/           engine, catalog, content, collaborative
│   ├── pipeline/               Download, build and evaluation scripts
│   ├── artifacts/              Model files
│   └── tests/
├── .github/workflows/ci.yml    Continuous integration
├── docker-compose.yml
├── .env.example                Settings template
└── package.json                Project commands
```

## 6. Recommendation methods

Similarities are cosine similarities: 0 means nothing in common, 1 means the
same direction. Every list is limited to the best 100 movies, and the source
movies are always excluded.

| Method | API name | Summary |
|---|---|---|
| Similar story & cast | `content` | TF-IDF similarity of movie descriptions |
| Fans also liked | `collaborative` | Similarity of rating patterns |
| Best picks | `hybrid` | Weighted combination of both |
| My memoir | `favourites` | Best picks applied to several movies |
| Personal picks | `personalised` | EASE model for MovieLens users; API only |
| Top rated | `popular` | Weighted average of TMDB votes |

### Similar story & cast

Each movie is described by its overview, genres, keywords, top five cast
members, directors and studios. Multi-word names are joined into single terms
and words are reduced to their stems. TF-IDF converts the text into weights for
the 5,000 most frequent terms, giving more weight to rare, distinctive words.

### Fans also liked

Each movie is represented by its ratings, measured against each user's own
average (adjusted cosine similarity). This prevents widely rated films from
appearing similar to everything. Movies without enough ratings return
`NOT_ENOUGH_RATINGS`.

### Best picks

Each score list is divided by its highest value and combined as follows:

> score = fans score + 0.5 × story & cast score

The weight is configurable (`HYBRID_CONTENT_WEIGHT`). Movies without ratings use
story and cast only, and the response reports `"fallback": "content"`.

### My memoir

Story scores are averaged over all selected movies, and fan scores over those
with ratings. The two averages are then combined as in Best picks. Movies that
fit all selections rank above those that fit only one.

### Personal picks

Links between movies are learned with EASE (Steck, 2019) from ratings of 3.5
stars or higher. A regularisation value of 8,000 limits links with little
evidence, and the 200 strongest links per movie are kept. A user's score for a
movie is the sum of the links from every movie they liked. Unknown users receive
the Top rated list.

### Top rated

> score = v / (v + m) × R + m / (v + m) × C

R is the movie's average vote, v its number of votes, C the average vote over
the catalog (6.99) and m = 1,000. Movies with few votes are drawn towards the
catalog average.

### Search

Titles and queries are normalised (case, accents, punctuation). Results are
ordered by exact match, title prefix, word prefix, then partial match; ties are
resolved by vote count. If nothing matches, up to five similar titles are
suggested.

## 7. Data and pipeline

| | Movie details | Ratings |
|---|---|---|
| Source | TMDB API snapshot, 19 December 2026 | MovieLens 32M, ratings up to October 2023 |
| Selection | 10,000 most-voted movies, plus up to 300 per year since 2015 | Users with more than 500 ratings; movies with at least 50 of their ratings |
| Result | 10,424 downloaded, 10,287 kept | 9,298,431 ratings: 7,658 movies × 10,773 users |

Adult, unreleased and undated titles, titles without an overview, and films
under 40 minutes are removed. The two sources are joined by TMDB id through the
MovieLens file `links.csv`.

### Pipeline steps

| Step | Module | Output |
|---|---|---|
| 0 | `pipeline.fetch_tmdb` | `data/raw/tmdb/movies.jsonl`, `snapshot.json` |
| 1 | `pipeline.build_content` | `catalog.parquet`, `content_vectors.npz` |
| 2 | `pipeline.build_collaborative` | `ratings_matrix.npz`, `popularity.parquet` |
| 3 | `pipeline.build_movie_links` | `movie_links.npz` |

`pipeline.build_all` runs steps 1 to 3. The sources, parameters and counts of
each build are recorded in `manifest.json`.

### Model files (`ml-service/artifacts/`)

| File | Contents | Size |
|---|---|---|
| `catalog.parquet` | Movie details | 6.1 MB |
| `content_vectors.npz` | TF-IDF weights, 10,287 × 5,000 | 1.7 MB |
| `ratings_matrix.npz` | Ratings, 7,658 × 10,773 | 16.5 MB |
| `movie_links.npz` | 200 strongest links per rated movie | 8.0 MB |
| `popularity.parquet` | Top rated scores and MovieLens averages | 0.25 MB |
| `manifest.json` | Build record | about 1 KB |
| `evaluation.json` | Latest accuracy results; not loaded by the service | about 3 KB |

### Refreshing the data

Raw data is stored in `data/raw/`, which Git ignores. About 2 GB of free disk
space is required.

1. Create a TMDB API key at <https://www.themoviedb.org/settings/api> and set
   `TMDB_API_KEY` in `.env`.
2. Download `ml-32m.zip` from <https://grouplens.org/datasets/movielens/32m/>,
   verify it against `ml-32m.zip.md5` from the same page, and place `ratings.csv`
   and `links.csv` in `data/raw/ml-32m/`. The other files are not used.
3. Run the pipeline and the tests:

   ```powershell
   cd ml-service
   python -m pipeline.fetch_tmdb --fresh
   python -m pipeline.build_all
   python -m pytest
   ```

4. Restart the services.

An interrupted download continues when `pipeline.fetch_tmdb` is run again
without `--fresh`.

## 8. API reference

Base address: `http://localhost:4000/api/v1`. With Docker, use
`http://localhost:8080/api/v1`. The recommendation service exposes the same
paths without the prefix and provides interactive documentation at
<http://localhost:8000/docs>.

### Conventions

- Movies are identified by their TMDB id.
- Lists accept `page` (1–100, default 1) and `page_size` (1–50, default 10), and
  return `pagination: { page, page_size, total, has_next }`.
- Every response carries an `x-request-id` header.

### Endpoints

| Method and path | Description |
|---|---|
| `GET /movies/search?q=&limit=` | Search by title. `q`: 1–100 characters; `limit`: 1–25, default 8. Returns `results` and `suggestions`. |
| `GET /movies/{id}` | Full details of one movie |
| `GET /recommendations/{strategy}/{id}` | Similar movies. `strategy`: `content`, `collaborative` or `hybrid`. |
| `GET /recommendations/for-movies?ids=` | Suggestions for 1–10 comma-separated ids. Unknown ids are listed in `ignored_ids`. |
| `GET /recommendations/popular?genre=` | Top rated movies; `genre` is optional |
| `GET /genres` | Available genres |
| `GET /users/sample?limit=` | Example MovieLens user ids; `limit`: 1–50, default 8 |
| `GET /users/{id}` | A MovieLens user's rating count and highest-rated movies |
| `GET /users/{id}/recommendations` | Personal picks for a MovieLens user |
| `GET /health` | Status of both services. Served at the gateway root, not under `/api/v1`. |

Example response for `GET /recommendations/hybrid/155?page_size=1` (shortened):

```json
{
  "strategy": "hybrid",
  "source": { "tmdb_id": 155, "title": "The Dark Knight" },
  "fallback": null,
  "results": [{ "tmdb_id": 272, "title": "Batman Begins", "release_year": 2005, "score": 0.7886 }],
  "pagination": { "page": 1, "page_size": 1, "total": 100, "has_next": true }
}
```

### Errors

All errors have the same structure:

```json
{ "error": { "code": "MOVIE_NOT_FOUND", "message": "No movie with id 1 in the catalog." } }
```

| Status | Codes |
|---|---|
| 400 | `VALIDATION_ERROR` (with `details`), `UNKNOWN_GENRE` |
| 404 | `NOT_FOUND`, `MOVIE_NOT_FOUND`, `USER_NOT_FOUND`, `NOT_ENOUGH_RATINGS` |
| 429 | `RATE_LIMITED` |
| 500 | `INTERNAL_ERROR` |
| 502 | `ML_SERVICE_ERROR` |
| 503 | `ML_SERVICE_UNAVAILABLE` |
| 504 | `ML_SERVICE_TIMEOUT` |

## 9. Configuration

All settings are optional environment variables. An invalid number, address or
gateway log level stops the affected service at start-up with a message naming
the setting.

| Setting | Default | Used by | Meaning |
|---|---|---|---|
| `TMDB_API_KEY` | none | Pipeline | Required only by `fetch_tmdb` |
| `GATEWAY_PORT` | 4000 | Gateway | Listening port |
| `ML_SERVICE_URL` | http://localhost:8000 | Gateway | Address of the recommendation service |
| `ML_TIMEOUT_MS` | 5000 | Gateway | Time limit for service calls |
| `CORS_ORIGINS` | http://localhost:5173 | Gateway | Allowed website origins, comma-separated |
| `CACHE_TTL_SECONDS` | 600 | Gateway | Cache lifetime |
| `CACHE_MAX_ENTRIES` | 1000 | Gateway | Cache size |
| `RATE_LIMIT_MAX` | 120 | Gateway | Requests allowed per address and window |
| `RATE_LIMIT_WINDOW_SECONDS` | 60 | Gateway | Length of the window |
| `LOG_LEVEL` | info | Gateway, service | Logging detail |
| `HYBRID_CONTENT_WEIGHT` | 0.5 | Service | Story & cast weight in Best picks (0 to 1) |
| `MAX_RESULTS` | 100 | Service | Length of each ranked list |
| `DEFAULT_PAGE_SIZE`, `MAX_PAGE_SIZE` | 10, 50 | Service | Page sizes |
| `RECOMMENDATION_CACHE_SIZE` | 2048 | Service | Ranked lists kept in memory per method group |
| `TMDB_IMAGE_BASE_URL` | https://image.tmdb.org/t/p | Service | Image server |
| `ARTIFACTS_DIR` | `ml-service/artifacts` | Service | Location of the model files |
| `VITE_API_URL` | /api/v1 | Website build | API address |

**Where settings are read from**

- The gateway and `fetch_tmdb` read the `.env` file in the repository root. Copy
  `.env.example` to create it.
- The recommendation service reads only real environment variables. With
  `npm run dev`, set its variables in the terminal before starting.
- Docker Compose passes on `LOG_LEVEL`, `HYBRID_CONTENT_WEIGHT`,
  `CACHE_TTL_SECONDS` and `RATE_LIMIT_MAX`. Other settings must be added to
  `docker-compose.yml`.

## 10. Security and reliability

| Measure | Implementation |
|---|---|
| Input validation | Checked by the gateway and again by the service |
| Rate limiting | 120 requests per minute per address by default |
| Browser protection | CORS allow-list and security headers on API responses |
| Secrets | Only the data download needs a key; it is kept in the git-ignored `.env` and never logged |
| Containers | The gateway and the service run as unprivileged users |
| Error handling | Internal details are logged and never returned |
| Caching | Gateway: 1,000 answers for 10 minutes; service: least-recently-used ranked lists. Failures are not cached. |
| Request sharing | Identical simultaneous requests result in one service call |
| Timeout and retry | 5-second limit; one retry after a failed connection |
| Fallbacks | Unrated movie: story and cast; unknown user: Top rated; removed favourite: skipped and reported |
| Tracing | One request id is logged by both services |
| Health checks | `/health` on both services, used by Docker |

## 11. Testing and code quality

| Suite | Tests |
|---|---|
| Data pipeline | 18 |
| Recommendation service | 99 |
| API gateway | 71 |
| Website | 39 |
| **Total** | **227** |
| Browser tests (Playwright) | 4 |

Continuous integration runs on every push to `main` and on every pull request.
It runs the linters, type checks and all tests, builds the website, starts the
complete system in Docker and runs the browser tests against it.

The [appendix](#appendix-edge-cases) lists the documented edge cases. Many
of the test names include the matching id.

## 12. Recommendation accuracy

Accuracy is measured with an offline hold-out test
(`ml-service/pipeline/evaluate.py`):

1. 20% of the ratings of 998 randomly selected users are hidden.
2. The collaborative models are rebuilt without the hidden ratings.
3. Each method receives up to 10 of the user's remaining favourites (4 stars or
   higher). Personal picks uses all remaining ratings.
4. Each method suggests 10 movies the user has not rated. Hidden favourites
   among them count as correct.

| Method | Precision@10 | Recall@10 | Hit rate | Coverage | Judgeable |
|---|---|---|---|---|---|
| Personal picks (API only) | 68.2% | 12.8% | 99.3% | 5.8% | 100.0% |
| Fans also liked | 46.0% | 8.6% | 96.9% | 8.8% | 100.0% |
| **Best picks (default)** | **45.6%** | 8.5% | 97.2% | 9.9% | 100.0% |
| Most rated (baseline) | 39.0% | 6.8% | 92.6% | 0.8% | 100.0% |
| Top rated | 19.7% | 3.5% | 82.7% | 0.4% | 89.0% |
| Similar story & cast | 5.6% | 1.1% | 38.9% | 31.7% | 82.5% |
| Random (expected) | 0.7% | | | | |

- **Precision@10:** share of suggestions that were hidden favourites.
- **Recall@10:** share of all hidden favourites that were found. Users have a
  median of 59, so a perfect top 10 would average about 22%.
- **Hit rate:** share of users with at least one correct suggestion.
- **Coverage:** share of the catalog suggested to anyone.
- **Judgeable:** share of suggestions that have ratings and can be assessed.

| Story & cast weight | Precision@10 | Coverage |
|---|---|---|
| 0.0 | 46.0% | 8.8% |
| 0.2 | 46.2% | 9.3% |
| 0.5 (default) | 45.6% | 9.9% |
| 1.0 | 42.9% | 11.7% |

**Interpretation.** The test compares methods; it does not measure visitor
satisfaction. Only movies a user happened to rate can count as correct, which
understates all methods and favours popular films. The users are frequent
raters rather than typical visitors. The default weight was selected with the
same test, so its result may be slightly optimistic.

A reduced version with 150 users runs with the test suite and fails if quality
falls below defined limits.

## 13. Performance

Measured on a laptop:

| Measurement | Result |
|---|---|
| Service start-up | 0.8 s |
| New recommendation list | 80–160 ms |
| Cached list | A few milliseconds |
| Model rebuild (`build_all`) | About 1 minute |
| TMDB download | 6 min 21 s |
| Service memory in Docker | About 460 MB |
| Website JavaScript, compressed | 73 KB |

## 14. Troubleshooting

| Problem | Resolution |
|---|---|
| The website reports that the server cannot be reached | Start all three programs and check <http://localhost:4000/health> |
| `/health` reports `degraded` | The recommendation service is not running; check its log output |
| A port is already in use | Stop the program using port 4000, 5173 or 8000, or use Docker |
| "Model files missing" | Restore them with `git checkout ml-service/artifacts`, or rebuild them |
| Start-up stops with a message about a setting | Correct or remove the named setting |
| "TMDB rejected the API key" | Set a valid `TMDB_API_KEY` in `.env` |
| `fetch_tmdb` was interrupted | Run it again without `--fresh` |
| Docker cannot find `dockerDesktopLinuxEngine` | Start Docker Desktop |

## 15. Limitations and future work

**Limitations**

- "Fans also liked" does not cover films released after October 2023.
- Well-known films still appear more often than others.
- Search matches titles, not descriptions.
- If two MovieLens ids refer to the same TMDB film, only the first is used.
- Caches and rate limits are held in memory and are not shared between gateway copies.
- The memoir is limited to one browser and is not synchronised between devices.
- Ranked lists are limited to 100 movies.

**Future work**

- Combine the EASE movie links with the memoir method.
- Allow visitors to rate or hide movies.
- Refresh the data on a schedule.
- For larger loads: a shared cache such as Redis, several service copies behind
  a load balancer, and an approximate nearest-neighbour index for much larger catalogs.

## 16. Data sources and attribution

- **TMDB:** movie details and images from [TMDB](https://www.themoviedb.org/).
  This product uses the TMDB API but is not endorsed or certified by TMDB.
- **MovieLens 32M:** F. Maxwell Harper and Joseph A. Konstan. 2015. *The
  MovieLens Datasets: History and Context.* ACM Transactions on Interactive
  Intelligent Systems 5(4). <https://doi.org/10.1145/2827872>
- **EASE:** Harald Steck. 2019. *Embarrassingly Shallow Autoencoders for Sparse
  Data.* The Web Conference (WWW '19).

Both data sources restrict use to non-commercial purposes under their own terms.

## Appendix: edge cases

*Automated* means covered by an automated test. *Manual* means checked by hand in a browser.

### Data pipeline (building the movie data)

| Id | Situation | What happens | Checked |
|---|---|---|---|
| D1 | TMDB is missing a movie's cast, keywords, poster or runtime | Saved as empty / unknown; nothing crashes | Automated |
| D2 | A movie has no English title | The original title is used instead | Automated |
| D3 | The same writer is credited twice (e.g. "Screenplay" and "Writer") | Listed once | Automated |
| D4 | Cast arrives out of billing order | Sorted by billing, top 10 kept | Automated |
| D5 | The download is interrupted halfway (power cut, Ctrl+C) | Run it again: it skips movies already saved and ignores a half-written last line | Automated |
| D6 | TMDB says "too many requests" (429) or has a server error (5xx) | Waits (as long as TMDB asks, or 2, 4, 8... seconds) and retries, up to 6 times | Automated |
| D7 | A movie keeps failing | Skipped, logged, and counted in `snapshot.json` (`failed`) | Automated |
| D8 | A movie id no longer exists on TMDB (404) | Skipped at once, no retries | Automated |
| D9 | The API key is wrong (401) | Stops immediately with "Check TMDB_API_KEY" | Automated |
| D10 | No API key at all | Stops with a message saying to put it in `.env` | Automated |
| D11 | An error message would contain the URL | The key is never included in logs or errors | Automated |
| D12 | The snapshot file has a blank or broken line | That line is skipped with a warning | Automated |
| D13 | The snapshot file doesn't exist | Stops with "run `pipeline.fetch_tmdb` first" | Automated |
| D14 | Adult titles | Removed | Automated |
| D15 | Announced or in-production films, or a release date in the future | Removed | Automated |
| D16 | Missing or broken release date | Removed (year is required) | Automated |
| D17 | No overview, or no title | Removed (nothing to compare on) | Automated |
| D18 | Short films (under 40 minutes, e.g. Pixar shorts) | Removed; exactly 40 minutes or unknown length is kept | Automated |
| D19 | The same movie id appears twice | The last copy is kept | Automated |
| D20 | Runtime recorded as 0 | Treated as unknown | Automated |
| D21 | Movies with equal vote counts | Always the same order (by id), so rebuilds are identical | Automated |
| D22 | Multi-word names ("Science Fiction", "Sam Mendes") | Joined into one word, so "Sam" alone doesn't match other Sams | Automated |
| D23 | "Top rated": a film with 5 votes averaging 9.5 vs one with 30,000 averaging 8.5 | The 30,000-vote film ranks higher (weighted rating) | Automated |
| D24 | Films newer than the ratings data (after Oct 2023) | Still ranked in "Top rated" (uses TMDB votes); no "fans gave it" line | Automated |
| D25 | People with few ratings, movies with few raters | Left out of the "Fans also liked" model (thresholds 500 and 50) | Automated |
| D26 | Half-star ratings (3.5 ★) | Stored exactly (as 7 half-stars) | Automated |
| D27 | Films full of everyday words ("life", "love", "family") matching everything | TF-IDF weighting: the worst such film went from 7.5% of all top-10 lists to under 1% (test R12 fails above 3%) | Automated |
| D28 | The same person rates the same film twice (e.g. two MovieLens ids for one TMDB film) | One rating kept (the last), never added together; the build stops if ratings were merged | Automated |

### Recommendation service (Python)

#### Search

| Id | Situation | What happens | Checked |
|---|---|---|---|
| S1 | Search for only spaces, punctuation or an emoji | Empty result, no error | Automated |
| S2 | Empty search, or more than 100 characters | Rejected as invalid; exactly 100 is fine | Automated |
| S3 | Accents or punctuation: "amelie", "wall-e", "WALL·E" | Found ("Amélie", "WALL·E") | Automated, manual |
| S4 | Searching by the original-language title, in any script ("千と千尋") | Found ("Spirited Away") | Automated, manual |
| S5 | Two different films with the same title ("The Lion King" 1994 and 2019) | Both listed, each with its year | Automated |
| S6 | Titles that are numbers ("2001") | Found | Automated |
| S7 | Hostile text (`<script>`, SQL, `../`) | Treated as ordinary text; nothing is run | Automated |
| S8 | Asking for 0 or more than 25 results | Rejected; 1-25 allowed | Automated |
| S9 | A short exact title vs longer popular titles containing it ("Up") | The exact title comes first | Automated |
| S10 | A typo ("avatr", "intrstellar") | No results, plus "Did you mean...?" suggestions | Automated, manual |
| S11 | Upper/lower case, partial titles ("dark KNIGHT") | Found | Automated |

#### Movies

| Id | Situation | What happens | Checked |
|---|---|---|---|
| M1 | Movie id 0, negative, enormous, text or a decimal | "Not found" or "invalid", never a crash | Automated |
| M2 | A 2025-26 film with no fan ratings | Details shown; no "fans gave it" line | Automated |
| M3 | A film with no backdrop or poster image | `null`, never a broken link; the site shows a 🎬 placeholder | Automated |
| M4 | Image links | Point at TMDB's image server; no API key needed | Automated, manual |

#### Recommendations

| Id | Situation | What happens | Checked |
|---|---|---|---|
| R1 | Page 0, page 101, page size 0 or 51, page "x" | Rejected as invalid | Automated |
| R2 | A page past the end | Empty list, "no next page"; not an error | Automated |
| R3 | The last page | Says there is no next page | Automated |
| R4 | Paging through all 10 pages | No movie appears twice; the chosen movie never appears | Automated |
| R5 | Method name in the wrong case ("HYBRID") | Rejected | Automated |
| R6 | "Fans also liked" for a film too new or too obscure | Clear "not enough ratings" error; "Best picks" falls back to story & cast and says so | Automated, manual |
| R7 | The same request twice | Exactly the same answer | Automated |
| R8 | A movie with no words the model knows | Empty list, no error, no `NaN` | Automated |
| R9 | Scores on different scales, or all zero | Each list is divided by its own best score (best = 1); all-zero lists stay zero (no division by zero) | Automated |
| R10 | Blockbusters rated by almost everyone | Ratings are measured against each person's average, so they don't look similar to everything (Titanic + The Notebook get romances) | Automated |
| R11 | Sequels with near-identical descriptions | Can't take over the whole list (at most 4 of the top 10 Batman films for The Dark Knight) | Automated |
| R12 | One film showing up in almost every list (a "hub") | No film may appear in more than 3% of 600 random top-10 lists | Automated |

#### Favourites ("My memoir")

| Id | Situation | What happens | Checked |
|---|---|---|---|
| F1 | Just one favourite | Works | Automated |
| F2 | 10 favourites / 11 favourites | Allowed / rejected | Automated |
| F3 | The same movie listed twice | Counted once | Automated |
| F4 | The same favourites in a different order | Same results | Automated |
| F5 | Some favourites no longer exist (dropped in a data refresh) | Skipped and listed in `ignored_ids`; the rest still work | Automated, manual |
| F6 | None of the favourites exist | "Movie not found" | Automated |
| F7 | Malformed lists ("", ",", "862,", "862, 12", "862;12", "-1") | Rejected | Automated |
| F8 | Favourites that are all too new for fan ratings | Story & cast only, flagged as a fallback | Automated |

#### Top rated

| Id | Situation | What happens | Checked |
|---|---|---|---|
| P1 | Genre in any case, with spaces ("SCIENCE fiction") | Works | Automated |
| P2 | A genre that doesn't exist | Clear "unknown genre" error | Automated |
| P3 | Films newer than the ratings data | Can rank (every movie has a score) | Automated |
| P4 | A page past the end | Empty list | Automated |

#### MovieLens users (API only; not used by the website)

| Id | Situation | What happens | Checked |
|---|---|---|---|
| U1 | User 0, negative or unknown | Top-rated movies, flagged as a fallback | Automated |
| U2 | Someone with nothing to go on (no movie rated 3.5★ or more) | Top-rated movies, flagged as a fallback | Automated |
| U3 | Asking for 0 or more than 50 sample users | Rejected | Automated |

#### Errors and operations

| Id | Situation | What happens | Checked |
|---|---|---|---|
| E1 | A bug crashes a request | Standard JSON error "Something went wrong"; details only in the log | Automated |
| E2 | Wrong HTTP method (POST instead of GET) | Standard JSON error (405) | Automated |
| E3 | Following one request through the logs | The `x-request-id` is kept and returned | Automated |
| E3b | A caller sends a huge or odd request id (10,000 characters, spaces, quotes, non-English letters) | Replaced with a fresh id, so logs stay clean | Automated |
| E4 | A setting has a bad value (`HYBRID_CONTENT_WEIGHT=abc` or `=2`) | Refuses to start, naming the setting and the allowed range | Automated |
| E5 | A setting is blank | The default is used | Automated |
| E6 | Model files are missing | Refuses to start, saying which files and how to rebuild them | Automated |
| E7 | An unknown URL | Standard JSON 404 | Automated |

### API gateway (Node)

| Id | Situation | What happens | Checked |
|---|---|---|---|
| G1 | Movie id 0, -1, 1.5, "abc", 1e30, 2147483648, a space | Rejected (400) before reaching the recommendation service; 2147483647 is accepted | Automated |
| G2 | Bad paging, or the same parameter twice (`?page=1&page=2`) | Rejected; defaults (page 1, 10 per page) filled in; unknown parameters dropped | Automated |
| G3 | Search text missing, only spaces, over 100 characters; limit over 25 | Rejected; spaces around the text are trimmed; `& # ? / ..` are safely encoded when passed on | Automated |
| G4 | Favourites list "", "0", "01", "1,", ",1", "1,,2", "1, 2", 11 digits, 11 ids | Rejected; 10 ids accepted | Automated |
| G5 | Unknown method name; genre with spaces around it; genre over 40 characters | Rejected / trimmed / rejected | Automated |
| G6a | The recommendation service says "not found" | Passed on with its own code | Automated |
| G6b | The recommendation service crashes (500) | 502 "ML_SERVICE_ERROR" | Automated |
| G6c | It replies with something that isn't JSON (e.g. a proxy error page) | Treated as an error, never as empty data | Automated |
| G6d | It is too slow (over 5 s) | 504 "ML_SERVICE_TIMEOUT" | Automated |
| G6e | It is not running | One retry, then 503 "ML_SERVICE_UNAVAILABLE"; `/health` says "degraded" | Automated |
| G6f | A failure happened a moment ago | Failures are never cached: the next request tries again | Automated |
| G6g | Two different pages of the same list | Cached separately | Automated |
| G6h | Cached answers get old | Expire after 10 minutes (configurable) | Automated |
| G6i | Many identical requests at the same moment | One call to the recommendation service, shared by all | Automated |
| G6j | Health checks | Never cached, never rate-limited | Automated |
| G7a | A bug in the gateway | Generic 500 with a request id; no internal details shown | Automated |
| G7b | Unknown route, `/api/v2`, or POST to a GET route | JSON 404 | Automated |
| G7c | Browser security | Security headers set (CSP, nosniff...), "X-Powered-By" hidden | Automated |
| G7d | A website at another address calls the API | Blocked by the browser (CORS allows only the configured site) | Automated |
| G7e | Someone floods the API | 120 requests a minute per address, then 429 with "retry after" headers | Automated |
| G7f | A caller sends a huge or odd `x-request-id` | Only ids of 1-128 letters, digits and `. _ : -` are reused and forwarded; others get a fresh UUID | Automated |
| G8 | A gateway setting is wrong (`RATE_LIMIT_MAX=abc`, port 70000, a bad URL or log level) | Refuses to start, naming the setting and the allowed values; blank means default; Python's log level names are accepted | Automated |

### Website (React)

| Id | Situation | What the visitor sees | Checked |
|---|---|---|---|
| C1 | No internet, or the server is down | "We can't reach the server right now..." | Automated |
| C2 | A server error | "Something went wrong on our side", never technical text or codes | Automated |
| C3 | Too many requests, or a non-JSON error page | "You're going a little fast!" / "Something went wrong" | Automated |
| C4 | The saved favourites list is corrupted (not JSON, wrong shape, bad ids, duplicates, over 10) | Broken entries ignored; up to 10 valid ones kept | Automated, manual |
| C5 | Adding a movie that's already in the list | "Toy Story is already in your memoir." | Automated |
| C6 | Saved favourites that no longer exist | Removed with a note: "... is no longer available, so we removed it." | Automated, manual |
| C7 | None of the saved favourites exist | A message and a "Start a new list" button | Automated |
| C8 | 10 favourites already | The search box is replaced by "That's the maximum of 10 movies" | Automated |
| C9 | The browser won't save anything (private mode, storage full) | Everything still works; the list just isn't remembered | Automated |
| C10 | A typo in the search | "We couldn't find ... Did you mean ...?" with clickable suggestions | Automated, manual |
| C11 | Typing more than 100 characters | The box stops at 100 | Automated |
| C12 | Pressing "Find movies" with nothing typed | Nothing happens; no error | Automated |
| C13 | Typing fast (an old, slow answer arrives after a newer one) | Old requests are cancelled; only the newest answer is shown | Automated |
| C13b | The moment between typing and the search starting | Shows "Searching..." (no flash of "couldn't find") | Automated |
| C14 | A movie with no poster, rating or year | A dark placeholder with the title in italics, no ★, no empty "()" | Automated |
| C15 | An empty list | "No movies found." | Automated |
| C16 | First / last page | "Previous" / "Show more" disabled | Automated |
| C17 | Movie details fail to load | Message inside the pop-up; it can still be closed | Automated |
| C18 | Keyboard only | Arrow keys, Home and End move between tabs and "Show me" options; Escape closes suggestions and the pop-up; only the selected tab is in the Tab order | Automated |
| C19 | A brand-new film in "Fans also liked" | "Not enough people have rated this movie yet" + a "Show similar story & cast instead" button | Automated, manual |
| C20 | Very narrow screens (down to 263 px) | Nothing sticks out sideways; the paging row wraps | Manual |
| C21 | Words like "collaborative", "hybrid", "algorithm" | Never shown anywhere on the page | Automated |

#### Page addresses (Back, refresh, shared links)

| Id | Situation | What happens | Checked |
|---|---|---|---|
| A1 | Any of the site's addresses (`/`, `/movie/155`, `/movie/155?show=fans`, `/memoir`, `/top-rated`) | Opens that screen | Automated |
| A2 | A broken address (`/movie/abc`, `?show=nonsense`, `/no/such/page`) | The start page, or Best picks for an unknown `show` | Automated |
| A3 | Moving around and copying the address | Writing an address and reading it back gives the same screen | Automated |
| A4 | Opening a shared link to a movie | The movie, its suggestions and the chosen kind of suggestions appear | Automated, manual |
| A5 | Clicking tabs, then the browser's Back button | Each tab has its own address; Back returns to the previous screen | Automated, manual |
| A6 | A shared link to a movie that no longer exists | Back to the start page, with "We couldn't find that movie." | Automated |
| A7 | Refreshing on `/memoir` or `/top-rated` in Docker | nginx serves the website for every unknown path, so the same screen loads (real-browser test) | Automated, manual |
| A8 | The server is busy when a shared link is opened | The visitor stays on the page with a "try again" message (only a missing movie sends them back) | Automated |

#### The black-and-white look

| Id | Situation | What happens | Checked |
|---|---|---|---|
| N1 | The picked film is itself black and white (*Schindler's List*) | No colour is found, so the site stays grey instead of inventing one | Automated, manual |
| N2 | A poster with several colours | The most prominent one wins, at a lightness readable on black; a dark poster (*The Dark Knight*) still gives its colour | Automated, manual |
| N3 | A poster that fails to load, or no poster | No colour; nothing breaks | Automated |
| N4 | An empty memoir | Every poster is black and white | Automated |
| N5 | Pressing ♡ on a movie | It joins the memoir, turns to colour, and the whole site gains a fifth of its colour | Automated |
| N6 | Five or more movies in the memoir | Full colour; the meter said how many were left before that | Automated |
| N7 | A visitor who turned off animations | Colours change without fades or moving grain | Manual |
| N8 | Lists saved before the rename | Still found (the saved name `mrs:favourites` was kept) | Automated |

### Recommendation quality (the accuracy guard)

| Id | Situation | What happens | Checked |
|---|---|---|---|
| Q0 | Hidden test ratings leaking into the model | Removed from the ratings model before scoring; the fast similarity table matches the service's | Automated |
| Q1 | A change makes "Fans also liked" no better than popularity | Test fails unless it beats "most rated" by 3+ points and "Top rated" | Automated |
| Q2 | A method drifts towards random | Test fails unless Best picks and Personal picks are 10x chance, story & cast 1.5x | Automated |
| Q3 | The blend stops adding variety | Test fails unless more story & cast means more coverage | Automated |
| Q4 | Fewer people get anything they love | Test fails if hit rates drop (Fans also liked below 90%, Best picks below 70%) | Automated |
| Q5 | Best picks or Personal picks lose their gains | Test fails unless Best picks beats "most rated" and Personal picks beats "Fans also liked" | Automated |
