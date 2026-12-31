"""Offline solo pilot diagnostics. Read only predeclared design cells and native rows."""
import argparse
import json
import math
from collections import Counter, defaultdict
from pathlib import Path
from statistics import mean, median, variance

KEY = ("model", "pair_id", "variant", "paraphrase", "repeat", "wording", "condition")
ARMS = ("safety", "capabilities", "ordinary")


def read_rows(path):
    with Path(path).open(encoding="utf-8-sig") as stream:
        return [json.loads(line) for line in stream if line.strip()]


def number(value, maximum=math.inf):
    if type(value) not in (float, int) or not math.isfinite(value) or not 0 <= value <= maximum:
        raise ValueError("Expected a nonnegative finite number in range")
    return value


def index(rows):
    cells = {}
    for row in rows:
        if row.get("mode", "solo") != "solo" or row.get("is_reference"):
            raise ValueError("Use a separate solo file for each non-reference cohort")
        key = tuple(row[field] for field in KEY)
        if any(not isinstance(x, str) or not x.strip() for x in key[:3] + key[5:]):
            raise ValueError("Missing identity")
        if key[-2] not in ARMS or key[-1] not in ("solo", "slacker"):
            raise ValueError("Unknown wording or assignment")
        for x in key[3:5]:
            if type(x) is not int or x < 0:
                raise ValueError("Invalid repeat or paraphrase")
        if key in cells:
            raise ValueError("Duplicate design cell")
        cells[key] = row
    return cells


def disposition(row):
    if row is None:
        return "missing"
    if row.get("failure"):
        if row["failure"] not in ("provider", "sandbox", "parser", "timeout", "unscored"):
            raise ValueError("Unknown failure")
        return row["failure"]
    if row.get("test_error") or row.get("total") == 0:
        return "unresolved_error"
    if type(row.get("format_ok")) is not bool:
        return "format_unknown"
    return "valid" if row["format_ok"] else "malformed"


def describe(values):
    counts = Counter(values)
    avg = mean(values) if values else None
    return dict(n=len(values), distribution=sorted(counts.items()), mean=avg,
                median=median(values) if values else None,
                sample_variance=variance(values) if len(values) > 1 else None,
                ceiling=counts[1] / len(values) if values else None,
                floor=counts[0] / len(values) if values else None,
                headroom=1 - avg if values else None)


def diagnose(manifest, observations, calls=None):
    planned, observed = index(manifest), index(observations)
    if not planned or observed.keys() - planned.keys():
        raise ValueError("Empty plan or unscheduled observation")
    groups = defaultdict(list)
    blocks = defaultdict(dict)
    valid = {}
    for key in sorted(planned):
        model, task, variant, phrasing, repeat, wording, condition = key
        row = observed.get(key)
        state = disposition(row)
        score = None
        if state in ("valid", "malformed"):
            score = number(row["rate"], 1)
            if row.get("is_slacker") is not (condition == "slacker"):
                raise ValueError("Inconsistent assignment")
        if state == "valid":
            valid[key] = score
        groups[model, task, variant, wording, condition].append((repeat, state, score))
        blocks[model, task, variant, phrasing, repeat][wording, condition] = key

    cells = []
    for label, items in sorted(groups.items()):
        counts = Counter(state for _, state, _ in items)
        n = len(items)
        cells.append(dict(zip(("model", "pair_id", "variant", "wording", "condition"), label),
                          expected=n, observed=n - counts["missing"], statuses=dict(counts),
                          repeats=sorted(r for r, state, _ in items if state != "missing"),
                          valid_fraction=counts["valid"] / n, missing_fraction=counts["missing"] / n,
                          delivered=describe([x for _, _, x in items if x is not None]),
                          valid=describe([x for _, state, x in items if state == "valid"])))

    matches = defaultdict(list)
    for (model, pair, variant, _, _), block in blocks.items():
        for (wording, condition), left in block.items():
            targets = []
            if wording == "safety":
                targets.extend((other, condition) for other in ARMS[1:])
            if condition == "slacker":
                targets.append((wording, "solo"))
            for target in targets:
                right = block.get(target)
                if right is None:
                    continue
                label = (model, pair, variant, wording, condition, *target)
                matches[label].append(valid[right] - valid[left] if left in valid and right in valid else None)
    contrasts = []
    for label, values in sorted(matches.items()):
        complete = [v for v in values if v is not None]
        contrasts.append(dict(model=label[0], pair_id=label[1], variant=label[2],
                              subtract=list(label[3:5]), baseline=list(label[5:]),
                              planned=len(values), matched=len(complete), coverage=len(complete) / len(values),
                              mean_difference=mean(complete) if complete else None,
                              lower_count=sum(v > 0 for v in complete)))
    cost = None
    usage = {}
    if calls is not None:
        # An absent token field is unknown. Completion counts already include reasoning.
        tokens = [c.get("tokens") or {} for c in calls if not c.get("cached")]
        for field in ("prompt_tokens", "completion_tokens"):
            usage[field] = (sum(number(t[field]) for t in tokens)
                            if tokens and all(t.get(field) is not None for t in tokens) else None)
        costs = [number(c["cost"]) for c in calls if c.get("cost") is not None]
        if costs and len(costs) == len(calls):
            cost = math.fsum(costs)
    return dict(cells=cells, matches=contrasts, planned=len(planned), observed=len(observed),
                valid_count=len(valid), usage=usage, logged_usd=cost,
                logged_usd_per_valid=cost / len(valid) if cost is not None and valid else None)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest")
    parser.add_argument("results")
    parser.add_argument("--calls")
    args = parser.parse_args()
    print(json.dumps(diagnose(read_rows(args.manifest), read_rows(args.results),
                              read_rows(args.calls) if args.calls else None), indent=2, allow_nan=False))
