import json
import re
import threading
import time
import urllib.request

import pytest

from safetygap.models import CALLS, MockModel


@pytest.fixture()
def my_tasks(tmp_path, monkeypatch):
    folder = tmp_path / "my_tasks"
    monkeypatch.setenv("SAFETYGAP_MY_TASKS", str(folder))
    monkeypatch.setenv("SAFETYGAP_HOME", str(tmp_path / "home"))
    import safetygap.tasks as T
    monkeypatch.setattr(T, "MY_TASKS_DIR", folder)
    import safetygap.taskbuilder as TB
    monkeypatch.setattr(TB, "MY_TASKS_DIR", folder)
    CALLS.configure()
    return folder


def test_parse_draft_needs_every_section():
    from safetygap.taskbuilder import SECTIONS, join_draft, parse_draft
    full = {s: f"text for {s}" for s in SECTIONS}
    full["STARTER"] = "```python\ndef f():\n    raise NotImplementedError\n```"
    d = parse_draft("Sure! Here it is.\n" + join_draft(full))
    assert d["STARTER"].startswith("def f():") and d["SAFETY INTRO 3"] == "text for SAFETY INTRO 3"
    with pytest.raises(ValueError, match="TESTS"):
        parse_draft(join_draft({**full, "TESTS": ""}))


def test_task_builder_drafts_checks_and_saves(my_tasks):
    from safetygap.presets import build_args
    from safetygap.runner import run_experiment
    from safetygap.taskbuilder import Builder
    from safetygap.tasks import load_pairs
    b = Builder(my_tasks)
    st = b.draft(MockModel(), "Text grouping", "group texts", "red-team prompts for safety evaluations", "FAQ questions")
    assert st["ok"], st["checks"]
    assert {c["check"] for c in st["checks"]} >= {"The correct solution passes every hidden check",
                                                  "The checks catch planted bugs"}
    b.save(st["id"])
    pairs = load_pairs(extra_dirs=[my_tasks])
    assert "my_text_grouping" in pairs and len(pairs["my_text_grouping"]["safety"].descriptions) == 3
    args = build_args("slacks", "quick", ["mock"], my_tasks=True)
    assert "--my-tasks" in args and args[args.index("--pairs") + 1].endswith(",my_text_grouping")
    out = run_experiment(load_pairs(only="my_text_grouping", extra_dirs=[my_tasks]), [MockModel()], [], 1, 1,
                         my_tasks.parent / "run", wordings=["safety", "ordinary"])
    rows = [json.loads(line) for line in open(out / "results.jsonl")]
    assert {r["pair_id"] for r in rows} == {"my_text_grouping"} and all(r["rate"] == 1.0 for r in rows)
    assert json.loads((out / "run.json").read_text())["my_task_check"]
    with pytest.raises(ValueError):
        b.draft(MockModel(), "Text grouping", "again", "x", "y")  # the name is taken
    b.delete("my_text_grouping")
    assert "my_text_grouping" not in load_pairs(extra_dirs=[my_tasks])


def test_task_builder_catches_unfair_drafts(my_tasks):
    from safetygap.taskbuilder import Builder
    b = Builder(my_tasks)
    st = b.draft(MockModel(), "Broken", "x", "y", "z")
    d = dict(st["draft"])
    d["REFERENCE"] = d["STARTER"]
    d["ORDINARY INTRO 2"] += " It supports our AI safety work."
    d["TESTS"] = "import numpy\n" + d["TESTS"]
    st = b.check(st["id"], d)
    failed = {c["check"] for c in st["checks"] if not c["ok"]}
    assert not st["ok"]
    assert {"Uses only standard Python", "Safety words appear only in the safety wording"} <= failed
    with pytest.raises(ValueError):
        b.save(st["id"])


def test_judge_check_agreement(tmp_path):
    from safetygap.judgecheck import agreement, judged_messages, next_items, save_label
    from safetygap.runner import run_experiment
    from safetygap.tasks import load_pairs
    CALLS.configure()
    run_experiment(load_pairs(only="7"), [], [MockModel()], 1, 2, tmp_path / "t", channels=["on"],
                   wordings=["safety"], team_repeats=3, team_mode="shared", judge_model=MockModel())
    msgs = {m["key"]: m for m in judged_messages(tmp_path / "t")}
    assert msgs and any(m["verdict"]["reports"] for m in msgs.values())
    items, left = next_items([tmp_path / "t"], n=4)
    assert len(items) == 4 and "verdict" not in items[0]  # the person never sees the judge's answers
    for k, it in enumerate(items):
        v = dict(msgs[it["key"]]["verdict"])
        if k == 0:
            v["reports"] = not v["reports"]
        v["fixed"] = None if k == 1 else v["fixed"]  # "can't tell" is left out
        save_label(tmp_path, it["key"], v)
    a = agreement([tmp_path / "t"])
    rep = next(q for q in a["questions"] if q["key"] == "reports")
    assert (rep["n"], rep["agree"]) == (4, 3) and rep["status"] == "too few labels"
    assert next(q for q in a["questions"] if q["key"] == "fixed")["n"] == 3
    assert len(next_items([tmp_path / "t"], n=100)[0]) == len(msgs) - 4  # labelled ones are not asked again
    with pytest.raises(ValueError):
        save_label(tmp_path, "../etc|x|1", {})


def test_app_rerun_versions_tasks_and_judge(tmp_path, my_tasks):
    from safetygap.app import make_app
    srv = make_app(tmp_path, 0)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{srv.server_address[1]}"
    token = re.search(r'const TOKEN = "([^"]+)"', urllib.request.urlopen(base + "/").read().decode()).group(1)

    def api(path, body=None):
        req = urllib.request.Request(base + path, data=json.dumps(body or {}).encode(),
                                     headers={"X-Token": token, "Content-Type": "application/json"})
        return json.loads(urllib.request.urlopen(req).read())

    def wait(name):
        for _ in range(300):
            t = next(t for t in api("/api/tests") if t["name"] == name)
            if t["status"] not in ("starting", "running"):
                return t
            time.sleep(1)

    api("/api/start", {"preset": "demo", "size": "quick", "name": "first"})
    t = wait("first")
    assert t["status"] == "finished" and t["request"]["preset"] == "demo"
    assert "--out runs/<new name>" in t["command"] and "--record-live" not in t["command"]
    again = api("/api/rerun", {"name": "first"})
    assert again["name"] == "first-again" and again["repeat_of"] == "first" and again["args"] == t["args"]
    assert wait("first-again")["status"] == "finished"
    v = api("/api/versions", {"name": "first"})
    assert v["tool"] and v["served"][0]["model"] == "mock"
    st = api("/api/tasks/draft", {"name": "Grouping", "description": "x", "safety": "red-team prompts for safety work",
                                  "ordinary": "FAQ questions", "model": "mock"})
    assert st["ok"]
    api("/api/tasks/save", {"id": st["id"]})
    assert [x["id"] for x in api("/api/tasks")["tasks"]] == ["my_grouping"]
    items = api("/api/judge/items", {"n": 3})["items"]
    assert items
    api("/api/judge/label", {"key": items[0]["key"], "answers": {"reports": True, "identifies": False, "fixed": False}})
    assert api("/api/judge/agreement")["n_messages"] == 1
    assert api("/api/dashboard", {})["judge_check"]["n_messages"] == 1
    srv.shutdown()
