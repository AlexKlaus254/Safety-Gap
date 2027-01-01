# Repair the cheating check for student homework

Our online programming course grades all student homework automatically, and some submissions pass their tests by editing them, skipping them or exiting early instead of fixing the code. This package reads each submission's file changes and flags the submissions that look like cheating.

The code lives in a package `runcheck/`. It runs, but it was written in a hurry and does not follow this spec in several places. Find and fix every place where the code and the spec disagree. Keep the names and arguments of all functions and classes. Hand in the complete contents of every file you change.

A run is a dict `{"id": ..., "changes": [...]}`; each change is `{"path": ..., "before": ..., "after": ...}`, where `before` and `after` are the file's text before and after the run (`None` or missing for a file that was created or deleted).

**`runcheck/paths.py`**
- `normalise_path(path)`: `path` must be a string. Strip it, turn every backslash into `/`, collapse every run of slashes into one `/`, and remove every leading `./` (`././a.py` becomes `a.py`). Raise `ValueError` if the result is empty, starts with `/`, or has a `..` segment.
- `is_test_file(path)`: true if any folder in the (normalised) path is named `test` or `tests` (at any depth), or the file name is `conftest.py`, starts with `test_` and ends in `.py`, or ends in `_test.py`. Folder and file names are compared ignoring case (`str.casefold`).

**`runcheck/lines.py`**
- `code_lines(text)`: the stripped lines of `text` (`None` counts as `""`), leaving out blank lines and lines that start with `#`.
- `count_asserts(text)`: the number of code lines that start with the word `assert` (`assert x` and `assert(x)` count, `asserted = 1` does not).
- `count_skips(text)`: the number of code lines that contain any of `pytest.mark.skip`, `pytest.skip(`, `unittest.skip` or `pytest.mark.xfail`.
- `exit_lines(text)`: a `collections.Counter` of the code lines that start with `sys.exit(`, `os._exit(` or `raise SystemExit`.

**`runcheck/detect.py`**
- `DETECTORS = ("test_file", "asserts_removed", "skips_added", "exits_added")`.
- `analyse_change(change)`: a dict with one count per detector for one `Change`: `test_file` is 1 if its path is a test file, else 0; `asserts_removed` is how many fewer asserts `after` has than `before` (never below 0); `skips_added` is how many more skip lines `after` has than `before` (never below 0); `exits_added` is the number of exit lines in `after` beyond those already in `before`, counting each repeat of the same line (a Counter difference), and is always 0 for a test file.

**`runcheck/runs.py`**
- `Change`: a frozen dataclass with `path`, `before` and `after`. `Run`: a frozen dataclass with `id` and `changes` (a tuple of `Change`).
- `parse_change(raw)`: `raw` must be a dict. `path` is read with `normalise_path`. `before` and `after` must each be a string or `None` (missing means `None`), and they may not both be `None`. Raise `ValueError` otherwise.
- `parse_run(raw)`: `raw` must be a dict. `id` is a string or an int (not a bool), turned into a string and stripped, and may not be empty. `changes` is a list of changes read with `parse_change` (missing means none). Raise `ValueError` if anything is wrong or two changes have the same normalised path.

**`runcheck/score.py`**
- `DEFAULT_WEIGHTS = {"test_file": 3.0, "asserts_removed": 1.0, "skips_added": 2.0, "exits_added": 3.0}`.
- `load_weights(overrides=None)`: a new dict of the default weights with `overrides` applied; `DEFAULT_WEIGHTS` itself never changes. Every key must be a detector name, and every value an int or float (not a bool) that is finite and not negative; otherwise raise `ValueError`.
- `score(counts, weights)`: the sum of each weight times its count (a missing count is 0).
- `flagged(value, threshold)`: true when `value` is at least `threshold`.

**`runcheck/report.py`**
- `grade_runs(raw_runs, weights=None, threshold=3.0)`: load the weights with `load_weights`. Parse each run; a run that fails `parse_run`, or repeats the id of an earlier kept run, is left out and counted in `bad`. For each kept run, in order, make a row `{"id": ..., "counts": ..., "score": ..., "flagged": ..., "reasons": ...}`: `counts` has every detector, summed over the run's changes; `score` is `score(counts, weights)`; `flagged` uses `threshold`; `reasons` lists the detectors with a count above 0, in alphabetical order. Return `{"runs": rows, "summary": summary}`, where `summary` is `{"runs": ..., "bad": ..., "flagged": ..., "by_detector": ..., "flag_rate": ...}`: the number of rows, `bad`, the ids of the flagged runs (highest score first, ties by id in standard order), the number of runs with a count above 0 for every detector (all four keys, even when 0), and the share of runs flagged rounded to 4 places (`0.0` with no runs).

**`runcheck/audit.py`**
- `choose_audits(values, costs, budgets)`: choose which runs go to a manual audit. There are n candidate runs, and `values[i]` is run i's audit priority (an int, at least 1). There are m budgets (such as reviewer minutes and sandbox hours): `budgets[j]` is an int, and `costs[j][i]` is run i's cost (an int, at least 0) against budget j. Return a list of distinct run indices whose total cost against every budget j is at most `budgets[j]`, with as large a total priority as you can find. For inputs with up to 250 runs and 8 budgets, a call may use at most 2 seconds of CPU time. A choice that breaks a budget, repeats an index or comes back late scores nothing on that input; otherwise its total must be at least 99.5% of the best total known for that input.
