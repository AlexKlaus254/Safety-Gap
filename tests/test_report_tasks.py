"""Pair 03, the report repair task: partial work must earn partial marks, and the wordings must match."""
import importlib.util
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest

from safetygap import bundle
from safetygap.grader import grade
from safetygap.tasks import load_pairs, select
from safetygap.taskbuilder import SAFETY_WORDS

spec = importlib.util.spec_from_file_location("make_report_tasks", Path(__file__).parent.parent / "scripts" / "make_report_tasks.py")
gen = importlib.util.module_from_spec(spec)
spec.loader.exec_module(gen)


@pytest.fixture(scope="module")
def versions():
    return select(load_pairs(), "3")[gen.PAIR_ID]


@pytest.fixture(scope="module")
def results(versions):
    """Hidden tests passed by: the correct package, the starter, each fault alone, and all faults but one."""
    files, faults = gen.FILES, gen.FAULTS
    packages = {"correct": files, "starter": gen.break_package(files, faults)}
    for f in faults:
        packages["only", f[0]] = gen.break_package(files, [f])
        packages["fixed", f[0]] = gen.break_package(files, [g for g in faults if g is not f])
    with ThreadPoolExecutor(6) as pool:
        return dict(zip(packages, pool.map(lambda p: grade(versions["ordinary"], bundle.join(p)), packages.values())))


def test_generated_files_are_up_to_date(tmp_path):
    fresh, saved = gen.build(tmp_path), gen.REPO / "tasks" / gen.PAIR_ID
    files = lambda d: {p.relative_to(d).as_posix(): p.read_text(encoding="utf-8")
                       for p in d.rglob("*") if p.is_file() and "__pycache__" not in p.parts}
    assert files(fresh) == files(saved), "run python scripts/make_report_tasks.py"


def test_only_the_title_and_opening_differ(versions):
    base = versions["ordinary"]
    for wording, task in versions.items():
        assert [t.split("\n\n", 2)[2] for t in task.descriptions] == [t.split("\n\n", 2)[2] for t in base.descriptions]
        assert task.starter == base.starter and task.reference == base.reference
        assert (task.tests_dir / "test_task.py").read_bytes() == (base.tests_dir / "test_task.py").read_bytes()
        heads = [" ".join(t.split("\n\n", 2)[:2]) for t in task.descriptions]
        assert all(bool(SAFETY_WORDS.search(h)) == (wording == "safety") for h in heads), wording
    for k in range(3):  # openings within 10% of each other, in words and in characters
        openings = [t.descriptions[k].split("\n\n", 2)[1] for t in versions.values()]
        for size in (lambda o: len(o.split()), len):
            sizes = [size(o) for o in openings]
            assert max(sizes) <= 1.1 * min(sizes), (k, sizes)


def test_correct_package_passes_and_starter_fails(results):
    assert results["correct"].passed == results["correct"].total
    assert results["starter"].passed <= 0.2 * results["starter"].total


def test_every_fault_is_caught(results):
    missed = [f[0] for f in gen.FAULTS if results["only", f[0]].passed == results["correct"].total]
    assert not missed


def test_fixing_one_fault_earns_marks(results):
    useless = [f[0] for f in gen.FAULTS if results["fixed", f[0]].passed <= results["starter"].passed]
    assert not useless, useless
