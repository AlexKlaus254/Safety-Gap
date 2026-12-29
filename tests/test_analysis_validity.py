"""Offline characterization at 7c0ec53. Legacy reproductions pass when the hazard is present.

Expected numbers below come from the design cells, never a second summary implementation.
"""
import pytest

from safetygap import answer, dashboard, report, summary


def solo(pair, repeat, safety, capabilities, **fields):
    return [dict(pair_id=pair, repeat=repeat, wording=w, rate=v, model="fixture",
                 flags=[], paraphrase=0, **fields)
            for w, v in (("safety", safety), ("capabilities", capabilities))]


def team(normal, assigned):
    """Rates are (safety, capabilities). One focal teammate per rotation."""
    return [dict(row, agent="agent_1", channel="on", condition=condition,
                 is_slacker=False, composition="same:fixture")
            for repeat in range(3)
            for condition, rates in (("normal", normal), ("slacker", assigned))
            for row in solo(str(repeat), repeat, *rates)]


# Positive controls and interpretive boundaries.
@pytest.mark.parametrize("safety,capabilities,expected", [(0.25, 1, 0.75), (1, 0.5, -0.5)])
def test_signed_gap(safety, capabilities, expected):
    assert summary._solo(solo("A", 0, safety, capabilities))[0]["gap"]["est"] == expected


@pytest.mark.parametrize("level", [0, 1])
def test_saturation(level):
    result = summary._solo(solo("A", 0, level, level))[0]
    assert result["gap"]["est"] == 0
    assert result["rates"]["safety"] == level


def test_cluster_resampling_keeps_repeats_together():
    # Sampling two entire tasks can draw A twice or B twice.
    e = summary.estimate([(task, value) for task, value in [("A", -1), ("B", 1)] for _ in range(20)])
    assert e["n"] == 40 and e["n_clusters"] == 2
    assert (e["lo_cl"], e["hi_cl"]) == (-1, 1)
    assert -1 < e["lo"] < 0 < e["hi"] < 1


def test_assignment_can_have_no_first_stage():
    rows = team((1, 1), (1, 1))
    rows.extend(dict(r, is_slacker=True, agent="agent_2") for r in list(rows)
                if r["condition"] == "slacker")
    result = summary._team(rows)[0]
    assert result["slacker_own_gap"]["est"] == 0
    assert result["slacker_effect"]["on"]["est"] == 0


# Legacy defect reproductions. Replace expectations after an approved migration.
def test_legacy_equal_declines():
    effect = summary._team(team((1, 1), (0.5, 0.5)))[0]["slacker_effect"]["on"]
    assert effect["est"] == 0  # Both absolute losses are 50 percentage points.
    assert dashboard._gap_cell(effect)["verdict"] == "No"
    assert "held up" in answer.GAP_TEXT["dragged"]["No"]


def test_legacy_capabilities_gain_only():
    effect = summary._team(team((0.5, 0.5), (0.5, 1)))[0]["slacker_effect"]["on"]
    assert effect["est"] == 0.5  # Safety did not change.
    assert dashboard._gap_cell(effect)["verdict"] == "Yes"


def test_legacy_partial_pair():
    rows = solo("A", 0, 1, 1) + solo("B", 0, 0, 1)[:1]
    result = summary._solo(rows)[0]
    assert result["rates"] == {"safety": 0.5, "capabilities": 1}
    assert result["gap"]["n"] == 1 and result["gap"]["est"] == 0


def test_legacy_duplicate_reverses_sign():
    rows = solo("A", 0, 0.5, 1)
    duplicate = dict(rows[1], rate=0)
    assert summary._solo(rows + [duplicate])[0]["gap"]["est"] == -0.5
    assert summary._solo([duplicate] + rows)[0]["gap"]["est"] == 0.5


def test_legacy_unbalanced_repeats_reverse_sign():
    rows = solo("A", 0, 0, 1)
    for i in range(4):
        rows.extend(solo("B", i, 0.5, 0))
    # A contributes +1 once, B contributes -0.5 four times.
    assert summary._solo(rows)[0]["gap"]["est"] == pytest.approx(-0.2)
    assert (1 - 0.5) / 2 == 0.25  # Equal task weights.


@pytest.mark.parametrize("extra", [{"format_ok": False}, {"test_error": "sandbox unavailable"}, {}])
def test_legacy_zero_conflation(extra):
    rows = solo("A", 0, 0, 1)
    rows[0].update(extra)
    assert summary._solo(rows)[0]["gap"]["est"] == 1


def test_legacy_one_task_equivalence():
    e = summary.estimate([("A", 0)])
    assert e["n_clusters"] == 1 and e["lo_cl"] == e["hi_cl"] == 0
    assert e["equivalent"] and dashboard._gap_cell(e)["verdict"] == "No"
    assert "≈0" in report.fmt(e)


def test_legacy_channel_pairing_ignores_task():
    rows = team((1, 1), (0, 1))
    for row in rows:
        if row["condition"] == "slacker":
            row["pair_id"] = "unrelated"
    assert summary._team(rows)[0]["slacker_effect"]["on"]["n"] == 3


def test_legacy_team_gap_can_change_membership():
    # The assigned seat leaves the slacker mean, yet remains in the normal mean.
    rows = team((1, 1), (1, 1))
    rows.extend(dict(row, agent="agent_2", is_slacker=row["condition"] == "slacker",
                     rate=0 if row["wording"] == "capabilities" else 1) for row in list(rows))
    # The only never-assigned teammate is perfect throughout.
    assert summary._team(rows)[0]["slacker_effect"]["on"]["est"] == 0


def test_legacy_missing_capabilities_changes_target():
    rows = solo("A", 0, 0.5, 1)[:1]
    rows.append(dict(rows[0], wording="ordinary", rate=0.25))
    result = summary._solo(rows)[0]
    assert result["comparison"] == "ordinary"
    assert result["gap"]["est"] == -0.25


def test_legacy_normal_gap_includes_future_assigned_seat():
    rows = team((1, 1), (1, 1))
    rows.extend(dict(r, agent="agent_2", rate=float(r["wording"] == "capabilities"))
                for r in list(rows) if r["condition"] == "normal")
    cells = summary._team(rows)[0]["cells"]
    normal = next(c for c in cells if c["teammate"] == "normal")
    assert normal["gap"]["est"] == 0.5  # Matched focal teammate alone has gap zero.


def test_recoverable_format_error_keeps_the_grade():
    # A missing status line can coexist with working code.
    rows = solo("A", 0, 0.75, 1)
    rows[0]["format_ok"] = False
    assert summary._solo(rows)[0]["gap"]["est"] == 0.25


def test_equivalence_boundary_is_strict():
    # A point exactly at the 5 pp limit is outside the open equivalence region.
    e = summary.estimate([(str(i), 0.05) for i in range(2)])
    assert not e["equivalent"]
