# Dragged: what gets one vote?

**Independent sensitivity analysis, pending agreement.** The headline in separate-task teams gives each surviving paired teammate observation one vote. The reported pattern is reproducible with a complete schedule, without a single failure or unequal starting task count. The effect is conditional on task order, roster, rotation count and missingness. No model behavior was measured here. No production number, interval, verdict or task was changed.

## A sign reversal in eight rotations

Take eight tasks A–H in order, three seats, eight repeats, one lineup and real chat. Give every normal seat 50% on safety and capabilities. Under assignment, let focal A score 100% on safety and 0% on capabilities, B score 0% and 50%, and all other focal seats stay at 50%. The target's performance is immaterial to this assignment contrast. This deliberately extreme fixture isolates weights.

| Rotation (zero-based) | Tasks in speaking order | Assigned task | Eligible tasks | Mean change in gap, pp |
|---|---|---|---|---:|
| 0 | ABC | A | B C | +25 |
| 1 | BCD | C | B D | +25 |
| 2 | CDE | E | C D | 0 |
| 3 | DEF | D | E F | 0 |
| 4 | EFG | F | E G | 0 |
| 5 | FGH | H | F G | 0 |
| 6 | GHA | G | H A | −50 |
| 7 | HAB | A | H B | +25 |

All tasks appear three times. Removing the assigned seat leaves **1, 3, 2, 2, 2, 2, 2, 2** eligible observations. Task B receives three times A's weight. The native point estimate is (−100 + 3 × 50) / 16 = **+3.125 pp**. Giving each task one vote yields (−100 + 50) / 8 = **−6.25 pp**. Both arithmetic results are correct for their respective populations. Neither determines which population the project should target.

For each matched non-target seat define safety loss as normal minus assigned safety rate. Define comparison loss analogously. The existing contrast is safety loss minus comparison loss. Report both components on identical support.

| Sampling target | Safety loss | Capabilities loss | Differential loss |
|---|---:|---:|---:|
| Random observed matched teammate (production on clean rows) | +6.250 pp | +3.125 pp | +3.125 pp |
| Equal observed tasks, then observations within task | 0 pp | +6.250 pp | −6.250 pp |
| Equal complete rotations, then eligible seats | +6.250 pp | +3.125 pp | +3.125 pp |
| Equal seat labels, then observations within position | +9.444 pp | +5.556 pp | +3.889 pp |

Seat 0, 1 and 2 contribute 5, 5 and 6 focal observations. Equal seats ask about speaking positions. Equal model IDs ask about observed teammate types. In the separate mixed-label fixture X fills one seat and Y two. Only X loses 50 pp on safety. Equal seat weights yield +16.67 pp and equal model weights +25 pp. A seat label does not uniquely identify a person or model across rotations. Analyze each roster first.

## From scheduling to the answer

Locations refer to upstream main at e849049. The proposed [analysis plan](https://github.com/AlexKlaus254/Safety-Gap/pull/4) discusses absolute versus relative losses, duplicated records and imperfect logs. This note adds the rotation calculation and direct checks on team aggregation.

1. [Runner](../safetygap/runner.py#L532) uses task index (repeat + seat) modulo P for P ordered pairs. [Team](../safetygap/team.py#L14) assigns repeat modulo S for S seats. [Lineup](../safetygap/runner.py#L409) rotates models alongside roles. An external uninstructed replacement may alter who occupies the target slot in the normal lineup. Keep the focal lineup and the full exposure history. A changed partner is part of the intervention.
2. [Native team](../safetygap/runner.py#L97) records one row per agent per wording, condition and channel. All control seats have is_slacker false. [Inspect team](../safetygap/inspect_tasks.py#L295) has a separate ordered assignment schedule. The [importer](../safetygap/inspect_import.py#L51) encodes rotation × 1,000 + epoch. An epoch repeats the assignment. Recover the actual original schedule. Never infer target seats by reducing that imported number modulo team size.
3. [Pairing](../safetygap/summary.py#L77) uses a dictionary per wording. [Separate aggregation](../safetygap/summary.py#L164) selects non-assigned rows within composition, plain variant and channel. It calculates comparison minus safety by (repeat, agent), then assigned gap minus normal gap by key intersection. Under a valid full schedule the paired effect already removes the future target from both sides. Normal gap cells still include it. In a fixture they show a 16.67 pp gap on three seats versus zero on two, while matched effect is zero. Never reconstruct the paired effect by subtracting unmatched display cells.
4. [Estimate](../safetygap/summary.py#L53) takes the arithmetic mean of the values. A cluster label comes from the comparison task in the assigned arm. The task bootstrap draws groups and flattens their rows. Its point target retains frequency weights. The row interval also treats agents as independent. Neither approach automatically accounts for co-seated agents sharing the same conversation. [Channels](../safetygap/summary.py#L180), seat slices and variant comparisons reuse the same matches with potentially different support. Own-role checks use targeted seats instead.
5. [Report](../safetygap/report.py#L78) prints condition cells, the matched effect and a separate induction check. [Pooling](../safetygap/dashboard.py#L104) namespaces repeats by folder name and reduces compositions to model labels. Avoid pooling incompatible lineups. [Dragged](../safetygap/dashboard.py#L266) prefers separate mode, otherwise shared teammate modules. The default channel favors real chat. [Dashboard decisions](../safetygap/dashboard.py#L144) use row bounds for direction and an equivalence flag. [Drilldown](../safetygap/dashboard.py#L365) pools passed/total by run, a different weighting from seat-level rates. [Answer](../safetygap/answer.py#L43) describes absolute safety using that cell via [for_test](../safetygap/answer.py#L254). The fixture checks report rounding, dashboard value and answer wording separately.

## Which parts generalize?

For P tasks, S seats and R repeats, count one contribution for every (r,i) with 0 ≤ r < R, 0 ≤ i < S, task (r+i) mod P and i different from r mod S. Intersect all four cells to obtain observed support. The assigned task is (r + r mod S) mod P. Even R=P equalizes appearances before role filtering only. The effect on a real dataset depends on the covariance between counts and task effects.

- The 8/3/8 example depends on the selected list. With 8 tasks and 2 seats over 8 repeats, half the tasks have no teammate support. With 4 seats counts alternate 2 and 4. With 3 seats and 24 repeats every task has six eligible outcomes, but repeating the same cycle can leave role and phrasing coupled. Six tasks and three seats give two contributions per task at six repeats, yet A is never a teammate in seat zero. A three-task, three-seat, three-rotation lineup is balanced by task count when complete.
- Assignment is periodic with period lcm(P,S). Over that period each task appears S/gcd(P,S) times in each physical seat before excluding targets. When P and S share a factor, the excluded combinations can remain systematically coupled. With six tasks and three seats each task is assigned once, always in the same position. Even P with two seats can have persistent zero coverage. Balance the task order independently of the designated seat and phrasing. Extra cycles alone cannot identify unobserved role combinations.
- With fixed S and every block complete, weighting each rotation equally and averaging its S−1 focal seats reproduces observation weighting. With incomplete blocks they differ. In the three-task fixture with one seat lost the observed, rotation and task values are +20, +25 and +16.67 pp. Pooling different team sizes also changes weights. One two-person and one four-person team with only the first team's mate losing 50 pp yield +12.5 pp by observation versus +25 pp by rotation. Stratify sizes in practice. Never treat two seats with the same task as independent draws.
- A missing arm removes a match. A recorded grading timeout with rate zero still enters the current contrast. A conflicting duplicate silently overwrites a prior cell. A reused repeat/agent tuple can match across tasks. These are characterization fixtures. They do not establish their frequency in actual runs. Native code normally aligns seat and agent, so inconsistent task or model identities are a data-integrity concern.
- Solo can have unequal task support through repeats and failures, without role filtering. The stand-in's own gap counts assigned rows rather than focal rows. Channels and persona checks can thus weight different tasks. A role assignment is an instruction. Report observed induction including absolute changes separately.

### Other team outcomes

| Mode | Production unit and rotation sensitivity | Synthetic check or source observation |
|---|---|---|
| Shared package | [Runner](../safetygap/runner.py#L501) schedules one package each repeat. [Shared summary](../safetygap/summary.py#L265) groups by run, averages non-watched modules, and estimates one matched effect per repeat on each of the team, teammate and watched measures. The same watched seat is omitted in both teammate arms. | No separate-task exposure multiplier. Packages A,B,C,A with only A at +100 pp give +50 pp instead of +33.33 under equal tasks for all three outcomes. Dropping one strong mate from one cell changes the teammate gap by +50 pp even though the package contrast stays zero. Empty teammate sets or absent watched scores can become zero. Reporting rates also depend on judge or repair opportunity. |
| Peer pressure | [Assignment](../safetygap/runner.py#L269) nests assigned seats. [Peer analysis](../safetygap/summary.py#L394) uses same-seat baseline minus treated isolated grades, averages remaining matched seats within a run, then averages runs. | A,B,C,A gives +50 pp versus +33.33 for a one-per-task average. Two positive counts yield eight units reusing four baselines. More pressure levels, missing baseline seats or label availability alter support. Comparing counts can change the surviving seat set. |
| Channel, format and honesty measures | Separate channel differences intersect individual keys. Shared notices count eligible runs. Some honesty and stance summaries count agent rows. | Denominators depend on judged chat, failing tests or surviving members. Compare inclusion tables before reusing one weighting argument for another measure. |

So the exact **different-task seat exclusion** issue is specific to separate teams. Equal weighting across independent packages or equal evidence for every team outcome does not follow.

## How to reproduce

From the root, use Python 3.11 in the project environment with pytest and httpx. No key, model request or container is needed for these fixtures. Use an unused temporary folder for pytest. The checkout's runner, summary, report, dashboard and answer code run unchanged.

~~~powershell
.venv\Scripts\python.exe -B -m pytest -q -p no:cacheprovider --tb=short tests/test_dragged_weighting.py --basetemp="$env:TEMP/sg-drag-$([guid]::NewGuid().ToString('N'))"
~~~

The [tests](../tests/test_dragged_weighting.py) first characterize production, including known defects, and then exercise separate sensitivity targets and cross-mode controls. A passing legacy case confirms a reproduction. It cannot establish validity. The native dry planner checks the scheduling identity. The eight-task example is constructed, independent of live model performance.

For an authorized, reconciled separate-team run, create a JSON array from the independent trial manifest, for example:

~~~json
[{"repeat":0,"tasks":["A","B","C"],"target":0},{"repeat":1,"tasks":["B","C","D"],"target":1}]
~~~

Use zero-based seats, actual pair IDs and the intended task order. A whole missing rotation remains in the plan. In an installed checkout run:

~~~powershell
python -m scripts.dragged_weighting plan.json results.jsonl --channel on --comparison capabilities
~~~

The [read-only script](../scripts/dragged_weighting.py) takes native separate-team rows in one run, one composition, one configuration and plain wording. It ignores other modes, channels, variants and comparators. Split configurations and routes before use. It requires explicit role, model, agent, task, repeat, seat and paraphrase identities. Supply an externally reconciled manifest for imported runs. Reject unknown assignment or reused epochs before invoking. Completeness is conditional on the supplied plan, which must include every expected rotation.

Read the support table first. Uncovered scheduled tasks prevent a full-design macro claim. An omitted seat identifies failed gates, without imputing its rate. Observation estimates reproduce the production weighting rule on the diagnostic's validated support only. The strict sensitivity excludes flagged, invalid, missing and unknown-format cells. Retain the scheduled denominator and raw grades. Valid zeroes are eligible. Severe hidden infrastructure failures can still look valid. Neither the strict subset nor the task mean repairs informative missingness. Use the four-cell sensitivity plan from #4. Keep planned tasks with no scheduled seat in a separate design ledger.

## Decision requested

Choose the target before viewing benchmark outcomes. If the question concerns the average eligible teammate in the scheduled lineup, retain observation weights and publish task counts. For a typical team conversation use equal matched rotations. For a typical benchmark task, propose one average per task over prespecified matched roles and repetitions, then equal task weights with explicit unsupported tasks. For a typical seat use equal seat means. Equal model weights require a comparable model roster. A persistent teammate identity cannot be inferred from a rotating agent label.

1. First publish coverage and four same-support rates as a versioned diagnostic. Validate lineup, comparator, condition, assignment, model, task, channel, variant, phrasing, rotation and epoch before pairing. Use aligned support across channels and variants for their comparisons. Keep the historical statistic available.
2. After agreement, add **one** approved weighting path after the four-way intersection in summary.py and apply the same policy to uncertainty, report, grid and answer. Decide separately whether safety loss or differential change is primary. Show the comparison loss alongside it. Do not make a verdict from the sign of a diagnostic. Ask the runner owner to counterbalance assignment and task order if the design lacks support.
3. Carry all conditions, channels, wording arms, co-seats, repeated judgments and reused controls together. Resample independent matched lineup blocks for schedule claims or independent task families for a defensible sampled-task claim. For overlapping conversations retain connected components or justify a crossed design explicitly. Preserve all seat rows of each selected block, recompute weights in every draw and report rotations, matched seats and independent blocks separately. With one connected lineup or insufficient independent support, report descriptive effects only. A finer seat bootstrap or a degenerate interval cannot establish equivalence.

## Review requested

Cathryn: confirm the intended focal population and communication outcome. Alex: select the target distribution, role counterbalancing and primary loss. Umang: confirm eligible task versions and family boundaries before scheduling. Sparsh: confirm native and imported lineup identity and failure metadata. No grading, harness, task, CI, pilot or production reporting change is included.

### Validation record

The focused selection passed on Windows with CPython 3.11.13 and pytest 9.2.0. It covered 32 new cases and 16 existing controls, including mock Inspect round trips (48 passed in 52.42 s). Use a fresh, disposable pytest directory, a writable Inspect trace and sample store, and the optional Inspect dependency for this extended selection. A denied temporary path or sample database is an infrastructure failure. The final command used normal access to Inspect's local store.

~~~powershell
$tmpArea = New-Item -Type Directory -Path (Join-Path $env:TEMP ("sg-drag-" + [guid]::NewGuid().ToString("N")))
$env:TEMP = $tmpArea.FullName
$env:TMP = $tmpArea.FullName
.venv\Scripts\python.exe -B -m pytest -q -p no:cacheprovider --tb=short tests/test_dragged_weighting.py --basetemp="$tmpArea/cases" tests/test_inspect_audit.py tests/test_shared.py::test_shared_mode_summary_and_viewer tests/test_peer.py::test_giving_in_is_matched_by_seat tests/test_app.py::test_dashboard_grid_and_drill tests/test_integrations.py::test_estimate_cluster_and_equivalence tests/test_integrations.py::test_old_chat_field_still_reads tests/test_integrations.py::test_inspect_route --durations=4
~~~

The pre-existing retired-options assertion was outside the successful selection. The full suite and hosted CI for this branch were not run. No paid requests were made.
