"""Edge cases of the data pipeline, on small made-up data (no downloads needed)."""

import datetime as dt
import json

import pandas as pd
import pytest
import scipy.sparse as sp

from pipeline import build_collaborative, build_content, fetch_tmdb

TODAY = dt.date(2026, 12, 19)


def movie(id, **overrides):
    base = {
        "id": id, "title": f"Movie {id}", "original_title": f"Movie {id}", "overview": "A story.",
        "tagline": "", "release_date": "2020-05-01", "runtime": 100, "status": "Released", "adult": False,
        "genres": ["Drama"], "keywords": ["love"], "cast": [{"name": "A B", "character": "C"}],
        "directors": ["D E"], "writers": [], "production_companies": [], "original_language": "en",
        "vote_average": 7.0, "vote_count": 100, "popularity": 1.0, "poster_path": "/p.jpg", "backdrop_path": None,
    }
    return {**base, **overrides}


# ---- step 0: fetch_tmdb ---------------------------------------------------------
def test_slim_survives_missing_credits_keywords_and_images():
    raw = {"id": 7, "title": "", "original_title": "Original", "genres": [], "status": "Released"}
    out = fetch_tmdb.slim(raw)
    assert out["title"] == "Original"  # falls back to the original title
    assert out["cast"] == [] and out["keywords"] == [] and out["directors"] == []
    assert out["poster_path"] is None and out["runtime"] is None and out["vote_count"] == 0


def test_slim_keeps_cast_in_billing_order_and_unique_writers():
    raw = {
        "id": 1, "title": "T",
        "credits": {
            "cast": [{"name": f"P{i}", "character": "", "order": 20 - i} for i in range(20)],
            "crew": [
                {"name": "W", "job": "Screenplay"}, {"name": "W", "job": "Writer"}, {"name": "X", "job": "Director"},
            ],
        },
    }
    out = fetch_tmdb.slim(raw)
    assert [c["name"] for c in out["cast"]][:2] == ["P19", "P18"]
    assert len(out["cast"]) == fetch_tmdb.TOP_CAST
    assert out["writers"] == ["W"] and out["directors"] == ["X"]


def test_resume_skips_a_half_written_last_line(tmp_path, monkeypatch):
    out = tmp_path / "movies.jsonl"
    out.write_text(json.dumps({"id": 1}) + "\n" + '{"id": 2, "tit', encoding="utf-8")
    monkeypatch.setattr(fetch_tmdb, "OUT_FILE", out)
    assert fetch_tmdb.already_fetched() == {1}


# ---- step 1: build_content -------------------------------------------------------
def test_read_snapshot_skips_broken_and_blank_lines(tmp_path):
    path = tmp_path / "movies.jsonl"
    path.write_text(json.dumps(movie(1)) + "\n\n{broken\n" + json.dumps(movie(2)) + "\n", encoding="utf-8")
    assert build_content.read_snapshot(path)["id"].tolist() == [1, 2]


def test_read_snapshot_explains_what_to_do_when_missing(tmp_path):
    with pytest.raises(SystemExit, match="fetch_tmdb"):
        build_content.read_snapshot(tmp_path / "nope.jsonl")


def test_clean_drops_movies_that_cannot_be_recommended():
    df = pd.DataFrame([
        movie(1),                                    # kept
        movie(2, adult=True),                        # adult
        movie(3, status="Post Production"),          # not released
        movie(4, release_date="2027-03-01"),         # dated in the future
        movie(5, release_date=None),                 # no date
        movie(6, release_date="not a date"),         # broken date
        movie(7, overview="   "),                    # no overview
        movie(8, title=""),                          # no title
        movie(9, title="Old copy"), movie(9, title="New copy"),  # duplicate id
        movie(10, runtime=7),                        # short film
        movie(11, runtime=None),                     # runtime unknown: kept
        movie(12, runtime=40),                       # exactly feature length: kept
    ])
    kept = build_content.clean(df, today=TODAY)
    assert kept["id"].tolist() == [1, 9, 11, 12]
    assert kept.loc[kept["id"] == 9, "title"].item() == "New copy"


def test_catalog_handles_missing_optional_fields():
    df = pd.DataFrame([
        movie(1, runtime=0, poster_path=None, vote_average=None, vote_count=None, genres=None, cast=None),
    ])
    cat = build_content.build_catalog(df)
    row = cat.iloc[0]
    assert pd.isna(row["runtime"])            # 0 minutes means "unknown"
    assert row["poster_path"] is None
    assert row["genres"] == [] and row["cast"] == []
    assert row["vote_count"] == 0


def test_catalog_order_is_stable_most_voted_first():
    df = pd.DataFrame([movie(3, vote_count=10), movie(1, vote_count=50), movie(2, vote_count=10)])
    assert build_content.build_catalog(df)["tmdb_id"].tolist() == [1, 2, 3]


def test_tags_join_multi_word_names_and_stem():
    df = pd.DataFrame([movie(1, overview="Running dogs", genres=["Science Fiction"], directors=["Sam Mendes"])])
    tags = build_content.build_tags(build_content.build_catalog(df)).iloc[0]
    assert "run" in tags.split() and "sciencefict" in tags and "sammend" in tags


# ---- step 2: build_collaborative ------------------------------------------------
def test_popularity_shrinks_movies_with_few_votes():
    catalog = pd.DataFrame({
        "tmdb_id": [1, 2, 3, 4],
        "vote_average": [9.5, 8.5, None, 6.0],
        "vote_count": [5, 30_000, 0, 100_000],  # 5 votes at 9.5 must not beat 30,000 at 8.5
    })                                          # (movie 4 makes the catalog average a realistic ~6.6)
    ratings = pd.DataFrame({"userId": [1, 2], "tmdbId": [2, 2], "rating": [4.0, 5.0]})
    table = build_collaborative.build_popularity(catalog, ratings)
    assert table["tmdb_id"].tolist()[0] == 2
    fans = table.set_index("tmdb_id")
    assert fans.loc[2, "rating_count"] == 2 and fans.loc[2, "rating_mean"] == 4.5
    assert pd.isna(fans.loc[1, "rating_count"])  # newer than MovieLens: no fan ratings, still ranked


def test_rating_matrix_keeps_only_active_users_and_known_movies(monkeypatch):
    monkeypatch.setattr(build_collaborative, "MIN_USER_RATINGS", 2)
    monkeypatch.setattr(build_collaborative, "MIN_MOVIE_RATINGS", 2)
    ratings = pd.DataFrame({
        "userId": [1, 1, 1, 2, 2, 2, 3],   # user 3 has 1 rating -> dropped
        "tmdbId": [10, 20, 30, 10, 20, 40, 10],
        "rating": [4.0, 3.5, 5.0, 2.0, 4.5, 1.0, 5.0],
    })
    arrays = build_collaborative.build_matrix(ratings)
    assert arrays["user_ids"].tolist() == [1, 2]
    assert arrays["item_tmdb_ids"].tolist() == [10, 20]   # 30 and 40 have one rating each
    assert sorted(arrays["data"].tolist()) == [4, 7, 8, 9]  # half-stars: 2.0->4, 3.5->7, 4.0->8, 4.5->9


def test_rating_matrix_never_adds_duplicate_ratings_together(monkeypatch):
    monkeypatch.setattr(build_collaborative, "MIN_USER_RATINGS", 1)
    monkeypatch.setattr(build_collaborative, "MIN_MOVIE_RATINGS", 1)
    ratings = pd.DataFrame({
        "userId": [1, 1, 1, 2, 2],
        "tmdbId": [10, 10, 20, 10, 20],   # user 1 rated movie 10 twice
        "rating": [4.0, 3.0, 5.0, 2.0, 1.0],
    })
    arrays = build_collaborative.build_matrix(ratings)
    m = sp.csr_matrix((arrays["data"], arrays["indices"], arrays["indptr"]), shape=tuple(arrays["shape"]))
    assert m[0, 0] == 6        # the last rating (3 stars = 6 half-stars), not 4 + 3 = 7 stars
    assert m.nnz == 4


# ---- step 0: talking to the TMDB API ---------------------------------------------
class FakeResponse:
    def __init__(self, body):
        self.body = body

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def read(self, *_):
        return json.dumps(self.body).encode()


def http_error(code, retry_after=None):
    import urllib.error
    from email.message import Message

    headers = Message()
    if retry_after:
        headers["Retry-After"] = retry_after
    return urllib.error.HTTPError("https://api.themoviedb.org/3/x", code, "err", headers, None)


def scripted_urlopen(monkeypatch, script):
    """Replace urlopen with one that raises/returns the scripted items in order."""
    calls = []

    def fake(url, timeout):
        calls.append(url)
        item = script.pop(0)
        if isinstance(item, Exception):
            raise item
        return FakeResponse(item)

    monkeypatch.setattr(fetch_tmdb.urllib.request, "urlopen", fake)
    monkeypatch.setattr(fetch_tmdb.time, "sleep", lambda s: None)
    return calls


def test_api_retries_when_rate_limited_then_succeeds(monkeypatch):
    calls = scripted_urlopen(monkeypatch, [http_error(429, "1"), http_error(503), {"id": 5}])
    assert fetch_tmdb.get_json("/movie/5", {}, "KEY") == {"id": 5}
    assert len(calls) == 3


def test_api_gives_up_after_max_tries(monkeypatch):
    scripted_urlopen(monkeypatch, [http_error(500)] * fetch_tmdb.MAX_TRIES)
    with pytest.raises(fetch_tmdb.FetchError, match="gave up"):
        fetch_tmdb.get_json("/movie/5", {}, "KEY")


def test_api_missing_movie_is_skipped_not_retried(monkeypatch):
    calls = scripted_urlopen(monkeypatch, [http_error(404)])
    with pytest.raises(fetch_tmdb.FetchError, match="not found"):
        fetch_tmdb.get_json("/movie/5", {}, "KEY")
    assert len(calls) == 1


def test_api_wrong_key_stops_with_a_clear_message(monkeypatch):
    scripted_urlopen(monkeypatch, [http_error(401)])
    with pytest.raises(SystemExit, match="TMDB_API_KEY"):
        fetch_tmdb.get_json("/movie/5", {}, "KEY")


def test_api_key_never_appears_in_errors(monkeypatch):
    scripted_urlopen(monkeypatch, [http_error(500)] * fetch_tmdb.MAX_TRIES)
    with pytest.raises(fetch_tmdb.FetchError) as err:
        fetch_tmdb.get_json("/movie/5", {}, "SECRET123")
    assert "SECRET123" not in str(err.value)


def test_missing_key_explains_where_to_put_it(monkeypatch, tmp_path):
    monkeypatch.delenv("TMDB_API_KEY", raising=False)
    monkeypatch.setattr(fetch_tmdb.paths, "REPO_DIR", tmp_path)  # no .env there
    with pytest.raises(SystemExit, match=r"\.env"):
        fetch_tmdb._api_key()
