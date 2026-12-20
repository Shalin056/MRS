# Start here: how this project is laid out

If the folders look overwhelming, read this page first. You don't need to read
most of the files to understand the project.

## The big picture in one sentence

A **website** asks an **API** for movie suggestions, and the API asks a
**recommendation service** that does the maths.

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

Why three separate programs instead of one? Each has one job, so each stays
small. The website only shows things, the gateway only protects and speeds
things up, and the recommendation service only does the maths. This split is
a common design in real companies, and showing it is part of the project.

## Follow one click through the code

You type **Spirited Away** and press Enter. Here is every file that takes
part, in order. Read these and you understand the whole project.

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

That's about 1,000 lines out of the whole project.

## What each folder is, and whether you need it

**Read these (the project itself)**

| Folder | What's inside |
|---|---|
| `client/src/views/` | The three screens: Discover, My memoir, Top rated |
| `client/src/components/` | Pieces used on those screens: movie card, search box, details pop-up |
| `client/src/memoir/` | The memoir (your loved movies) and how it is saved |
| `client/src/lib/address.js` | Page addresses (`/movie/155`, `/memoir`), so Back, refresh and links work |
| `api-gateway/src/routes/` | The list of web addresses the API answers |
| `ml-service/app/services/` | **The recommendation maths** (engine, story & cast, fans also liked, movie data) |
| `ml-service/pipeline/` | Builds the data files, once: downloads movies, prepares the models (including the "movie links" for Personal picks), measures accuracy |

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
| `notebooks/` | The original 2023 college research notebooks | History only |
| `Dockerfile`, `docker-compose.yml`, `nginx.conf` | Running everything in containers | Only for deployment |
| `.github/workflows/ci.yml` | GitHub runs all tests on every push | No |
| `package.json`, `requirements*.txt`, `*.config.js`, `jsconfig.json`, `ruff.toml`, `mypy.ini`, `pytest.ini` | Lists of libraries and tool settings | No |

## Run it

```powershell
npm run dev
```

Then open <http://localhost:5173>. Check everything still works with `npm test`.

## Where to read more

- [docs/HANDBOOK.md](docs/HANDBOOK.md): everything, explained from start to finish in plain words.
- [docs/architecture.md](docs/architecture.md): the technical design.
- [docs/api.md](docs/api.md): every web address the API answers.
- [docs/EDGE_CASES.md](docs/EDGE_CASES.md): unusual situations and what happens in each.
