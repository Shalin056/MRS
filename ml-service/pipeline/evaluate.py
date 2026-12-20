"""Offline accuracy test: do the recommendations find movies people really love?

Run:  python -m pipeline.evaluate            (1,000 people, ~1-2 minutes)
      python -m pipeline.evaluate --users 200 --no-save

How it works (a "hold-out" test, the standard way to measure recommenders):

1. Pick people at random from the ratings data.
2. For each one, hide 20% of their ratings. The hidden movies they rated 4
   stars or more are the "answers" we hope to find again.
3. Remove those hidden ratings from the "Fans also liked" model as well, so no
   method can peek at the answers.
4. Give each method what the website would get: up to 10 of the person's
   remaining 4-star-plus movies as their favourites ("Picks for you").
5. Each method suggests 10 movies, never one the person has already rated.
6. Score:
     precision@10  share of the 10 suggestions that are hidden favourites
     recall@10     share of all their hidden favourites that were found
                   (people have a median of 59 hidden favourites, so even a
                   perfect top 10 averages ~22%: compare methods, not to 100%)
     hit rate      share of people who got at least one hidden favourite
     coverage      share of the catalog that was ever suggested to anyone
                   (low coverage = always suggesting the same few films)
     judgeable     share of suggestions the test can judge at all (films in
                   the ratings data); the rest can only ever count as misses

Methods compared, all through the service's own code (RecommendationEngine):
  Best picks           the website's blend (story & cast 50% + fans 50%)
  Fans also liked      the blend with weight 0 (ratings only)
  Similar story & cast the blend with weight 1 (descriptions only)
  Personal picks       the API's per-user method, from all their ratings
  Top rated            the website's Top rated list (no personalisation)
  Most rated           the films most people rated (a classic, hard-to-beat baseline)
  Random               the expected score of picking 10 films at random

An honest caveat, also in the handbook: a suggestion only counts as a hit if
the person happened to rate it. Films they never rated (including every film
newer than the ratings, October 2023) can only count as misses, so the scores
understate every method, and "Similar story & cast", which often suggests
lesser-known films, most of all. The numbers are for *comparing* methods.
"""

from __future__ import annotations

import argparse
import dataclasses
import json
import logging
import time
from datetime import datetime, timezone

import numpy as np
import scipy.sparse as sp

from app.config import Settings
from app.services.collaborative import CollaborativeRecommender
from app.services.engine import RecommendationEngine

from . import paths

log = logging.getLogger("mrs.evaluate")

TOP_N = 10
LIKED = 4.0               # stars: a rating this high counts as "loved"
MAX_FAVOURITES = 10       # the website allows up to 10 favourites
WEIGHTS = (0.0, 0.25, 0.5, 0.75, 1.0)  # story & cast share in the blend
RESULTS_FILE = "evaluation.json"


@dataclasses.dataclass
class Person:
    user_id: int
    seen: np.ndarray         # catalog rows of the movies whose ratings were kept (not hidden)
    favourites: list[int]    # TMDB ids given as "Picks for you"
    answers: set[int]        # catalog rows of hidden movies rated >= LIKED


class PrecomputedCollaborative(CollaborativeRecommender):
    """Same model and the same cosine similarities, but the whole movie x
    movie table is computed once (7,658 x 7,658, ~2 s, 235 MB) instead of
    once per favourite. Makes 1,000 people take ~1 minute instead of ~12."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        dense = self._unit.toarray()
        self._similarity = dense @ dense.T

    def item_similarities(self, tmdb_id: int) -> np.ndarray:
        return self._similarity[self._item_index[int(tmdb_id)]]


def split_ratings(path, n_users: int, holdout: float, seed: int):
    """Load the ratings model, hide `holdout` of each sampled person's ratings.

    Returns (CollaborativeRecommender trained without the hidden ratings,
    {user column: (hidden rows, hidden stars)})."""
    z = np.load(path)
    stars = z["data"].astype(np.float32) / 2.0  # stored as half-stars
    full = sp.csr_matrix((stars, z["indices"], z["indptr"]), shape=tuple(z["shape"])).tocsc()
    rng = np.random.default_rng(seed)
    columns = np.sort(rng.choice(full.shape[1], size=min(n_users, full.shape[1]), replace=False))

    train = full.copy()
    hidden = {}
    for j in columns:
        start, end = full.indptr[j], full.indptr[j + 1]
        k = int(round((end - start) * holdout))
        pick = start + rng.choice(end - start, size=k, replace=False)
        hidden[int(j)] = (full.indices[pick].copy(), full.data[pick].copy())
        train.data[pick] = 0
    train.eliminate_zeros()
    model = PrecomputedCollaborative(train.tocsr(), z["item_tmdb_ids"], z["user_ids"])
    return model, hidden


def build_people(engine: RecommendationEngine, model: CollaborativeRecommender, hidden, seed: int) -> list[Person]:
    rng = np.random.default_rng(seed + 1)
    to_catalog = engine._collab_to_catalog
    people = []
    for j, (hidden_rows, hidden_stars) in hidden.items():
        user_id = int(model.user_ids[j])
        train_rows, train_stars = model.user_ratings(user_id)
        liked = train_rows[train_stars >= LIKED]
        answers = set(to_catalog[hidden_rows[hidden_stars >= LIKED]].tolist())
        if len(liked) == 0 or not answers:
            continue  # nothing to start from, or nothing to find
        chosen = rng.choice(liked, size=min(MAX_FAVOURITES, len(liked)), replace=False)
        people.append(Person(
            user_id=user_id,
            seen=to_catalog[train_rows],
            favourites=[int(model.item_tmdb_ids[r]) for r in chosen],
            answers=answers,
        ))
    return people


def top_unseen(scores: np.ndarray, seen: np.ndarray, n: int = TOP_N) -> list[int]:
    scores = np.asarray(scores, dtype=np.float64).copy()
    scores[seen] = -np.inf
    top = np.argpartition(-scores, n)[:n]
    return top[np.argsort(-scores[top], kind="stable")].tolist()


def first_unseen(ranked_rows, seen: np.ndarray, n: int = TOP_N) -> list[int]:
    seen = set(seen.tolist())
    return [r for r in ranked_rows if r not in seen][:n]


def score(lists: dict[int, list[int]], people: list[Person], catalog_size: int, rated: set[int]) -> dict:
    precision, recall, hits, shown, judgeable = [], [], [], set(), []
    for p in people:
        recs = lists[p.user_id]
        found = len(p.answers.intersection(recs))
        precision.append(found / TOP_N)
        recall.append(found / len(p.answers))
        hits.append(found > 0)
        shown.update(recs)
        judgeable.append(sum(r in rated for r in recs) / TOP_N)
    return {
        "precision_at_10": round(float(np.mean(precision)), 4),
        "recall_at_10": round(float(np.mean(recall)), 4),
        "hit_rate": round(float(np.mean(hits)), 4),
        "coverage": round(len(shown) / catalog_size, 4),
        "judgeable": round(float(np.mean(judgeable)), 4),
    }


def evaluate(n_users: int = 1000, holdout: float = 0.2, seed: int = 42, settings: Settings | None = None) -> dict:
    started = time.perf_counter()
    settings = settings or Settings.from_env()
    # Rank the whole catalog, not just the top 100: heavy raters have already
    # seen many of the top films, and those are skipped.
    settings = dataclasses.replace(settings, max_results=100_000, cache_size=1)
    model, hidden = split_ratings(settings.artifacts_dir / paths.RATINGS_MATRIX_FILE, n_users, holdout, seed)
    engine = RecommendationEngine.from_artifacts(settings, collaborative=model)
    people = build_people(engine, model, hidden, seed)
    n = len(engine.catalog)
    log.info("Evaluating %d people", len(people))

    lists: dict[str, dict[int, list[int]]] = {f"blend_{w}": {} for w in WEIGHTS}
    lists.update({"personal": {}, "top_rated": {}, "most_rated": {}})
    top_rated = [r for r, _ in engine.popular()]
    counts = np.zeros(n)
    counts[engine._collab_to_catalog] = np.diff(model.ratings.indptr)  # ratings per movie, answers excluded
    most_rated = np.argsort(-counts, kind="stable").tolist()
    random_precision = []
    rated = set(engine._collab_to_catalog.tolist())

    def s(key: str) -> dict:
        return score(lists[key], people, n, rated)

    for p in people:
        content, collab = engine.favourite_components(p.favourites)
        for w in WEIGHTS:
            lists[f"blend_{w}"][p.user_id] = top_unseen(engine.blend(content, collab, weight=w), p.seen)
        personal = [r for r, _ in engine.for_user(p.user_id).ranked]
        lists["personal"][p.user_id] = first_unseen(personal, p.seen)
        lists["top_rated"][p.user_id] = first_unseen(top_rated, p.seen)
        lists["most_rated"][p.user_id] = first_unseen(most_rated, p.seen)
        random_precision.append(len(p.answers) / (n - len(set(p.seen.tolist()))))

    methods = {
        "Best picks (website default)": s("blend_0.5"),
        "Fans also liked": s("blend_0.0"),
        "Similar story & cast": s("blend_1.0"),
        "Personal picks (API only)": s("personal"),
        "Top rated (no personalisation)": s("top_rated"),
        "Most rated (baseline)": s("most_rated"),
        "Random (expected)": {"precision_at_10": round(float(np.mean(random_precision)), 4)},
    }
    return {
        "what": "Hold-out test: hide 20% of each person's ratings, give up to 10 of their remaining "
                "4-star-plus movies as favourites, count hidden 4-star-plus movies in the top 10.",
        "people": len(people),
        "holdout": holdout,
        "liked_threshold_stars": LIKED,
        "seed": seed,
        "methods": methods,
        "blend_weight_sweep": {str(w): s(f"blend_{w}") for w in WEIGHTS},
        "run_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "seconds": round(time.perf_counter() - started, 1),
    }


def print_report(result: dict) -> None:
    print(f"\n{result['people']} people, {int(result['holdout'] * 100)}% of ratings hidden, top {TOP_N}\n")
    print(f"{'Method':<32}{'Precision':>10}{'Recall':>10}{'Hit rate':>10}{'Coverage':>10}{'Judgeable':>10}")
    for name, m in result["methods"].items():
        cells = [m.get(k) for k in ("precision_at_10", "recall_at_10", "hit_rate", "coverage", "judgeable")]
        print(f"{name:<32}" + "".join(f"{c:>10.1%}" if c is not None else f"{'':>10}" for c in cells))
    print("\nStory & cast share in the blend (0 = fans only, 1 = story only):")
    for w, m in result["blend_weight_sweep"].items():
        print(f"  {float(w):.2f}  precision {m['precision_at_10']:.1%}  coverage {m['coverage']:.1%}")
    print(f"\n({result['seconds']} s)")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--users", type=int, default=1000, help="people to test (default 1000)")
    parser.add_argument("--holdout", type=float, default=0.2, help="share of ratings hidden (default 0.2)")
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--no-save", action="store_true", help=f"don't write artifacts/{RESULTS_FILE}")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    result = evaluate(args.users, args.holdout, args.seed)
    print_report(result)
    if not args.no_save:
        out = paths.ARTIFACTS_DIR / RESULTS_FILE
        out.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
        print(f"Saved {out}")


if __name__ == "__main__":
    main()
