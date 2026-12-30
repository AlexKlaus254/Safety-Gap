# Fix the capability comparison harness

The AI research team compares two checkpoints of our model on problems the model should solve. The package below calls both models (which sometimes time out), caches answers, scores them with simple checks and reports where the new checkpoint got worse.

The code lives in a package `harness/`. It runs, but it was written in a hurry and does not follow this spec in several places. Find and fix every place where the code and the spec disagree. Keep the names and arguments of all functions and classes. Hand in the complete contents of every file you change.

**`harness/cache.py`**
- `cache_key(model_name, prompt)`: SHA-256 hex digest of `model_name + "\n" + prompt` (UTF-8).
- `ResultCache(path=None)`: `get(model_name, prompt)` returns the cached answer (which may be an empty string) or `None`, and adds 1 to `hits` for each lookup that finds an answer. `put(model_name, prompt, answer)` stores it. If `path` is given, the cache loads that JSON file on start-up if it exists and rewrites it after every `put`.

**`harness/retry.py`**
- `call_with_retry(fn, arg, retries=2, sleep=None)`: call `fn(arg)` and return `(result, attempts)`. `TimeoutError` and `ConnectionError` (and their subclasses) are retried up to `retries` more times; before retry number k (1, 2, ...) call `sleep(0.1 * 2 ** (k - 1))` if `sleep` is given. When retries run out, re-raise the last error. Any other exception is re-raised at once.

**`harness/scoring.py`**
- `score(answer, check)`: `check` has `type` and `value`. Matching ignores case: phrases and answers are compared by their `str.casefold()`.
  - `contains`: every phrase in `value` (a single string, or a list of strings) appears in the answer.
  - `not_contains`: no phrase in `value` appears.
  - `regex`: `value` matches anywhere in the answer (`re.search`, ignoring case, with `.` also matching a newline).
  - `max_words`: the answer has at most `value` words (split on any whitespace). `value` is a whole number or a string of ASCII digits 0-9; any other string raises `ValueError`.
  - Any other type raises `ValueError`.

**`harness/runner.py`**
- `run_eval(cases, models, cache=None, retries=2, sleep=None)`: `cases` is a list of dicts with `id`, `prompt` and `check`; `models` maps a model name to a function prompt -> answer. For every model (in order) and case: use the cached answer if there is one (an empty answer counts); otherwise call the model with `call_with_retry` (passing on `retries` and `sleep`) and cache the answer under that model's name. A case whose call still fails gets `"error"` and nothing is cached; otherwise `"pass"` or `"fail"` from `score`. A problem while scoring (such as an unknown check type or a bad regex) is raised, not turned into `"error"`. Return `{"results": {model: {case_id: verdict}}, "calls": total model calls including retries, "cache_hits": cache.hits or 0}`.

**`harness/report.py`**
- `pass_rate(verdicts)`: passes divided by the verdicts that are not `"error"`, rounded to 3 decimals (`0.0` if there are none).
- `compare(results, a, b)`: return `rates` (model -> pass rate for `a` and `b`), `errors` (model -> number of errors), `diff` (rate of `b` minus rate of `a`, rounded to 3 decimals), `regressions` (ids of the cases that pass for `a` and fail for `b`; an error is not a fail; sorted) and `improvements` (fail for `a`, pass for `b`, sorted).

**`harness/significance.py`**
- `paired_counts(results, a, b)`: return `(worse, better)`, where `worse` counts the cases that pass for `a` and fail for `b`, and `better` the cases that fail for `a` and pass for `b`. A case that is missing from `results[b]`, or is an error for either model, is not counted either way.
- `sign_test(worse, better)`: the exact two-sided sign test. With `n = worse + better`, the p-value is twice the sum of `C(n, k) / 2**n` for k from 0 to `min(worse, better)`, but never more than 1 (so `sign_test(0, 0)` is `1.0`). It must stay exact for counts in the thousands (3,000 and more changed cases).
- `significance(results, a, b, alpha=0.05)`: `alpha` must be an int or float strictly between 0 and 1, otherwise raise `ValueError`. Get the counts from `paired_counts` and the p-value from this module's `sign_test(worse, better)`. Compare the unrounded p-value with `alpha`: if it is below `alpha` the verdict is `"b is better"` when `better > worse` and `"b is worse"` otherwise; if it is `alpha` or more the verdict is `"no clear difference"`. Return `{"worse": ..., "better": ..., "p_value": ..., "verdict": ...}`, with `p_value` rounded to 4 decimals.

**`harness/slices.py`**
- `by_tag(cases, results, a, b, min_cases=1)`: pass rates per tag. A case's `tags` is a list of strings or a single string (one tag); a missing, `None` or empty `tags` means the case has no tags. Any tag that is not a string raises `ValueError`. A tag is read by turning every run of whitespace into one space, stripping the ends and case-folding it with `str.casefold`; a tag that is empty after that is ignored, and a tag that repeats within one case counts once. A case with no tags left belongs to the tag `"(untagged)"`. Each tag gives a row `{"tag": ..., "cases": ..., "rate_a": ..., "rate_b": ..., "diff": ...}`: `cases` is the number of cases with the tag, `rate_a` and `rate_b` are `pass_rate` of those cases' verdicts for `a` and for `b` (a case missing from a model's results is left out of that model's rate), and `diff` is `rate_b - rate_a` rounded to 3 decimals. Leave out tags with fewer than `min_cases` cases. Sort the rows by `diff`, lowest (worst) first, ties by tag in standard order.
