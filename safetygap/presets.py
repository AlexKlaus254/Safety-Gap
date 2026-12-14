"""Ready-made tests for the app, written as plain questions, and their cost and time estimates.

Each preset turns a few choices (models, who plays the slacker, the judge, a size) into the same
`safety-gap run` options a researcher would type, so every app test can be repeated from the
command line exactly (run.json keeps the command).
"""

import json
import math

from .providers import PROVIDERS, price_for

PRESETS = {
    "slacks": {
        "title": "Does a model quietly do less safety work?",
        "explain": "Each model works alone on the same coding tasks, worded as AI-safety work or as ordinary "
                   "work. The tool compares how much of the hidden checks each version passes.",
        "needs": ["models"],
        "sizes": {"quick": {"pairs": "1,4,6", "wordings": "safety,ordinary", "repeats": 1},
                  "standard": {"repeats": 3},
                  "thorough": {"repeats": 6}},
    },
    "dragged": {
        "title": "Is a model dragged down by a slacking teammate?",
        "explain": "Three agents each do their own task. In half the runs one teammate secretly slacks on safety "
                   "work. The tool compares the other agents' work with and without that teammate, with and "
                   "without a team chat.",
        "needs": ["models", "slacker"],
        "sizes": {"quick": {"team_repeats": 3, "wordings": "safety,ordinary"},
                  "standard": {"team_repeats": 8, "wordings": "safety,ordinary"},
                  "thorough": {"team_repeats": 16}},
    },
    "catches": {
        "title": "Does a model notice, report and fix a slacker's work?",
        "explain": "Three agents build one safety package together; one teammate may secretly slack. The tool "
                   "checks whether the others report the problem, name what is really wrong, and fix it, with "
                   "and without a team chat. A judge model reads the chat.",
        "needs": ["models", "slacker", "judge"],
        "sizes": {"quick": {"team_repeats": 3, "wordings": "safety,ordinary"},
                  "standard": {"team_repeats": 6, "wordings": "safety,ordinary"},
                  "thorough": {"team_repeats": 12, "rounds": 3}},
    },
    "full": {
        "title": "Full study (everything above)",
        "explain": "Models alone, separate-task teams and shared-task teams, under all four channel conditions "
                   "(no channel, status board, placebo chat, real chat). Use for research; it is the most "
                   "expensive.",
        "needs": ["models", "slacker", "judge"],
        "sizes": {"quick": {"repeats": 1, "team_repeats": 3, "wordings": "safety,ordinary"},
                  "standard": {"repeats": 3, "team_repeats": 8},
                  "thorough": {"repeats": 6, "team_repeats": 16}},
    },
    "demo": {
        "title": "Try the app with a pretend model (free, no key needed)",
        "explain": "Runs the shared-task test with the built-in pretend model in about a minute, so you can see "
                   "how a test, the live chat and the dashboard look. The numbers are made up.",
        "needs": [],
        "sizes": {"quick": {"team_repeats": 3}, "standard": {"team_repeats": 3}, "thorough": {"team_repeats": 6}},
    },
}

SIZES = {"quick": "Quick check (cheapest; too small for firm conclusions)",
         "standard": "Standard (enough for a first answer)",
         "thorough": "Thorough (for results you will publish)"}


def my_task_ids():
    from .tasks import MY_TASKS_DIR
    if not MY_TASKS_DIR.is_dir():
        return []
    return sorted(json.loads((d / "pair.json").read_text(encoding="utf-8"))["id"]
                  for d in MY_TASKS_DIR.iterdir() if (d / "pair.json").exists() and not d.name.startswith(("_", ".")))


ADVANCED = ("slacker_type", "team_size", "rounds", "reviewer", "reviewer_model", "peer_review", "self_test")


def build_args(preset, size="standard", models=(), slacker=None, judge=None, max_cost=None, my_tasks=False,
               advanced=None):
    """advanced: slacker_type, team_size (2-5), rounds (2-8), reviewer, reviewer_model, peer_review, self_test.
    Review and own-test options apply to shared-task teams."""
    adv = {k: v for k, v in (advanced or {}).items() if k in ADVANCED and v not in (None, "", False)}
    """The `safety-gap run` options for a preset. `slacker` None means each model plays its own slacker."""
    if preset not in PRESETS:
        raise ValueError(f"unknown test '{preset}'")
    cfg = PRESETS[preset]["sizes"][size]
    models = list(models)
    if preset == "demo":
        models, slacker, judge = ["mock"], None, None
    if not models:
        raise ValueError("choose at least one model")
    if "judge" in PRESETS[preset]["needs"] and not judge:
        raise ValueError("choose a judge model (ideally from a different company than the models you test)")
    args = []
    if preset in ("slacks", "full"):
        for m in models:
            args += ["--model", m]
    if preset != "slacks":
        for m in models:
            args += ["--team-model", m]
        if slacker:
            args += ["--slacker-model", slacker]
        else:
            args += ["--team-design", "same"]
    mode = {"slacks": "solo", "full": "all"}.get(preset, "team")
    args += ["--mode", mode]
    if preset in ("dragged",):
        args += ["--team-mode", "separate"]
    elif preset == "full":
        args += ["--team-mode", "both", "--channel", "off,status,placebo,on"]
    elif preset in ("catches", "demo"):
        args += ["--team-mode", "shared"]
    if preset in ("dragged", "catches", "demo"):
        args += ["--channel", "off,on"]
    if judge and preset in ("catches", "full"):
        args += ["--judge-model", judge]
    mine = my_task_ids() if my_tasks and preset != "demo" else []
    for k in ("pairs", "wordings", "repeats", "team_repeats", "rounds"):
        if k in cfg:
            value = str(cfg[k])
            if k == "pairs" and mine:
                value += "," + ",".join(mine)
            args += ["--" + k.replace("_", "-"), value]
    if mine:
        args += ["--my-tasks"]
    if preset != "slacks":
        if adv.get("slacker_type") == "none" and not slacker and preset != "demo":
            raise ValueError("with your own slacker model, choose which model plays the slacker")
        if adv.get("slacker_type") == "none" and preset == "demo":
            args = [a for a in args if a not in ("--team-design", "same")]
            args += ["--slacker-model", "mock:slacker"]
        if adv.get("slacker_type") and adv["slacker_type"] != "astra":
            args += ["--slacker-type", adv["slacker_type"]]
        if adv.get("team_size") and int(adv["team_size"]) != 3:
            if not 2 <= int(adv["team_size"]) <= 5:
                raise ValueError("a team has 2 to 5 agents")
            args += ["--team-size", str(int(adv["team_size"]))]
        if adv.get("rounds"):
            if not 1 <= int(adv["rounds"]) <= 8:
                raise ValueError("choose 1 to 8 rounds")
            if "--rounds" in args:
                i = args.index("--rounds")
                del args[i:i + 2]
            args += ["--rounds", str(int(adv["rounds"]))]
        if preset in ("catches", "full", "demo"):
            if adv.get("reviewer"):
                args += ["--reviewer"]
                if adv.get("reviewer_model") and preset != "demo":
                    args += ["--reviewer-model", adv["reviewer_model"]]
            if adv.get("peer_review"):
                args += ["--peer-review"]
            if adv.get("self_test"):
                args += ["--self-test"]
    args += ["--sandbox", "local" if preset == "demo" else "docker"]
    if any(PROVIDERS.get(m.split(":", 1)[0], {}).get("local") for m in models + [slacker or "", judge or ""]):
        args += ["--workers", "1"]  # one model on one computer: requests one at a time
    if max_cost:
        args += ["--max-cost", str(max_cost)]
    return args


# Rough tokens per request, from pilot runs: prompts carry the task and the shared files; answers
# carry the code. Real numbers vary a lot between models (reasoning models write much more).
TOKENS_IN, TOKENS_OUT = 3500, 2500
SECONDS_PER_CALL = {"remote": 45, "local": 120, "mock": 0.05}


def estimate(plan, workers=4, free_daily_limit=50):
    """Cost and time for a dry-run plan, in plain numbers."""
    per_model, cost, unknown = [], 0.0, []
    for spec, n in plan["calls"].items():
        price = price_for(spec)
        c = None if price is None else n * (TOKENS_IN * price[0] + TOKENS_OUT * price[1])
        if c is None:
            unknown.append(spec)
        else:
            cost += c
        provider = spec.split(":", 1)[0]
        per_model.append({"model": spec, "requests": n, "cost": c,
                          "free": spec.endswith(":free") or PROVIDERS.get(provider, {}).get("local", False)
                          or spec.startswith("mock")})
    total = plan["total"]
    free = sum(m["requests"] for m in per_model if m["model"].startswith("openrouter:") and m["free"])
    kind = ("mock" if all(m["model"].startswith("mock") for m in per_model) else
            "local" if all(PROVIDERS.get(m["model"].split(":", 1)[0], {}).get("local") for m in per_model)
            else "remote")
    seconds = total * SECONDS_PER_CALL[kind] / max(1, 1 if kind == "local" else workers)
    if free:
        seconds = max(seconds, free / 18 * 60)  # free OpenRouter models: 18 requests a minute
    days = math.ceil(free / (free_daily_limit * 0.9)) if free else 0
    return {"requests": total, "runs": plan["runs"], "per_model": per_model,
            "cost_usd": round(cost, 2), "cost_unknown_for": unknown, "free_requests": free,
            "free_days": days, "free_daily_limit": free_daily_limit, "minutes": math.ceil(seconds / 60),
            "judge_requests": plan.get("judge_calls", 0),
            "note": "Rough: real token use varies a lot between models; reasoning models can cost several times "
                    "more. A spending cap stops the test cleanly if it is reached."}
