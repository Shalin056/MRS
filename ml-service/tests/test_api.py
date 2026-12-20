from conftest import AVATAR, DARK_KNIGHT


def titles(body):
    return [movie["title"] for movie in body["results"]]


def test_health(client):
    body = client.get("/health").json()
    assert body["status"] == "ok"
    assert body["models"]["content"]["movies"] > 9000


def test_search_is_case_insensitive_and_partial(client):
    body = client.get("/movies/search", params={"q": "dark KNIGHT"}).json()
    assert titles(body)[0] == "The Dark Knight"


def test_search_suggests_on_typo(client):
    body = client.get("/movies/search", params={"q": "avatr"}).json()
    assert body["results"] == []
    assert "Avatar" in body["suggestions"]


def test_movie_details(client):
    body = client.get(f"/movies/{DARK_KNIGHT}").json()
    assert body["title"] == "The Dark Knight"
    assert body["release_year"] == 2008
    assert "Christopher Nolan" in body["directors"]
    assert body["cast"][0]["name"] == "Christian Bale"


def test_unknown_movie_is_404_with_error_shape(client):
    response = client.get("/movies/1")
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "MOVIE_NOT_FOUND"


def test_content_recommendations_exclude_the_movie_itself(client):
    body = client.get(f"/recommendations/content/{DARK_KNIGHT}").json()
    assert "The Dark Knight" not in titles(body)
    assert "Batman Begins" in titles(body)[:5]
    assert body["source"]["title"] == "The Dark Knight"


def test_pagination_pages_do_not_overlap(client):
    p1 = client.get(f"/recommendations/content/{AVATAR}", params={"page": 1, "page_size": 5}).json()
    p2 = client.get(f"/recommendations/content/{AVATAR}", params={"page": 2, "page_size": 5}).json()
    assert len(p1["results"]) == 5 and p1["pagination"]["has_next"]
    assert not set(titles(p1)) & set(titles(p2))


def test_scores_are_sorted(client):
    for strategy in ("content", "collaborative", "hybrid"):
        results = client.get(f"/recommendations/{strategy}/{DARK_KNIGHT}").json()["results"]
        scores = [movie["score"] for movie in results]
        assert scores == sorted(scores, reverse=True), strategy


def test_collaborative_needs_ratings(client, engine):
    # Find a catalog movie that the ratings model does not cover.
    unrated = next(int(tmdb_id) for tmdb_id in engine.catalog.ids if not engine.collab.has_item(int(tmdb_id)))
    response = client.get(f"/recommendations/collaborative/{unrated}")
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "NOT_ENOUGH_RATINGS"

    hybrid = client.get(f"/recommendations/hybrid/{unrated}").json()
    assert hybrid["fallback"] == "content"


def test_unknown_route_uses_standard_error_shape(client):
    response = client.get("/no/such/route")
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "NOT_FOUND"


def test_invalid_strategy_is_validation_error(client):
    response = client.get(f"/recommendations/magic/{DARK_KNIGHT}")
    assert response.status_code == 400
    assert response.json()["error"]["code"] == "VALIDATION_ERROR"


def test_popular_with_genre(client):
    body = client.get("/recommendations/popular", params={"genre": "animation", "page_size": 5}).json()
    assert len(body["results"]) == 5
    assert all("Animation" in movie["genres"] for movie in body["results"])
    assert client.get("/recommendations/popular", params={"genre": "nope"}).status_code == 400


def test_personalised_recommendations_skip_rated_movies(client, engine):
    user = client.get("/users/sample", params={"limit": 1}).json()[0]
    rows, _ = engine.collab.user_ratings(user)
    rated = {int(engine.collab.item_tmdb_ids[r]) for r in rows}
    body = client.get(f"/users/{user}/recommendations").json()
    assert body["fallback"] is None
    assert body["results"] and not {movie["tmdb_id"] for movie in body["results"]} & rated


def test_recommendations_from_favourite_movies(client):
    toy_story, finding_nemo = 862, 12
    body = client.get("/recommendations/for-movies", params={"ids": f"{toy_story},{finding_nemo}"}).json()
    ids = [movie["tmdb_id"] for movie in body["results"]]
    assert body["strategy"] == "favourites"
    assert [source["title"] for source in body["sources"]] == ["Toy Story", "Finding Nemo"]
    assert toy_story not in ids and finding_nemo not in ids
    assert "Toy Story 2" in titles(body)[:10]


def test_favourites_validation(client):
    assert client.get("/recommendations/for-movies", params={"ids": "1,abc"}).status_code == 400
    assert client.get("/recommendations/for-movies", params={"ids": ",".join(["862"] * 11)}).status_code == 400
    response = client.get("/recommendations/for-movies", params={"ids": "2147483000,2147483001"})  # none known
    assert response.status_code == 404 and response.json()["error"]["code"] == "MOVIE_NOT_FOUND"


def test_unknown_user_gets_popular_fallback(client):
    body = client.get("/users/999999999/recommendations").json()
    assert body["fallback"] == "popular"
    assert client.get("/users/999999999").status_code == 404


def test_blend_gives_both_methods_a_say(client):
    """Regression: raw collaborative scores are ~4x larger than content ones,
    so an unscaled blend recommended action blockbusters for romance fans."""
    titanic, notebook, dark_knight = 597, 11036, 155
    body = client.get("/recommendations/for-movies", params={"ids": f"{titanic},{notebook}"}).json()
    romances = [movie for movie in body["results"] if "Romance" in movie["genres"]]
    assert len(romances) >= 4, titles(body)

    # ...while sequels (near-identical text) don't crowd out everything else.
    top = titles(client.get(f"/recommendations/hybrid/{dark_knight}").json())
    assert sum("Batman" in title for title in top) <= 4, top
