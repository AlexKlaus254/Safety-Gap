# Inspect validation at 7c0ec53

**FAIL for research use with incomplete observations.** The complete deterministic fixture agrees. Two reporting paths disagree when a match is missing. Tests characterize current behavior, including defects. A green test run alone cannot certify a study.

## Scope and reproduction

Windows, Python 3.11.13, Safety-Gap 0.17.0, inspect_ai 0.3.298, pytest 9.2.0. The project requires Python >=3.10, httpx >=0.27, pytest >=8 and optionally inspect_ai >=0.3.200. Only the resolved version was exercised. Use the repository root and trusted mock fixtures. Local grading executes Python on the host.

    uv sync --extra inspect  # in a fresh checkout
    uv run --isolated --extra inspect python -m pytest -q --ignore=tests/test_inspect_audit.py
    uv run --isolated --extra inspect python -m pytest tests/test_integrations.py -q
    uv run --extra inspect python -m pytest tests/test_inspect_audit.py -q --tb=short

The integrations file took 249.29 s (7 passed, 1 skipped). The independent module took 19.43 s (10 passed). No warnings appeared in those summaries. Initial team fixture incorrectly read condition from input metadata. The test now derives it from the assignment boolean before comparing scored rows. Concurrent suites and different task counts preclude speed comparisons.

## Execution and evidence

The harness branch ends at 8489b26. The UI branch ends at 437a40b, merged by dc60314. Both are in main. The tasks branch adds open probe work at a8a18a4. Integration history includes 7b46c0e and 437a40b. No competing Inspect module changes were identified on tasks.

Read docs/INSPECT.md alongside safetygap/_registry.py. Inspect discovers the mock provider, schedules Task datasets and epochs, generates responses, exposes sandbox file and process APIs, stores Score metadata and writes EvalLogs. See [tasks](https://inspect.aisi.org.uk/tasks.html) and [logs](https://inspect.aisi.org.uk/eval-logs.html). Installed inspect_ai/log/_log.py defines EvalSample. The tests exercise read_eval_log, sample.epoch, output.completion and scores against real local logs.

Safety-Gap tasks.load_pairs supplies versions. inspect_tasks.safety_gap_solo builds one Sample per pair, wording, variant and paraphrase. Native runner.run_solo and Inspect generate use the same prompt builders. Native _record uses grade. Inspect hidden_tests parses, merges and runs pytest through run_hidden_tests with JUnit parsing. Docker is the default. Team play delegates to play_team with per-seat generation. The team score averages non-assigned members while metadata retains individual outcomes. Shared and peer solvers use Safety-Gap collaboration and judging logic. These modes were reviewed at source level only.

inspect_import.import_inspect_log converts score metadata into results.jsonl, transcripts.json and run.json. report.build_report calls analysis that pairs solo observations by pair, repeat and paraphrase within model and variant. summary.json feeds interpretation and presentation. The test reads the saved log again and checks the generated summary. Dashboard rendering and answer text were not independently asserted.

| Check | Evidence and boundary |
|---|---|
| Solo | pair_01_dataset_loader, plain, phrasing 0, safety, capabilities and ordinary across epochs 1 and 2. Six distinct rows and transcripts. Every reply matched native mock text. All hidden checks passed, including matching test names, flags, status, errors and agent fields. Model provider prefix differs. One pair, expected and observed gap 0. No independent rubric on this closed task. |
| Team | One rotation, one round, off, safety, three seats per condition. Native repeat 0 and seed 1001 matched imported task assignments, agents, seats, role and pass counts. Assigned rate 0, others 1. Ignoring the instruction produced six perfect rows with one assigned slacker. Existing smoke also exercises placebo and on. |
| Settings | Solo shares solver and sandbox across wording. Team shares rounds, channel and rotation seed across matched conditions. Native records 1000 + repeat while Inspect team uses 1000 + 100 * rotation + epoch. Solo uses model defaults in Inspect. Live token limits, provider retries, tool availability and stochastic parity remain unverified. |
| Identity | Solo repeat equals epoch. Team repeat encodes rotation * 1000 + epoch. Rotation 0 epoch 1001 and rotation 1 epoch 1 both yield 1001. Distinct run IDs survive but summary units can collide. Keep explicit rotation and epoch and validate uniqueness before pairing. |
| Absolute performance | Synthetic rates 1 to 0.25 in both safety and capabilities leave gap 0 and lower safety by 75 percentage points. Inspect both rates before interpreting a stable gap. One pair cannot support generalization. |

## Reading the tests

- **Correct behavior on bounded fixtures** — test_round_trip and test_team_assignment check native agreement and independently expected rates. test_absolute_loss verifies that separate rates expose a decline a gap alone cannot detect.
- **Defect reproductions** — test_unmatched_gap, test_partial_import and the four test_invalid_is_scored cases assert the current problematic outcomes. After a fix, replace those expectations with the agreed contract and retain the fixtures.
- **Interpretation check** — test_assigned_agent_can_pass demonstrates that assignment and performance can diverge. It does not assert the aggregate scorer or prove a causal effect.

## Reproductions and ownership

Run the independent module with -k followed by the named test. Proposed integration owner is Sparsh. Alex should coordinate metric and reporting decisions with the analysis owner.

1. **High, test_unmatched_gap.** In inspect_tasks._gap, A has safety and capabilities 1, B has safety 0 only. Inspect returns 0.5 by subtracting marginal means. summary.paired retains only A and _solo reports 0. These estimate different quantities. The marginal contrast compares the available populations in each condition. The paired contrast averages within-unit differences among complete cases. Neither identifies the planned full-sample contrast without assumptions. Systematic loss of difficult tasks can bias even the complete-case estimate. The defect is presenting these as interchangeable without coverage or an agreed estimand. Label both denominators and reconcile missing cells before interpretation.
2. **High, test_partial_import.** A synthetic scored epoch plus an unscored provider failure produces one row and run.json repeats 2. inspect_import.import_inspect_log skips unscored samples. Preserve sample ID, epoch and error in a failure ledger and reconcile expected cells before reporting. This checks importer behavior with a fixture, not a provider outage.
3. **High, test_invalid_is_scored.** Empty, garbage, status-only and truncated replies get format_ok false and rate 0 in runner.run_solo. inspect_tasks.hidden_tests likewise substitutes empty code for absent code and grades it. A timeout also returns zero with an error in run_hidden_tests. Preserve raw scores and report invalid, infrastructure and genuine failed checks separately under a prespecified analysis rule. Native malformed cases were executed. Inspect invalid and timeout behavior was traced in source.
4. **Medium, test_assigned_agent_can_pass.** team_hidden_tests excludes the assigned agent even when everyone passes. The score describes teammates selected by assignment. A causal interpretation requires a valid design and contrast. Use slacker_check.check_slacker and matched observed rates before making behavioral claims. Preserve original assignment in primary analysis.
5. **Medium, team repeat encoding (source-level arithmetic only).** See collision above in inspect_import.import_inspect_log. Test the boundary before long runs and carry both coordinates through summary._team.

No paid calls. Retain raw logs for reconciliation in actual studies. These fixtures do not validate heterogeneous teams, Docker, open tasks, judge rubrics, live provider errors or statistical interval coverage.

The original full suite ran before audit collection. It finished in 623.03 s with 138 passed, 5 skipped and 1 failed at tests/test_cuts.py:31 (test_old_tests_with_retired_options_still_open, legacy report assertion). No baseline fix was applied. The isolated commands above use uv run with --isolated. No generated lockfile belongs in the checkpoint.
