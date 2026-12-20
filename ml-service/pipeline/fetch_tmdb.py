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
TIMEOUT_S = 20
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
    pass


def _api_key() -> str:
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
            with urllib.request.urlopen(url, timeout=TIMEOUT_S) as resp:
                return json.load(resp)
        except urllib.error.HTTPError as err:
            if err.code == 404:
                raise FetchError(f"{path}: not found") from None
            if err.code == 401:
                raise SystemExit("TMDB rejected the API key (401). Check TMDB_API_KEY.") from None
            retryable = err.code == 429 or err.code >= 500
            wait = float(err.headers.get("Retry-After") or 0) or 2 ** attempt
        except (urllib.error.URLError, TimeoutError, ConnectionError) as err:
            retryable, wait = True, 2 ** attempt
            log.debug("network error on %s: %s", path, err)
        if not retryable or attempt == MAX_TRIES:
            raise FetchError(f"{path}: gave up after {attempt} tries")
        time.sleep(min(wait, 30) + random.random())
    raise AssertionError("unreachable")


def discover_ids(key: str, this_year: int) -> list[int]:
    """Movie ids from lists A and B, in first-seen order, without duplicates."""
    jobs = [
        {"sort_by": "vote_count.desc", "vote_count.gte": MIN_VOTES_TOP, "page": p}
        for p in range(1, TOP_PAGES + 1)
    ] + [
        {"sort_by": "vote_count.desc", "vote_count.gte": MIN_VOTES_RECENT, "primary_release_year": y, "page": p}
        for y in range(FIRST_RECENT_YEAR, this_year + 1)
        for p in range(1, PAGES_PER_YEAR + 1)
    ]
    common = {"include_adult": "false", "include_video": "false", "language": "en-US"}
    pages: dict[int, list[int]] = {}
    with ThreadPoolExecutor(WORKERS) as pool:
        futures = {pool.submit(get_json, "/discover/movie", {**common, **job}, key): i for i, job in enumerate(jobs)}
        for fut in as_completed(futures):
            try:
                pages[futures[fut]] = [m["id"] for m in fut.result().get("results", []) if not m.get("adult")]
            except FetchError as err:
                log.warning("skipping a listing page: %s", err)
    seen: dict[int, None] = {}
    for i in sorted(pages):
        for movie_id in pages[i]:
            seen.setdefault(movie_id, None)
    return list(seen)


def slim(d: dict) -> dict:
    """Keep only the fields the project uses (about 1.7 KB per movie): the
    full response also carries every crew member, alternative data and more."""
    crew = d.get("credits", {}).get("crew", [])

    def crew_names(jobs: set[str]) -> list[str]:
        names: list[str] = []
        for person in crew:
            if person.get("job") in jobs and person["name"] not in names:
                names.append(person["name"])
        return names

    cast = sorted(d.get("credits", {}).get("cast", []), key=lambda p: p.get("order", 0))
    return {
        "id": d["id"],
        "imdb_id": d.get("imdb_id") or None,
        "title": d.get("title") or d.get("original_title") or "",
        "original_title": d.get("original_title") or "",
        "original_language": d.get("original_language") or "",
        "overview": d.get("overview") or "",
        "tagline": d.get("tagline") or "",
        "release_date": d.get("release_date") or None,
        "runtime": d.get("runtime") or None,
        "status": d.get("status") or "",
        "adult": bool(d.get("adult")),
        "genres": [g["name"] for g in d.get("genres", [])],
        "keywords": [k["name"] for k in d.get("keywords", {}).get("keywords", [])],
        "cast": [{"name": p["name"], "character": p.get("character") or ""} for p in cast[:TOP_CAST]],
        "directors": crew_names({"Director"}),
        "writers": crew_names(WRITER_JOBS),
        "production_companies": [c["name"] for c in d.get("production_companies", [])][:5],
        "vote_average": d.get("vote_average") or 0.0,
        "vote_count": d.get("vote_count") or 0,
        "popularity": d.get("popularity") or 0.0,
        "poster_path": d.get("poster_path") or None,
        "backdrop_path": d.get("backdrop_path") or None,
    }


def already_fetched() -> set[int]:
    if not OUT_FILE.exists():
        return set()
    done = set()
    with OUT_FILE.open(encoding="utf-8") as fh:
        for line in fh:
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
    todo = [i for i in ids if i not in done]
    log.info("%d movies listed, %d already downloaded, %d to fetch", len(ids), len(done), len(todo))

    lock = threading.Lock()
    failed = 0
    with OUT_FILE.open("a", encoding="utf-8") as out, ThreadPoolExecutor(WORKERS) as pool:
        params = {"language": "en-US", "append_to_response": "credits,keywords"}
        futures = {pool.submit(get_json, f"/movie/{i}", params, key): i for i in todo}
        for n, fut in enumerate(as_completed(futures), 1):
            try:
                record = slim(fut.result())
            except FetchError as err:
                failed += 1
                log.warning("skipping movie %s: %s", futures[fut], err)
                continue
            with lock:
                out.write(json.dumps(record, ensure_ascii=False) + "\n")
            if n % 500 == 0:
                out.flush()
                log.info("%d / %d", n, len(todo))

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
