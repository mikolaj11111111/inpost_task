from __future__ import annotations

import hashlib
import json
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any


class JsonCache:
    def __init__(self, base_dir: Path | str, ttl_hours: int = 24) -> None:
        self.base_dir = Path(base_dir)
        self.ttl = timedelta(hours=ttl_hours)

    def get(self, namespace: str, key: str, *, force_refresh: bool = False) -> Any | None:
        if force_refresh:
            return None

        path = self._path(namespace, key)
        if not path.exists():
            return None

        with path.open("r", encoding="utf-8") as file:
            cached = json.load(file)

        created_at = datetime.fromisoformat(cached["created_at"])
        if datetime.now(UTC) - created_at > self.ttl:
            return None

        return cached["payload"]

    def set(self, namespace: str, key: str, payload: Any) -> Path:
        path = self._path(namespace, key)
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("w", encoding="utf-8") as file:
            json.dump(
                {
                    "created_at": datetime.now(UTC).isoformat(),
                    "payload": payload,
                },
                file,
                ensure_ascii=False,
                indent=2,
            )
        return path

    def _path(self, namespace: str, key: str) -> Path:
        digest = hashlib.sha256(key.encode("utf-8")).hexdigest()[:24]
        return self.base_dir / namespace / f"{digest}.json"
