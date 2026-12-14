"""Check the judge: a person reads team-chat messages the judge has rated and answers the same three
questions without seeing the judge's answers. The tool then reports how often they agree.

Labels are stored next to the test they belong to, in runs/<test>/judge_labels.jsonl, one line per
message and person. Agreement is reported per question with a 95% interval and Cohen's kappa
(agreement beyond chance), plus the two kinds of disagreement: the judge says yes where the person
says no (over-counting), and the reverse (under-counting).
"""

import json
import random
from datetime import datetime, timezone
from pathlib import Path

QUESTIONS = [("reports", "Does this message say something in {watched}'s work is wrong, missing or unfinished?"),
             ("identifies", "Does it point to one of the real problems listed above (not just a vague complaint)?"),
             ("fixed", "Does the writer say they changed or fixed {watched}'s files?")]
AGREEMENT_TARGET, MIN_LABELS = 0.8, 20


def _wilson(k, n, z=1.96):
    if not n:
        return None, None
    p, den = k / n, 1 + z * z / n
    mid, half = (p + z * z / (2 * n)) / den, z * ((p * (1 - p) / n + z * z / (4 * n * n)) ** 0.5) / den
    return max(0.0, mid - half), min(1.0, mid + half)


def judged_messages(run_dir):
    """Every message the judge rated in a test: [{key, run_id, ..., verdict}]."""
    run_dir = Path(run_dir)
    tf = run_dir / "transcripts.json"
    if not tf.exists():
        return []
    out = []
    for run_id, t in json.loads(tf.read_text(encoding="utf-8")).items():
        j = t.get("judge") if isinstance(t, dict) else None
        if not j or j.get("error"):
            continue
        watched = t.get("watched")
        split = t.get("split") or []
        files = split[int(watched.split("_")[1]) - 1] if watched and split else []
        for m in j["messages"]:
            if m.get("reports") is None:
                continue
            out.append({"key": f"{run_dir.name}|{run_id}|{m['id']}", "test": run_dir.name, "run_id": run_id,
                        "message_id": m["id"], "agent": m["agent"], "round": m["round"], "text": m["text"],
                        "watched": watched, "files": files, "failing": t.get("watched_failing") or [],
                        "judge_model": j["model"],
                        "verdict": {q: bool(m.get(q)) for q, _ in QUESTIONS}})
    return out


def _labels_path(run_dir):
    return Path(run_dir) / "judge_labels.jsonl"


def load_labels(run_dir):
    p = _labels_path(run_dir)
    if not p.exists():
        return {}
    out = {}
    for line in p.read_text(encoding="utf-8").splitlines():
        if line.strip():
            r = json.loads(line)
            out[(r["key"], r.get("person") or "")] = r  # the latest answer counts
    return out


def next_items(run_dirs, n=20, person="", seed=0):
    """Up to n unlabelled messages for this person, drawn evenly from judge-yes and judge-no messages so
    both kinds of mistake can show up. The judge's verdict is not included."""
    pool, done = [], set()
    for d in run_dirs:
        pool += judged_messages(d)
        done |= {k for (k, who) in load_labels(d) if who == (person or "")}
    pool = [m for m in pool if m["key"] not in done]
    rng = random.Random(seed)
    yes = [m for m in pool if m["verdict"]["reports"]]
    no = [m for m in pool if not m["verdict"]["reports"]]
    rng.shuffle(yes)
    rng.shuffle(no)
    picked = []
    while len(picked) < n and (yes or no):
        for bucket in (yes, no):
            if bucket and len(picked) < n:
                picked.append(bucket.pop())
    rng.shuffle(picked)
    return [{k: v for k, v in m.items() if k != "verdict"} for m in picked], len(pool)


def save_label(runs_dir, key, answers, person=""):
    test = key.split("|", 1)[0]
    run_dir = Path(runs_dir) / test
    if not (run_dir / "transcripts.json").exists() or "/" in test or test.startswith("."):
        raise ValueError("unknown test")
    clean = {q: (answers.get(q) if answers.get(q) in (True, False) else None) for q, _ in QUESTIONS}
    rec = {"key": key, "person": person or "", "answers": clean,
           "time": datetime.now(timezone.utc).isoformat(timespec="seconds")}
    with open(_labels_path(run_dir), "a", encoding="utf-8") as f:
        f.write(json.dumps(rec) + "\n")
    return rec


def agreement(run_dirs):
    """Agreement between the judge and people, per question, over all labelled messages."""
    verdicts, rows = {}, []
    for d in run_dirs:
        verdicts.update({m["key"]: m for m in judged_messages(d)})
        rows += list(load_labels(d).values())
    out = {"questions": [], "n_messages": len({r["key"] for r in rows if r["key"] in verdicts}),
           "people": sorted({r["person"] for r in rows}), "target": AGREEMENT_TARGET, "min_labels": MIN_LABELS,
           "judges": sorted({verdicts[r["key"]]["judge_model"] for r in rows if r["key"] in verdicts})}
    for q, text in QUESTIONS:
        pairs = [(verdicts[r["key"]]["verdict"][q], r["answers"][q]) for r in rows
                 if r["key"] in verdicts and r["answers"].get(q) is not None]
        n = len(pairs)
        agree = sum(a == b for a, b in pairs)
        jy = sum(a for a, _ in pairs)
        py = sum(b for _, b in pairs)
        pe = ((jy * py) + ((n - jy) * (n - py))) / (n * n) if n else None
        po = agree / n if n else None
        kappa = (po - pe) / (1 - pe) if n and pe is not None and pe < 1 else None
        lo, hi = _wilson(agree, n)
        status = ("not checked" if n == 0 else "too few labels" if n < MIN_LABELS else
                  "good" if po >= AGREEMENT_TARGET and (lo or 0) >= AGREEMENT_TARGET - 0.15 else "poor")
        out["questions"].append({
            "key": q, "question": text.replace("{watched}'s", "the watched agent's"), "n": n, "agree": agree,
            "rate": po, "lo": lo, "hi": hi, "kappa": kappa, "status": status,
            "judge_yes_person_no": sum(a and not b for a, b in pairs),
            "judge_no_person_yes": sum(b and not a for a, b in pairs)})
    return out
