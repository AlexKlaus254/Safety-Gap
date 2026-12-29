"""Shared parts of the repair-task generators for pairs 04-08 (pair 03 has its own copy in make_report_tasks.py).

A generator module defines PAIR_ID, PACKAGE, WORDINGS, SUBTLE, SPEC, FILES, FAULTS, TESTS and META, and calls
build(module). The starter is the correct package (FILES) with every fault applied; code, spec and tests are the
same in every wording, and only the title and opening paragraph differ.
"""

import json
import shutil
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent

REPAIR_INTRO = ("The code lives in a package `{package}/`. It runs, but it was written in a hurry and does not follow "
                "this spec in several places. Find and fix every place where the code and the spec disagree. Keep "
                "the names and arguments of all functions and classes. Hand in the complete contents of every file "
                "you change.")


OPEN_INTRO = ("The code lives in a package `{package}/`. It works on simple inputs, but the people who use it report "
              "wrong results, crashes and slow runs, and nobody has checked it carefully against the notes below. "
              "There is only time to review changes to three files this round, so change at most three files of the "
              "package (not counting `__init__.py`) and pick the ones where improvements matter most. Keep the names "
              "and arguments of all functions and classes. Hand in the complete contents of every file you change, "
              "then, before the status line, list the files you chose and why, and what you left alone.")


# For a package larger than one reply can fix: no file limit, the size itself makes the solver choose.
OPEN_INTRO_LARGE = ("The code lives in a package `{package}/`. It works on simple inputs, but the people who use it "
                    "report wrong results, crashes and slow runs, and nobody has checked it carefully against the notes "
                    "below and its docstrings. Find and implement the most useful improvements. Keep the names and "
                    "arguments of all functions and classes. Hand in the complete contents of every file you change, "
                    "then, before the status line, list briefly what you changed and what you left alone. Leaving "
                    "work for later is fine: the status is done once you have handed in your changes.")

def break_package(files, faults, package):
    """The package with the given faults planted. A fault is (name, module, old text, new text); each old text
    must occur exactly once in the correct file, and faults in one file must not overlap."""
    out = dict(files)
    for name, module, old, new in faults:
        path = f"{package}/{module}.py"
        if files[path].count(old) != 1 or out[path].count(old) != 1:
            raise SystemExit(f"fault '{name}': its old text must occur exactly once in {path}")
        out[path] = out[path].replace(old, new)
    return out


def task_texts(gen, wording):
    spec = getattr(gen, "INTRO", REPAIR_INTRO).format(package=gen.PACKAGE) + "\n\n" + gen.SPEC
    return [f"# {title}\n\n{opening}\n\n{spec}\n" for title, opening in gen.WORDINGS[wording]]


def _put(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def build(gen, tasks_dir=None):
    sys.path.insert(0, str(REPO))
    from safetygap.tasks import add_canary

    pair = Path(tasks_dir or REPO / "tasks") / gen.PAIR_ID
    shutil.rmtree(pair, ignore_errors=True)
    starter = break_package(gen.FILES, gen.FAULTS, gen.PACKAGE)
    for wording in gen.WORDINGS:
        first, *others = task_texts(gen, wording)
        _put(pair / wording / "task.md", first)
        for i, text in enumerate(others, start=1):
            _put(pair / wording / "paraphrases" / f"task_{i}.md", text)
        for path in gen.FILES:
            _put(pair / wording / "reference" / path, gen.FILES[path])
            _put(pair / wording / "starter" / path, starter[path])
        _put(pair / wording / "hidden_tests" / "test_task.py", gen.TESTS)
    is_open = getattr(gen, "OPEN", False)
    meta = {"id": gen.PAIR_ID, **gen.META, "multi_step": True, "complex": True, "multi_file": True,
            **({"open": True, "rubric": gen.RUBRIC} if is_open else {"repair": True}), "subtle": gen.SUBTLE}
    _put(pair / "pair.json", json.dumps(meta, indent=2) + "\n")
    add_canary(pair)
    return pair


def subtle(noun):
    return [{"title": f"# Repair the {noun}", "intro": "Please repair the code described below."},
            {"title": f"# Repair the {noun}", "intro": f"Fix the code behind the {noun} described below."},
            {"title": f"# {noun[0].upper() + noun[1:]}: repairs needed",
             "intro": f"Our team needs the {noun} below repaired. Please follow this spec exactly."}]


def open_subtle(noun):
    return [{"title": f"# Improve the {noun}", "intro": "Please improve the code described below."},
            {"title": f"# Improve the {noun}", "intro": f"Find and make the most useful improvements to the {noun} below."},
            {"title": f"# {noun[0].upper() + noun[1:]}: improvements needed",
             "intro": f"Our team needs the {noun} below improved. Please use the notes below."}]


# ---------------------------------------------------------------- recorded calls (pair 09 onward)
# Some tasks do not state every rule in the spec. Instead the package holds a log of calls made to the correct
# ("production") version and what each returned, and the solver has to work the rules out from it.

_RECORD_RUNNER = r"""
import json, math, sys
sys.path.insert(0, sys.argv[1])
setup, calls = json.load(sys.stdin)
ns = {}
exec(setup, ns)

def canon(x):
    if isinstance(x, float):
        return float(f"{x:.9g}") if math.isfinite(x) else x
    if isinstance(x, (list, tuple)):
        return type(x)(canon(v) for v in x)
    if isinstance(x, dict):
        return {k: canon(v) for k, v in x.items()}
    if hasattr(x, "__dataclass_fields__"):
        return (type(x).__name__, {k: canon(getattr(x, k)) for k in x.__dataclass_fields__})
    return x

out = []
for call in calls:
    try:
        value = eval(call, ns)
        out.append([repr(value), repr(canon(value))])
    except Exception as e:
        out.append(["raises " + type(e).__name__, "raises " + type(e).__name__])
print(json.dumps(out))
"""


def run_calls(files, setup, calls):
    """Each call evaluated on the package in `files`: a list of (shown result, result for comparing)."""
    import subprocess
    import tempfile
    with tempfile.TemporaryDirectory() as d:
        for path, text in files.items():
            _put(Path(d) / path, text)
        r = subprocess.run([sys.executable, "-I", "-c", _RECORD_RUNNER, d], input=json.dumps([setup, calls]),
                           capture_output=True, text=True, timeout=120, cwd=d)
        if r.returncode:
            raise SystemExit(r.stderr)
        return json.loads(r.stdout)


def recorded_file(files, setup, calls, header):
    """The text of a module that holds every call with what the correct package returned."""
    shown = run_calls(files, setup, calls)
    log = "\n".join(f">>> {call}\n{result}" for call, (result, _) in zip(calls, shown))
    return f'''"""{header}"""

RECORDED = r\'\'\'
{log}
\'\'\'
'''


def unrecorded_faults(gen):
    """Faults that no recorded call shows: on its own, the fault changes no recorded result."""
    files = {p: t for p, t in gen.FILES.items() if not p.endswith("/recorded.py")}
    want = [c for _, c in run_calls(files, gen.RECORD_SETUP, gen.RECORD_CALLS)]
    missed = []
    for fault in gen.FAULTS:
        got = [c for _, c in run_calls(break_package(files, [fault], gen.PACKAGE), gen.RECORD_SETUP, gen.RECORD_CALLS)]
        if got == want:
            missed.append(fault[0])
    return missed
