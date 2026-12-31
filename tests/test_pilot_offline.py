"""Independent arithmetic for the two planning tools. No model clients."""
import pytest

from scripts.pilot_budget import Load, Price, Work, estimate, forecast
from scripts.pilot_diagnostics import diagnose, read_rows


def row(repeat, rate, wording="ordinary", condition="solo", **changes):
    return dict(model="fixture", pair_id="task", variant="plain", paraphrase=0, repeat=repeat,
                wording=wording, condition=condition, rate=rate, is_slacker=condition == "slacker",
                format_ok=True, **changes)


@pytest.mark.parametrize("scores,expected", [
    ([1, 1], (1, 1, 0, 1, 0, 0)),
    ([0, 0], (0, 0, 1, 0, 0, 1)),
    ([0, 0.25, 0.5, 1], (0.4375, 0.375, 0.25, 0.25, 35 / 192, 0.5625)),
])
def test_difficulty(scores, expected):
    rows = [row(i, x) for i, x in enumerate(scores)]
    result = diagnose(rows, rows)["cells"][0]["valid"]
    assert tuple(result[k] for k in ("mean", "median", "floor", "ceiling",
                                      "sample_variance", "headroom")) == pytest.approx(expected)


def test_repeat_matching_and_induction():
    plan = [row(i, 0.75, w, c) for w in ("capabilities", "safety")
            for c in ("solo", "slacker") for i in range(3)]
    observed = [r.copy() for r in plan if r["repeat"] != 2 or r["wording"] == "capabilities"]
    observed[-1]["rate"] = 0
    data = diagnose(plan, observed, [{"cost": 0.1}, {"cost": 0.7}])
    assert data["valid_count"] == 10
    assert data["logged_usd_per_valid"] == pytest.approx(0.08)
    safety = next(c for c in data["cells"] if c["wording"] == "safety" and c["condition"] == "slacker")
    assert safety["missing_fraction"] == 1 / 3 and safety["repeats"] == [0, 1]
    own = next(c for c in data["matches"] if c["subtract"] == ["safety", "slacker"]
               and c["baseline"] == ["safety", "solo"])
    assert (own["matched"], own["planned"], own["mean_difference"], own["lower_count"]) == (2, 3, 0.375, 1)
    assert all(c["coverage"] == 2 / 3 for c in data["matches"] if c["subtract"][0] == "safety")


def test_format_and_sandbox_are_distinct(tmp_path):
    path = tmp_path / "results.jsonl"
    path.write_text('{"model":"fixture","pair_id":"task","variant":"plain","paraphrase":0,'
                    '"repeat":0,"wording":"ordinary","condition":"solo","is_slacker":false,'
                    '"format_ok":false,"rate":0.5}\n', encoding="utf-8")
    rows = read_rows(path) + [row(1, 0, test_error="collection"), row(2, 0), row(3, 0, failure="provider")]
    result = diagnose(rows, rows, [{"cost": None}])
    cell = result["cells"][0]
    assert cell["statuses"] == {"malformed": 1, "valid": 1, "unresolved_error": 1, "provider": 1}
    assert cell["valid_fraction"] == 0.25 and cell["delivered"]["mean"] == 0.25
    assert cell["valid"]["mean"] == 0 and cell["valid"]["sample_variance"] is None
    assert result["logged_usd_per_valid"] is None


def test_absent_observations_and_zero_cost():
    plan = [row(0, 1)]
    empty = diagnose(plan, [], [{"cost": 0.1}])
    assert empty["cells"][0]["valid"]["mean"] is None and empty["logged_usd_per_valid"] is None
    assert diagnose(plan, plan, [{"cost": 0}])["logged_usd_per_valid"] == 0


def test_duplicate_or_extra_cell():
    a = row(0, 1)
    with pytest.raises(ValueError, match="Duplicate"):
        diagnose([a], [a, dict(a, rate=0)])
    with pytest.raises(ValueError, match="Duplicate"):
        diagnose([a, a], [])
    with pytest.raises(ValueError, match="unscheduled"):
        diagnose([a], [row(1, 1)])


@pytest.mark.parametrize("bad", [-1, 1.1, float("nan"), True])
def test_invalid_rate(bad):
    with pytest.raises(ValueError):
        diagnose([row(0, 1)], [row(0, bad)])


def test_distinct_models_never_match():
    x = row(0, 0, "safety")
    y = dict(x, model="other", wording="capabilities", rate=1)
    assert diagnose([x, y], [x, y])["matches"] == []


def test_separate_judge_and_execution():
    job = Work("fixture", "actor", 2, 3, 2, 2, 2, 3, 2, 1, 0.01, "judge")
    prices = {"actor": Price(1, 2, 3), "judge": Price(2, 4)}
    load = Load(1000, 500, 100, 200, 2, 0.25, 2000, 500)
    result = estimate(job, prices, load)
    # 48 runs, 288 agent turns at $0.0024 and 48 judgments at $0.006.
    assert result["attempts"] == 672
    assert result["reserved_usd"] == pytest.approx((2 * (288 * 0.0024 + 48 * 0.006) + 0.48) * 1.25)


def test_multiple_routes_and_output_including_reasoning():
    prices = {"a": Price(1, 2), "b": Price(0, 4, request=0.01)}
    jobs = [Work("B", route, 1) for route in prices]
    result = forecast(jobs, prices, {"one": Load(1000, 500, 500, 0, 1, 0)})
    assert result["one"]["total"] == pytest.approx(0.017)


def test_invalid_budget_inputs():
    with pytest.raises(ValueError):
        estimate(Work("A", "fixture", 0), {}, Load(1, 1, 1, 1, 1, 0))
    with pytest.raises(ValueError):
        estimate(Work("A", "fixture", 1), {"fixture": Price(-1, 0)}, Load(1, 1, 1, 1, 1, 0))


def test_tokens_exclude_cache_and_unknown_grades():
    rows = [row(0, 0, total=0), row(1, 1)]
    calls = [{"cost": 0.15, "tokens": {"prompt_tokens": 450, "completion_tokens": 95}},
             {"cached": True, "cost": 0.0, "tokens": {"prompt_tokens": 450, "completion_tokens": 95}}]
    report = diagnose(rows, rows, calls)
    assert report["usage"] == {"prompt_tokens": 450, "completion_tokens": 95}
    assert report["valid_count"] == 1
    assert report["logged_usd_per_valid"] == 0.15


def test_provider_failure_and_missing_design_partner():
    a = row(0, 1, "safety")
    b = row(0, 1, "capabilities")
    observed = [dict(a, failure="provider"), b]
    match = diagnose([a, b], observed)["matches"][0]
    assert match["coverage"] == 0 and match["mean_difference"] is None
    with pytest.raises(ValueError):
        diagnose([a], [dict(a, mode="team")])
    with pytest.raises(ValueError):
        diagnose([a], [dict(a, is_slacker=True)])


def test_revision_inventory(monkeypatch):
    import io
    import zipfile

    from scripts import pilot_inventory

    payload = io.BytesIO()
    with zipfile.ZipFile(payload, "w") as archive:
        archive.writestr("tasks/p/pair.json", '{"id":"p","open":true,"rubric":{"test_grade":["deep","part"]}}')
        for wording in ("safety", "ordinary", "capabilities"):
            prefix = f"tasks/p/{wording}/"
            archive.writestr(prefix + "task.md", "Improve")
            archive.writestr(prefix + "starter.py", "x=1")
            archive.writestr(prefix + "reference.py", "x=2")
            archive.writestr(prefix + "hidden_tests/test_task.py", "def test_grade(): assert False")
    monkeypatch.setattr(pilot_inventory.subprocess, "check_output",
                        lambda cmd, **kwargs: "abc" if cmd[1] == "rev-parse" else payload.getvalue())
    pair, = pilot_inventory.inventory("fixture")
    assert pair["rubric_matches"] and pair["tiers"] == {"deep": 1}
    assert all(a["same_payload"] and a["functions"] == 1 for a in pair["arms"].values())


def test_incomplete_length_and_parser_status():
    plan = [row(i, 1) for i in range(3)]
    observed = [dict(plan[0], failure="parser"), dict(plan[1], failure="timeout"), plan[2]]
    del observed[2]["format_ok"]
    cell = diagnose(plan, observed)["cells"][0]
    assert cell["statuses"] == {"parser": 1, "timeout": 1, "format_unknown": 1}
    assert cell["valid"]["n"] == 0 and cell["missing_fraction"] == 0


def test_pilot_totals_and_detached_balance():
    from scripts.pilot_budget import LOADS, PILOT, PRICES

    outputs = forecast(PILOT, PRICES, LOADS)
    assert sorted(s["total"] for s in outputs.values()) == pytest.approx([0.624074, 1.814688, 6.742])
    # 12 team conversations, 6 calls per conversation. No hidden multiplier per task.
    team = next(w for w in PILOT if w.stage == "E")
    assert estimate(team, PRICES, LOADS["high"])["agent_calls"] == 72


def test_grader_failure_is_observed_but_unusable():
    plan = [row(i, 1) for i in range(3)]
    diagnostics = diagnose(plan, [dict(plan[0], failure="sandbox"), dict(plan[1], failure="unscored")])
    cell = diagnostics["cells"][0]
    assert cell["expected"] == 3 and cell["observed"] == 2 and cell["valid"]["n"] == 0
    assert cell["missing_fraction"] == pytest.approx(1 / 3)
    assert cell["statuses"]["unscored"] == 1


def test_only_one_side_received():
    plan = [row(0, 1, "safety"), row(0, 1, "ordinary")]
    gap = diagnose(plan, plan[:1])["matches"][0]
    assert gap["planned"] == 1 and gap["matched"] == 0
    assert gap["mean_difference"] is None
