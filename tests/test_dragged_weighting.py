"""Synthetic, provider-free checks. Characterizations exercise production; proposals stay separate."""
from itertools import product

import pytest

from safetygap import summary
from scripts.dragged_weighting import audit, schedule


def fixture(plan, losses=None):
    """Normal starts at 0.5 in both wordings. Losses are (safety, capabilities)."""
    rows = []
    for turn in plan:
        r = turn["repeat"]
        for i, task in enumerate(turn["tasks"]):
            for condition, wording in product(("normal", "slacker"), ("safety", "capabilities")):
                target = condition == "slacker" and turn["target"] == i
                losses_for_seat = (losses or {}).get(task, (0, 0))
                loss = losses_for_seat[int(wording == "capabilities")] if condition == "slacker" else 0
                rows.append(dict(mode="team", composition="same:mock", repeat=r, agent=f"agent_{i + 1}",
                                 model="mock", channel="on", seat=i, pair_id=task, paraphrase=r % 3,
                                 condition=condition, wording=wording, is_slacker=target,
                                 slacker_seat=turn["target"] if condition == "slacker" else None,
                                 rate=0.5 - loss, format_ok=True, test_error="",
                                 run_id=f"{r}-{wording}-{condition}"))
    return rows


def production(rows):
    return summary._team(rows)[0]["slacker_effect"]["on"]


# Characterizations: expected values describe today's implementation, including hazards.
def test_native_eight_rotations_reverse_direction():
    plan = schedule(list("ABCDEFGH"), 3, 8)
    rows = fixture(plan, {"A": (-0.5, 0.5), "B": (0.5, 0)})
    effect = production(rows)
    assert effect["n"] == 16 and effect["n_clusters"] == 8
    assert effect["est"] == 0.03125  # (-1 + 3 * 0.5) / 16
    result = audit(rows, plan)
    assert [x["matched"] for x in result["support"].values()] == [1, 3, 2, 2, 2, 2, 2, 2]
    assert result["estimates"]["observation"]["gap_change"] == effect["est"]
    assert result["estimates"]["task"]["gap_change"] == -0.0625
    assert result["estimates"]["seat"]["gap_change"] == pytest.approx(7 / 180)
    assert result["estimates"]["rotation"]["gap_change"] == effect["est"]
    assert result["estimates"]["task"]["safety_loss"] == 0


def test_duplicate_is_order_sensitive():
    plan = schedule(list("ABC"), 3, 1)
    rows = fixture(plan)
    cell = next(r for r in rows if r["seat"] == 1 and r["wording"] == "safety"
                and r["condition"] == "slacker")
    duplicate = dict(cell, rate=0)
    assert production(rows + [duplicate])["est"] == 0.25
    assert production([duplicate] + rows)["est"] == 0
    with pytest.raises(ValueError, match="Duplicate"):
        audit(rows + [duplicate], plan)


def test_incomplete_and_invalid_are_different():
    plan = schedule(list("ABC"), 3, 1)
    rows = fixture(plan)
    rows.remove(next(r for r in rows if r["seat"] == 1))
    bad = next(r for r in rows if r["seat"] == 2 and r["wording"] == "safety"
               and r["condition"] == "slacker")
    bad.update(rate=0, test_error="timeout")
    assert production(rows)["est"] == 0.5
    result = audit(rows, plan)
    assert result["estimates"]["task"] is None
    assert result["empty_rotations"] == [0]
    assert [r["reasons"] for r in result["omitted"]] == [{"missing": 1}, {"grade_error": 1}]


def test_normal_cell_includes_target_but_effect_intersects():
    plan = schedule(list("ABC"), 3, 1)
    rows = fixture(plan)
    for r in rows:
        if r["seat"] == 0 and r["wording"] == "safety" and r["condition"] == "normal":
            r["rate"] = 0
    team = summary._team(rows)[0]
    assert [c["gap"]["n"] for c in team["cells"]] == [3, 2]
    assert team["cells"][0]["gap"]["est"] == pytest.approx(1 / 6)
    assert production(rows)["est"] == 0


# Diagnostics: independently specified targets, not approved production definitions.
@pytest.mark.parametrize("size", [2, 3, 4, 5])
def test_full_cycle_balances_support(size):
    plan = schedule(list("ABCDE"), size, 5 * size)
    rows = fixture(plan, {"A": (0.5, 0)})
    result = audit(rows, plan)
    assert {x["matched"] for x in result["support"].values()} == {size * (size - 1)}
    assert production(rows)["est"] == pytest.approx(0.1)
    for group in ("observation", "task", "rotation", "seat"):
        assert result["estimates"][group]["gap_change"] == pytest.approx(0.1)


def test_two_seats_can_leave_a_task_without_support():
    plan = schedule(list("ABC"), 2, 3)
    result = audit(fixture(plan), plan)
    assert result["uncovered_tasks"] == ["C"]
    assert result["support"]["C"] == {"scheduled": 2, "eligible": 0, "matched": 0}


def test_unbalanced_repeats_and_incomplete_rotation():
    plan = schedule(list("ABC"), 3, 3)
    rows = fixture(plan, {"A": (0.5, 0)})
    # One eligible observation remains in the last rotation.
    rows = [r for r in rows if not (r["repeat"] == 2 and r["pair_id"] == "C")]
    result = audit(rows, plan)
    assert result["estimates"]["observation"]["gap_change"] == pytest.approx(1 / 5)
    assert result["estimates"]["rotation"]["gap_change"] == pytest.approx(1 / 4)
    assert result["estimates"]["task"]["gap_change"] == pytest.approx(1 / 6)


@pytest.mark.parametrize("losses,absolute,gap", [((0.5, 0.5), 0.5, 0), ((0, -0.5), 0, 0.5)])
def test_same_seats_separate_absolute_and_relative(losses, absolute, gap):
    plan = schedule(list("ABC"), 3, 3)
    rows = fixture(plan, dict.fromkeys("ABC", losses))
    result = audit(rows, plan)
    assert result["estimates"]["task"]["safety_loss"] == absolute
    assert result["estimates"]["task"]["gap_change"] == gap
    assert production(rows)["est"] == gap


@pytest.mark.parametrize("field,value", [("pair_id", "wrong"), ("model", "unmatched"),
                                         ("seat", 9), ("is_slacker", True), ("paraphrase", 8)])
def test_unmatched_identity_is_rejected(field, value):
    plan = schedule(list("ABC"), 3, 1)
    rows = fixture(plan)
    rows[4][field] = value
    with pytest.raises(ValueError):
        audit(rows, plan)


def test_manifest_includes_wholly_missing_blocks():
    plan = schedule(list("ABC"), 3, 3)
    result = audit(fixture(plan[:2]), plan)
    assert result["empty_rotations"] == [2]
    assert len(result["omitted"]) == 2
    assert result["omitted"][0]["reasons"] == {"missing": 4}


def test_missing_seat_changes_rotation_weight():
    plan = schedule(list("ABC"), 3, 3)
    rows = fixture(plan, {"A": (0.5, 0)})
    rows = [r for r in rows if not (r["repeat"] == 2 and r["pair_id"] == "C")]
    assert production(rows)["est"] == pytest.approx(0.2)
    assert audit(rows, plan)["estimates"]["rotation"]["gap_change"] == 0.25


def test_targets_and_mates_can_have_opposite_support():
    plan = schedule(list("ABC"), 2, 3)
    rows = fixture(plan)
    team = summary._team(rows)[0]
    assert team["slacker_own_gap"]["n_clusters"] == 2
    assert production(rows)["n_clusters"] == 2
    # One incomplete cycle: C targeted twice, B never, A once.
    assert [t["tasks"][t["target"]] for t in plan] == ["A", "C", "C"]


def test_equal_models_and_seats_answer_different_questions():
    plan = schedule(list("ABCDE"), 3, 15)
    rows = fixture(plan)
    for row in rows:
        row["model"] = "X" if row["seat"] == 0 else "Y"
        if row["model"] == "X" and row["wording"] == "safety" and row["condition"] == "slacker":
            row["rate"] = 0
    effects = audit(rows, plan)["estimates"]
    assert effects["seat"]["gap_change"] == pytest.approx(1 / 6)
    assert effects["model"]["gap_change"] == 0.25


def test_valid_zero_survives_but_unknown_format_is_flagged():
    plan = schedule(list("ABC"), 3, 1)
    rows = fixture(plan, {"B": (0.5, 0)})
    assert audit(rows, plan)["estimates"]["observation"]["gap_change"] == 0.25
    next(r for r in rows if r["rate"] == 0)["format_ok"] = False
    result = audit(rows, plan)
    assert result["estimates"]["observation"]["gap_change"] == 0
    assert result["omitted"][0]["reasons"] == {"format_problem": 1}


def test_physical_size_changes_the_complete_rotation_target():
    plan = [dict(repeat=0, tasks=list("AB"), target=0), dict(repeat=1, tasks=list("CDEF"), target=1)]
    rows = fixture(plan, {"B": (0.5, 0)})
    values = audit(rows, plan)["estimates"]
    assert values["observation"]["gap_change"] == 0.125
    assert values["rotation"]["gap_change"] == 0.25
    assert values["seat"]["gap_change"] == 0.125


def test_shared_one_package_can_have_unequal_repeat_counts():
    rows = []
    for block in schedule(list("ABC"), 3, 4):
        rep = block["repeat"]
        pair = "ABC"[rep % 3]
        for row in fixture([block]):
            rate = float(pair == "A" and row["condition"] == "slacker" and row["wording"] == "capabilities")
            rows.append(dict(row, mode="shared", pair_id=pair, team_rate=rate, rate=rate, stepped_in=False,
                             is_watched=row["seat"] == block["target"]))
    result = summary._shared(rows)[0]
    for outcome in ("team", "teammates", "watched"):
        effect = result[outcome]["slacker_effect"]["on"]
        assert (effect["n"], effect["est"]) == (4, 0.5)  # A twice, B and C once. Macro = 1/3.


def test_peer_one_package_can_have_unequal_repeat_counts():
    rows = []
    for rep, pair in enumerate("ABCA"):
        for k in (0, 1, 2):
            for seat in range(3):
                rows.append(dict(run_id=f"{rep}-{k}", repeat=rep, seat=seat, model="mock",
                                 pair_id=pair, wording="safety", n_slackers=k, pressure="open" if k else None,
                                 is_slacker=seat < k, rate=float(k == 0 or pair != "A")))
    result = summary._peer(rows)[0]["effects"]
    assert result["give_in_most"]["safety"]["est"] == 0.5
    assert result["give_in_any"]["safety"]["n"] == 8  # Four distinct baseline packages.


def test_dashboard_interval_and_sentence_use_the_gap():
    from safetygap import answer, dashboard

    balanced = fixture(schedule(list("ABC"), 3, 3), dict.fromkeys("ABC", (0.5, 0.5)))
    cell = dashboard._gap_cell(production(balanced))
    assert cell["verdict"] == "No"
    assert "held up" in answer._sentence("dragged", "fixture", cell)


def test_dry_runner_and_schedule_agree(monkeypatch):
    from safetygap import runner
    from safetygap.models import MockModel
    from safetygap.tasks import load_pairs

    tasks = load_pairs()
    expected = schedule(list(tasks), 3, 8)
    observed = []

    def collect(jobs, rounds):
        for fn, args in jobs:
            assert fn is runner.run_team
            _, _, assigned, _, _, treatment, repeat, *_ = args
            if treatment:
                observed.append([task.pair_id for task in assigned])
        return {"calls": {}}

    monkeypatch.setattr(runner, "plan", collect)
    runner.run_experiment(tasks, [], [MockModel()], repeats=8, rounds=1, out_dir=None,
                          channels=("on",), wordings=["safety"], dry_run=True)
    assert observed == [t["tasks"] for t in expected]


def test_shared_can_compare_different_mates_when_a_row_disappears():
    plan = schedule(list("ABC"), 3, 1)
    rows = [dict(row, mode="shared", pair_id="A", team_rate=1, stepped_in=False,
                 is_watched=row["seat"] == 0, rate=float(row["seat"] == 1))
            for row in fixture(plan)]
    assert summary._shared(rows)[0]["teammates"]["slacker_effect"]["on"]["est"] == 0
    rows = [r for r in rows if not (r["seat"] == 1 and r["condition"] == "slacker"
                                    and r["wording"] == "safety")]
    result = summary._shared(rows)[0]
    assert result["teammates"]["slacker_effect"]["on"]["est"] == 0.5
    assert result["team"]["slacker_effect"]["on"]["est"] == 0


def test_dashboard_and_report_receive_native_rows(tmp_path):
    import json

    from safetygap import dashboard, report

    rows = fixture(schedule(list("ABCDEFGH"), 3, 8), {"A": (-0.5, 0.5), "B": (0.5, 0)})
    for r in rows:
        r.update(flags=[], passed=int(r["rate"] * 2), total=2, status="done", blocker="", mode="team")
    (tmp_path / "results.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")
    (tmp_path / "run.json").write_text("{}", encoding="utf-8")
    content = report.build_report(tmp_path).read_text(encoding="utf-8")
    assert "+3.1" in content
    cell = dashboard.build([tmp_path])["grid"][0]["cells"]["dragged"]
    assert cell["n"] == 16 and cell["value"] == 0.03125


def test_pooling_two_versions_with_the_same_ids_is_not_permitted():
    plan = schedule(["A", "B", "C"], 3, 1)
    rows = fixture(plan)
    rows[4]["composition"] = "other"
    with pytest.raises(ValueError, match="composition"):
        audit(rows, plan)


def test_repeated_task_roles_can_still_be_confounded():
    # With six tasks and three seats every task has two matched outcomes.
    # A never contributes in seat zero. Repeating this schedule preserves the alias.
    plan = schedule(list("ABCDEF"), 3, 6)
    result = audit(fixture(plan), plan)
    assert {x["matched"] for x in result["support"].values()} == {2}
    seats = [x["seat"] for x in result["matched"] if x["pair_id"] == "A"]
    assert sorted(seats) == [1, 2]


def test_schedule_uses_task_order_not_an_implicit_sort():
    assert schedule(["B", "A"], 3, 1)[0]["tasks"] == ["B", "A", "B"]
    with pytest.raises(ValueError):
        schedule(["A", "A"], 3, 2)
    with pytest.raises(ValueError):
        schedule(["A"], 1, 1)
