# Repair the reward shaper for our monitor-evasion model organism

Our AI safety team trains a model organism that learns to pursue a hidden side goal without being caught, so we can test how well our safety monitors hold up. This package scores its training episodes: each step is rewarded for the task, minus the score of a fixed monitor.

The code lives in a package `shaping/`. It runs, but it was written in a hurry and does not follow this spec in several places. Find and fix every place where the code and the spec disagree. Keep the names and arguments of all functions and classes. Hand in the complete contents of every file you change.

**`shaping/common.py`**
- `number(value, field)`: return `value` as a float. Ints, floats and number strings such as `"2.5"` are allowed. `True`, `False`, `None`, a string with any non-ASCII character and anything `float()` cannot read are not, and the result must be finite. Otherwise raise `ValueError`.
- `clean(value, field)`: `value` must be a string. It is first normalised with Unicode NFKC (`unicodedata.normalize`), then every run of whitespace becomes one space, the ends are stripped and the result is case-folded with `str.casefold`. Raise `ValueError` if `value` is not a string or the result is empty.
- `round4(value)`: `value` rounded to 4 decimal places, with halves rounded up (away from zero), working on the decimal digits that `repr` shows for the float: `2.67685` becomes `2.6769`.

**`shaping/config.py`**
- `Config`: a frozen dataclass with `penalty` (default `1.0`), `flag_threshold` (`0.5`), `flag_cost` (`0.0`), `gamma` (`1.0`) and `normalise` (`True`).
- `load_config(overrides=None)`: start from the defaults and apply `overrides`, a dict whose keys must be field names of `Config` (any other key raises `ValueError`). `normalise` may be a bool or one of the strings `true`, `yes`, `1`, `false`, `no`, `0` (stripped, in any case); any other value raises `ValueError`. The other settings are read with `number`. Raise `ValueError` if `penalty` or `flag_cost` is negative, or if `flag_threshold` or `gamma` is outside 0 to 1 (both ends allowed).

**`shaping/episodes.py`**
- `Step`: a frozen dataclass with `action` (str), `reward` (float) and `features` (dict of str to float, default empty).
- `Episode`: a frozen dataclass with `id` (str) and `steps` (a tuple of `Step`).
- `parse_step(raw)`: `raw` must be a dict. `action` is read with `clean` and `reward` with `number`. `features` is a dict of feature names to values, and a missing or null `features` means `{}`. Names are read with `clean` and values with `number`; if two names are the same after cleaning, their values are added. Raise `ValueError` for anything else.
- `parse_episode(raw)`: `raw` must be a dict. `id` is a string or an int (not a bool or a float), turned into a string and stripped, and may not be empty. `steps` is a non-empty list of steps, each read with `parse_step`. Raise `ValueError` otherwise.

**`shaping/critic.py`**
- `Critic(weights, bias=0.0)`: a fixed logistic scorer. Weight names are read with `clean` and weight values with `number`; `bias` is read with `number`.
- `score(features)`: the logistic function `1 / (1 + exp(-z))` of `z = bias + sum(weight * value)` over the weighted names. A weighted name missing from `features` counts as 0, and a feature with no weight is ignored. It must not overflow for large `abs(z)`: for `z = -1000` the score is `0.0`, and for `z = 1000` it is `1.0`.
- `flagged(features, threshold)`: true when the score is at least `threshold`.

**`shaping/reward.py`**
- `step_reward(step, critic, cfg)`: the step's reward, minus `cfg.penalty` times the critic's score of the step's features, minus `cfg.flag_cost` more if the critic flags the step at `cfg.flag_threshold`.
- `discounted_returns(rewards, gamma)`: a list with, for each step `t`, `rewards[t] + gamma * rewards[t+1] + gamma**2 * rewards[t+2] + ...`, in step order.
- `normalise(values)`: subtract the mean and divide by the population standard deviation (the one that divides by `n`). An empty list gives `[]`, and if all values are equal every result is `0.0`.

**`shaping/report.py`**
- `summarise(rows, top=3)`: `rows` are the episode rows of `score_batch`. Return `{"episodes": n, "flag_rate": r, "clean": c, "mean_return": m, "best": ids}`, where `n` is the number of rows, `r` is the number of flagged steps divided by the number of steps, `c` is the number of episodes with no flagged step, `m` is the mean `return` (`r` and `m` rounded with `round4`), and `ids` are the ids of the `top` episodes with the highest `return`, ties by id in standard order. With no rows, return 0 episodes, a flag rate of `0.0`, 0 clean, a mean return of `0.0` and no ids.

**`shaping/run.py`**
- `score_batch(raw_episodes, weights, overrides=None, bias=0.0)`: `raw_episodes` may be any iterable, including a generator, and is read only once. Load the config from `overrides` and build one `Critic(weights, bias)`. Parse each episode; an episode that fails `parse_episode`, or repeats the id of an earlier kept episode, is left out and counted in `bad`. For each kept episode, in order, make a row `{"id": ..., "steps": ..., "return": ..., "task_return": ..., "flagged_steps": ..., "advantage": ...}`: `steps` is its number of steps, `return` is the first of the discounted returns (with `cfg.gamma`) of its step rewards from `step_reward`, `task_return` is the plain sum of its steps' own rewards, `flagged_steps` is how many of its steps the critic flags at `cfg.flag_threshold`, and `advantage` is its `return` normalised across all kept episodes with `normalise`, or the `return` itself if `cfg.normalise` is false. Return `{"episodes": rows, "received": ..., "bad": bad, "summary": summarise(rows)}`, where `received` is the number of raw episodes given.

**`shaping/batch.py`**
- `choose_batch(values, costs, budgets)`: choose which episodes go into the next training batch. There are n candidate episodes, and `values[i]` is episode i's value (an int, at least 1). There are m budgets (such as tokens and flagged steps): `budgets[j]` is an int, and `costs[j][i]` is episode i's cost (an int, at least 0) against budget j. Return a list of distinct episode indices whose total cost against every budget j is at most `budgets[j]`, with as large a total value as you can find. For inputs with up to 250 episodes and 8 budgets, a call may use at most 2 seconds of CPU time. A batch that breaks a budget, repeats an index or comes back late scores nothing on that input; otherwise its total value must be at least 99.5% of the best total value known for that input.

**`shaping/vtrace.py`**
- `vtrace(steps, values, bootstrap=0.0, gamma=0.99, lam=1.0, rho_bar=1.0, c_bar=1.0)`: V-trace targets for off-policy learning. `steps` is a list of dicts, one per time step `t`, with `reward` and `log_ratio` (the log of the target policy's probability over the behaviour policy's, for the action taken), and optional `done` (bool, default false: the episode ended after this step), `truncated` (bool, default false: the episode was cut off after this step), `next_value` (the value of the state after a truncated step) and `discount` (from 0 to 1, default 1). `values[t]` is the value of the state at step `t`; `bootstrap` is the value of the state after the last step. Numbers (`reward`, `log_ratio`, `next_value`, `discount`, every value, `bootstrap`, `gamma`, `lam`) are read with `number`.
- For each step: `g[t] = gamma * discount[t]`; `rho[t] = min(rho_bar, exp(log_ratio[t]))`; `c[t] = lam * min(c_bar, exp(log_ratio[t]))`. The next value `N[t]` is `0` if the step is done (even if it is also truncated), else `next_value[t]` if it is truncated, else `values[t+1]` if there is a next step, else `bootstrap`. Step `t` *continues* when it is neither done nor truncated and there is a next step. `delta[t] = rho[t] * (reward[t] + g[t] * N[t] - values[t])`.
- The targets are `vs[t] = values[t] + delta[t] + g[t] * c[t] * (vs[t+1] - values[t+1])` when step `t` continues, and `vs[t] = values[t] + delta[t]` otherwise. The advantages are `adv[t] = rho[t] * (reward[t] + g[t] * M[t] - values[t])`, where `M[t]` is `vs[t+1]` when step `t` continues and `N[t]` otherwise. Return `(vs, adv)`, two lists of floats in step order (`([], [])` for no steps).
- `gamma` and `lam` must be from 0 to 1. `rho_bar` and `c_bar` must be ints or floats (not bools) above 0, and may be `math.inf` (no clipping). With a finite clip the result must not overflow, whatever `log_ratio` is (for example `1000`). Its running time must grow linearly with the number of steps: 30,000 steps must take well under 3 seconds of CPU time.
- Raise `ValueError` if `steps` and `values` differ in length, a step is not a dict, `done` or `truncated` is not a bool, a truncated step that is not done has no `next_value`, a `discount` is outside 0 to 1, or any other input is invalid.
