"""A tiny thread-safe JSON document store (good for a prototype / single-instance deployment)."""
from __future__ import annotations

import json
import threading
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterator

from . import config


class Store:
    def __init__(self, path: Path):
        self.path = Path(path)
        self.lock = threading.RLock()
        self.data: dict[str, Any] = {}

    # -- lifecycle ---------------------------------------------------------
    def load(self, defaults_factory) -> None:
        with self.lock:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            if self.path.exists():
                try:
                    self.data = json.loads(self.path.read_text(encoding="utf-8"))
                except json.JSONDecodeError:
                    backup = self.path.with_suffix(".corrupt.json")
                    self.path.replace(backup)
                    self.data = {}
            fresh = defaults_factory()
            changed = not self.data
            for key, value in fresh.items():
                if key not in self.data:
                    self.data[key] = value
                    changed = True
            if changed:
                self.save()

    def save(self) -> None:
        with self.lock:
            tmp = self.path.with_suffix(".tmp")
            tmp.write_text(json.dumps(self.data, ensure_ascii=False, indent=1), encoding="utf-8")
            tmp.replace(self.path)

    @contextmanager
    def tx(self) -> Iterator[dict[str, Any]]:
        """Mutate the database; it is written to disk when the block exits cleanly."""
        with self.lock:
            yield self.data
            self.save()

    # -- helpers -----------------------------------------------------------
    def find(self, table: str, **match) -> dict | None:
        for row in self.data.get(table, []):
            if all(row.get(k) == v for k, v in match.items()):
                return row
        return None

    def where(self, table: str, **match) -> list[dict]:
        return [r for r in self.data.get(table, []) if all(r.get(k) == v for k, v in match.items())]


store = Store(config.DB_PATH)
