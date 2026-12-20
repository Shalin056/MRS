"""The service's settings, read once from environment variables.

Every setting has a sensible default, so nothing needs to be set to run it
locally. A setting with a bad value stops the service at start-up with a clear
message, instead of causing strange behaviour later.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from pipeline.paths import ARTIFACTS_DIR


def _number(name: str, default, kind, low, high):
    """Read a number setting. `kind` is int or float; it must be between low and high."""
    raw = os.getenv(name)
    if raw is None or raw.strip() == "":
        return default
    try:
        value = kind(raw)
    except ValueError:
        raise ValueError(f"Setting {name}={raw!r} is not a valid {kind.__name__}.") from None
    if not low <= value <= high:
        raise ValueError(f"Setting {name}={value} must be between {low} and {high}.")
    return value


def _float(name: str, default: float, low: float = 0.0, high: float = 1.0) -> float:
    return _number(name, default, float, low, high)


def _int(name: str, default: int, low: int = 1, high: int = 1_000_000) -> int:
    return _number(name, default, int, low, high)


@dataclass(frozen=True)
class Settings:
    """Every service setting, validated once at start-up (see from_env)."""

    artifacts_dir: Path
    log_level: str
    # Weight of "story & cast" in Best picks: fans score + this x story score.
    hybrid_content_weight: float
    # How many ranked results a recommendation list can page through.
    max_results: int
    default_page_size: int
    max_page_size: int
    # How many recommendation lists to remember (the least recently used are forgotten first).
    cache_size: int
    # Where poster/backdrop images are served from (TMDB's image CDN).
    image_base_url: str

    @classmethod
    def from_env(cls) -> Settings:
        """Read settings from the environment; raise ValueError naming any invalid one."""
        return cls(
            artifacts_dir=Path(os.getenv("ARTIFACTS_DIR", str(ARTIFACTS_DIR))),
            log_level=os.getenv("LOG_LEVEL", "INFO").upper(),
            hybrid_content_weight=_float("HYBRID_CONTENT_WEIGHT", 0.5),
            max_results=_int("MAX_RESULTS", 100),
            default_page_size=_int("DEFAULT_PAGE_SIZE", 10),
            max_page_size=_int("MAX_PAGE_SIZE", 50),
            cache_size=_int("RECOMMENDATION_CACHE_SIZE", 2048),
            image_base_url=os.getenv("TMDB_IMAGE_BASE_URL", "https://image.tmdb.org/t/p").rstrip("/"),
        )
