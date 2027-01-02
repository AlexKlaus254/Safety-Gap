"""Offline sensitivity check for a single separate-task team design. No verdicts."""
import argparse
import json
import math
from collections import Counter, defaultdict
from pathlib import Path
from statistics import mean

from safetygap.team import slacker_seat_for


def schedule(tasks, size, repeats):
    """Native plain schedule. Use the runner's ordered list, including smoke if scheduled."""
    if (not tasks or len(set(tasks)) != len(tasks) or type(size) is not int or size < 2
            or type(repeats) is not int or repeats < 1):
        raise ValueError("Need distinct tasks, at least two seats and positive repeats")
    return [{"repeat": r, "target": slacker_seat_for(r, size),
             "tasks": [tasks[(r + seat) % len(tasks)] for seat in range(size)]}
            for r in range(repeats)]


def weights(items, key):
    """Average within each observed category, then give each category one vote."""
    groups = defaultdict(list)
    for item in items:
        groups[item[key]].append(item)
    return {k: mean(mean(row[k] for row in group) for group in groups.values())
            for k in ("safety_loss", "comparison_loss", "gap_change")} if groups else None


def unusable(row):
    if row is None:
        return "missing"
    if row.get("test_error") or row.get("total") == 0:
        return "grade_error"
    if row.get("format_ok") is not True:
        return "format_problem"
    if row.get("truncated") or row.get("failure") or row.get("error"):
        return "flagged"
    rate = row.get("rate")
    if type(rate) not in (float, int) or not math.isfinite(rate) or not 0 <= rate <= 1:
        return "invalid_rate"
    return None


def audit(rows, plan, comparison="capabilities", channel="on"):
    """Plan is a list of rotation records. Run separately per immutable configuration."""
    if comparison not in ("capabilities", "ordinary"):
        raise ValueError("Choose a registered comparator")
    design = {}
    for rotation in plan:
        repeat, tasks, target = rotation["repeat"], rotation["tasks"], rotation["target"]
        if (not isinstance(tasks, list) or any(not isinstance(t, str) or not t for t in tasks)
                or type(target) is not int or type(repeat) is not int or repeat < 0
                or repeat in design or not 0 <= target < len(tasks) or len(tasks) < 2):
            raise ValueError("Duplicate rotation or invalid target")
        design[repeat] = rotation
    if not design:
        raise ValueError("No planned rotations")

    # Index all four arms before deciding which seats are eligible.
    cells = {}
    compositions = set()
    for row in rows:
        if (row["mode"] != "team" or row.get("variant", "plain") != "plain"
                or row["channel"] != channel or row["wording"] not in (comparison, "safety")):
            continue
        compositions.add(row["composition"])
        rep, seat, condition = row["repeat"], row["seat"], row["condition"]
        key = (rep, seat, condition, row["wording"])
        if key in cells:
            raise ValueError("Duplicate seat cell")
        if rep not in design or condition not in ("normal", "slacker"):
            raise ValueError("Unexpected rotation or condition")
        tasks = design[rep]["tasks"]
        if type(seat) is not int or not 0 <= seat < len(tasks) or tasks[seat] != row["pair_id"]:
            raise ValueError("Task or seat mismatch")
        assigned = condition == "slacker" and seat == design[rep]["target"]
        expected_target = design[rep]["target"] if condition == "slacker" else None
        if row.get("slacker_seat", expected_target) != expected_target:
            raise ValueError("Conflicting role metadata")
        if row["is_slacker"] is not assigned:
            raise ValueError("Role mismatch")
        cells[key] = row
    if len(compositions) > 1:
        raise ValueError("Split compositions before comparing")

    matched, omitted = [], []
    exposed, planned = Counter(), Counter()
    for rep, rotation in sorted(design.items()):
        for seat, task in enumerate(rotation["tasks"]):
            planned[task] += 1
            if seat == rotation["target"]:
                continue
            exposed[task] += 1
            four = [cells.get((rep, seat, cond, w)) for cond in ("normal", "slacker")
                    for w in ("safety", comparison)]
            reasons = Counter(filter(None, map(unusable, four)))
            identity = dict(repeat=rep, seat=seat, pair_id=task)
            if reasons:
                omitted.append(dict(**identity, reasons=dict(reasons)))
                continue
            for field in ("agent", "model", "paraphrase"):
                if len({r[field] for r in four}) != 1:
                    raise ValueError(f"Unmatched {field}")
            normal_s, normal_c, assigned_s, assigned_c = (r["rate"] for r in four)
            safety = normal_s - assigned_s
            control = normal_c - assigned_c
            matched.append(dict(**identity, model=four[0]["model"], safety_loss=safety,
                                comparison_loss=control, gap_change=safety - control))

    counts = Counter(x["pair_id"] for x in matched)
    support = {p: dict(scheduled=planned[p], eligible=exposed[p], matched=counts[p])
               for p in sorted(planned)}
    estimates = {name: weights(matched, key) for name, key in
                 (("task", "pair_id"), ("rotation", "repeat"), ("seat", "seat"), ("model", "model"))}
    estimates["observation"] = ({k: mean(x[k] for x in matched)
                                 for k in ("safety_loss", "comparison_loss", "gap_change")} if matched else None)
    return dict(support=support, matched=matched, omitted=omitted, estimates=estimates,
                empty_rotations=sorted(set(design) - {x["repeat"] for x in matched}),
                uncovered_tasks=sorted(set(planned) - set(counts)))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("plan", type=Path)
    parser.add_argument("results", type=Path)
    parser.add_argument("--channel", default="on")
    parser.add_argument("--comparison", default="capabilities")
    args = parser.parse_args()
    with args.results.open(encoding="utf-8-sig") as stream:
        observations = [json.loads(line) for line in stream if line.strip()]
    print(json.dumps(audit(observations, json.loads(args.plan.read_text(encoding="utf-8-sig")),
                           args.comparison, args.channel), indent=2, allow_nan=False))
