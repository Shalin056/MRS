"""Download a fresh movie catalog from the TMDB API (step 0 of the pipeline).

Why: the original project used the Kaggle "TMDB 5000" file, which stops in
2017. This script builds the same kind of data, but current, straight from
TMDB, and saves it as one JSON object per line in data/raw/tmdb/movies.jsonl.

Which movies:
  A. The 10,000 movies with the most votes on TMDB (the API allows at most
     500 pages x 20 results per listing). These are the films most people
     have heard of, old and new.
  B. For every year from 2015 to the current year, the 300 most-voted films
     of that year (at least MIN_VOTES_RECENT votes). Recent films have had less
     time to collect votes, so list A alone would under-represent them.
  Adult titles are excluded. Duplicates between A and B are removed.

For each movie we then request its details, credits and keywords in one call
(`append_to_response`) and keep only the fields the project uses.

Being polite to the API: at most WORKERS requests at once, retry with backoff
on 429 (rate limited) and 5xx errors, and a timeout on every request.

Resumable: movies already in movies.jsonl are skipped, so if the script is
interrupted, running it again carries on where it stopped. Use --fresh to
start over.

Needs TMDB_API_KEY (read from the repo's .env file or the environment).

Run:  python -m pipeline.fetch_tmdb            (about 10 minutes)
      python -m pipeline.fetch_tmdb --fresh
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import logging
import os
import random
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed

from . import paths

log = logging.getLogger("pipeline.fetch_tmdb")

API = "https://api.themoviedb.org/3"
WORKERS = 12
TIMEOUT_SECONDS = 20
MAX_TRIES = 6
TOP_PAGES = 500          # list A: 500 pages x 20 = 10,000 movies
MIN_VOTES_TOP = 100
FIRST_RECENT_YEAR = 2015  # list B
PAGES_PER_YEAR = 15       # 15 x 20 = 300 movies per year
MIN_VOTES_RECENT = 30
TOP_CAST = 10
WRITER_JOBS = {"Screenplay", "Writer", "Story", "Novel", "Author"}

OUT_FILE = paths.TMDB_DIR / "movies.jsonl"
META_FILE = paths.TMDB_DIR / "snapshot.json"


class FetchError(RuntimeError):
    """A request to TMDB failed for good (after retries)."""


def _api_key() -> str:
    """The TMDB key from the environment, or else from the repo's .env file."""
    key = os.environ.get("TMDB_API_KEY", "").strip()
    env_file = paths.REPO_DIR / ".env"
    if not key and env_file.exists():
        for line in env_file.read_text(encoding="utf-8").splitlines():
            name, _, value = line.partition("=")
            if name.strip() == "TMDB_API_KEY":
                key = value.strip().strip('"').strip("'")
    if not key:
        raise SystemExit("TMDB_API_KEY is not set. Put it in the repo's .env file (see .env.example).")
    return key


def get_json(path: str, params: dict, key: str) -> dict:
    """GET {API}{path} with retries. Never logs the API key."""
    query = urllib.parse.urlencode({**params, "api_key": key})
    url = f"{API}{path}?{query}"
    for attempt in range(1, MAX_TRIES + 1):
        try:
            with urllib.request.urlopen(url, timeout=TIMEOUT_SECONDS) as response:
                return json.load(response)
        except urllib.error.HTTPError as err:
            if err.code == 404:
                raise FetchError(f"{path}: not found") from None
            if err.code == 401:
                raise SystemExit("TMDB rejected the API key (401). Check TMDB_API_KEY.") from None
            retryable = err.code == 429 or err.code >= 500  # too many requests, or a TMDB server problem
            # Wait as long as TMDB asks (Retry-After), or else 2, 4, 8, 16... seconds.
            wait = float(err.headers.get("Retry-After") or 0) or 2 ** attempt
        except (urllib.error.URLError, TimeoutError, ConnectionError) as err:
            retryable, wait = True, 2 ** attempt
            log.debug("network error on %s: %s", path, err)
        if not retryable or attempt == MAX_TRIES:
            raise FetchError(f"{path}: gave up after {attempt} tries")
        time.sleep(min(wait, 30) + random.random())  # a little randomness so the workers don't retry together
    raise AssertionError("unreachable")


def discover_ids(key: str, this_year: int) -> list[int]:
    """Movie ids from lists A and B, in first-seen order, without duplicates."""
    # One request per listing page.
    page_requests = []
    for page in range(1, TOP_PAGES + 1):  # list A
        page_requests.append({"sort_by": "vote_count.desc", "vote_count.gte": MIN_VOTES_TOP, "page": page})
    for year in range(FIRST_RECENT_YEAR, this_year + 1):  # list B
        for page in range(1, PAGES_PER_YEAR + 1):
            page_requests.append({
                "sort_by": "vote_count.desc", "vote_count.gte": MIN_VOTES_RECENT,
                "primary_release_year": year, "page": page,
            })
    same_for_all = {"include_adult": "false", "include_video": "false", "language": "en-US"}

    # Download the pages, several at a time. ids_on_page[n] = movie ids on request n.
    ids_on_page: dict[int, list[int]] = {}
    with ThreadPoolExecutor(WORKERS) as pool:
        request_number = {}
        for number, request in enumerate(page_requests):
            job = pool.submit(get_json, "/discover/movie", {**same_for_all, **request}, key)
            request_number[job] = number
        for job in as_completed(request_number):
            try:
                movies = job.result().get("results", [])
                ids_on_page[request_number[job]] = [movie["id"] for movie in movies if not movie.get("adult")]
            except FetchError as err:
                log.warning("skipping a listing page: %s", err)

    # Put them in request order and drop duplicates (a dict keeps insertion order).
    unique_ids: dict[int, None] = {}
    for number in sorted(ids_on_page):
        for movie_id in ids_on_page[number]:
            unique_ids.setdefault(movie_id, None)
    return list(unique_ids)


def slim(movie: dict) -> dict:
    """Keep only the fields the project uses (about 1.7 KB per movie): the
    full response also carries every crew member, alternative data and more."""
    crew = movie.get("credits", {}).get("crew", [])

    def crew_names(jobs: set[str]) -> list[str]:
        names: list[str] = []
        for person in crew:
            if person.get("job") in jobs and person["name"] not in names:
                names.append(person["name"])
        return names

    cast = sorted(movie.get("credits", {}).get("cast", []), key=lambda person: person.get("order", 0))
    return {
        "id": movie["id"],
        "imdb_id": movie.get("imdb_id") or None,
        "title": movie.get("title") or movie.get("original_title") or "",
        "original_title": movie.get("original_title") or "",
        "original_language": movie.get("original_language") or "",
        "overview": movie.get("overview") or "",
        "tagline": movie.get("tagline") or "",
        "release_date": movie.get("release_date") or None,
        "runtime": movie.get("runtime") or None,
        "status": movie.get("status") or "",
        "adult": bool(movie.get("adult")),
        "genres": [genre["name"] for genre in movie.get("genres", [])],
        "keywords": [keyword["name"] for keyword in movie.get("keywords", {}).get("keywords", [])],
        "cast": [{"name": person["name"], "character": person.get("character") or ""} for person in cast[:TOP_CAST]],
        "directors": crew_names({"Director"}),
        "writers": crew_names(WRITER_JOBS),
        "production_companies": [company["name"] for company in movie.get("production_companies", [])][:5],
        "vote_average": movie.get("vote_average") or 0.0,
        "vote_count": movie.get("vote_count") or 0,
        "popularity": movie.get("popularity") or 0.0,
        "poster_path": movie.get("poster_path") or None,
        "backdrop_path": movie.get("backdrop_path") or None,
    }


def already_fetched() -> set[int]:
    """Ids of the movies already saved in movies.jsonl (to resume an interrupted run)."""
    if not OUT_FILE.exists():
        return set()
    done = set()
    with OUT_FILE.open(encoding="utf-8") as file:
        for line in file:
            try:
                done.add(json.loads(line)["id"])
            except (json.JSONDecodeError, KeyError):
                continue  # a half-written last line from an interrupted run
    return done


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--fresh", action="store_true", help="ignore movies.jsonl and download everything again")
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(levelname)s %(message)s")

    key = _api_key()
    paths.TMDB_DIR.mkdir(parents=True, exist_ok=True)
    if args.fresh and OUT_FILE.exists():
        OUT_FILE.unlink()

    today = dt.date.today()
    started = time.time()
    ids = discover_ids(key, today.year)
    done = already_fetched()
    todo = [movie_id for movie_id in ids if movie_id not in done]
    log.info("%d movies listed, %d already downloaded, %d to fetch", len(ids), len(done), len(todo))

    lock = threading.Lock()  # only one thread writes to the file at a time
    failed = 0
    with OUT_FILE.open("a", encoding="utf-8") as out, ThreadPoolExecutor(WORKERS) as pool:
        # Details, credits and keywords in one request per movie.
        params = {"language": "en-US", "append_to_response": "credits,keywords"}
        movie_of_job = {pool.submit(get_json, f"/movie/{movie_id}", params, key): movie_id for movie_id in todo}
        for count, job in enumerate(as_completed(movie_of_job), 1):
            try:
                record = slim(job.result())
            except FetchError as err:
                failed += 1
                log.warning("skipping movie %s: %s", movie_of_job[job], err)
                continue
            with lock:
                out.write(json.dumps(record, ensure_ascii=False) + "\n")
            if count % 500 == 0:
                out.flush()
                log.info("%d / %d", count, len(todo))

    META_FILE.write_text(
        json.dumps(
            {
                "source": "TMDB API (https://www.themoviedb.org/)",
                "fetched_on": today.isoformat(),
                "movies_listed": len(ids),
                "failed": failed,
                "selection": {
                    "top_by_votes": {"pages": TOP_PAGES, "min_votes": MIN_VOTES_TOP},
                    "per_year": {
                        "from": FIRST_RECENT_YEAR,
                        "to": today.year,
                        "pages": PAGES_PER_YEAR,
                        "min_votes": MIN_VOTES_RECENT,
                    },
                },
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    log.info(
        "done in %.0fs: %d movies in %s (%d failed)", time.time() - started, len(already_fetched()), OUT_FILE, failed
    )


if __name__ == "__main__":
    main()
