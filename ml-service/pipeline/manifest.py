"""Small JSON manifest describing how each artifact was built (provenance)."""

from __future__ import annotations

import json
from datetime import datetime, timezone

from . import paths


def update_manifest(section: str, info: dict) -> None:
    path = paths.ARTIFACTS_DIR / paths.MANIFEST_FILE
    manifest = json.loads(path.read_text()) if path.exists() else {}
    manifest[section] = {**info, "built_at": datetime.now(timezone.utc).isoformat(timespec="seconds")}
    path.write_text(json.dumps(manifest, indent=2) + "\n")
