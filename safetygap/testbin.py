"""The bin: deleted tests wait here for 15 days, so a mistake can be undone.

A deleted test's folder moves from runs/<name>/ to runs-bin/<id>/ (outside runs/, so nothing that reads
runs/ sees it), and runs-bin/bin.json remembers when it was deleted and which project it was in. Restoring
moves it back (to its project if that still exists, else to My tests). Items older than KEEP_DAYS are
deleted for good the next time the bin is opened or the app starts, and "Delete forever" or "Empty the bin"
does it at once.
"""

import json
import math
import re
import shutil
from datetime import datetime, timedelta, timezone
from pathlib import Path

KEEP_DAYS = 15
ACTIVE = ("running", "starting", "pausing", "stopping")


def _now():
    return datetime.now(timezone.utc)


class Bin:
    def __init__(self, runs_dir, projects, keep_days=KEEP_DAYS):
        self.runs_dir = Path(runs_dir)
        self.dir = self.runs_dir.parent / "runs-bin"
        self.projects = projects
        self.keep = timedelta(days=keep_days)

    def _load(self):
        p = self.dir / "bin.json"
        try:
            return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}
        except ValueError:
            return {}

    def _save(self, data):
        self.dir.mkdir(parents=True, exist_ok=True)
        (self.dir / "bin.json").write_text(json.dumps(data, indent=1), encoding="utf-8")

    @staticmethod
    def _check_name(name):
        if not name or not re.fullmatch(r"[A-Za-z0-9._\-]+", name) or name.startswith("."):
            raise ValueError("no such test")

    def put(self, name, status=None, reason="deleted"):
        """Move one test into the bin. Refuses a test that is still running."""
        self._check_name(name)
        folder = self.runs_dir / name
        if not folder.is_dir():
            raise ValueError("no such test")
        if status in ACTIVE:
            raise ValueError(f"'{name}' is still running. Stop it first, then delete it.")
        data = self._load()
        bid, k = name, 2
        while bid in data or (self.dir / bid).exists():
            bid, k = f"{name}~{k}", k + 1
        pid = self.projects.of(name)
        pname = next((p["name"] for p in self.projects.list([]) if p["id"] == pid), "My tests")
        self.dir.mkdir(parents=True, exist_ok=True)
        shutil.move(str(folder), str(self.dir / bid))
        self.projects.forget(name)
        data[bid] = {"name": name, "deleted": _now().isoformat(timespec="seconds"), "project": pid,
                     "project_name": pname, "reason": reason}
        self._save(data)
        return bid

    def list(self):
        self.purge()
        out = []
        for bid, it in sorted(self._load().items(), key=lambda x: x[1]["deleted"], reverse=True):
            gone = datetime.fromisoformat(it["deleted"]) + self.keep
            title = label = None
            try:
                m = json.loads((self.dir / bid / "app.json").read_text(encoding="utf-8"))
                title, label = m.get("title"), m.get("label")
            except (OSError, ValueError):
                pass
            out.append({"id": bid, **it, "title": title, "label": label or it["name"], "gone": gone.isoformat(timespec="seconds"),
                        "days_left": max(0, math.ceil((gone - _now()).total_seconds() / 86400))})
        return out

    def restore(self, bid):
        data = self._load()
        it = data.get(bid)
        if not it:
            raise ValueError("That test is no longer in the bin.")
        name, k = it["name"], 2
        while (self.runs_dir / name).exists():
            name, k = f"{it['name']}-restored{'' if k == 2 else '-' + str(k - 1)}", k + 1
        self.runs_dir.mkdir(parents=True, exist_ok=True)
        shutil.move(str(self.dir / bid), str(self.runs_dir / name))
        meta = self.runs_dir / name / "app.json"
        if name != it["name"] and meta.exists():
            try:
                m = json.loads(meta.read_text(encoding="utf-8"))
                m["name"] = name
                meta.write_text(json.dumps(m, indent=1), encoding="utf-8")
            except ValueError:
                pass
        alive = any(p["id"] == it.get("project") for p in self.projects.list([]))
        if alive and it.get("project") != "my-tests":
            self.projects.assign(name, it["project"])
        del data[bid]
        self._save(data)
        return {"name": name, "project": it.get("project") if alive else "my-tests"}

    def delete_forever(self, bid):
        data = self._load()
        if bid not in data:
            raise ValueError("That test is no longer in the bin.")
        shutil.rmtree(self.dir / bid, ignore_errors=True)
        del data[bid]
        self._save(data)

    def empty(self):
        n = 0
        for bid in list(self._load()):
            self.delete_forever(bid)
            n += 1
        return n

    def purge(self):
        """Delete for good whatever has been in the bin longer than the keep time."""
        data = self._load()
        old = [bid for bid, it in data.items() if datetime.fromisoformat(it["deleted"]) + self.keep <= _now()]
        for bid in old:
            shutil.rmtree(self.dir / bid, ignore_errors=True)
            del data[bid]
        if old:
            self._save(data)
        return len(old)
