"""Projects: named groups of tests, like folders. Kept in runs/projects.json.

A test that no project claims belongs to the first project ("My tests"), so tests made before projects
existed, or outside the app, still show up.
"""

import json
import os
import re
from datetime import datetime, timezone
from pathlib import Path

DEFAULT = {"id": "my-tests", "name": "My tests"}


class Projects:
    def __init__(self, runs_dir):
        self.path = Path(runs_dir) / "projects.json"

    def _load(self):
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            data = {}
        data.setdefault("projects", [])
        data.setdefault("assign", {})
        if not any(p["id"] == DEFAULT["id"] for p in data["projects"]):
            data["projects"].insert(0, {**DEFAULT, "created": None})
        return data

    def _save(self, data):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps(data, indent=1), encoding="utf-8")
        os.replace(tmp, self.path)

    def list(self, test_names=()):
        data = self._load()
        counts = {p["id"]: 0 for p in data["projects"]}
        for t in test_names:
            pid = data["assign"].get(t, DEFAULT["id"])
            counts[pid if pid in counts else DEFAULT["id"]] += 1
        return [{**p, "tests": counts.get(p["id"], 0)} for p in data["projects"]]

    def of(self, test_name):
        data = self._load()
        pid = data["assign"].get(test_name, DEFAULT["id"])
        return pid if any(p["id"] == pid for p in data["projects"]) else DEFAULT["id"]

    def create(self, name):
        name = (name or "").strip()[:60]
        if not name:
            raise ValueError("Give the project a name.")
        data = self._load()
        base = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-") or "project"
        pid, k = base, 2
        while any(p["id"] == pid for p in data["projects"]):
            pid, k = f"{base}-{k}", k + 1
        p = {"id": pid, "name": name, "created": datetime.now(timezone.utc).isoformat(timespec="seconds")}
        data["projects"].append(p)
        self._save(data)
        return p

    def rename(self, pid, name):
        name = (name or "").strip()[:60]
        if not name:
            raise ValueError("Give the project a name.")
        data = self._load()
        for p in data["projects"]:
            if p["id"] == pid:
                p["name"] = name
                self._save(data)
                return p
        raise ValueError("no such project")

    def tests_in(self, pid, test_names):
        return [t for t in test_names if self.of(t) == pid]

    def delete(self, pid):
        """Remove a project from the list. The app moves its tests to the bin first (testbin.py)."""
        if pid == DEFAULT["id"]:
            raise ValueError("My tests cannot be deleted.")
        data = self._load()
        if not any(p["id"] == pid for p in data["projects"]):
            raise ValueError("no such project")
        data["projects"] = [p for p in data["projects"] if p["id"] != pid]
        data["assign"] = {t: q for t, q in data["assign"].items() if q != pid}
        self._save(data)

    def forget(self, test_name):
        data = self._load()
        if data["assign"].pop(test_name, None) is not None:
            self._save(data)

    def assign(self, test_name, pid):
        data = self._load()
        if not any(p["id"] == pid for p in data["projects"]):
            raise ValueError("no such project")
        data["assign"][test_name] = pid
        self._save(data)
