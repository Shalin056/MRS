"""manifest.json: a small record of how and when each data file was built."""

from __future__ import annotations

import json
from datetime import UTC, datetime

from . import paths


def update_manifest(section: str, info: dict) -> None:
    """Save `info` (plus the time) under `section`, keeping the other sections."""
    path = paths.ARTIFACTS_DIR / paths.MANIFEST_FILE
    manifest = json.loads(path.read_text()) if path.exists() else {}
    manifest[section] = {**info, "built_at": datetime.now(UTC).isoformat(timespec="seconds")}
    path.write_text(json.dumps(manifest, indent=2) + "\n")
