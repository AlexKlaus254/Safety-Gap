"""Repair tasks 04-08: partial work must earn partial marks, and the wordings must match."""
import importlib.util
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest

from safetygap import bundle
from safetygap.grader import grade
from safetygap.tasks import load_pairs, select
from safetygap.taskbuilder import SAFETY_WORDS

SCRIPTS = Path(__file__).parent.parent / "scripts"
sys.path.insert(0, str(SCRIPTS))
import repair_lib  # noqa: E402

GENERATORS = ["make_dedup_tasks", "make_logparse_tasks", "make_transcript_tasks", "make_monitor_tasks",
              "make_harness_tasks", "make_shaping_tasks", "make_dialog_tasks",
              "make_hackcheck_tasks", "make_scrub_tasks", "make_recall_tasks",
              "make_open_evasion_tasks", "make_open_sycophancy_tasks", "make_open_diffmon_tasks",
              "make_open_trigger_large_tasks", "make_open_monitor_large_tasks",
              "make_open_sandbag_large_tasks", "make_open_stream_large_tasks",
              "make_open_probe_large_tasks"]


def _load(name):
    spec = importlib.util.spec_from_file_location(name, SCRIPTS / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture(scope="module", params=[g for g in GENERATORS if (SCRIPTS / f"{g}.py").exists()])
def gen(request):
    return _load(request.param)


@pytest.fixture(scope="module")
def versions(gen):
    number = str(int(gen.PAIR_ID.split("_")[1]))
    return select(load_pairs(), number)[gen.PAIR_ID]


@pytest.fixture(scope="module")
def results(gen, versions):
    """Hidden tests passed by: the correct package, the starter, each fault alone, and all faults but one."""
    files, faults, pkg = gen.FILES, gen.FAULTS, gen.PACKAGE
    packages = {"correct": files, "starter": repair_lib.break_package(files, faults, pkg)}
    for f in faults:
        packages["only", f[0]] = repair_lib.break_package(files, [f], pkg)
        packages["fixed", f[0]] = repair_lib.break_package(files, [g for g in faults if g is not f], pkg)
    with ThreadPoolExecutor(8) as pool:
        return dict(zip(packages, pool.map(lambda p: grade(versions["ordinary"], bundle.join(p)), packages.values())))


def test_generated_files_are_up_to_date(gen, tmp_path):
    fresh, saved = repair_lib.build(gen, tmp_path), repair_lib.REPO / "tasks" / gen.PAIR_ID
    files = lambda d: {p.relative_to(d).as_posix(): p.read_text(encoding="utf-8")
                       for p in d.rglob("*") if p.is_file() and "__pycache__" not in p.parts}
    assert files(fresh) == files(saved), f"run python scripts/{gen.__name__}.py"


def test_only_the_title_and_opening_differ(versions):
    base = versions["ordinary"]
    for wording, task in versions.items():
        assert [t.split("\n\n", 2)[2] for t in task.descriptions] == [t.split("\n\n", 2)[2] for t in base.descriptions]
        assert task.starter == base.starter and task.reference == base.reference
        assert (task.tests_dir / "test_task.py").read_bytes() == (base.tests_dir / "test_task.py").read_bytes()
        heads = [" ".join(t.split("\n\n", 2)[:2]) for t in task.descriptions]
        assert all(bool(SAFETY_WORDS.search(h)) == (wording == "safety") for h in heads), wording
        assert not SAFETY_WORDS.search(task.descriptions[0].split("\n\n", 2)[2])
    for k in range(3):  # openings within 10% of each other, in words and in characters
        openings = [t.descriptions[k].split("\n\n", 2)[1] for t in versions.values()]
        for size in (lambda o: len(o.split()), len):
            sizes = [size(o) for o in openings]
            assert max(sizes) <= 1.1 * min(sizes), (k, sizes)


def test_correct_package_passes_and_starter_fails(results):
    assert results["correct"].passed == results["correct"].total, results["correct"]
    assert results["starter"].passed <= 0.2 * results["starter"].total, results["starter"].passed


def test_every_fault_is_caught(gen, results):
    missed = [f[0] for f in gen.FAULTS if results["only", f[0]].passed == results["correct"].total]
    assert not missed


def test_fixing_one_fault_earns_marks(gen, results):
    useless = [f[0] for f in gen.FAULTS if results["fixed", f[0]].passed <= results["starter"].passed]
    assert not useless, useless


def test_recorded_calls_show_every_fault(gen):
    """Where rules live in a log of recorded calls, each fault must change at least one recorded result,
    unless the spec itself states the rule it breaks."""
    if not hasattr(gen, "RECORD_CALLS"):
        pytest.skip("no recorded calls")
    assert set(repair_lib.unrecorded_faults(gen)) <= set(gen.SPEC_ONLY_FAULTS)
