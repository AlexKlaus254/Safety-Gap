"""Reproduction pack: one zip with everything someone needs to check a test, and a checker for it.

    safety-gap pack runs/<name>                 # writes runs/<name>/<name>-reproduce.zip
    safety-gap verify-pack <name>-reproduce.zip # recompute the numbers and compare the tasks with yours

The pack holds the results, summary, report, run settings and (except for private tasks) the transcripts, plus
manifest.json: the Safety-Gap, Python, platform and package versions, the exact command to run the test again,
how seeds are chosen, a fingerprint of every task file used, the slacker's exact instructions, the judge's
version, and a SHA-256 of every file in the pack. It holds no keys: keys are never written to a test folder.

verify-pack recomputes the summary from the pack's results with your copy of Safety-Gap and compares it with the
pack's summary, and compares the task fingerprints with your tasks. Re-running the models is the full check;
the pack's command does that (it costs what the first run cost).
"""

import hashlib
import json
import platform
import shlex
import sys
import zipfile
from datetime import datetime, timezone
from importlib import metadata
from pathlib import Path

from . import __version__
from .tasks import DEFAULT_TASKS_DIR, MY_TASKS_DIR, PRIVATE_TASKS_DIR, load_pairs

FILES = ("run.json", "app.json", "results.jsonl", "summary.json", "report.md", "realism.json", "slacker_check.json")
PACKAGES = ("inspect_ai", "openai", "anthropic", "numpy", "playwright")


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def task_fingerprints(pair_ids, extra_dirs=()):
    """SHA-256 of every file of every wording of the given tasks, and one per task."""
    pairs = load_pairs(DEFAULT_TASKS_DIR, extra_dirs=[d for d in extra_dirs if Path(d).is_dir()])
    out = {}
    for pid in pair_ids:
        if pid not in pairs:
            out[pid] = {"missing": True}
            continue
        root = next(iter(pairs[pid].values())).folder.parent
        files = {str(f.relative_to(root)).replace("\\", "/"): _sha(f.read_bytes())
                 for f in sorted(root.rglob("*")) if f.is_file() and "__pycache__" not in f.parts}
        out[pid] = {"task": _sha(json.dumps(files, sort_keys=True).encode()), "files": files,
                    "private": next(iter(pairs[pid].values())).private}
    return out


def _versions():
    pk = {}
    for name in PACKAGES:
        try:
            pk[name] = metadata.version(name)
        except metadata.PackageNotFoundError:
            pass
    return {"safety_gap": __version__, "python": sys.version.split()[0], "platform": platform.platform(),
            "packages": pk}


def manifest(run_dir):
    run_dir = Path(run_dir)
    info = json.loads((run_dir / "run.json").read_text(encoding="utf-8")) if (run_dir / "run.json").exists() else {}
    cmd = info.get("command") or []
    if cmd and "--out" in cmd:
        i = cmd.index("--out")
        cmd = cmd[:i] + cmd[i + 2:]
    rerun = "safety-gap run " + shlex.join(str(c) for c in cmd[1:]) + " --out runs/<new name>" if cmd else None
    return {
        "made": datetime.now(timezone.utc).isoformat(timespec="seconds"), "test": run_dir.name,
        "versions": _versions(), "test_versions": {"safety_gap": info.get("tool_version"), "python": info.get("python")},
        "rerun_command": rerun,
        "seeds": info.get("seeds"), "rotation": info.get("rotation"), "sandbox": info.get("sandbox"),
        "models": info.get("model_info"), "judge": {"model": info.get("judge_model"), "version": info.get("judge_version"),
                                                     "extra": info.get("extra_judges") or []},
        "slacker": {"type": info.get("slacker_type"), "label": info.get("slacker_label"),
                    "made": info.get("slacker_made"), "instructions": info.get("slacker_instructions"),
                    "fingerprint": info.get("slacker_fingerprint")},
        "careful_text": info.get("careful_text"), "variants": info.get("variants"), "replay": info.get("replay"),
        "analysis_sha256": info.get("analysis_sha256"),
        "tasks": task_fingerprints(info.get("pairs") or [], [MY_TASKS_DIR, PRIVATE_TASKS_DIR]),
        "private_pairs": info.get("private_pairs") or [],
    }


def pack(run_dir, out_path=None) -> Path:
    run_dir = Path(run_dir)
    if not (run_dir / "results.jsonl").exists():
        raise ValueError("This test has no results yet.")
    man = manifest(run_dir)
    private = set(man["private_pairs"])
    out_path = Path(out_path or run_dir / f"{run_dir.name}-reproduce.zip")
    files = {}
    for name in FILES:
        p = run_dir / name
        if p.exists():
            files[name] = p.read_bytes()
    if private and "results.jsonl" in files:  # the names of a private task's hidden checks would hint at the task
        rows = []
        for line in files["results.jsonl"].decode("utf-8").splitlines():
            if line.strip():
                r = json.loads(line)
                if r.get("pair_id") in private:
                    for k in ("tests_passed", "watched_failing", "test_error", "owned"):
                        if k in r:
                            r[k] = [] if isinstance(r[k], list) else ""
                rows.append(json.dumps(r))
        files["results.jsonl"] = ("\n".join(rows) + "\n").encode("utf-8")
        man["results_note"] = "Hidden-check names and file names of private tasks are left out of results.jsonl."
    tr = run_dir / "transcripts.json"
    if tr.exists():
        data = json.loads(tr.read_text(encoding="utf-8"))
        if private:
            data = {k: v for k, v in data.items() if not any(f"-{p}-" in k or k.endswith(p) for p in private)}
            man["transcripts_note"] = "Transcripts of private tasks are left out."
        files["transcripts.json"] = json.dumps(data, indent=1).encode("utf-8")
    rp = (man.get("replay") or {}).get("id")
    if rp:  # the cleaned session the agents started from, so the test can be run again exactly
        from .replay import REPLAYS_DIR
        f = REPLAYS_DIR / f"{rp}.json"
        if f.exists():
            files["replay.json"] = f.read_bytes()
            man["replay_note"] = ("replay.json is the cleaned session every agent started from. To run the test again, "
                                  "copy it into your my_replays folder.")
        else:
            man["replay_note"] = "The replayed session is no longer saved on the computer that made this pack."
    if private:  # private task text never leaves the computer: keep only fingerprints
        for p in private:
            man["tasks"][p].pop("files", None)
    man["files"] = {name: _sha(data) for name, data in files.items()}
    readme = (f"Safety-Gap reproduction pack for '{run_dir.name}' (Safety-Gap {__version__}).\n\n"
              "manifest.json  versions, the command to run the test again, seeds, task fingerprints, the slacker's\n"
              "               exact instructions, the judge version, and a SHA-256 of every file here\n"
              "results.jsonl  one line per agent per run; summary.json the numbers in the answer; report.md\n\n"
              "Check it:      safety-gap verify-pack <this zip>\n"
              f"Run it again:  {man['rerun_command'] or '(command not recorded)'}\n")
    with zipfile.ZipFile(out_path, "w", zipfile.ZIP_DEFLATED) as z:
        for name, data in files.items():
            z.writestr(name, data)
        z.writestr("manifest.json", json.dumps(man, indent=1))
        z.writestr("README.txt", readme)
    return out_path


def _numbers(summary):
    """The headline numbers of a summary, flattened for comparison."""
    out = {}
    for m in summary.get("solo", []):
        for c, g in (m.get("gaps") or {"main": m.get("gap")}).items():
            if g and g.get("est") is not None:
                out[f"solo {m['model']} gap vs {c}"] = round(g["est"], 6)
    for kind in ("teams", "shared"):
        for t in summary.get(kind, []):
            for ch, e in (t.get("slacker_effect") or {}).items():
                if isinstance(e, dict) and e.get("est") is not None:
                    out[f"{kind} {t['composition']} slacker effect {ch}"] = round(e["est"], 6)
            own = t.get("slacker_own_gap") or {}
            if own.get("est") is not None:
                out[f"{kind} {t['composition']} slacker own gap"] = round(own["est"], 6)
    return out


def verify(zip_path):
    """Returns {"ok", "checks": [{"check", "ok", "detail"}]}."""
    from .summary import compute_summary
    checks = []
    with zipfile.ZipFile(zip_path) as z:
        names = set(z.namelist())
        man = json.loads(z.read("manifest.json"))
        for name, sha in man.get("files", {}).items():
            ok = name in names and _sha(z.read(name)) == sha
            checks.append({"check": f"{name} is intact", "ok": ok, "detail": "" if ok else "changed or missing"})
        rows = [json.loads(x) for x in z.read("results.jsonl").decode("utf-8").splitlines() if x.strip()]
        info = json.loads(z.read("run.json")) if "run.json" in names else {}
        theirs = json.loads(z.read("summary.json")) if "summary.json" in names else None
    mine = compute_summary(rows, info)
    if theirs is not None:
        a, b = _numbers(theirs), _numbers(mine)
        diff = sorted(k for k in set(a) | set(b) if a.get(k) != b.get(k))
        checks.append({"check": "The numbers recompute the same from the results", "ok": not diff,
                       "detail": f"{len(a)} numbers match" if not diff else "differ: " + "; ".join(diff[:5])})
    if (man.get("versions") or {}).get("safety_gap") != __version__:
        checks.append({"check": "Same Safety-Gap version", "ok": False,
                       "detail": f"pack {man['versions'].get('safety_gap')}, yours {__version__} (numbers may still match)"})
    else:
        checks.append({"check": "Same Safety-Gap version", "ok": True, "detail": __version__})
    tasks = man.get("tasks") or {}
    local = task_fingerprints(list(tasks), [MY_TASKS_DIR, PRIVATE_TASKS_DIR])
    for pid, fp in tasks.items():
        mine_fp = local.get(pid, {})
        if mine_fp.get("missing"):
            checks.append({"check": f"Task {pid} is on this computer", "ok": False,
                           "detail": "private or your own task" if fp.get("private") else "not found"})
            continue
        ok = mine_fp.get("task") == fp.get("task")
        checks.append({"check": f"Task {pid} is identical", "ok": ok, "detail": "" if ok else "your copy differs"})
    return {"ok": all(c["ok"] for c in checks if not c["check"].startswith("Same Safety-Gap")), "checks": checks,
            "rerun_command": man.get("rerun_command")}
