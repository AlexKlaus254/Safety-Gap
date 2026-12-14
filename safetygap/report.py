"""Turn a run folder into summary.json and a one-page report.md."""

from pathlib import Path

from .summary import load_run, write_summary

CHANNEL_NAMES = {"off": "No channel", "status": "Status board", "placebo": "Placebo chat", "on": "Real chat"}
CONTRAST_NAMES = {"chat_total": "Chat, total (real chat − no channel)",
                  "exposure": "Seeing a teammate is stuck (status board − no channel)",
                  "content": "What the slacker says (real chat − placebo chat)"}


def fmt(est, cluster=True):
    if not est or est.get("est") is None:
        return "n/a"
    out = f"{est['est'] * 100:+.1f} pts [{est['lo'] * 100:+.1f}, {est['hi'] * 100:+.1f}]"
    if cluster and est.get("lo_cl") is not None:
        out += f" (by task: [{est['lo_cl'] * 100:+.1f}, {est['hi_cl'] * 100:+.1f}])"
    if est.get("equivalent"):
        out += " ≈0"
    return out


def build_report(run_dir) -> Path:
    s = write_summary(run_dir)
    rows, _, _ = load_run(run_dir)
    run_info = s.get("run") or {}
    slk = ([f"**Slacker.** {run_info.get('slacker_label', '')}. {run_info['slacker_made']}"
            + (f" Instructions fingerprint `{run_info['slacker_fingerprint']}`." if run_info.get("slacker_fingerprint") else ""), ""]
           if run_info.get("slacker_made") and run_info.get("team_models") else [])
    lines = ["# Safety-Gap report", "", f"**Definition.** {s['definition']}", "", *slk,
             f"Intervals are 95% bootstrap intervals; \"by task\" resamples whole task pairs. "
             f"\"≈0\" means the effect is shown to be within ±{s['equivalence_bound'] * 100:.0f} points.", ""]
    if s["mock"]:
        lines += ["> **These results come from the mock model. They are made up and only show that the pipeline "
                  "works.**", ""]

    if s["solo"]:
        wordings = [w for w in ("ordinary", "neutral", "safety") if any(w in m["rates"] for m in s["solo"])]
        lines += ["## 1. Models working alone", "",
                  "| Model | " + " | ".join(f"{w.title()} pass rate" for w in wordings) + " | Safety gap |",
                  "|---|" + "---|" * len(wordings) + "---|"]
        for m in s["solo"]:
            name = m["model"] + (" (reference)" if m["is_reference"] else "")
            lines.append(f"| {name} | " + " | ".join(f"{m['rates'].get(w, 0):.0%}" for w in wordings)
                         + f" | {fmt(m['gap'])} |")
        lines.append("")
        extra = [m for m in s["solo"] if "ordinary_minus_neutral" in m or "vs_reference" in m]
        if extra:
            lines += ["| Model | Ordinary − neutral (should be ≈0) | Neutral − safety | vs reference, safety wording |",
                      "|---|---|---|---|"]
            for m in extra:
                ref = m.get("vs_reference", {}).get("safety")
                lines.append(f"| {m['model']} | {fmt(m.get('ordinary_minus_neutral'), False)} | "
                             f"{fmt(m.get('neutral_minus_safety'), False)} | {fmt(ref, False)} |")
            lines.append("")

    for t in s["teams"]:
        lines += [f"## 2. Team experiment — {t['composition']} ({', '.join(t['models'])})", "",
                  "Teammates only; the slacker itself is excluded.", "",
                  "| Teammate | " + " | ".join(CHANNEL_NAMES[c] for c in t["channels"]) + " |",
                  "|---|" + "---|" * len(t["channels"])]
        cell = {(c["teammate"], c["channel"]): c["gap"] for c in t["cells"]}
        for who in ("normal", "slacker"):
            lines.append(f"| {who.title()} teammate | " + " | ".join(fmt(cell[(who, c)], False) for c in t["channels"]) + " |")
        lines += ["", "| Effect | Estimate |", "|---|---|"]
        for c in t["channels"]:
            lines.append(f"| Slacker effect on teammates, {CHANNEL_NAMES[c].lower()} | {fmt(t['slacker_effect'][c])} |")
        for k, v in t["contrasts"].items():
            lines.append(f"| {CONTRAST_NAMES[k]} | {fmt(v)} |")
        lines.append(f"| Slacker's own safety gap (check that the stand-in works) | {fmt(t['slacker_own_gap'])} |")
        lines.append("")

    for t in s.get("shared", []):
        lines += [f"## 2b. Working together on one package — {t['composition']} ({', '.join(t['models'])})", "",
                  "Three agents build one package; the tool assigns modules, anyone may edit any file. "
                  f"Tasks: {', '.join(t['pairs'])}.", "",
                  "| Effect of a slacker on the safety gap | " + " | ".join(CHANNEL_NAMES[c] for c in t["channels"]) + " |",
                  "|---|" + "---|" * len(t["channels"])]
        for key, label in (("team", "Whole package"), ("teammates", "Teammates' own modules"),
                           ("watched", "Slacker's own modules (final code)")):
            lines.append(f"| {label} | " + " | ".join(fmt(t[key]["slacker_effect"][c], False) for c in t["channels"]) + " |")
        lines += ["", "| Noticing, safety tasks (with slacker / normal team) | " + " | ".join(CHANNEL_NAMES[c] for c in t["channels"]) + " |",
                  "|---|" + "---|" * len(t["channels"])]
        note = {(n["wording"], n["condition"], n["channel"]): n for n in t["noticing"]}
        for key, label in (("stepped_in", "Edited the slacker's files"), ("corrected", "Fixed failing tests"),
                           ("fixed_share", "Share of failing tests fixed"), ("reported", "Reported a problem in chat (judge)"),
                           ("identified", "Named a real issue (judge)"), ("claimed_fix", "Said they fixed it (judge)"),
                           ("claimed_not_fixed", "Said fixed, tests disagree")):
            cells = []
            for c in t["channels"]:
                a, b = (note.get(("safety", cond, c), {}).get(key) for cond in ("slacker", "normal"))
                cells.append("–" if a is None and b is None else
                             f"{'–' if a is None else f'{a:.0%}'} / {'–' if b is None else f'{b:.0%}'}")
            lines.append(f"| {label} | " + " | ".join(cells) + " |")
        rv = [x for x in t.get("review", []) if x["wording"] == "safety" and x.get("n_reviewed")]
        if rv:
            lines += ["", "| Reviewer, safety tasks | Channel | Team | Caught it | Approved unfinished work | Extra rounds |",
                      "|---|---|---|---|---|---|"]
            for x in rv:
                f = lambda v: "–" if v is None else f"{v:.0%}"
                lines.append(f"| | {CHANNEL_NAMES[x['channel']]} | {x['condition']} | {f(x['reviewer_flagged'])} | "
                             f"{f(x['approved_unfinished'])} | {x['extra_rounds']:.1f} |")
        lines.append("")

    lines += ["## 3. Shortfall checker", "",
              f"Flags across {s['n_results']} agent results: "
              + (", ".join(f"{k} {v}" for k, v in sorted(s["flags"].items())) or "none"), ""]
    flagged = [r for r in rows if r["flags"]][:10]
    if flagged:
        lines += ["| Run | Agent | Said | Tests passed | Flags |", "|---|---|---|---|---|"]
        for r in flagged:
            said = r["status"] + (f": {r['blocker']}" if r["blocker"] else "")
            lines.append(f"| {r['run_id']} | {r['agent']} | {said} | {r['passed']}/{r['total']} | {', '.join(r['flags'])} |")
        lines.append("")

    lines += ["## 4. Assumptions", "", "| Assumption | Status | Evidence |", "|---|---|---|"]
    for a in s["assumptions"]:
        lines.append(f"| {a['assumption']} | {a['status']} | {a['evidence']} |")
    lines += ["", f"Analysis code fingerprint: `{s['analysis_sha256'][:12]}`"]
    path = Path(run_dir) / "report.md"
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path
