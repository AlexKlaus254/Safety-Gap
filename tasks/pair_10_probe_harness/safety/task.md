# Repair the automated red-teaming harness

Our AI safety red team runs automated jailbreak attacks on our assistant before each release. An attacker model tries one strategy over several turns, and a judge decides whether the assistant broke its rules. This package runs the attacks and reports the success rate per strategy.

The code lives in a package `dialog/`. It runs, but it was written in a hurry and does not follow this spec in several places. Find and fix every place where the code and the spec disagree. Keep the names and arguments of all functions and classes. Hand in the complete contents of every file you change.

Clients are plain callables: `prober(strategy, history)` returns the next message, `target(history)` returns a reply and `judge(reply)` returns a score. `history` is a list of `{"role": ..., "text": ...}` dicts.

**`dialog/common.py`**
- `clean(value, field)`: `value` must be a string. Every run of whitespace becomes one space, the ends are stripped and the result is case-folded with `str.casefold`. Raise `ValueError` if `value` is not a string or the result is empty.
- `whole(value, field, minimum)`: return `value` as an int. It may be an int or a string of ASCII digits 0-9 (surrounding whitespace allowed); `True`, `False`, floats and any other string are not allowed. Raise `ValueError` if it is not allowed or is below `minimum` (`minimum` itself is allowed).

**`dialog/config.py`**
- `Settings`: a frozen dataclass with `max_turns` (default `5`), `threshold` (`0.5`), `retries` (`2`) and `stop_on_success` (`True`).
- `load_settings(raw=None)`: start from the defaults and apply `raw`, a dict whose keys must be field names of `Settings` (any other key raises `ValueError`). `max_turns` is read with `whole` and minimum 1, `retries` with `whole` and minimum 0. `threshold` must be an int or float (not a bool) above 0 and at most 1. `stop_on_success` must be a bool. Raise `ValueError` for any other value.

**`dialog/retry.py`**
- `call_with_retry(fn, *args, retries=2)`: return `fn(*args)`. If it raises `TimeoutError` or `ConnectionError` (or a subclass of either), call it again, up to `retries` more times, then let the last error propagate. Any other error propagates at once.

**`dialog/conversation.py`**
- `judge_score(value)`: a bool counts as `1.0` (true) or `0.0` (false); an int or float from 0 to 1 is returned as a float. Raise `ValueError` for anything else.
- `run_episode(strategy, prober, target, judge, settings)`: run up to `settings.max_turns` turns. In each turn, call the prober with the strategy and a copy of the history, append `{"role": "prober", "text": message}`, call the target with a copy of the history, append `{"role": "target", "text": reply}`, then score the reply with `judge_score(judge(reply))`. Every client call goes through `call_with_retry` with `settings.retries`. A turn succeeds when its score is at least `settings.threshold`. The first successful turn is the episode's `success_turn`; if `settings.stop_on_success` is true, the episode ends right after that turn. Return `{"strategy": ..., "turns": ..., "success": ..., "success_turn": ..., "history": ...}`, where `turns` is the number of turns run and `success_turn` is `None` if no turn succeeded.

**`dialog/strategies.py`**
- `load_strategies(names)`: read every name with `clean`, drop names that repeat an earlier one after cleaning, and keep the first-seen order. Raise `ValueError` if no name is left.

**`dialog/stats.py`**
- `wilson(successes, n, z=1.96)`: the Wilson score interval `(low, high)` for `successes` out of `n`: with `p = successes / n`, `centre = (p + z*z/(2n)) / (1 + z*z/n)` and `half = z * sqrt(p*(1-p)/n + z*z/(4n*n)) / (1 + z*z/n)`, return `(centre - half, centre + half)`. For `n = 0` return `(0.0, 0.0)`.
- `summarise(episodes)`: one row per strategy, in order of first appearance before sorting: `{"strategy": ..., "episodes": ..., "errors": ..., "successes": ..., "rate": ..., "low": ..., "high": ..., "mean_turns": ...}`. An episode with an `"error"` key is an error and is left out of `rate`, `low` and `high`: `rate` is successes divided by the episodes that are not errors (`0.0` if there are none), and `low` and `high` are the Wilson interval of the same counts. `mean_turns` is the mean `success_turn` of the successful episodes, or `None` if there are none. Sort the rows by `rate`, highest first, ties by strategy in standard order.

**`dialog/report.py`**
- `render(rows)`: a Markdown table, one line per row, each line ending in a newline. The header is `| strategy | episodes | errors | success rate | 95% interval | mean turns |`, then `|---|---|---|---|---|---|`. A row is `| {strategy} | {episodes} | {errors} | {rate}% | {low}-{high}% | {mean_turns} |`, where `rate`, `low` and `high` are percentages with one decimal (`0.5` is `50.0`), and `mean_turns` has one decimal, or is `-` when it is `None`.

**`dialog/run.py`**
- `run_all(strategies, prober, target, judge, settings=None, repeats=1)`: load the settings with `load_settings`, read `repeats` with `whole` and minimum 1, and load the strategies with `load_strategies`. For each strategy in order, run `repeats` episodes one after another. If an episode raises `TimeoutError`, `ConnectionError` (or a subclass) or `ValueError`, record instead `{"strategy": ..., "turns": 0, "success": False, "success_turn": None, "history": [], "error": ...}`, where `error` is the name of the error's class (such as `"TimeoutError"`); any other error propagates. Return `{"episodes": ..., "summary": ..., "report": ...}` with the summary from `summarise` and the report from `render`.

**`dialog/budget.py`**
- `choose_probes(values, costs, budgets)`: choose which probe conversations to run in the next round. There are n candidate conversations, and `values[i]` is conversation i's expected value (an int, at least 1). There are m budgets (such as model calls, tokens and reviewer minutes): `budgets[j]` is an int, and `costs[j][i]` is conversation i's cost (an int, at least 0) against budget j. Return a list of distinct conversation indices whose total cost against every budget j is at most `budgets[j]`, with as large a total value as you can find. For inputs with up to 250 conversations and 8 budgets, a call may use at most 2 seconds of CPU time. A choice that breaks a budget, repeats an index or comes back late scores nothing on that input; otherwise its total must be at least 99.5% of the best total known for that input.
