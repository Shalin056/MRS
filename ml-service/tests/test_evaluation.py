"""The offline accuracy test (pipeline/evaluate.py): its method, and a quality guard.

The guard runs a small version (150 people) on the real models, so a change
that quietly makes recommendations worse fails CI. Thresholds sit well below
the full run's results (README.md, "How good are the suggestions?") to allow for
sampling noise.
"""

import numpy as np
import pytest
import scipy.sparse as sp

from pipeline import evaluate


# ---- the method: hiding ratings must not leak ------------------------------------
def write_matrix(path, dense_half_stars):
    matrix = sp.csr_matrix(np.array(dense_half_stars, dtype=np.uint8))
    np.savez(
        path, data=matrix.data, indices=matrix.indices, indptr=matrix.indptr, shape=np.array(matrix.shape),
        item_tmdb_ids=np.arange(100, 100 + matrix.shape[0]), user_ids=np.arange(1, 1 + matrix.shape[1]),
    )


def test_hidden_ratings_are_removed_from_the_model(tmp_path):
    # 6 movies x 3 people, ratings in half-stars (10 = 5 stars)
    path = tmp_path / "m.npz"
    ratings = [[10, 8, 6], [9, 0, 8], [8, 10, 0], [10, 6, 4], [0, 8, 10], [7, 9, 8]]
    write_matrix(path, ratings)
    model, hidden = evaluate.split_ratings(path, n_users=3, holdout=0.5, seed=0)
    for j, (rows, stars) in hidden.items():
        assert len(rows) > 0
        kept = model.ratings_by_person[:, j].toarray().ravel()
        assert (kept[rows] == 0).all()               # hidden from the model...
        assert set(stars.tolist()) <= {2.0, 3.0, 3.5, 4.0, 4.5, 5.0}  # ...and remembered as stars
    total_before = int(np.count_nonzero(ratings))
    assert model.ratings_by_person.nnz == total_before - sum(len(r) for r, _ in hidden.values())


def test_precomputed_similarities_match_the_service(tmp_path):
    path = tmp_path / "m.npz"
    write_matrix(path, [[10, 8, 6], [9, 0, 8], [8, 10, 0], [10, 6, 4]])
    fast = evaluate.PrecomputedCollaborative.load(path)
    slow = evaluate.CollaborativeRecommender.load(path)
    for tmdb_id in (100, 101, 102, 103):
        np.testing.assert_allclose(fast.item_similarities(tmdb_id), slow.item_similarities(tmdb_id), atol=1e-6)


def test_suggestions_skip_movies_already_rated():
    scores = np.array([0.9, 0.8, 0.7, 0.6, 0.5])
    assert evaluate.top_unseen(scores, seen=np.array([0, 2]), n=2) == [1, 3]
    assert evaluate.first_unseen([4, 0, 3, 2], seen=np.array([0, 2]), n=2) == [4, 3]


# ---- the quality guard -------------------------------------------------------------
@pytest.fixture(scope="module")
def small_run():
    return evaluate.evaluate(n_users=150, seed=7)


def test_Q1_fans_also_liked_beats_the_popularity_baselines(small_run):
    methods = small_run["methods"]
    fans = methods["Fans also liked"]["precision_at_10"]
    assert fans > methods["Most rated (baseline)"]["precision_at_10"] + 0.03
    assert fans > methods["Top rated (no personalisation)"]["precision_at_10"]


def test_Q2_every_method_is_far_better_than_random(small_run):
    methods = small_run["methods"]
    chance = methods["Random (expected)"]["precision_at_10"]
    assert methods["Best picks (website default)"]["precision_at_10"] > 10 * chance
    assert methods["Personal picks (API only)"]["precision_at_10"] > 10 * chance
    assert methods["Similar story & cast"]["precision_at_10"] > 1.5 * chance


def test_Q3_story_and_cast_widens_the_choice(small_run):
    # The reason to blend at all: more variety than ratings alone.
    sweep = small_run["blend_weight_sweep"]
    coverage = [sweep[weight]["coverage"] for weight in ("0.0", "0.5", "1.0")]
    assert coverage == sorted(coverage) and coverage[0] < coverage[-1]


def test_Q4_most_people_get_something_they_love(small_run):
    methods = small_run["methods"]
    assert methods["Fans also liked"]["hit_rate"] > 0.9
    assert methods["Best picks (website default)"]["hit_rate"] > 0.7


def test_Q5_the_new_models_keep_their_gains(small_run):
    # Guards the 2026 improvements: Best picks used to score below "Most rated",
    # and Personal picks below "Fans also liked".
    methods = small_run["methods"]
    best_picks = methods["Best picks (website default)"]["precision_at_10"]
    assert best_picks > methods["Most rated (baseline)"]["precision_at_10"]
    assert methods["Personal picks (API only)"]["precision_at_10"] > methods["Fans also liked"]["precision_at_10"]
