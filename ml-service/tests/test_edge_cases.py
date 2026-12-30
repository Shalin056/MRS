"""Edge cases of the recommendation service, one test per case in
the README.md appendix (the ids in comments, e.g. S3, refer to that list)."""

import numpy as np
import pytest
from conftest import DARK_KNIGHT
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app

TOY_STORY, FINDING_NEMO = 862, 12


def titles(body):
    return [movie["title"] for movie in body["results"]]


def search(client, q, **params):
    return client.get("/movies/search", params={"q": q, **params})


# ---- search ---------------------------------------------------------------------
@pytest.mark.parametrize("query", ["   ", "!!!", "🎬", "-"])
def test_S1_query_with_no_letters_finds_nothing_without_error(client, query):
    response = search(client, query)
    assert response.status_code == 200 and response.json()["results"] == []


def test_S2_query_length_limits(client):
    assert search(client, "").status_code == 400
    assert search(client, "a" * 100).status_code == 200
    assert search(client, "a" * 101).status_code == 400


def test_S3_accents_and_punctuation_do_not_matter(client):
    assert "Amélie" in titles(search(client, "amelie").json())
    for query in ("wall-e", "WALL·E", "wall e"):
        assert titles(search(client, query).json())[0] == "WALL·E", query


def test_S4_original_language_title_is_searchable(client):
    assert "Spirited Away" in titles(search(client, "千と千尋").json())


def test_S5_same_title_different_films_show_their_years(client):
    results = search(client, "The Lion King", limit=10).json()["results"]
    found = [movie for movie in results if movie["title"] == "The Lion King"]
    assert {movie["release_year"] for movie in found} >= {1994, 2019}


def test_S6_numbers_in_titles(client):
    assert titles(search(client, "2001").json())[0].startswith("2001")


@pytest.mark.parametrize("query", ["<script>alert(1)</script>", "'; DROP TABLE movies; --", "%00", "../../etc/passwd"])
def test_S7_hostile_text_is_treated_as_plain_text(client, query):
    response = search(client, query)
    assert response.status_code == 200
    assert "<script>" not in response.text or response.json()["query"] == query  # echoed back only as JSON data


def test_S8_result_limit_bounds(client):
    assert len(search(client, "the", limit=25).json()["results"]) == 25
    assert search(client, "the", limit=26).status_code == 400
    assert search(client, "the", limit=0).status_code == 400


def test_S9_exact_title_beats_more_popular_partial_matches(client):
    assert titles(search(client, "Up").json())[0] == "Up"


# ---- movie ids --------------------------------------------------------------------
@pytest.mark.parametrize(
    "bad, status", [("0", 404), ("-5", 404), ("99999999999999999999", 404), ("abc", 400), ("1.5", 400)]
)
def test_M1_bad_movie_ids(client, bad, status):
    response = client.get(f"/movies/{bad}")
    assert response.status_code == status
    assert response.json()["error"]["code"] in {"MOVIE_NOT_FOUND", "VALIDATION_ERROR"}


def recent_unrated(engine) -> list[int]:
    """TMDB ids of 2025+ films that have no fan ratings (newer than MovieLens)."""
    years = engine.catalog.frame["release_year"]
    return [int(t) for t, y in zip(engine.catalog.ids, years, strict=True)
            if y and y >= 2025 and not engine.collab.has_item(int(t))]


def test_M2_recent_movie_without_fan_ratings_still_has_details(client, engine):
    new = recent_unrated(engine)[0]
    body = client.get(f"/movies/{new}").json()
    assert body["release_year"] >= 2025
    assert body["rating_count"] is None and body["rating_mean"] is None
    assert body["overview"]


def test_M3_missing_images_are_null_not_broken_urls(engine):
    frame = engine.catalog.frame
    no_backdrop = frame.index[frame["backdrop_path"].isna()]
    if len(no_backdrop) == 0:
        pytest.skip("every movie in this snapshot has a backdrop")
    tmdb_id = int(frame.loc[no_backdrop[0], "tmdb_id"])
    assert engine.catalog.details(tmdb_id)["backdrop_url"] is None


def test_M4_image_urls_point_at_the_tmdb_cdn(client):
    body = client.get(f"/movies/{DARK_KNIGHT}").json()
    assert body["poster_url"].startswith("https://image.tmdb.org/t/p/w500/")
    assert body["backdrop_url"].startswith("https://image.tmdb.org/t/p/w1280/")


# ---- recommendations --------------------------------------------------------------
@pytest.mark.parametrize("params", [{"page": 0}, {"page": 101}, {"page_size": 0}, {"page_size": 51}, {"page": "x"}])
def test_R1_paging_bounds(client, params):
    assert client.get(f"/recommendations/content/{DARK_KNIGHT}", params=params).status_code == 400


def test_R2_page_past_the_end_is_empty_not_an_error(client):
    body = client.get(f"/recommendations/content/{DARK_KNIGHT}", params={"page": 100}).json()
    assert body["results"] == [] and body["pagination"]["has_next"] is False


def test_R3_last_page_says_there_is_no_next(client):
    total = client.get(f"/recommendations/hybrid/{DARK_KNIGHT}").json()["pagination"]["total"]
    last = -(-total // 10)
    body = client.get(f"/recommendations/hybrid/{DARK_KNIGHT}", params={"page": last}).json()
    assert body["results"] and body["pagination"]["has_next"] is False


def test_R4_no_duplicates_and_never_the_movie_itself_across_all_pages(client):
    for strategy in ("content", "collaborative", "hybrid"):
        seen = []
        for page in range(1, 11):
            body = client.get(f"/recommendations/{strategy}/{DARK_KNIGHT}", params={"page": page}).json()
            seen += [movie["tmdb_id"] for movie in body["results"]]
        assert len(seen) == len(set(seen)) and DARK_KNIGHT not in seen, strategy


def test_R5_strategy_names_are_exact(client):
    assert client.get(f"/recommendations/HYBRID/{DARK_KNIGHT}").status_code == 400


def test_R6_brand_new_movie_falls_back_to_story_and_cast(client, engine):
    new = recent_unrated(engine)[0]
    assert client.get(f"/recommendations/collaborative/{new}").json()["error"]["code"] == "NOT_ENOUGH_RATINGS"
    hybrid = client.get(f"/recommendations/hybrid/{new}").json()
    assert hybrid["fallback"] == "content" and hybrid["results"]


def test_R7_same_request_same_answer(client):
    first = client.get(f"/recommendations/hybrid/{DARK_KNIGHT}").json()
    second = client.get(f"/recommendations/hybrid/{DARK_KNIGHT}").json()
    assert first == second


def test_R8_movie_with_no_usable_words_gives_an_empty_list_not_an_error(engine):
    """No movie in the current data has this problem, so build one: a vector
    of all zeros must give zero similarity (not NaN) and an empty list."""
    import scipy.sparse as sp

    from app.services.content import ContentRecommender

    model = ContentRecommender(sp.csr_matrix(np.array([[0, 0, 0], [1, 2, 0], [0, 1, 1]], dtype=np.float32)))
    sims = model.similarities(0)
    assert np.all(sims == 0) and not np.isnan(sims).any()
    assert engine._top(sims, exclude=0) == []


def test_R9_scores_are_scaled_so_the_best_is_one_and_zeros_stay_zero():
    from app.services.engine import scale_to_one

    assert scale_to_one(np.array([0.0, 0.5, 2.0])).tolist() == [0.0, 0.25, 1.0]
    assert scale_to_one(np.zeros(3)).tolist() == [0.0, 0.0, 0.0]  # nothing in common: no division by zero


# ---- favourites ("Picks for you") ------------------------------------------------
def fav(client, ids, **params):
    return client.get("/recommendations/for-movies", params={"ids": ids, **params})


def test_F1_one_favourite_is_enough(client):
    body = fav(client, str(TOY_STORY)).json()
    assert body["results"] and TOY_STORY not in [movie["tmdb_id"] for movie in body["results"]]


def test_F2_ten_favourites_allowed_eleven_rejected(client, engine):
    ids = [str(int(tmdb_id)) for tmdb_id in engine.catalog.ids[:11]]
    assert fav(client, ",".join(ids[:10])).status_code == 200
    assert fav(client, ",".join(ids)).status_code == 400


def test_F3_duplicates_are_ignored(client):
    body = fav(client, f"{TOY_STORY},{TOY_STORY},{FINDING_NEMO}").json()
    assert [source["tmdb_id"] for source in body["sources"]] == [TOY_STORY, FINDING_NEMO]
    assert body["results"] == fav(client, f"{TOY_STORY},{FINDING_NEMO}").json()["results"]


def test_F4_order_does_not_matter(client):
    one_way = fav(client, f"{TOY_STORY},{FINDING_NEMO}").json()["results"]
    other_way = fav(client, f"{FINDING_NEMO},{TOY_STORY}").json()["results"]
    assert one_way == other_way


def test_F5_unknown_ids_are_skipped_and_reported(client):
    body = fav(client, f"{TOY_STORY},1").json()
    assert body["ignored_ids"] == [1]
    assert [source["tmdb_id"] for source in body["sources"]] == [TOY_STORY]
    assert body["results"]


def test_F6_all_unknown_is_not_found(client):
    response = fav(client, "2147483000,2147483001")
    assert response.status_code == 404 and response.json()["error"]["code"] == "MOVIE_NOT_FOUND"


@pytest.mark.parametrize("ids", ["", ",", "862,", ",862", "862, 12", "862;12", "-1"])
def test_F7_malformed_lists_are_rejected(client, ids):
    assert fav(client, ids).status_code == 400


def test_F8_favourites_without_ratings_use_story_and_cast(client, engine):
    new = recent_unrated(engine)[:2]
    body = fav(client, ",".join(map(str, new))).json()
    assert body["fallback"] == "content" and body["results"]


# ---- top rated -------------------------------------------------------------------
def test_P1_genre_is_case_insensitive_and_may_contain_spaces(client):
    science_fiction = client.get("/recommendations/popular", params={"genre": "SCIENCE fiction"}).json()
    results = science_fiction["results"]
    assert results and all("Science Fiction" in movie["genres"] for movie in results)


def test_P2_unknown_genre_is_a_clear_error(client):
    response = client.get("/recommendations/popular", params={"genre": "Cooking"})
    assert response.status_code == 400 and response.json()["error"]["code"] == "UNKNOWN_GENRE"


def test_P3_every_catalog_movie_can_rank_including_ones_newer_than_the_ratings(engine):
    assert len(engine._popular_rows) == len(engine.catalog)


def test_P4_page_past_the_end_is_empty(client):
    body = client.get("/recommendations/popular", params={"page": 100}).json()
    assert body["results"] == [] and body["pagination"]["has_next"] is False


# ---- MovieLens users (API only) --------------------------------------------------
@pytest.mark.parametrize("user", [0, -1, 999_999_999])
def test_U1_unknown_users_get_top_rated(client, user):
    assert client.get(f"/users/{user}/recommendations").json()["fallback"] == "popular"


def test_U2_user_who_rated_everything_the_same_gets_top_rated(client, engine, monkeypatch):
    user = client.get("/users/sample", params={"limit": 1}).json()[0]
    monkeypatch.setattr(engine.collab, "user_scores", lambda _u: np.zeros(engine.collab.n_items))
    engine._for_user.cache_clear()
    try:
        assert client.get(f"/users/{user}/recommendations").json()["fallback"] == "popular"
    finally:
        engine._for_user.cache_clear()


def test_U3_sample_limit_bounds(client):
    assert client.get("/users/sample", params={"limit": 0}).status_code == 400
    assert client.get("/users/sample", params={"limit": 51}).status_code == 400


# ---- errors and operations --------------------------------------------------------
def test_E1_unexpected_crash_returns_standard_json(engine, monkeypatch):
    def boom(*_a, **_k):
        raise RuntimeError("bug")

    with TestClient(create_app(engine=engine), raise_server_exceptions=False) as c:
        monkeypatch.setattr(engine.catalog, "search", boom)
        response = c.get("/movies/search", params={"q": "x"})
    assert response.status_code == 500
    assert response.json() == {"error": {"code": "INTERNAL_ERROR", "message": "Something went wrong."}}
    assert "bug" not in response.text  # internals never leak


def test_E2_wrong_method_uses_standard_shape(client):
    response = client.post("/genres")
    assert response.status_code == 405 and "error" in response.json()


def test_E3_request_id_is_echoed(client):
    assert client.get("/health", headers={"x-request-id": "abc"}).headers["x-request-id"] == "abc"


@pytest.mark.parametrize("bad", ["x" * 10_000, 'a b "c" <d>', "ünïcode"])
def test_E3b_unsafe_request_ids_are_replaced(client, bad):
    rid = client.get("/health", headers={"x-request-id": bad.encode("utf-8")}).headers["x-request-id"]
    assert rid != bad and len(rid) == 12


@pytest.mark.parametrize(
    "value, problem", [("abc", "not a valid float"), ("2", "between 0.0 and 1.0"), ("-0.1", "between")]
)
def test_E4_bad_settings_fail_fast_with_a_clear_message(monkeypatch, value, problem):
    monkeypatch.setenv("HYBRID_CONTENT_WEIGHT", value)
    with pytest.raises(ValueError, match=problem):
        Settings.from_env()


def test_E5_blank_setting_means_default(monkeypatch):
    monkeypatch.setenv("HYBRID_CONTENT_WEIGHT", "  ")
    assert Settings.from_env().hybrid_content_weight == 0.5


def test_E6_missing_model_files_explain_how_to_rebuild(tmp_path, monkeypatch):
    monkeypatch.setenv("ARTIFACTS_DIR", str(tmp_path))
    from app.services.engine import RecommendationEngine

    with pytest.raises(RuntimeError, match="pipeline.build_all"):
        RecommendationEngine.from_artifacts(Settings.from_env())


def test_R12_no_movie_shows_up_in_almost_every_list(engine):
    """'Hubs': with raw word counts, films full of everyday words ("life",
    "love") appeared in 7.5% of all top-10 lists. TF-IDF must keep any one
    film under 3% of 600 random lists (it is under 1% today)."""
    import collections

    import numpy as np

    rng = np.random.default_rng(0)
    rows = rng.choice(len(engine.catalog), size=600, replace=False)
    counts = collections.Counter()
    for row in rows:
        scores = engine.content.similarities(int(row)).astype(np.float64)
        scores[row] = -np.inf
        counts.update(np.argpartition(-scores, 10)[:10].tolist())
    worst_row, worst = counts.most_common(1)[0]
    assert worst / len(rows) < 0.03, (engine.catalog.frame.iloc[worst_row]["title"], worst)
