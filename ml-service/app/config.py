"""Configuration, read once from environment variables (12-factor style)."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from pipeline.paths import ARTIFACTS_DIR


def _float(name: str, default: float) -> float:
    return float(os.getenv(name, default))


def _int(name: str, default: int) -> int:
    return int(os.getenv(name, default))


@dataclass(frozen=True)
class Settings:
    artifacts_dir: Path
    log_level: str
    # Weight of the content score in the hybrid blend (the rest is collaborative).
    hybrid_content_weight: float
    # How many ranked results a recommendation list can page through.
    max_results: int
    default_page_size: int
    max_page_size: int
    # Size of the in-process LRU cache of computed recommendation lists.
    cache_size: int

    @classmethod
    def from_env(cls) -> "Settings":
        return cls(
            artifacts_dir=Path(os.getenv("ARTIFACTS_DIR", str(ARTIFACTS_DIR))),
            log_level=os.getenv("LOG_LEVEL", "INFO").upper(),
            hybrid_content_weight=_float("HYBRID_CONTENT_WEIGHT", 0.5),
            max_results=_int("MAX_RESULTS", 100),
            default_page_size=_int("DEFAULT_PAGE_SIZE", 10),
            max_page_size=_int("MAX_PAGE_SIZE", 50),
            cache_size=_int("RECOMMENDATION_CACHE_SIZE", 2048),
        )
