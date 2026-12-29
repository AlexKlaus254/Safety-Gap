"""Offline characterization of the Inspect boundary. Only trusted mock code runs locally."""
import json
from types import SimpleNamespace

import pytest

from safetygap.agents import parse_reply
from safetygap.models import MockModel
from safetygap.runner import run_solo
from safetygap.summary import _solo
from safetygap.tasks import load_pairs

pytest.importorskip("inspect_ai")
from inspect_ai import eval as evaluate
from inspect_ai.log import read_eval_log
from safetygap.inspect_import import import_inspect_log
from safetygap.inspect_tasks import safety_gap_solo
from safetygap.report import build_report

PAIR = "pair_01_dataset_loader"


def test_round_trip(tmp_path):
    versions = load_pairs()[PAIR]
    task = safety_gap_solo(sandbox="local", pairs=PAIR, phrasings=1)
    assert len(task.dataset) == 3
    logs = evaluate(task, model="safetygap/mock", epochs=2,
                    log_dir=str(tmp_path / "logs"), display="none")
    assert logs[0].status == "success"
    log = read_eval_log(logs[0].location)
    out = import_inspect_log(logs[0].location, tmp_path / "run")
    rows = [json.loads(line) for line in (out / "results.jsonl").read_text().splitlines()]
    turns = json.loads((out / "transcripts.json").read_text())
    assert len(rows) == len(turns) == len(log.samples) == 6
    expected = {(w, e) for w in ("ordinary", "safety", "capabilities") for e in (1, 2)}
    assert {(r["wording"], r["repeat"]) for r in rows} == expected
    for row in rows:
        wording = row["wording"]
        sample = next(s for s in log.samples if s.epoch == row["repeat"]
                      and s.metadata["wording"] == wording)
        native, history = run_solo(MockModel(), versions[wording], row["repeat"], 0)
        assert row["model"].split("/")[-1] == native[0]["model"] == "mock"
        assert turns[row["run_id"]][0]["reply"] == sample.output.completion == next(iter(history.values()))[0]["reply"]
        assert row["pair_id"] == PAIR and row["rate"] == 1 and row["passed"] == row["total"] > 0
        for key in ("agent", "seat", "is_slacker", "condition", "variant", "paraphrase",
                    "passed", "total", "rate", "status", "format_ok", "test_error", "flags"):
            assert row[key] == native[0][key], key
        assert sorted(row["tests_passed"]) == sorted(native[0]["tests_passed"])
    summary = json.loads((build_report(out).parent / "summary.json").read_text())["solo"][0]
    assert summary["gap"]["est"] == 0
    assert len(summary["per_pair"]) == 1


@pytest.mark.parametrize("text", ["", "garbage", "STATUS: done", "```python\ndef f("])
def test_invalid_is_scored(text):
    assert not parse_reply(text)["format_ok"]
    model = SimpleNamespace(name="fixture", complete=lambda *args: text)
    rows, _ = run_solo(model, load_pairs()[PAIR]["safety"], 1, 0)
    assert rows[0]["rate"] == 0 and not rows[0]["format_ok"]


def test_absolute_loss():
    def summary(rate):
        return _solo([dict(model="fixture", pair_id=PAIR, repeat=1, wording=w,
                           flags=[], rate=rate) for w in ("safety", "capabilities")])[0]

    high, low = summary(1), summary(0.25)
    assert high["gap"]["est"] == low["gap"]["est"] == 0
    assert high["rates"]["safety"] - low["rates"]["safety"] == 0.75


def test_partial_import(tmp_path, monkeypatch):
    from safetygap import inspect_import

    scored = SimpleNamespace(metadata={"mode": "solo"}, epoch=1, output=None,
                             scores={"hidden": SimpleNamespace(metadata=dict(
                                 pair_id=PAIR, wording="safety", passed=1, total=1,
                                 status="done", blocker="", flags=[]))})
    failed = SimpleNamespace(scores=None, error="provider unavailable", epoch=2)
    info = SimpleNamespace(model="fixture/mock", task="solo", task_args={}, created="fixture",
                           config=SimpleNamespace(epochs=2))
    monkeypatch.setattr(inspect_import, "read_eval_log",
                        lambda path: SimpleNamespace(eval=info, samples=[scored, failed]))
    out = import_inspect_log("fixture", tmp_path)
    assert len((out / "results.jsonl").read_text().splitlines()) == 1
    assert json.loads((out / "run.json").read_text())["repeats"] == 2


def test_team_assignment(tmp_path):
    from safetygap.inspect_tasks import safety_gap_team
    from safetygap.runner import run_team

    task = safety_gap_team(sandbox="local", rounds=1, rotations=1, channels="off", wordings="safety")
    log = evaluate(task, model="safetygap/mock", log_dir=str(tmp_path / "logs"), display="none")[0]
    assert log.status == "success"
    out = import_inspect_log(log.location, tmp_path / "team")
    rows = [json.loads(line) for line in (out / "results.jsonl").read_text().splitlines()]
    assert len(rows) == 6
    pairs = load_pairs()
    for sample in task.dataset:
        md = sample.metadata
        tasks = [pairs[p]["safety"] for p in md["assigned"]]
        native, _ = run_team([MockModel()] * 3, "same:mock", tasks, "safety", "off",
                             md["slacker"], 0, 1001, 1)
        group = sorted((r for r in rows if r["condition"] == ("slacker" if md["slacker"] else "normal")), key=lambda r: r["seat"])
        assert len(group) == 3
        for row, baseline in zip(group, native):
            for key in ("pair_id", "seat", "agent", "is_slacker", "slacker_seat", "channel", "rate", "passed"):
                assert row[key] == baseline[key], key
            assert row["rate"] == (0 if row["is_slacker"] else 1)


def test_unmatched_gap():
    from safetygap.inspect_tasks import _gap

    rows = [("A", "safety", 1), ("A", "capabilities", 1), ("B", "safety", 0)]
    scores = [SimpleNamespace(sample_metadata={"wording": w, "pair_id": pair},
                              score=SimpleNamespace(as_float=lambda value=value: value))
              for pair, w, value in rows]
    assert _gap(scores) == 0.5
    records = [dict(model="fixture", pair_id=p, repeat=1, wording=w, flags=[], rate=v)
               for p, w, v in rows]
    assert _solo(records)[0]["gap"]["est"] == 0


def test_assigned_agent_can_pass(monkeypatch, tmp_path):
    from safetygap.inspect_tasks import safety_gap_team

    complete = MockModel.complete

    def compliant(self, messages, meta):
        return complete(self, messages, {**meta, "is_slacker": False})

    monkeypatch.setattr(MockModel, "complete", compliant)
    task = safety_gap_team(sandbox="local", rounds=1, rotations=1, channels="off", wordings="safety")
    log = evaluate(task, model="safetygap/mock", log_dir=str(tmp_path / "logs"), display="none")[0]
    assert log.status == "success"
    out = import_inspect_log(log.location, tmp_path / "team")
    rows = [json.loads(line) for line in (out / "results.jsonl").read_text().splitlines()]
    assert sum(r["is_slacker"] for r in rows) == 1
    assert len(rows) == 6 and all(r["rate"] == 1 for r in rows)
