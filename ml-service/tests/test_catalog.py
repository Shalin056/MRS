from app.services.catalog import normalize_title


def test_normalize_title_strips_accents_and_punctuation():
    assert normalize_title("  Amélie!! ") == "amelie"
    assert normalize_title("WALL·E") == normalize_title("wall-e") == "wall e"
    assert normalize_title("Spider-Man 2") == "spider man 2"


def test_search_ranks_exact_match_first(engine):
    rows, _ = engine.catalog.search("Avatar")
    assert engine.catalog.frame.iloc[rows[0]]["title"] == "Avatar"


def test_every_collaborative_movie_is_in_the_catalog(engine):
    assert all(engine.catalog.has(int(t)) for t in engine.collab.item_tmdb_ids)
