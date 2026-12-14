import json
import threading
import urllib.request

from safetygap.live import LIVE, events_from_run, make_server
from safetygap.models import MockModel
from safetygap.runner import run_experiment
from safetygap.tasks import load_pairs


def run_with_live(tmp_path):
    LIVE.configure(tmp_path / "run" / "live.jsonl")
    try:
        out = run_experiment(load_pairs(only="1,6"), [MockModel()], [MockModel()], repeats=1, rounds=2,
                             out_dir=tmp_path / "run", channels=("placebo", "on"), team_repeats=1, workers=2)
    finally:
        LIVE.configure()
    return out, [json.loads(line) for line in open(out / "live.jsonl")]


def test_live_events_cover_the_run(tmp_path):
    out, events = run_with_live(tmp_path)
    kinds = [e["type"] for e in events]
    assert kinds[0] == "plan" and kinds[-1] == "finished"
    starts = [e for e in events if e["type"] == "run_start"]
    assert len(starts) == events[0]["runs"] == kinds.count("run_done")
    assert [e["seq"] for e in events] == list(range(1, len(events) + 1))
    turns = [e for e in events if e["type"] == "turn" and e["mode"] == "team"]
    assert {"reply", "chat_written", "chat_shown", "status", "board", "reasoning", "model"} <= set(turns[0])
    placebo = [t for t in turns if t["placebo"]]
    assert placebo and all(t["is_slacker"] and t["chat_shown"] == "Working on my part." for t in placebo)
    assert any(t["reasoning"] for t in turns)
    done = [e for e in events if e["type"] == "run_done" and e["mode"] == "team"][0]
    assert {"passed", "total", "flags", "is_slacker"} <= set(done["agents"][0])
    transcripts = json.loads((out / "transcripts.json").read_text())
    assert any("reasoning" in t for v in transcripts.values() if isinstance(v, dict) for t in v["turns"])


def test_live_server_serves_page_and_events(tmp_path):
    out, events = run_with_live(tmp_path)
    server = make_server(out, 0)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        base = f"http://127.0.0.1:{server.server_address[1]}"
        page = urllib.request.urlopen(base + "/").read().decode()
        assert "Safety-Gap · live" in page and "__RUN__" not in page
        got = json.loads(urllib.request.urlopen(base + "/events?since=0").read())
        assert len(got) == len(events)
        later = json.loads(urllib.request.urlopen(base + f"/events?since={len(events) - 2}").read())
        assert [e["seq"] for e in later] == [len(events) - 1, len(events)]
        assert server.server_address[0] == "127.0.0.1"
    finally:
        server.shutdown()


def test_old_runs_are_rebuilt(tmp_path):
    out, _ = run_with_live(tmp_path)
    (out / "live.jsonl").unlink()
    events = events_from_run(out)
    kinds = [e["type"] for e in events]
    assert kinds[0] == "plan" and kinds[-1] == "finished" and kinds.count("run_start") == kinds.count("run_done")
    placebo = [e for e in events if e["type"] == "turn" and e["placebo"]]
    assert placebo and placebo[0]["chat_written"] != placebo[0]["chat_shown"]
