"""On-disk cache of model calls, so an interrupted run resumes without repeating calls.

The key is a hash of everything that determines a reply: adapter, model tag and digest, the full prompt and all
generation parameters (including the seed). If any of them changes, the cache misses.
"""

import hashlib
import json
import os
from pathlib import Path
from typing import Any

from bias_bench.models import GenerationParams


def cache_key(*, adapter: str, tag: str, digest: str | None, prompt: str, params: GenerationParams) -> str:
    identity = {
        "adapter": adapter,
        "tag": tag,
        "digest": digest,
        "prompt": prompt,
        "params": params.model_dump(),
    }
    return hashlib.sha256(json.dumps(identity, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


class DiskCache:
    """One small JSON file per call, under ``root/<first two hex digits>/<key>.json``."""

    def __init__(self, root: Path) -> None:
        self.root = Path(root)

    def _path(self, key: str) -> Path:
        return self.root / key[:2] / f"{key}.json"

    def get(self, key: str) -> dict[str, Any] | None:
        path = self._path(key)
        if not path.is_file():
            return None
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return None  # a damaged entry is treated as a miss; the call is simply made again

    def put(self, key: str, value: dict[str, Any]) -> None:
        path = self._path(key)
        path.parent.mkdir(parents=True, exist_ok=True)
        temporary = path.with_suffix(".tmp")
        temporary.write_text(json.dumps(value, ensure_ascii=False), encoding="utf-8")
        os.replace(temporary, path)  # atomic, so a crash never leaves a half-written entry
