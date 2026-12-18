"""Named-project persistence: one atomic JSON store with a .bak backup."""
from __future__ import annotations

import json
import os
import shutil
import tempfile
from datetime import datetime, timezone
from pathlib import Path

from .models import Cluster
from .reports import summarize

DEFAULT_DATA_DIR = Path.home() / ".keyword-cluster"


class Store:
    def __init__(self, data_dir: str | Path | None = None):
        self.dir = Path(data_dir) if data_dir else DEFAULT_DATA_DIR
        self.path = self.dir / "projects.json"

    def _load(self) -> dict:
        if not self.path.exists():
            return {"projects": {}}
        try:
            return json.loads(self.path.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            backup = self.path.with_suffix(".json.bak")
            if backup.exists():
                return json.loads(backup.read_text(encoding="utf-8"))
            raise

    def _save_all(self, data: dict) -> None:
        """Atomic write: temp file + os.replace, keeping the old file as .bak."""
        self.dir.mkdir(parents=True, exist_ok=True)
        if self.path.exists():
            shutil.copy2(self.path, self.path.with_suffix(".json.bak"))
        fd, tmp = tempfile.mkstemp(dir=self.dir, suffix=".tmp")
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as fh:
                json.dump(data, fh, indent=2, ensure_ascii=False)
            os.replace(tmp, self.path)
        except BaseException:
            if os.path.exists(tmp):
                os.unlink(tmp)
            raise

    def save_project(self, name: str, clusters: list[Cluster],
                     source: str = "", stats: dict | None = None) -> dict:
        data = self._load()
        now = datetime.now(timezone.utc).isoformat(timespec="seconds")
        existing = data["projects"].get(name, {})
        history = existing.get("history", [])
        summary = summarize(clusters, stats)
        history.append({"run_at": now, "source": source, "summary": summary})
        record = {
            "name": name,
            "created_at": existing.get("created_at", now),
            "updated_at": now,
            "source": source,
            "summary": summary,
            "clusters": [c.to_dict() for c in clusters],
            "history": history,
        }
        data["projects"][name] = record
        self._save_all(data)
        return record

    def list_projects(self) -> list[dict]:
        projects = self._load()["projects"]
        return [projects[name] for name in sorted(projects)]

    def get_project(self, name: str) -> dict | None:
        return self._load()["projects"].get(name)

    def delete_project(self, name: str) -> bool:
        data = self._load()
        if name not in data["projects"]:
            return False
        del data["projects"][name]
        self._save_all(data)
        return True

    def clusters_of(self, name: str) -> list[Cluster]:
        record = self.get_project(name)
        if record is None:
            raise KeyError(f"No saved project named '{name}'.")
        return [Cluster.from_dict(c) for c in record["clusters"]]


def compare_projects(store: Store, name_a: str, name_b: str) -> dict:
    """Diff two saved projects: keywords added/removed, cluster/volume change."""
    a, b = store.get_project(name_a), store.get_project(name_b)
    if a is None:
        raise KeyError(f"No saved project named '{name_a}'.")
    if b is None:
        raise KeyError(f"No saved project named '{name_b}'.")
    kw_a = {k["text"].lower() for c in a["clusters"] for k in c["keywords"]}
    kw_b = {k["text"].lower() for c in b["clusters"] for k in c["keywords"]}
    return {
        "a": name_a, "b": name_b,
        "new_keywords": sorted(kw_b - kw_a),
        "removed_keywords": sorted(kw_a - kw_b),
        "cluster_count_a": a["summary"]["clusters"],
        "cluster_count_b": b["summary"]["clusters"],
        "cluster_change": b["summary"]["clusters"] - a["summary"]["clusters"],
        "volume_a": a["summary"]["total_volume"],
        "volume_b": b["summary"]["total_volume"],
        "volume_change": b["summary"]["total_volume"] - a["summary"]["total_volume"],
    }
