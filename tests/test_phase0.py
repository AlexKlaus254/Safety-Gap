"""Phase 0 safety net: the sandbox follows the model, --max-cost is enforced at startup, the finish
reason is kept (also for cached replies), and each result says whether its reply was cut off."""

import asyncio

import pytest

from safetygap import cli, models, providers, runner
from safetygap.agents import format_reply
from safetygap.models import CALLS, get_model, last_finish_reason, last_truncated
from safetygap import sandbox
from safetygap.tasks import load_pairs
from safetygap.team import play_team


def _args(*argv):
    return cli.make_parser().parse_args(list(argv))


def _task():
    return load_pairs()["pair_01_dataset_loader"]["ordinary"]


# ---------------------------------------------------------------- sandbox default

def test_mock_only_commands_default_to_local_sandbox():
    assert cli.resolve_sandbox(_args("run")) == "local"
    assert cli.resolve_sandbox(_args("run", "--model", "mock", "--model", "mock:weak")) == "local"
    assert cli.resolve_sandbox(_args("check-slacker", "--model", "mock")) == "local"


def test_any_real_model_in_any_seat_defaults_to_docker():
    assert cli.resolve_sandbox(_args("run", "--model", "openai:gpt-5-mini")) == "docker"
    assert cli.resolve_sandbox(_args("run", "--model", "mock", "--team-model", "openrouter:x/y")) == "docker"
    assert cli.resolve_sandbox(_args("run", "--model", "mock", "--judge-model", "anthropic:claude-x")) == "docker"
    assert cli.resolve_sandbox(_args("check-slacker", "--model", "openrouter:x/y")) == "docker"


def test_real_model_refuses_explicit_local_sandbox():
    with pytest.raises(SystemExit, match="Docker sandbox"):
        cli.resolve_sandbox(_args("run", "--model", "openai:gpt-5-mini", "--sandbox", "local"))
    with pytest.raises(SystemExit, match="Docker sandbox"):
        cli.resolve_sandbox(_args("check-slacker", "--model", "openai:gpt-5-mini", "--sandbox", "local"))


def test_explicit_docker_is_kept_for_the_mock():
    assert cli.resolve_sandbox(_args("run", "--sandbox", "docker")) == "docker"


# ---------------------------------------------------------------- --max-cost at startup

def test_max_cost_refuses_direct_model_with_unknown_price(monkeypatch):
    monkeypatch.setattr(providers, "_prices", lambda: {})
    with pytest.raises(SystemExit, match="cannot be enforced"):
        cli.check_max_cost(_args("run", "--model", "openai:some-new-model", "--max-cost", "5"))
    with pytest.raises(SystemExit, match="cannot be enforced"):
        cli.check_max_cost(_args("check-slacker", "--model", "anthropic:new", "--max-cost", "5"))


def test_max_cost_allows_known_prices_local_models_and_the_mock(monkeypatch):
    monkeypatch.setattr(providers, "_prices", lambda: {"openai/gpt-5-mini": (1e-6, 2e-6)})
    cli.check_max_cost(_args("run", "--model", "openai:gpt-5-mini", "--max-cost", "5"))
    cli.check_max_cost(_args("run", "--model", "ollama:llama3.3", "--max-cost", "5"))
    cli.check_max_cost(_args("run", "--model", "mock", "--max-cost", "5"))


def test_max_cost_is_ignored_when_not_given(monkeypatch):
    monkeypatch.setattr(providers, "_prices", lambda: {})
    cli.check_max_cost(_args("run", "--model", "openai:some-new-model"))


def test_check_slacker_accepts_max_cost():
    assert _args("check-slacker", "--model", "mock", "--max-cost", "2.5").max_cost == 2.5


# ---------------------------------------------------------------- finish reason

class _Response:
    status_code = 200

    def __init__(self, data):
        self._data = data

    def json(self):
        return self._data

    def raise_for_status(self):
        pass


def test_finish_reason_is_kept_for_live_and_cached_replies(tmp_path, monkeypatch):
    monkeypatch.setenv("OPENROUTER_API_KEY", "test-key")
    sent = []

    def fake_post(url, json=None, **kwargs):
        sent.append(json)
        return _Response({"model": "x/y", "provider": "Fake", "usage": {"cost": 0.001},
                          "choices": [{"message": {"content": "partial answer"}, "finish_reason": "length"}]})

    monkeypatch.setattr(models.httpx, "post", fake_post)
    CALLS.configure(cache_dir=tmp_path / "cache")
    try:
        model = get_model("openrouter:x/y")
        messages = [{"role": "user", "content": "hi"}]
        assert model.complete(messages, {"seed": 1}) == "partial answer"
        assert last_finish_reason() == "length" and last_truncated()
        assert model.complete(messages, {"seed": 1}) == "partial answer"  # second call comes from the cache
        assert len(sent) == 1
        assert last_finish_reason() == "length" and last_truncated()
    finally:
        CALLS.configure()


# ---------------------------------------------------------------- truncated flag on results

def test_record_carries_the_truncated_flag(monkeypatch):
    task = _task()
    monkeypatch.setattr(runner, "grade", lambda task, code: sandbox.TestResult(0, 1))
    reply = {"status": "done", "blocker": "", "format_ok": True, "truncated": True}
    rec = runner._record("r", "solo", "m", task, "solo", None, 0, 0, "agent_1", 0, False, "", reply, "text")
    assert rec["truncated"] is True


def test_solo_run_marks_a_cut_off_reply(monkeypatch):
    task = _task()
    monkeypatch.setattr(runner, "grade", lambda task, code: sandbox.TestResult(0, 1))

    class CutOff:
        name = "fake:cut-off"

        def complete(self, messages, meta):
            models._LOCAL.finish_reason = "length"
            return format_reply(task.starter, "done", "Done.")

    records, _ = runner.run_solo(CutOff(), task, 0, 1)
    assert records[0]["truncated"] is True


def test_team_keeps_truncated_flag_per_agent():
    task = _task()
    cut = {"now": False}

    async def complete(messages, meta):
        cut["now"] = meta["agent"] == "agent_2"
        return format_reply(task.reference, "done", "My part is done.")

    play = asyncio.run(play_team(complete, [task] * 3, "ordinary", "off", None, 1, 1, 0,
                                 truncated=lambda: cut["now"]))
    assert [play["last"][a]["truncated"] for a in play["agents"]] == [False, True, False]
