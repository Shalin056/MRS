"""Offline accuracy test: do the recommendations find movies people really love?

Run:  python -m pipeline.evaluate            (1,000 people, about a minute)
      python -m pipeline.evaluate --users 200 --no-save

How it works (a "hold-out" test, the standard way to measure recommenders):

1. Pick people at random from the ratings data.
2. For each one, hide 20% of their ratings. The hidden movies they rated 4
   stars or more are the "answers" we hope to find again.
3. Rebuild the fans model and the movie links without those hidden ratings,
   so no method can peek at the answers.
4. Give each method what the website would get: up to 10 of the person's
   remaining 4-star-plus movies, as their memoir.
5. Each method suggests 10 movies, never one the person has already rated.
6. Score:
     precision  share of the 10 suggestions that are hidden favourites
     recall     share of all their hidden favourites that were found
                (people have a median of 59 hidden favourites, so even a
                perfect top 10 averages ~22%: compare methods, not to 100%)
     hit rate   share of people who got at least one hidden favourite
     coverage   share of the catalog that was ever suggested to anyone
                (low coverage = always suggesting the same few films)
     judgeable  share of suggestions the test can judge at all (films in
                the ratings data); the rest can only ever count as misses

Methods compared, all through the service's own code (RecommendationEngine):
  Best picks           the website's default: fans + 0.5 x story & cast
  Fans also liked      fans scores only
  Similar story & cast story & cast scores only
  Personal picks       the API's per-user method (movie links), from all their ratings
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
from datetime import UTC, datetime

import numpy as np
import scipy.sparse as sp

from app.config import Settings
from app.services.collaborative import CollaborativeRecommender
from app.services.engine import RecommendationEngine

from . import paths
from .build_movie_links import learn_links

log = logging.getLogger("mrs.evaluate")

TOP_N = 10                # how many suggestions each method makes
LOVED = 4.0               # stars: a rating this high counts as "loved"
MAX_FAVOURITES = 10       # a memoir holds up to 10 movies
STORY_WEIGHTS = (0.0, 0.1, 0.2, 0.3, 0.5, 1.0)  # story & cast weights in Best picks, to compare
RESULTS_FILE = "evaluation.json"


@dataclasses.dataclass
class Person:
    """One person in the test."""

    user_id: int
    seen: np.ndarray        # catalog rows of the movies whose ratings were kept (not hidden)
    favourites: list[int]   # TMDB ids given as their memoir
    answers: set[int]       # catalog rows of hidden movies they loved


class PrecomputedCollaborative(CollaborativeRecommender):
    """The same fans model with the same similarities, but the whole
    movie x movie similarity table is worked out once (7,658 x 7,658, ~2 s,
    235 MB) instead of once per favourite. Makes the test about 10x faster."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Each movie's ratings divided by their length: then similarity = a dot product.
        unit_ratings = (sp.diags(1 / self.movie_lengths) @ self.centred_ratings).toarray()
        self._similarity_table = unit_ratings @ unit_ratings.T

    def item_similarities(self, tmdb_id: int) -> np.ndarray:
        return self._similarity_table[self._row_of_movie[int(tmdb_id)]]


def split_ratings(path, n_users: int, holdout: float, seed: int):
    """Load the ratings and hide `holdout` (e.g. 20%) of each chosen person's ratings.

    Returns (a fans model built without the hidden ratings,
             {person's column: (hidden movie rows, hidden stars)}).
    """
    saved = np.load(path)
    stars = saved["data"].astype(np.float32) / 2.0  # stored as half-stars
    shape = tuple(saved["shape"])
    all_ratings = sp.csr_matrix((stars, saved["indices"], saved["indptr"]), shape=shape).tocsc()  # by person

    random = np.random.default_rng(seed)
    people_count = min(n_users, all_ratings.shape[1])
    chosen_people = np.sort(random.choice(all_ratings.shape[1], size=people_count, replace=False))

    visible = all_ratings.copy()
    hidden = {}
    for person in chosen_people:
        # This person's ratings are stored between positions `start` and `end`.
        start, end = all_ratings.indptr[person], all_ratings.indptr[person + 1]
        how_many = int(round((end - start) * holdout))
        to_hide = start + random.choice(end - start, size=how_many, replace=False)
        hidden[int(person)] = (all_ratings.indices[to_hide].copy(), all_ratings.data[to_hide].copy())
        visible.data[to_hide] = 0
    visible.eliminate_zeros()
    visible = visible.tocsr()

    # The movie links are learned from the visible ratings only, like everything else.
    links = learn_links(visible)
    model = PrecomputedCollaborative(visible, saved["item_tmdb_ids"], saved["user_ids"], links)
    return model, hidden


def build_people(engine: RecommendationEngine, model: CollaborativeRecommender, hidden, seed: int) -> list[Person]:
    """Turn the hidden ratings into test people (with a memoir and answers)."""
    random = np.random.default_rng(seed + 1)
    catalog_row = engine.rated_movie_rows  # ratings row -> catalog row
    people = []
    for person, (hidden_movies, hidden_stars) in hidden.items():
        user_id = int(model.user_ids[person])
        visible_movies, visible_stars = model.user_ratings(user_id)
        loved = visible_movies[visible_stars >= LOVED]
        answers = set(catalog_row[hidden_movies[hidden_stars >= LOVED]].tolist())
        if len(loved) == 0 or not answers:
            continue  # nothing to start from, or nothing to find
        memoir = random.choice(loved, size=min(MAX_FAVOURITES, len(loved)), replace=False)
        people.append(Person(
            user_id=user_id,
            seen=catalog_row[visible_movies],
            favourites=[int(model.item_tmdb_ids[movie]) for movie in memoir],
            answers=answers,
        ))
    return people


def top_unseen(scores: np.ndarray, seen: np.ndarray, n: int = TOP_N) -> list[int]:
    """The n best-scoring catalog rows, skipping movies the person has seen."""
    scores = np.asarray(scores, dtype=np.float64).copy()
    scores[seen] = -np.inf
    best = np.argpartition(-scores, n)[:n]  # the n best, in no particular order
    return best[np.argsort(-scores[best], kind="stable")].tolist()


def first_unseen(ranked_rows, seen: np.ndarray, n: int = TOP_N) -> list[int]:
    """The first n rows of an already ranked list, skipping movies the person has seen."""
    seen_rows = set(seen.tolist())
    return [row for row in ranked_rows if row not in seen_rows][:n]


def score(suggestions: dict[int, list[int]], people: list[Person], catalog_size: int, rated: set[int]) -> dict:
    """Precision, recall, hit rate, coverage and judgeable share (see the top of this file)."""
    precision, recall, hits, judgeable = [], [], [], []
    ever_suggested = set()
    for person in people:
        their_suggestions = suggestions[person.user_id]
        found = len(person.answers.intersection(their_suggestions))
        precision.append(found / TOP_N)
        recall.append(found / len(person.answers))
        hits.append(found > 0)
        ever_suggested.update(their_suggestions)
        judgeable.append(sum(row in rated for row in their_suggestions) / TOP_N)
    return {
        "precision_at_10": round(float(np.mean(precision)), 4),
        "recall_at_10": round(float(np.mean(recall)), 4),
        "hit_rate": round(float(np.mean(hits)), 4),
        "coverage": round(len(ever_suggested) / catalog_size, 4),
        "judgeable": round(float(np.mean(judgeable)), 4),
    }


def evaluate(n_users: int = 1000, holdout: float = 0.2, seed: int = 42, settings: Settings | None = None) -> dict:
    """Run the whole test and return the results (also what gets saved as JSON)."""
    started = time.perf_counter()
    settings = settings or Settings.from_env()
    # Rank the whole catalog, not just the top 100: heavy raters have already
    # seen many of the top films, and those are skipped.
    settings = dataclasses.replace(settings, max_results=100_000, cache_size=1)
    model, hidden = split_ratings(settings.artifacts_dir / paths.RATINGS_MATRIX_FILE, n_users, holdout, seed)
    engine = RecommendationEngine.from_artifacts(settings, collaborative=model)
    people = build_people(engine, model, hidden, seed)
    catalog_size = len(engine.catalog)
    rated = set(engine.rated_movie_rows.tolist())  # movies the test can judge
    log.info("Evaluating %d people", len(people))

    # Lists that are the same for everyone.
    top_rated = [row for row, _score in engine.popular()]
    ratings_count = np.zeros(catalog_size)
    ratings_count[engine.rated_movie_rows] = np.diff(model.ratings_by_person.tocsr().indptr)  # hidden ones excluded
    most_rated = np.argsort(-ratings_count, kind="stable").tolist()

    # Each method's 10 suggestions for each person: suggestions[method][user id].
    suggestions: dict[str, dict[int, list[int]]] = {f"best_picks_{weight}": {} for weight in STORY_WEIGHTS}
    suggestions.update({"story": {}, "personal": {}, "top_rated": {}, "most_rated": {}})
    random_precision = []
    for person in people:
        story, fans = engine.memoir_scores(person.favourites)
        assert fans is not None  # test favourites always come from the ratings, so they have fans scores
        for weight in STORY_WEIGHTS:
            best_picks = engine.blend(story, fans, story_weight=weight)
            suggestions[f"best_picks_{weight}"][person.user_id] = top_unseen(best_picks, person.seen)
        suggestions["story"][person.user_id] = top_unseen(story, person.seen)
        personal = [row for row, _score in engine.for_user(person.user_id).ranked]
        suggestions["personal"][person.user_id] = first_unseen(personal, person.seen)
        suggestions["top_rated"][person.user_id] = first_unseen(top_rated, person.seen)
        suggestions["most_rated"][person.user_id] = first_unseen(most_rated, person.seen)
        unseen_count = catalog_size - len(set(person.seen.tolist()))
        random_precision.append(len(person.answers) / unseen_count)

    def score_of(method: str) -> dict:
        return score(suggestions[method], people, catalog_size, rated)

    methods = {
        "Best picks (website default)": score_of(f"best_picks_{settings.hybrid_content_weight}"),
        "Fans also liked": score_of("best_picks_0.0"),
        "Similar story & cast": score_of("story"),
        "Personal picks (API only)": score_of("personal"),
        "Top rated (no personalisation)": score_of("top_rated"),
        "Most rated (baseline)": score_of("most_rated"),
        "Random (expected)": {"precision_at_10": round(float(np.mean(random_precision)), 4)},
    }
    return {
        "what": "Hold-out test: hide 20% of each person's ratings, give up to 10 of their remaining "
                "4-star-plus movies as favourites, count hidden 4-star-plus movies in the top 10.",
        "people": len(people),
        "holdout": holdout,
        "liked_threshold_stars": LOVED,
        "seed": seed,
        "methods": methods,
        "blend_weight_sweep": {str(weight): score_of(f"best_picks_{weight}") for weight in STORY_WEIGHTS},
        "run_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "seconds": round(time.perf_counter() - started, 1),
    }


def print_report(result: dict) -> None:
    """Print the results as a table."""
    print(f"\n{result['people']} people, {int(result['holdout'] * 100)}% of ratings hidden, top {TOP_N}\n")
    print(f"{'Method':<32}{'Precision':>10}{'Recall':>10}{'Hit rate':>10}{'Coverage':>10}{'Judgeable':>10}")
    columns = ("precision_at_10", "recall_at_10", "hit_rate", "coverage", "judgeable")
    for name, numbers in result["methods"].items():
        line = f"{name:<32}"
        for column in columns:
            value = numbers.get(column)
            line += f"{value:>10.1%}" if value is not None else " " * 10
        print(line)
    print("\nStory & cast weight in Best picks (0 = fans only):")
    for weight, numbers in result["blend_weight_sweep"].items():
        print(f"  {float(weight):.2f}  precision {numbers['precision_at_10']:.1%}  coverage {numbers['coverage']:.1%}")
    print(f"\n({result['seconds']} s)")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--users", type=int, default=1000, help="people to test (default 1000)")
    parser.add_argument("--holdout", type=float, default=0.2, help="share of ratings hidden (default 0.2)")
    parser.add_argument("--seed", type=int, default=42, help="change it to test a different group of people")
    parser.add_argument("--no-save", action="store_true", help=f"don't write artifacts/{RESULTS_FILE}")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    result = evaluate(args.users, args.holdout, args.seed)
    print_report(result)
    if not args.no_save:
        results_path = paths.ARTIFACTS_DIR / RESULTS_FILE
        results_path.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
        print(f"Saved {results_path}")


if __name__ == "__main__":
    main()
