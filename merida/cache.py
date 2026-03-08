from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any


def stable_cache_key(payload: dict[str, Any]) -> str:
    encoded = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()[:24]


def metadata_path(render_dir: Path, cache_key: str) -> Path:
    return render_dir / f"{cache_key}.json"


def media_path(render_dir: Path, cache_key: str, extension: str) -> Path:
    suffix = extension if extension.startswith(".") else f".{extension}"
    return render_dir / f"{cache_key}{suffix}"


def load_metadata(path: Path) -> dict[str, Any] | None:
    if not path.exists():
        return None
    return json.loads(path.read_text())


def write_metadata(path: Path, payload: dict[str, Any]) -> None:
    path.write_text(json.dumps(payload, indent=2, sort_keys=True))
