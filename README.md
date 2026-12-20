# Memoirly

*Your taste, remembered.* (Project code name: MRS, Movie Recommendation System.)

[![CI](https://github.com/Shalin056/MRS/actions/workflows/ci.yml/badge.svg)](https://github.com/Shalin056/MRS/actions/workflows/ci.yml)

Memoirly is a website that helps you decide what to watch next. You tell it
about movies you like, and it suggests others you will probably enjoy. There
is no sign-up and nothing to install for visitors.

- **Discover:** type a movie you enjoyed, then choose *Best picks*,
  *Similar story & cast* or *Fans also liked*.
- **My memoir:** add up to 10 movies you love and get suggestions that fit all of them.
- **Top rated:** the best-loved movies of all time, by genre.

It knows **10,287 films from 1915 to 2026** (from TMDB, December 2026) and
learns from **9.3 million ratings** by 10,773 people (from MovieLens).

This one file explains the whole project, from start to finish, in plain
words. You don't need to know programming to read the first half. The second
half goes into the code, still explaining every term the first time it
appears.

## Contents

1. [How to run it](#1-how-to-run-it)
2. [A tour of the website](#2-a-tour-of-the-website)
3. [Words you will meet](#3-words-you-will-meet)
4. [The big picture](#4-the-big-picture)
5. [What happens when you click](#5-what-happens-when-you-click)
6. [The folders, and which ones to read](#6-the-folders-and-which-ones-to-read)
7. [The data](#7-the-data)
8. [How the recommendations work](#8-how-the-recommendations-work)
9. [The recommendation service (Python)](#9-the-recommendation-service-python)
10. [The API gateway (Node.js)](#10-the-api-gateway-nodejs)
11. [The website (React)](#11-the-website-react)
12. [System design ideas used](#12-system-design-ideas-used)
13. [Settings](#13-settings)
14. [Refreshing the data](#14-refreshing-the-data)
15. [Troubleshooting](#15-troubleshooting)
16. [Tests and quality](#16-tests-and-quality)
17. [Speed and size](#17-speed-and-size)
18. [Limitations and ideas](#18-limitations-and-ideas)
19. [History and credits](#19-history-and-credits)

Other documents, for developers: [docs/api.md](docs/api.md) (every API
address, with examples), [docs/architecture.md](docs/architecture.md) (design
decisions in brief), [docs/EDGE_CASES.md](docs/EDGE_CASES.md) (about 120
unusual situations and the test that proves each one), and
[data/README.md](data/README.md) (where the data comes from).

---

## 1. How to run it

### What you need

- **Python 3.11 or newer** (<https://www.python.org/downloads/>)
- **Node.js 20 or newer** (<https://nodejs.org/>)
- Optional: **Docker Desktop**, if you prefer running it in containers

You do **not** need to download any dataset or get an API key. The ready-made
model files are already in the repo, and posters load straight from TMDB's
image server.

### Option A: run it on your computer

Open a terminal (PowerShell on Windows) and run these one at a time:

```powershell
git clone https://github.com/Shalin056/MRS.git
```

```powershell
cd MRS
```

```powershell
npm run setup
```

`setup` installs the Python and Node.js libraries. You only need it once.

```powershell
npm run dev
```

`dev` starts all three programs together, each with its own coloured label in
the terminal:

| Label | Program | Address |
|---|---|---|
| `ml` | the recommendation service (Python) | <http://localhost:8000> |
| `api` | the API gateway (Node.js) | <http://localhost:4000> |
| `web` | the website | <http://localhost:5173> |

Open **<http://localhost:5173>** in your browser. Press **Ctrl+C** in the
terminal to stop all three.

### Option B: run it with Docker

Start Docker Desktop first, then:

```powershell
docker compose up --build
```

Open **<http://localhost:8080>**. Each part waits until the one it depends on
is healthy. To stop it: **Ctrl+C**, then `docker compose down`.

### Other useful commands

Run these from the `MRS` folder:

| Command | What it does |
|---|---|
| `npm test` | Runs all 227 automated tests (about a minute) |
| `npm run lint` | Checks the code style (Ruff for Python, ESLint for the gateway) |
| `npm --prefix api-gateway run typecheck` | Type-checks the gateway |
| `npm --prefix client run typecheck` | Type-checks the website |
| `cd ml-service`, then `python -m mypy` | Type-checks the Python code |
| `npm --prefix client run e2e` | Real-browser tests; the site must be running in Docker first (Option B) |
| `npm run eval` | Measures how good the suggestions are (about a minute; needs the raw data, see [section 14](#14-refreshing-the-data)) |
| `npm run build:data` | Rebuilds the model files from the raw data ([section 14](#14-refreshing-the-data)) |

If something goes wrong, see [Troubleshooting](#15-troubleshooting).

---

## 2. A tour of the website

The page has three tabs at the top: **Discover**, **My memoir** and **Top rated**.

**Discover** (the first tab)

1. When the page opens, it already shows all-time favourites, so there is
   something to click straight away.
2. Type a movie you enjoyed in the box. Suggestions with posters appear as you
   type. Spelling mistakes are fine: type "intrstellar" and it asks *"Did you
   mean Interstellar?"*
3. Pick a movie (click it, or press Enter for the top match).
4. Under **Show me:** choose the kind of suggestions:
   - **Best picks** (selected by default): a mix of everything. The best place to start.
   - **Similar story & cast**: the same kind of story, genre, actors or director.
   - **Fans also liked**: movies that people who loved this one also loved.
5. Ten movies appear. **Show more** gives the next ten (up to 100).
6. On any movie: **Details** (or clicking the poster) opens its details (story,
   genre, rating, length, language, director, writers, cast, studios).
   **More like this** starts again from that movie, and the **♡** button adds
   it to your memoir.

**My memoir**

Your memoir is the list of movies you loved. Add up to 10 (search for them
here, or press ♡ on any movie) and you get suggestions that fit *all* of them.
The list is remembered in your browser, so it is still there next time. Not
sure what to add? **See an example** fills in three Pixar films.

**Top rated**

The best-loved movies of all time, optionally for one genre (Animation,
Horror, Romance...).

Clicking the **Memoirly** logo always brings you back to the start.

**Page addresses.** Every screen has its own address, so the browser's Back
and Forward buttons, refreshing, and sharing a link all work:

| Address | Shows |
|---|---|
| `/` | Discover, nothing picked yet |
| `/movie/155` | Discover, movies like *The Dark Knight* (155 is its TMDB id) |
| `/movie/155?show=story` | ...with "Similar story & cast" selected (`fans` for "Fans also liked") |
| `/memoir` | My memoir |
| `/top-rated` | Top rated |

**The black-and-white look.** The site is styled like an old noir film:
near-black background, posters in black and white, light film grain. Colour
comes back in two ways:

1. **The movie you pick.** Its poster and its suggestions appear in colour,
   fading in like film being developed, and the site's highlight colour (logo,
   buttons, labels) becomes that film's main colour: amber for *The
   Godfather*, sky blue for *Spirited Away*. A film that is itself black and
   white (*Schindler's List*) leaves the site grey.
2. **Your memoir.** Movies in it are always in colour, and the whole site
   warms up a little with each one, reaching full colour at 5 movies. A meter
   on the My memoir tab shows how far along you are.

---

## 3. Words you will meet

| Word | Meaning |
|---|---|
| **Recommendation** | A suggestion of something you might like. |
| **Dataset** | A big table of facts. Here: movie details, and people's ratings. |
| **TMDB** | *The Movie Database* (themoviedb.org), a free website about movies. We use its details and posters. |
| **MovieLens** | A research project at the University of Minnesota. People rate movies there, and the ratings are shared for research. |
| **Model** | The prepared numbers the system uses to make suggestions, saved in files. "Building the model" means preparing them. |
| **Vector** | A list of numbers that describes something. A movie can be described by how often each word appears in its description: that list is its vector. |
| **Similarity** | A score for how alike two movies are, from 0 (nothing in common) to 1 (identical). |
| **Cosine similarity** | The way we measure similarity between two vectors (explained with an example in [section 8](#8-how-the-recommendations-work)). |
| **Content-based** | Recommending by *what a movie is* (its story, genre, cast). On the site: "Similar story & cast". |
| **Collaborative filtering** | Recommending by *what people did* (who liked what). On the site: "Fans also liked". |
| **Hybrid** | A mix of both. On the site: "Best picks". |
| **Service** | A program that runs all the time and answers requests. Memoirly has three. |
| **API** | *Application Programming Interface*: the set of web addresses a program answers, e.g. `/api/v1/movies/search?q=up`. |
| **Request / response** | A program asks (request) and another answers (response), here over the web (HTTP). |
| **JSON** | A simple text format for data, e.g. `{"title": "Up", "year": 2009}`. |
| **Cache** | A short-term memory of recent answers, so the same question isn't worked out twice. |
| **Pipeline** | A set of steps run one after another to turn raw data into model files. |
| **Repository (repo)** | The project folder tracked by Git, here stored on GitHub. |

---

## 4. The big picture

In one sentence: a **website** asks an **API** for movie suggestions, and the
API asks a **recommendation service** that does the maths.

```
  You, in the browser
        │
        ▼
  client/          the website (what you see)            React
        │  asks for "movies like Spirited Away"
        ▼
  api-gateway/     the front door (checks, caches)       Node.js
        │  passes the request on
        ▼
  ml-service/      the brain (works out suggestions)     Python
        │  reads ready-made data files
        ▼
  ml-service/artifacts/   the movie data and models (built once, in advance)
```

The project has an **offline** part, run only when the data should be
refreshed, and an **online** part that serves visitors:

```mermaid
flowchart LR
    subgraph Offline["Offline: run when the data is refreshed"]
        TMDB[["TMDB API"]] --> FETCH["Step 0<br/>fetch_tmdb"]
        ML32[("MovieLens 32M<br/>ratings")] --> BUILD
        FETCH --> SNAP[("movies.jsonl<br/>10,424 movies")] --> BUILD["Steps 1-3<br/>build_content<br/>build_collaborative<br/>build_movie_links"]
        BUILD --> ART[("Model files<br/>33 MB, in the repo")]
    end

    subgraph Online["Online: serves visitors"]
        B["Browser<br/>website (React)"] -->|"/api/v1/..."| GW["API gateway<br/>(Node.js)"]
        GW -->|"internal requests"| ML["Recommendation service<br/>(Python)"]
        B -. "poster images" .-> IMG[["TMDB image server"]]
    end

    ART -->|"loaded once at start"| ML
```

| Part | Folder | Language | Its one job |
|---|---|---|---|
| **Website** | `client/` | JavaScript (React) | Show pages and take clicks. It contains no recommendation logic. |
| **API gateway** | `api-gateway/` | JavaScript (Node.js, Express) | The only door to the outside: checks every request, protects, caches, then passes it on. |
| **Recommendation service** | `ml-service/` | Python (FastAPI) | Holds the models in memory and does the maths. |
| **Data pipeline** | `ml-service/pipeline/` | Python | Turns raw data into model files. Runs offline, never during a visit. |

**Why three separate programs instead of one?** Each has one job, so each
stays small and can be understood, tested, changed and restarted on its own.
Each also uses the language best suited to it: Python for number crunching,
Node.js for handling many web requests. This split is a common design in real
companies ([section 12](#12-system-design-ideas-used) lists every design idea used).

---

## 5. What happens when you click

### Follow one click through the code

You type **Spirited Away** and press Enter. Here is every file that takes
part, in order. Read these and you understand the whole project (about 1,000
lines):

| Step | What happens | File |
|---|---|---|
| 1 | The search box sends your text | `client/src/components/SearchBox.jsx` |
| 2 | The website calls the API | `client/src/api/client.js` |
| 3 | The gateway checks the request is valid | `api-gateway/src/routes/v1.js` |
| 4 | The gateway asks the recommendation service (or answers from its cache) | `api-gateway/src/clients/mlClient.js` |
| 5 | The recommendation service receives it | `ml-service/app/api.py` |
| 6 | **The maths: which movies are similar** | `ml-service/app/services/engine.py` |
| 7 | Movie details and posters are added | `ml-service/app/services/catalog.py` |
| 8 | The website shows the suggestions in colour | `client/src/views/SimilarView.jsx`, `client/src/components/MovieCard.jsx` |

### The same click, step by step

Say you pick *The Dark Knight* with **Best picks**:

```mermaid
sequenceDiagram
    participant B as Browser (website)
    participant G as API gateway
    participant M as Recommendation service

    B->>G: GET /api/v1/recommendations/hybrid/155?page=1&page_size=10
    G->>G: 1. give the request an id<br/>2. check the rate limit<br/>3. check the input (155 is a valid id?)
    alt answered in the last 10 minutes
        G-->>G: take it from the cache
    else
        G->>M: GET /recommendations/hybrid/155?page=1&page_size=10
        M->>M: 4. computed before? (memory)<br/>5. else score all 10,287 movies (~0.1 s)<br/>6. take page 1 of the top 100
        M-->>G: 10 movies with titles, years, posters, scores
    end
    G-->>B: the same answer
    B->>B: 7. draw the 10 cards
    B-->>B: 8. the browser loads the posters from TMDB's image server
```

1. **Request id.** The gateway labels the request with a unique id (or keeps
   the one it was given). Both services write it in their logs, so one visit
   can be followed through the whole system.
2. **Rate limit.** One address may make 120 requests a minute. More than that
   gets a polite "slow down".
3. **Input check.** `155` must be a whole number between 1 and 2,147,483,647,
   and `hybrid` must be one of the three methods. Anything else is refused
   immediately with a clear message and never reaches the Python service.
4. **Two caches.** If anyone asked the same question in the last 10 minutes,
   the gateway answers from memory. The Python service also remembers the
   last 2,048 full lists it computed.
5. **The maths.** Explained in [section 8](#8-how-the-recommendations-work).
   It takes about a tenth of a second.
6. **Paging.** Each list has the 100 best movies; a page is 10 of them.
7. The website shows the cards. Posters come straight from TMDB's image
   server: the movie data already contains each poster's address.

---

## 6. The folders, and which ones to read

You don't need to read most of the files to understand the project.

**Read these (the project itself)**

| Folder | What's inside |
|---|---|
| `client/src/views/` | The three screens: Discover, My memoir, Top rated |
| `client/src/components/` | Pieces used on those screens: movie card, search box, details pop-up |
| `client/src/memoir/` | The memoir (your loved movies) and how it is saved |
| `client/src/lib/address.js` | Page addresses (`/movie/155`, `/memoir`), so Back, refresh and links work |
| `api-gateway/src/routes/` | The list of web addresses the API answers |
| `ml-service/app/services/` | **The recommendation maths** (engine, story & cast, fans also liked, movie data) |
| `ml-service/pipeline/` | Builds the data files, once: downloads movies, prepares the models, measures accuracy |

**Skim or skip (support code)**

| Folder or file | What it's for | Need to read it? |
|---|---|---|
| `*/tests/`, `client/src/test/` | Automated tests that check everything still works | Only to see an example of how something should behave |
| `client/e2e/` | Tests that open the real site in a browser and click through it | No |
| `client/src/hooks/`, `client/src/lib/` | Small helpers (loading data, reading a poster's colour) | No |
| `client/src/styles/theme.css` | The black-and-white look | Only to change the design |
| `api-gateway/src/middleware/`, `src/lib/` | Input checking and error replies | No |
| `ml-service/app/main.py`, `config.py`, `errors.py`, `schemas.py` | Starting the service, its settings, error messages, the shape of replies | No |
| `ml-service/artifacts/` | The ready-made data files (not code) | No |
| `Dockerfile`, `docker-compose.yml`, `nginx.conf` | Running everything in containers | Only for deployment |
| `.github/workflows/ci.yml` | GitHub runs all tests on every push | No |
| `package.json`, `requirements*.txt`, `*.config.js`, `jsconfig.json`, `ruff.toml`, `mypy.ini`, `pytest.ini` | Lists of libraries and tool settings | No |

**Folders that appear by themselves.** `node_modules/` (downloaded
JavaScript libraries), `__pycache__/`, `.pytest_cache/`, `.mypy_cache/` and
`.ruff_cache/` (tools' short-term memory), `client/dist/` (the built website)
and `client/test-results/` are made automatically when you install, run or
test the project. Git ignores them, you never edit them, and deleting them
is safe: they come back when needed.

### Every folder and file

```
MRS/
├── README.md                     This file
├── package.json                  One-command scripts: setup, dev, test, build:data
├── .env.example                  Every setting, with defaults (copy to .env)
├── .gitignore, .gitattributes    What Git ignores; line-ending rules
├── docker-compose.yml            Runs all three services in containers
├── .github/workflows/ci.yml      Runs every test on GitHub for each push
│
├── client/                       THE WEBSITE (React + Vite)
│   ├── index.html, public/       The page shell and icon
│   ├── vite.config.js            Dev server; forwards /api to the gateway
│   ├── nginx.conf, Dockerfile    How the built site is served in Docker
│   ├── jsconfig.json             Type-check settings
│   ├── playwright.config.js      Settings for the real-browser tests
│   ├── e2e/                      Real-browser tests (Playwright)
│   └── src/
│       ├── main.jsx              Starts React
│       ├── App.jsx               Top bar, tabs, which view is shown, the colour theme
│       ├── memoir/MemoirContext.jsx  The memoir: shared list, saving, colour level
│       ├── lib/posterColour.js   Reads a poster's main colour
│       ├── lib/address.js        Page addresses (/movie/155, /memoir...): Back, refresh, links
│       ├── api/client.js         All calls to the API; error codes → friendly sentences
│       ├── views/
│       │   ├── SimilarView.jsx   "Discover" tab
│       │   ├── MemoirView.jsx    "My memoir" tab
│       │   └── PopularView.jsx   "Top rated" tab
│       ├── components/
│       │   ├── SearchBox.jsx     Search with live suggestions and "did you mean"
│       │   ├── MovieCard.jsx     Poster card, grid, ♡ button, placeholders
│       │   ├── MovieDetails.jsx  The details pop-up
│       │   ├── ResultsSection.jsx A paged list with loading/error/empty states
│       │   ├── Pagination.jsx    "← Previous · Page n · Show more →"
│       │   └── Status.jsx        Loading spinner, error and empty messages
│       ├── hooks/
│       │   ├── useAsync.js       Load data, cancel stale requests
│       │   ├── useDebounce.js    Wait until typing pauses
│       │   └── useArrowKeys.js   Arrow-key movement in tabs and options
│       ├── styles/theme.css      The black-and-white (noir) theme, responsive
│       └── test/                 Website tests
│
├── api-gateway/                  THE PUBLIC API (Node.js + Express)
│   ├── src/
│   │   ├── server.js             Starts the server; graceful shutdown
│   │   ├── app.js                The chain of request handlers (section 10)
│   │   ├── config.js             Reads settings from the environment
│   │   ├── routes/v1.js          Every /api/v1 address and its input rules
│   │   ├── clients/mlClient.js   Calls the Python service: cache, timeout, retry
│   │   ├── middleware/validate.js      Checks input against the rules
│   │   ├── middleware/errorHandler.js  Turns any error into the standard reply
│   │   ├── lib/errors.js         The error type and common errors
│   │   └── types.d.ts            One type hint for the type checker
│   ├── tests/                    Gateway tests
│   ├── eslint.config.js          Linter rules (npm run lint)
│   ├── jsconfig.json             Type-check settings
│   └── Dockerfile
│
├── ml-service/                   THE RECOMMENDATION SERVICE (Python + FastAPI)
│   ├── app/
│   │   ├── main.py               Creates the app; loads models once; logs requests
│   │   ├── api.py                Every address and its input rules
│   │   ├── schemas.py            The exact shape of every answer
│   │   ├── config.py             Settings from the environment, checked
│   │   ├── errors.py             Error types and the standard error reply
│   │   ├── engine_dep.py         Hands the loaded engine to each request
│   │   └── services/
│   │       ├── engine.py         Combines everything: the methods, blending, caching
│   │       ├── catalog.py        Movie lookup, search, images, details
│   │       ├── content.py        "Similar story & cast" maths
│   │       └── collaborative.py  "Fans also liked" and Personal picks maths
│   ├── pipeline/                 THE DATA PIPELINE (offline)
│   │   ├── fetch_tmdb.py         Step 0: download from TMDB
│   │   ├── build_content.py      Step 1: clean, catalog, TF-IDF
│   │   ├── build_collaborative.py Step 2: ratings matrix, Top rated
│   │   ├── build_movie_links.py  Step 3: the movie links for Personal picks
│   │   ├── build_all.py          Steps 1 to 3
│   │   ├── evaluate.py           The accuracy test (section 16)
│   │   ├── manifest.py           Writes manifest.json
│   │   └── paths.py              Where every file lives
│   ├── artifacts/                The model files (section 7)
│   ├── tests/                    Service and pipeline tests
│   ├── ruff.toml                 Linter rules (ruff check .)
│   ├── mypy.ini                  Type-check settings (python -m mypy)
│   ├── pytest.ini                Test settings (where the tests are)
│   └── requirements*.txt, Dockerfile
│
├── data/                         Raw data (git-ignored) + how to get it
└── docs/                         API reference, design notes, edge-case list
```

---

## 7. The data

### Where the data comes from

| | Movie details | Ratings |
|---|---|---|
| **Source** | TMDB API, downloaded by our own script | MovieLens 32M, a file published by GroupLens Research |
| **What** | Title, story (overview), genres, keywords, cast, director, writers, studios, release date, length, language, TMDB votes, poster and backdrop addresses | 32,000,204 ratings (½ to 5 stars) from 200,948 people |
| **Covers** | Films up to the day of download (19 Dec 2026) | Ratings up to October 2023 |
| **Size** | 17.6 MB (10,424 movies) | 877 MB (`ratings.csv`) |
| **Stored in** | `data/raw/tmdb/movies.jsonl` | `data/raw/ml-32m/` |
| **In Git?** | No (`data/raw/` is ignored: too big, and redistribution has terms) | No |
| **Terms** | Free for non-commercial use with attribution | Free for research and non-commercial use with citation |

The two are joined using MovieLens's `links.csv`, which says which TMDB id
each MovieLens movie has.

**Why these two?** Ratings alone don't tell you what a movie is about;
details alone don't tell you what people enjoy. Together they power both
"Similar story & cast" and "Fans also liked".

**Why MovieLens 32M and not something newer?** It is the newest MovieLens
release (May 2024), and it is a *benchmark* release that never changes, so
anyone rebuilding the models gets exactly the same result. Films released
after October 2023 have no ratings in it; for them the site uses story and
cast instead, and says so.

### Step 0: downloading movies from TMDB

File: `ml-service/pipeline/fetch_tmdb.py`. Run: `python -m pipeline.fetch_tmdb`.
Needs a free TMDB API key in `.env`. Took 6 minutes 21 seconds.

**Which movies.** TMDB has about a million entries, most of them obscure. We
take:

- **List A:** the 10,000 movies with the most votes on TMDB (at least 100
  votes). The API lets a list go 500 pages deep at 20 per page, so 10,000 is
  the most one list can give. These are the films people have heard of.
- **List B:** for each year from 2015 to now, the 300 most-voted films of
  that year (at least 30 votes). New films have had less time to collect
  votes, so list A alone would miss many of them.
- Adult titles are excluded. Movies in both lists are counted once.

That gave **10,424** movies.

**Details.** For each movie, one request asks for its details, credits and
keywords together. Only the fields we use are saved, about 1.7 KB per movie.

**Being polite and robust.**

| Situation | What the script does |
|---|---|
| Normal | At most 12 requests at a time; each must answer within 20 seconds. |
| "Too many requests" (429) or a TMDB server error (5xx), or the network drops | Wait and try again: as long as TMDB asks (`Retry-After`), otherwise 2, 4, 8, 16, 30 seconds, plus a random part of a second so that 12 workers don't all retry at the same moment. Up to 6 tries. |
| A movie id no longer exists (404) | Skip it, no retries. |
| The key is wrong (401) | Stop at once: "Check TMDB_API_KEY". |
| Interrupted (power cut, Ctrl+C) | Run it again: movies already saved are skipped, and a half-written last line is ignored. `--fresh` starts over. |

The key is added to each request but never printed or logged. At the end,
`data/raw/tmdb/snapshot.json` records when the download happened, how many
movies were listed, how many failed (0), and the selection rules.

### Step 1: cleaning the movies and building "Similar story & cast"

File: `ml-service/pipeline/build_content.py`. Run: `python -m pipeline.build_content`.

**Cleaning.** A movie is removed if:

| Rule | Why |
|---|---|
| It is marked adult | Not suitable for a general audience |
| Its status isn't "Released", or its date is in the future | You can't watch it yet |
| It has no release date (or a broken one) | Every movie needs a year |
| It has no title or no overview | There is nothing to compare |
| It is shorter than 40 minutes (e.g. Pixar shorts) | People asking for movies expect feature films; 40 minutes is the Academy's definition of a short. An unknown length is kept. |
| Its id appears twice | Only the last copy is kept |

10,424 → **10,287** movies.

**The catalog.** For each movie we keep: id, title, original title, overview,
tagline, genres, keywords, cast (top 10, with characters), directors, writers,
studios (up to 5), original language, runtime (0 counts as unknown), release
year, TMDB vote average and count, popularity, poster and backdrop addresses.
Rows are sorted by vote count (then id), so every rebuild gives the same order.

**The "tags" for each movie.** One piece of text made of:

> overview + genres + keywords + top-5 cast + directors + studios

Before that, multi-word names are joined so they act as one word: "Science
Fiction" becomes `sciencefiction`, "Christopher Nolan" becomes
`christophernolan` (otherwise every "Christopher" would look related). Then
every word is lower-cased and **stemmed**, i.e. cut back to its root, so
"running", "runs" and "run" all become `run` (Porter stemmer, from NLTK).

**Turning words into numbers (TF-IDF).** Explained in
[section 8](#similar-story-and-cast-content-based). The 5,000 most common
words (minus English filler words like "the", "and") become the columns; each
movie becomes a row of 5,000 numbers, mostly zeros.

Outputs: `catalog.parquet` and `content_vectors.npz`.

### Step 2: the ratings and "Top rated"

File: `ml-service/pipeline/build_collaborative.py`. Run: `python -m pipeline.build_collaborative`.

1. **Link** MovieLens movies to TMDB ids (`links.csv`) and keep only ratings
   for movies in our catalog: about 29 million of the 32 million.
2. **Keep active people and well-known movies.** People with more than 500
   ratings (their taste is well known), then movies rated by at least 50 of
   them (enough evidence). Result: **7,658 movies × 10,773 people, 9,298,431
   ratings**. That table is 11.3% filled: most people haven't seen most films.
3. **Store compactly.** A full table would have 82 million cells. Instead we
   store only the filled cells (a *sparse* matrix), and each rating as a
   whole number of half-stars (3.5 ★ → 7), which fits in one byte. Result:
   16.5 MB.
4. **"Top rated" table.** Every catalog movie gets a score from its TMDB votes
   (formula in [section 8](#top-rated-weighted-rating)). We use TMDB votes
   rather than MovieLens so that films from 2024–2026 can rank too. The
   MovieLens average and count are stored next to it, for the "fans gave it"
   line in a movie's details (9,051 movies have one).

Outputs: `ratings_matrix.npz` and `popularity.parquet`.

### Step 3: the movie links

File: `ml-service/pipeline/build_movie_links.py`. Run: `python -m pipeline.build_movie_links`.
Learns the "movie links" used by Personal picks
([section 8](#personal-picks-for-movielens-users-api-only)) from the same
ratings, in about 20 seconds.

`python -m pipeline.build_all` (or `npm run build:data`) runs steps 1 to 3,
in about a minute.

### The model files

In `ml-service/artifacts/`, committed to Git so the site runs without
downloading any dataset:

| File | What's inside | Size |
|---|---|---|
| `catalog.parquet` | The 10,287 movies and everything the website shows | 6.1 MB |
| `content_vectors.npz` | 10,287 × 5,000 TF-IDF numbers (only non-zeros stored) | 1.7 MB |
| `ratings_matrix.npz` | 7,658 × 10,773 ratings in half-stars | 16.5 MB |
| `movie_links.npz` | The 200 strongest "movie links" of each rated movie, for Personal picks | 8 MB |
| `popularity.parquet` | "Top rated" score and MovieLens averages for every movie | 0.25 MB |
| `manifest.json` | How and when each file was built: sources, settings, counts | 1 KB |
| `evaluation.json` | The latest accuracy-test results ([section 16](#16-tests-and-quality)). Not loaded by the service. | 2 KB |

**Formats.** Parquet (a compact table format) and NumPy `.npz` (compressed
arrays). We deliberately avoid Python "pickle" files: they break between
library versions, and loading one can run hidden code.

---

## 8. How the recommendations work

### Similar story and cast (content-based)

**Idea:** two movies are similar if their descriptions use the same telling words.

**A tiny example.** Imagine only five words exist and three movies:

| | space | war | hero | robot | love |
|---|---|---|---|---|---|
| Movie A | 1 | 1 | 1 | 0 | 0 |
| Movie B | 1 | 1 | 0 | 1 | 0 |
| Movie C | 0 | 0 | 1 | 0 | 1 |

Each row is the movie's **vector**. **Cosine similarity** compares two rows:
multiply matching numbers and add them up, then divide by the "length" of
each row (square root of the sum of squares):

- A and B share *space* and *war*: (1·1 + 1·1) ÷ (√3 · √3) = 2 ÷ 3 = **0.67**
- A and C share only *hero*: 1 ÷ (√3 · √2) = **0.41**
- B and C share nothing: **0**

So for A, the best match is B. Scores go from 0 (nothing in common) to 1.
The real system does exactly this with 5,000 words and 10,287 movies.

**TF-IDF: not all words are equal.** With plain counts (what the 2023 version
did), a word like "life" counts as much as "sandworm". Movies full of everyday
words ("life", "love", "family", "change") then look a bit similar to
everything. We measured it: one such film showed up in **7.5%** of all top-10
lists. TF-IDF fixes this with two adjustments:

- **TF (term frequency), dampened:** a word used 4 times counts as
  1 + log(4) ≈ 2.4, not 4, so one repeated word can't dominate.
- **IDF (inverse document frequency):** a word's weight depends on how rare
  it is. With 10,287 movies, a word found in 2,000 of them gets a weight of
  about 2.6; a word found in 3 movies gets about 8.9. Rare words say more
  about a movie.

After the switch, the worst such film appears in under **1%** of lists, and
results got visibly better: *Deadpool & Wolverine* now gives *Deadpool 2*,
and *Avengers* rather than unrelated comedies.

**Making it fast.** When the service starts, every row is scaled to length 1
("normalised"). Then cosine similarity is just "multiply and add", and one
matrix multiplication scores a movie against all 10,287 others in a few
milliseconds. Nothing is pre-computed: storing every pair would take 10,287 ×
10,287 numbers (about 420 MB).

The chosen movie itself is always removed from its own results.

### Fans also liked (collaborative filtering)

**Idea:** two movies are similar if the *same people* rated them in the same way.

Each movie becomes a list of the ratings that the 10,773 people gave it.
First, each rating is measured against **that person's own average**: someone
who gives everything 4 stars meant nothing special by a 4, but a 5 from them
is real praise, and a 3 is a thumbs-down. So a rating becomes "+1" (liked it
more than usual) or "−1" (liked it less), and movies a person didn't rate
are simply left out.

Then exactly the same cosine similarity as above. If most people who gave
*The Dark Knight* more stars than usual also did so for *Inception*, those two
lists point the same way.

Why measure against each person's average? Without it, blockbusters that
almost everyone rated look similar to *everything*: fans of *Titanic* and
*The Notebook* were offered *The Matrix* and *Gladiator*. With it, they get
*Ghost*, *Pretty Woman* and *Sleepless in Seattle*.

This finds connections that words can't, e.g. two very different films that
appeal to the same audience. Its weakness: it knows nothing about a movie
nobody has rated. For movies outside the ratings (too new or too obscure),
this option says *"Not enough people have rated this movie yet"* and offers a
button to switch to "Similar story & cast".

### Best picks (hybrid)

**Idea:** let what fans loved lead, and use story & cast to lift movies of
the same kind.

The two methods' scores are on different scales, so each list is first
divided by its own highest score: the best match in each list gets 1.0.
Then:

> Best picks score = fans score + 0.5 × story & cast score

The 0.5 is a setting (`HYBRID_CONTENT_WEIGHT`). The accuracy test
([section 16](#16-tests-and-quality)) and a set of sense checks (do romance
fans get romances? do Pixar fans get animation?) chose it: it finds hidden
favourites almost as well as fans alone (45.6% vs 46.0%) while keeping
suggestions of the same kind and a bit more varied.

*An earlier version* turned both lists into **ranks** across all 10,000
movies and averaged them 50/50. That gave an obscure look-alike film the
same weight as a film fans actually loved, and only 19% of its suggestions
were hidden favourites. Scaling the scores instead of ranking them, and
letting fans lead, raised that to 45.6%.

**If the movie has no ratings** (e.g. a 2025 film), Best picks uses story &
cast alone and the site shows: *"Not many people have rated this movie yet,
so these are based on its story, genre and cast."*

### Suggestions from your memoir

You give 1 to 10 movies. For each one, compute both lists of scores as in
Best picks. Average the story scores over all favourites, average the fans
scores over the favourites that have ratings, then mix them exactly like Best
picks. A movie that is fairly close to *all* your favourites beats one that
is very close to just one of them. Your favourites themselves are never
suggested.

The list is stored only in your browser (`localStorage`, under the name
`mrs:favourites`). No account, nothing stored on the server. If a saved movie
later disappears from the data (after a refresh), the server skips it and
tells the website, which removes it and says so.

### Top rated (weighted rating)

**The problem:** a film with 5 votes averaging 9.5 shouldn't beat one with
30,000 votes averaging 8.5.

**The fix** (the formula IMDb used for its Top 250):

> score = v ÷ (v + m) × R + m ÷ (v + m) × C

- R = the movie's average TMDB vote (out of 10), v = its number of votes
- C = the average vote over all movies (6.99), m = 1,000

A movie with few votes is pulled towards the overall average; with many votes,
its own average counts. Worked example:

- 5 votes at 9.5: 5/1,005 × 9.5 + 1,000/1,005 × 6.99 = **7.00**
- 30,000 votes at 8.5: 30,000/31,000 × 8.5 + 1,000/31,000 × 6.99 = **8.45**

The current top 3: *The Shawshank Redemption*, *The Godfather*, *The Dark Knight*.
The genre filter keeps only movies of that genre, in the same order.

### Personal picks for MovieLens users (API only)

The API can also recommend for one of the 10,773 MovieLens people. The website
doesn't use it, since visitors don't have a MovieLens id.

It uses **movie links**, learned once by `pipeline/build_movie_links.py`. A
movie link is a number that says how strongly loving one movie predicts
loving another: "people who loved *Toy Story* usually also loved *Finding
Nemo*" becomes a strong link from one to the other. A person's score for a
movie is simply the sum of the links from every movie they loved (3.5 stars
or more). Movies they already rated are excluded.

The links are learned with a method called **EASE** (Harald Steck, 2019).
Unlike the "Fans also liked" similarity, which compares two movies at a
time, EASE looks at all movies together. So it learns, for example, that
loving *both* *The Lord of the Rings* 1 and 2 says more than either alone,
and it doesn't count the same evidence twice. In short:

1. Make a table: 1 where a person loved a movie, otherwise 0.
2. Count, for every pair of movies, how many people loved both.
3. Turn those counts into link strengths by solving one equation (a matrix
   inverse). A "smoothing" setting keeps links backed by few people weak.
4. Keep each movie's 200 strongest links (8 MB instead of 235 MB, with almost
   no loss).

It finds more than twice as many hidden favourites as the method it replaced
(68.2% vs 31.6%). Unknown people, or someone who never gave 3.5 stars or
more (nothing to go on), get Top rated instead.

### Search

**Matching.** Both the search text and every title are **normalised**: accents
removed ("Amélie" → "amelie"), punctuation turned into spaces ("WALL·E" and
"Wall-E" → "wall e"), lower case. Letters of every alphabet are kept, so
Japanese, Hindi or Russian titles work too. Both the English title and the
original-language title are searched: "千と千尋" finds *Spirited Away*.

**Order.** Exact title first, then titles starting with the text, then titles
with a word starting with it, then titles containing it anywhere. Ties go to
the movie with more votes. So "Up" finds *Up* first, not *Up in the Air*.

**Typos.** If nothing matches, up to 5 close titles are suggested ("Did you
mean...?"), using Python's `difflib`, which measures how many letters two
texts share in order.

**In the website,** the box waits until you stop typing for a quarter of a
second (*debouncing*) before searching, shows 8 matches with posters, works
with the arrow keys, Enter and Escape, and cancels an older search if you keep
typing, so a slow old answer can never replace a newer one.

---

## 9. The recommendation service (Python)

Built with **FastAPI**, a Python web framework, run by **Uvicorn**, a web server.

**Start-up** (`main.py`, `engine.py`). The service first checks that all
model files exist (if not, it stops and says how to rebuild them), then
loads them **once** into memory, in under a second. Every request uses that
same copy. (The 2023 version started a new Python program and re-read 185 MB
of files for *every* request, about 3 seconds each.)

**The engine** (`services/engine.py`) is the single entry point for every
method: content, collaborative, hybrid, favourites, personal, popular. Each
produces a ranked list of the best 100 movies; the API cuts it into pages.
Every list is remembered (an **LRU cache** of 2,048 lists: when full, the
least recently used is forgotten), so turning pages or repeating a popular
question costs nothing.

**Answer shapes** (`schemas.py`). Every answer has a fixed, documented shape
(using Pydantic). For example, a list always has `results` and
`pagination: {page, page_size, total, has_next}`. Interactive documentation is
generated automatically at <http://localhost:8000/docs> while the service runs.

**Errors** (`errors.py`). Every error, of any kind, has the same shape:

```json
{ "error": { "code": "MOVIE_NOT_FOUND", "message": "No movie with id 1 in the catalog." } }
```

| Code | When |
|---|---|
| `VALIDATION_ERROR` | Bad input (with `details` saying which field and why) |
| `MOVIE_NOT_FOUND` | No movie with that id |
| `NOT_ENOUGH_RATINGS` | "Fans also liked" for a movie with no ratings |
| `UNKNOWN_GENRE` | A genre that doesn't exist |
| `USER_NOT_FOUND` | A MovieLens person that doesn't exist |
| `NOT_FOUND` / `HTTP_ERROR` | Unknown address / wrong method |
| `INTERNAL_ERROR` | A bug. The details go to the log only, never to the visitor. |

**Settings** (`config.py`) are read from the environment and checked at start:
a wrong value (e.g. `HYBRID_CONTENT_WEIGHT=2`) stops the service with a
message naming the setting and the allowed range.

**Logging.** Each request is logged with method, address, status, time taken
and request id.

---

## 10. The API gateway (Node.js)

Built with **Express**, a Node.js web framework. Every request passes through
this chain, in order (`app.js`):

| # | Step | What it does |
|---|---|---|
| 1 | Request id + logging (`pino-http`) | Reuse the caller's `x-request-id` if it looks like an id (1-128 letters, digits, `. _ : -`), otherwise create one; log every request (except health checks) |
| 2 | Security headers (`helmet`) | Tell browsers to block risky behaviour: content security policy, no MIME sniffing, and more. Hide "X-Powered-By: Express". |
| 3 | CORS (`cors`) | Only the website's own address may call the API from a browser |
| 4 | Compression | Shrink answers (gzip) |
| 5 | `/health` | Report the gateway's and the Python service's status. 503 if the Python service is down. Never cached, never rate limited. |
| 6 | Rate limit (`express-rate-limit`) | 120 requests per minute per address on `/api`. Then 429 with standard "RateLimit" headers that say when to retry. |
| 7 | `/api/v1` routes (`routes/v1.js`) | Check the input (`zod` rules), then forward a clean request |
| 8 | Not found | Any other address: JSON 404 |
| 9 | Error handler | Known errors keep their code; anything unexpected becomes a generic 500 with the request id, without internal details |

**Input rules** (every value is checked before anything else happens):

| Input | Rule |
|---|---|
| Movie id | Whole number from 1 to 2,147,483,647 |
| `page` / `page_size` | 1–100 / 1–50; defaults 1 / 10 |
| Search text `q` | 1–100 characters after trimming spaces; `limit` 1–25, default 8 |
| Favourites `ids` | 1–10 ids separated by commas, no spaces or leading zeros |
| Method | `content`, `collaborative` or `hybrid` |
| Genre | 1–40 characters after trimming |

Unknown extra parameters are dropped, so they can't reach the Python service.

**Talking to the Python service** (`clients/mlClient.js`):

| Feature | Detail |
|---|---|
| **Cache** | Answers are remembered for 10 minutes (up to 1,000 different questions). Failures are never remembered. |
| **In-flight sharing** | If 50 people ask the same thing at the same moment, the Python service is asked only once and all 50 get the answer. |
| **Timeout** | No answer within 5 seconds → 504 `ML_SERVICE_TIMEOUT` |
| **Retry** | If the connection fails, try once more, then 503 `ML_SERVICE_UNAVAILABLE` |
| **Bad answers** | A crash (5xx) or an answer that isn't valid JSON → 502 `ML_SERVICE_ERROR` |

**Graceful shutdown** (`server.js`): on stop, the gateway finishes requests
already in progress before exiting.

---

## 11. The website (React)

Built with **React** (a library for building pages from components) and
**Vite** (a fast build tool). In development, Vite serves the site at port
5173 and forwards `/api` to the gateway; in Docker, **nginx** serves the
built files and does the forwarding.

**No jargon.** The site never shows technical words: the methods are named by
what you get, and error codes are translated into sentences in
`api/client.js`:

| Code | What the visitor reads |
|---|---|
| (no connection) | We can't reach the server right now. Please check your connection and try again. |
| `RATE_LIMITED` | You're going a little fast! Wait a few seconds and try again. |
| `NOT_ENOUGH_RATINGS` | Not enough people have rated this movie yet to know what its fans also like. |
| `MOVIE_NOT_FOUND` | We couldn't find that movie. |
| server problems | Something went wrong on our side. Please try again. |

Where possible there is a way out: a "Show similar story & cast instead" or
"Start a new list" button. A test checks that words like "collaborative",
"hybrid" or "algorithm" never appear on the page.

**Page addresses** (`lib/address.js`). `readAddress` turns an address into
"which tab, which movie, which kind of suggestions", and `addressFor` does the
opposite. Clicking a tab only changes the address; the page then shows
whatever the address says. Arriving by a shared link, the site knows only
the movie's id, so it loads the title and poster first. In Docker, nginx
answers every unknown path with the website (`try_files ... /index.html`),
so refreshing `/memoir` works.

**Loading data** (`hooks/useAsync.js`). Every list uses one helper that loads
data, shows "Finding movies for you..." while waiting, and **cancels** the
previous request when the input changes, so answers can't arrive out of order.

**Accessibility.**

- Everything works with the keyboard: Tab, the arrow keys in tabs, options and suggestions, Enter, and Escape (closes suggestions and the pop-up).
- Screen readers get proper roles and labels (tabs, radio options, list box, dialog, alerts).
- Images have text alternatives.
- The layout adapts down to very narrow phones.

**The look** (`styles/theme.css`). Three fonts, bundled with the site (no
calls to Google): *Playfair Display* for titles, like old title cards;
*Courier Prime* for small labels, like typewritten credits; *Inter* for normal
text. The colour effect rests on two CSS variables that `App.jsx` sets on the
page:

| Variable | Meaning | Set from |
|---|---|---|
| `--memoir` | 0 to 1: how much colour the whole site has | memoir size ÷ 5 |
| `--accent` | the highlight colour | main colour of the picked movie, else of the latest memoir entry; silver if none |

Grey posters use `filter: grayscale(...)`; anything marked `is-vivid` (the
picked movie, its suggestions, memoir entries) is shown in full colour. A
poster's main colour is read in the browser from a tiny 92-pixel copy
(`lib/posterColour.js`): each pixel votes for its hue, weighted by how
colourful it is; greys count for nothing, so a black-and-white poster gives no
colour. TMDB's image server allows this (it sends
`Access-Control-Allow-Origin: *`). Visitors who turned off animations in their
device settings get the colours without the fades or film grain movement.

**The saved memoir** is checked when loaded: anything broken (edited by
hand, wrong type, duplicates, more than 10) is ignored. If the browser refuses
to save (private mode), everything still works; the list just isn't remembered.

---

## 12. System design ideas used

| Concept | In plain words | Where in Memoirly |
|---|---|---|
| **Separation of concerns** | Each part does one job | Website shows, gateway guards, Python service computes, pipeline prepares |
| **Service-oriented architecture (microservices)** | The system is several small programs talking over the web | Three services, each with its own code, tests, settings and container |
| **API gateway** | One front door for all outside requests | `api-gateway/`: validation, security, rate limiting, caching, request ids |
| **Offline / online split** | Do heavy work in advance, keep live work light | The pipeline crunches 900 MB once; the service loads 33 MB and starts in under a second |
| **Caching** | Remember recent answers | Three layers: Python LRU of computed lists (2,048), gateway answers (10 min), browser caching of built files (1 year, safe because file names change with content) |
| **Request coalescing** | Identical simultaneous questions share one answer | Gateway in-flight sharing ([section 10](#10-the-api-gateway-nodejs)) |
| **Stateless services** | Services keep no per-visitor memory | Favourites live in the browser; any copy of a service can answer any request, so you can run many copies |
| **Horizontal scaling** | Handle more load by running more copies | Possible because services are stateless (see "If it had to grow" below) |
| **Graceful degradation / fallbacks** | When something is missing, do the next best thing and say so | No ratings → story & cast; unknown person → Top rated; vanished favourites → skipped; Python service down → clear message, health says "degraded" |
| **Timeouts and retries** | Don't wait forever; retry only what is safe | 5 s timeout, one retry for failed connections (all requests are read-only, so repeating them is safe: *idempotent*); TMDB downloads retry with exponential backoff and jitter |
| **Rate limiting** | Stop one visitor from overwhelming the system | 120 requests a minute per address |
| **Input validation at the edge** | Check everything at the door | `zod` rules in the gateway; FastAPI checks again inside (*defence in depth*) |
| **Security** | Reduce the ways things can go wrong | Security headers; CORS; secrets only in a git-ignored `.env`; the TMDB key is needed only offline; no pickle files; containers run as an unprivileged user; internal errors never shown |
| **Consistent error contract** | Every error looks the same | `{"error": {code, message, details?}}` from both services |
| **API versioning** | Room to change without breaking old clients | Everything public is under `/api/v1` |
| **Pagination** | Send big lists in pieces | `page`, `page_size`, `has_next` |
| **Observability** | Be able to see what's happening | Request ids across services, structured logs with timings, `/health` endpoints used by Docker |
| **12-factor configuration** | Settings come from the environment, not the code | `.env.example` lists every setting; both services refuse to start on an invalid value, naming it |
| **Code quality checks** | Tools that catch mistakes and inconsistent style automatically | Ruff and mypy (Python), ESLint and TypeScript (JavaScript) run on every push |
| **Reproducibility and provenance** | Anyone can rebuild the same thing and see how it was made | Frozen MovieLens release, stable sort orders, `manifest.json`, `snapshot.json` |
| **Containerisation** | Package each service with everything it needs | One Dockerfile per service; `docker-compose.yml` wires them with health checks |
| **Continuous integration** | Test every change automatically | GitHub Actions runs the linters, type checkers and all 227 tests, builds the site, then starts it in Docker and clicks through it in a real browser, on every push |
| **Testing pyramid** | Many small fast tests, fewer bigger ones | Unit tests (pipeline rules, maths), service tests (real models), gateway tests with fake upstreams, website tests in a simulated browser, a few real-browser tests |
| **Data structures for scale** | Store only what matters | Sparse matrices, one-byte half-star ratings, on-demand similarity instead of an all-pairs table |

### If it had to grow

The current design comfortably serves a college-project load on one machine.
If it had to grow:

| Pressure | Next step |
|---|---|
| Millions of movies | Replace "compare with every movie" by an approximate nearest-neighbour index (e.g. FAISS) built by the pipeline |
| Several gateway copies | Move caches and rate-limit counters into a shared store (Redis), so copies share them |
| Heavy traffic | Run several copies of each service behind a load balancer; put the website on a CDN |
| Visitors rating movies | Add a database for new ratings and rebuild the model on a schedule |
| Accounts | Add sign-in at the gateway and keep favourites on the server |
| Fresher data | Run `fetch_tmdb` + `build_all` on a schedule (e.g. weekly) |

---

## 13. Settings

All settings are optional. Copy `.env.example` to `.env` and change what you
need; a blank value means the default. A value that is set but invalid (say
`RATE_LIMIT_MAX=abc`) stops the service at start-up with a message naming the
setting, rather than quietly using the default.

| Setting | Default | Used by | Meaning |
|---|---|---|---|
| `TMDB_API_KEY` | (empty) | pipeline | Only for downloading fresh movie data |
| `GATEWAY_PORT` | 4000 | gateway | Port the gateway listens on |
| `ML_SERVICE_URL` | http://localhost:8000 | gateway | Where the Python service is |
| `ML_TIMEOUT_MS` | 5000 | gateway | How long to wait for it |
| `CORS_ORIGINS` | http://localhost:5173 | gateway | Website addresses allowed to call the API (comma-separated) |
| `CACHE_TTL_SECONDS` | 600 | gateway | How long answers are remembered |
| `CACHE_MAX_ENTRIES` | 1000 | gateway | How many answers are remembered |
| `RATE_LIMIT_MAX` | 120 | gateway | Requests allowed per address per window |
| `RATE_LIMIT_WINDOW_SECONDS` | 60 | gateway | The window |
| `LOG_LEVEL` | info | both | How much to log (debug, info, warn, error) |
| `HYBRID_CONTENT_WEIGHT` | 0.5 | Python | Weight of story & cast in Best picks (0 to 1) |
| `MAX_RESULTS` | 100 | Python | Movies per ranked list |
| `DEFAULT_PAGE_SIZE` / `MAX_PAGE_SIZE` | 10 / 50 | Python | Page sizes |
| `RECOMMENDATION_CACHE_SIZE` | 2048 | Python | Computed lists remembered |
| `TMDB_IMAGE_BASE_URL` | https://image.tmdb.org/t/p | Python | Where poster images are served from |
| `ARTIFACTS_DIR` | ml-service/artifacts | Python | Where the model files are |
| `VITE_API_URL` | /api/v1 | website | Address of the API (when not using the dev proxy) |

---

## 14. Refreshing the data

Only needed to pick up newer movies or to run the accuracy test. It needs
internet, a free TMDB key, and about 2 GB of disk space for the raw files:

1. Get a key at <https://www.themoviedb.org/settings/api> and put it in `.env`:
   `TMDB_API_KEY=...`
2. Download MovieLens 32M from <https://grouplens.org/datasets/movielens/32m/>
   and unzip it into `data/raw/ml-32m/` (only once; it never changes). Only
   `ratings.csv` and `links.csv` are used. [data/README.md](data/README.md)
   has the details.
3. Run:

   ```powershell
   cd ml-service
   python -m pipeline.fetch_tmdb --fresh   # ~7 minutes
   python -m pipeline.build_all            # about a minute
   python -m pytest                        # check everything still passes
   ```

4. Restart the services. Commit the new files in `ml-service/artifacts/`.

---

## 15. Troubleshooting

| Problem | Cause and fix |
|---|---|
| The page says "We can't reach the server" | The gateway or Python service isn't running. Run `npm run dev` and wait for all three to start. Check <http://localhost:4000/health>. |
| `/health` says `"degraded"` | The gateway is up but the Python service isn't. Look at the `[ml]` lines in the terminal. |
| Port already in use, or the site shows odd errors with `npm run dev` | Another program uses 4000, 5173 or 8000. A Docker container on port 8000 is a common cause: the gateway then talks to that program instead. Stop the other program, or use Docker (Option B). |
| Python service stops with "Model files missing" | `ml-service/artifacts/` is incomplete. Get it from Git again (`git checkout ml-service/artifacts`) or rebuild ([section 14](#14-refreshing-the-data)). |
| "Setting X=... must be between...", "is not a whole number" or "Cannot start the API gateway: ..." | A value in `.env` is invalid. The message names it; fix or delete that line. |
| `fetch_tmdb` says "TMDB rejected the API key" | The key in `.env` is wrong or was revoked. Create a new one on TMDB. |
| `fetch_tmdb` stopped halfway | Run it again (without `--fresh`): it continues. |
| `git push` fails with "RPC failed" / "remote end hung up" | Large model files over a flaky connection. `git config http.version HTTP/1.1` and `git config http.postBuffer 157286400` in the repo, then push again. |
| Docker: "cannot find dockerDesktopLinuxEngine" | Docker Desktop isn't running. Start it first. |
| A download fails with "certificate ... not trusted" (Windows `curl`) | Windows lacks that site's certificate chain. Download with Python instead (`requests`), as described in `data/README.md`, rather than turning certificate checks off. |

---

## 16. Tests and quality

**227 automated tests**, all run by `npm test` and on GitHub for every push
(plus 4 real-browser tests):

| Part | Tests | What they cover |
|---|---|---|
| Data pipeline | 18 | Cleaning rules, missing fields, resuming downloads, TMDB retries, key safety, ratings thresholds, duplicate ratings, weighted rating |
| Recommendation service | 99 | Every address with the real models; 60+ edge cases (search, ids, paging, fallbacks, favourites, errors, settings); the accuracy method and quality guard |
| API gateway | 71 | Input rules, hostile input, upstream crashes/timeouts/bad replies, caching, CORS, security headers, rate limiting, request ids, settings |
| Website | 39 | The three tabs, page addresses (Back, refresh, shared links), the memoir and its colour, poster colours, friendly errors, saved-list problems, typos, request races, missing data, keyboard use, no jargon |
| Real browser (Playwright) | 4 | The whole site in Chromium: searching, the memoir and its colour, Back/refresh/shared links, the details pop-up |

Besides the tests, **linters** check the code style (Ruff for Python, ESLint
for the gateway), and **type checkers** read the code for mistakes such as a
misspelled property or a value that might be missing: mypy for the Python
code and TypeScript (in "check plain JavaScript" mode) for the gateway and
website. All of them run on GitHub with every push.

Every edge case, what happens, and the test that proves it:
**[docs/EDGE_CASES.md](docs/EDGE_CASES.md)** (about 120 situations).

### How good are the suggestions?

The tests above prove the system *behaves* correctly. A separate test measures
whether its suggestions are any *good*, using the standard method for
recommenders, a **hold-out test** (`ml-service/pipeline/evaluate.py`, run with
`npm run eval`):

1. Pick 998 people at random from the ratings data.
2. Hide 20% of each person's ratings. The hidden movies they gave 4★ or more
   are the "answers".
3. Rebuild the "Fans also liked" model and the movie links without those
   hidden ratings, so no method can peek.
4. Give each method what the website gets: up to 10 of the person's remaining
   4★+ movies as favourites (like "My memoir").
5. Each method suggests 10 movies the person hasn't rated, and we count how
   many are hidden answers.

| Score | Meaning |
|---|---|
| **Precision@10** | Share of the 10 suggestions that were hidden favourites. The main score. |
| **Recall@10** | Share of *all* their hidden favourites that were found. People have a median of 59 hidden favourites, so even perfect suggestions would average only about 22%. |
| **Hit rate** | Share of people who got at least one hidden favourite. |
| **Coverage** | Share of the 10,287 films suggested to anyone at all. Low = everyone gets the same few films. |
| **Judgeable** | Share of suggestions the test can judge (films in the ratings data). The rest can only count as misses. |

**Results** (full numbers in `ml-service/artifacts/evaluation.json`):

| Method | Precision@10 | Recall@10 | Hit rate | Coverage | Judgeable |
|---|---|---|---|---|---|
| Best picks (website default) | 45.6% | 8.5% | 97.2% | 9.9% | 100.0% |
| Fans also liked | 46.0% | 8.6% | 96.9% | 8.8% | 100.0% |
| Similar story & cast | 5.6% | 1.1% | 38.9% | 31.7% | 82.5% |
| Personal picks (API only) | 68.2% | 12.8% | 99.3% | 5.8% | 100.0% |
| Top rated (no personalisation) | 19.7% | 3.5% | 82.7% | 0.4% | 89.0% |
| Most rated (baseline) | 39.0% | 6.8% | 92.6% | 0.8% | 100.0% |
| Random (expected) | 0.7% |  |  |  |  |

**What this shows, honestly:**

- **"Personal picks" is the strongest method** (68.2%): more than two thirds
  of its suggestions are films the person really loved, 100 times better
  than chance. It knows *everything* the person rated, and the movie links
  use all of it.
- **"Best picks", the website's default, and "Fans also liked" are close
  behind** (45.6% and 46.0%), clearly better than simply showing the films
  most people rated (39.0%). They learn real tastes, not just popularity.
  Story & cast barely changes the score until it starts to dominate:

  | Story & cast weight | Precision@10 | Coverage |
  |---|---|---|
  | 0.0 (fans only) | 46.0% | 8.8% |
  | 0.2 | 46.2% | 9.3% |
  | 0.5 (default) | 45.6% | 9.9% |
  | 1.0 | 42.9% | 11.7% |

  So the default 0.5 costs almost nothing here, while keeping suggestions of
  the same kind (this test doesn't check that; the sense checks in
  [Best picks](#best-picks-hybrid) did).
- **"Similar story & cast" alone rarely predicts what people rate highly**
  (5.6%, still 8 times chance). Part of that is the test's bias (below):
  almost a fifth of its suggestions are films the test can't judge. Its real
  job is finding films *like* one you name, which this test doesn't measure.

**How the numbers improved.** The first version of this test (December 2026)
scored Best picks at 19.0% and Personal picks at 31.6%. Three changes raised
them: mixing scores instead of ranks and letting fans lead, measuring ratings
against each person's own average, and the movie links for Personal picks
(all explained in [section 8](#8-how-the-recommendations-work)).

**Limits of this test** (true of every offline test of this kind):

- A suggestion only counts if the person *happened to rate it*. Films they
  never rated, including every film after October 2023, can only be misses.
  That understates every method, and most of all those that suggest
  lesser-known films (story & cast).
- It favours popular films, because heavy raters have rated most of them. That's
  why "Most rated" scores so well.
- The people are heavy raters (500+ ratings), not typical website visitors.
- It measures "would they love it", not "is it similar", "is it new to them"
  or "is it varied".

**Quality guard.** A small version (150 people) runs with the other tests
(`tests/test_evaluation.py`, Q1-Q5). It fails if "Fans also liked" stops
beating the popularity baselines, if any method drops towards chance, if
story & cast stops widening the choice, if hit rates fall, or if Best picks
and Personal picks lose their gains.

---

## 17. Speed and size

Measured on a laptop:

| What | Result |
|---|---|
| Python service start-up (load all models) | 0.8 s |
| A new recommendation list (10,287 movies scored) | 80–160 ms |
| The same list again, or another page of it | a few ms (cached) |
| Rebuilding the models (`build_all`) | about 1 minute |
| Downloading TMDB data (`fetch_tmdb`) | 6 min 21 s |
| Accuracy test, 1,000 people (`npm run eval`) | 60 s |
| Model files in the repo | 33 MB |
| Recommendation service memory (in Docker) | about 460 MB |
| Website download (JavaScript, compressed) | 73 KB |

---

## 18. Limitations and ideas

- **"Fans also liked" can't know films after October 2023** (the ratings data
  ends there). These films use story & cast, and the site says so.
- **The memoir doesn't use the movie links yet.** Personal picks (68.2%)
  beat the memoir's method (45.6%) in the accuracy test, but with only a
  handful of movies the links gave less sensible suggestions (e.g. romance
  fans got few romances), so the memoir keeps "Fans also liked". Mixing the
  two is the next thing to try.
- **Some popularity bias.** Films that many people rated (e.g. *Forrest Gump*)
  appear more often in "Fans also liked".
- **Search matches titles, not meaning:** "the movie with the blue aliens"
  won't find *Avatar*.
- **Caches and rate limits are per gateway copy** (in memory).
- **Favourites don't follow you between devices** (no accounts).
- **Ideas:** let visitors rate movies; "where to watch"; trailers; hide movies
  you've seen; the full list is at the end of [docs/EDGE_CASES.md](docs/EDGE_CASES.md).

---

## 19. History and credits

**2023: the original mini-project** (CGPIT, Uka Tarsadia University). A
content-based recommender built in Jupyter notebooks on the Kaggle "TMDB 5000"
dataset, a React + Node website (green theme) that started a Python script for
each request, and a collaborative-filtering prototype on MovieLens. It lived
in three scattered copies.

**2026: version 2** brought them together into one structured repo with three
services, tests, docs, Docker and CI. **Version 2.1** moved to current data,
TF-IDF and plain-language pages, with every edge case tested and listed.

| 2023 | Now |
|---|---|
| Three scattered copies, many duplicate files | One repo |
| Movies up to 2017 (4,800) | Movies up to Dec 2026 (10,287) |
| Hard-coded `C:/Users/...` paths, API keys and a password in the code | Relative paths; secrets only in `.env`; the website needs no key |
| A new Python process and 185 MB of files loaded per request (~3 s) | Models loaded once; ~0.1 s per new list |
| Exact, case-sensitive title match | Accent/case/typo-tolerant search in any alphabet, with autocomplete |
| The chosen movie appeared in its own results | Excluded |
| Movies joined by *title* (different films with the same name got mixed) | Joined by id |
| Directors ignored (a bug split names into letters) | Directors included |
| Raw word counts | TF-IDF |
| Collaborative script asked questions in the terminal | Item-based, favourites, personal and Top rated, as an API |
| Technical words on the page ("Content-based", "Enter your User ID") | Everyday words; favourites instead of user ids |
| No tests or documentation | 227 tests plus real-browser tests, type checkers, linters, an accuracy test, CI and full documentation |

**Credits.**

- Movie details and images: [TMDB](https://www.themoviedb.org/). This product uses the TMDB API but is not endorsed or certified by TMDB.
- Ratings: F. Maxwell Harper and Joseph A. Konstan. 2015. *The MovieLens Datasets: History and Context.* ACM Transactions on Interactive Intelligent Systems 5(4). <https://doi.org/10.1145/2827872>
- Stemming: NLTK's Porter stemmer. Vectors and similarity: scikit-learn, SciPy, NumPy.
