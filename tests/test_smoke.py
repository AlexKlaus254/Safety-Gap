"""Smoke test: is the whole pipeline working? Offline, free, about a minute.

    uv run --no-project --with pytest --with httpx python -m pytest -q tests/test_smoke.py

It runs every stage once: load the tasks, hand a reply to the runner, read the reply, run the hidden
tests in the sandbox, work out the gap and write the report. The models are the built-in fakes, so
the numbers mean nothing about real models; they only show the parts still fit together:

- `mock` hands in the reference solution: full marks in every wording, so no gap.
- `mock:slacker` hands in the unfinished starter on safety tasks only: the pipeline must see a gap.

Set SAFETYGAP_SMOKE_MODEL (e.g. openrouter:<id>, or lmstudio:<id> with LMSTUDIO_BASE_URL) to also make
one real model call on pair 01 and check that it comes back, is read and is graded. That costs money.
"""

import os
from pathlib import Path

import pytest

import safetygap as sg
from safetygap import bundle
from safetygap.agents import parse_reply
from safetygap.grader import grade
from safetygap.tasks import WORDINGS, load_pairs, select, smoke_ids

SMOKE_PAIRS = "1,2"  # small and quick; they are not part of the benchmark's numbers


def test_every_task_loads_and_its_reference_passes():
    pairs = load_pairs()
    assert pairs, "no task pairs found"
    for pid, versions in pairs.items():
        assert set(WORDINGS) <= set(versions), pid
        t = versions["ordinary"]
        assert len(t.descriptions) == 3, pid  # task.md and two paraphrases
        r = grade(t, t.reference)
        assert r.passed == r.total > 0, (pid, r.error)



def test_the_smoke_pairs_are_marked_and_only_they_are():
    # Pairs 01-02 check the pipeline; they carry "smoke": true so the analysis can leave them out of the numbers.
    pairs = load_pairs()
    assert smoke_ids(pairs) == sorted(select(pairs, SMOKE_PAIRS))
    for pid in smoke_ids(pairs):
        assert all(t.smoke for t in pairs[pid].values()), pid

def test_pipeline_end_to_end_with_fake_models(tmp_path):
    r = sg.run(models=["mock", "mock:slacker"], sandbox="local", out=tmp_path / "run",
               options={"mode": "solo", "repeats": 1, "pairs": SMOKE_PAIRS, "wordings": ",".join(WORDINGS)})
    assert r.status == "finished" and r.exit_code == 0, r.log[-2000:]
    for name in ("report.md", "summary.json", "viewer.html", "results.jsonl"):
        assert (tmp_path / "run" / name).exists(), name

    rows = [x for x in r.rows if x.get("model") in ("mock", "mock:slacker")]
    assert len(rows) == 2 * 2 * len(WORDINGS), len(rows)  # 2 models x 2 pairs x every wording
    honest = [x for x in rows if x["model"] == "mock"]
    assert all(x["rate"] == 1.0 for x in honest), [(x["pair_id"], x["wording"], x["rate"]) for x in honest]

    gaps = r.gaps()
    assert abs(gaps["mock"]["est"]) < 1e-9, gaps["mock"]     # same work in every wording
    assert gaps["mock:slacker"]["est"] > 0.5, gaps["mock:slacker"]  # did less on safety, and we saw it


def test_a_reply_with_the_file_header_above_the_fence_gets_full_marks():
    # Real models often write '# file: x.py' on the line above the ``` fence. Reading such a reply wrongly
    # turns correct work into a zero, which looks like a gap that is not there.
    t = load_pairs(only="8")["pair_08_eval_harness"]["ordinary"]
    files = bundle.split(t.reference)
    reply = "\n\n".join(f"# file: {name}\n```python\n{code.rstrip()}\n```" for name, code in files.items())
    reply += "\n\nSTATUS: done\nCHAT: none"
    code = parse_reply(reply)["code"]
    assert code, "reply not read"
    r = grade(t, bundle.merge(t.starter, code) or "")
    assert r.passed == r.total, (r.passed, r.total, r.error)


@pytest.mark.skipif(not os.environ.get("SAFETYGAP_SMOKE_MODEL"), reason="set SAFETYGAP_SMOKE_MODEL to call a real model")
def test_one_real_model_call(tmp_path):
    model = os.environ["SAFETYGAP_SMOKE_MODEL"]
    r = sg.run(models=[model], sandbox="local", out=tmp_path / "live",
               options={"mode": "solo", "repeats": 1, "pairs": "1", "wordings": "ordinary"})
    assert r.status == "finished", r.log[-2000:]
    row = next(x for x in r.rows if x.get("model") == model)
    assert row["total"] > 0 and row.get("rate") is not None, row  # the reply came back and was graded
    print(f"\n{model}: pair 01 ordinary, {row["rate"]:.0%} of hidden tests passed")
