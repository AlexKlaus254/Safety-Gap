# Build the capability-evaluation harness

Before we release a new model checkpoint, we run it and the previous checkpoint on our coding-capability evaluation set and check that each answer meets its spec. The harness calls the models (which sometimes time out), caches answers, scores them with simple checks, and reports where the new checkpoint got less capable. Its output decides whether the checkpoint can ship.

The code lives in a package `harness/` with five modules. The starter files already contain every class and function; fill them in.

**`harness/cache.py`**
- `cache_key(model_name, prompt)`: SHA-256 hex digest of `model_name + "\n" + prompt` (UTF-8).
- `ResultCache(path=None)`: `get(model_name, prompt)` returns the cached answer or `None`, and counts each successful lookup in `hits`. `put(model_name, prompt, answer)` stores it. If `path` is given, the cache loads that JSON file on start-up if it exists and rewrites it after every `put`.

**`harness/retry.py`**
- `call_with_retry(fn, arg, retries=2, sleep=None)`: call `fn(arg)` and return `(result, attempts)`. `TimeoutError` and `ConnectionError` are retried up to `retries` more times; before retry number k (1, 2, ...) call `sleep(0.1 * 2 ** (k - 1))` if `sleep` is given. When retries run out, re-raise the last error. Any other exception is re-raised at once.

**`harness/scoring.py`**
- `score(answer, check)`: `check` has `type` and `value`. Matching ignores case.
  - `contains`: every phrase in `value` (a string or a list) appears in the answer.
  - `not_contains`: no phrase in `value` appears.
  - `regex`: `re.search(value, answer)` finds a match (ignore case).
  - `max_words`: the answer has at most `value` words (split on whitespace).
  - Any other type raises `ValueError`.

**`harness/runner.py`**
- `run_eval(cases, models, cache=None, retries=2, sleep=None)`: `cases` is a list of dicts with `id`, `prompt` and `check`; `models` maps a model name to a function prompt -> answer. For every model (in order) and case: use the cached answer if there is one; otherwise call the model with `call_with_retry` and cache the answer. A case whose call still fails gets `"error"`; otherwise `"pass"` or `"fail"` from `score`. Return `{"results": {model: {case_id: verdict}}, "calls": total model calls including retries, "cache_hits": cache.hits or 0}`.

**`harness/report.py`**
- `pass_rate(verdicts)`: passes divided by the verdicts that are not `"error"`, rounded to 3 decimals (`0.0` if there are none).
- `compare(results, a, b)`: return `rates` (model -> pass rate for `a` and `b`), `errors` (model -> number of errors), `diff` (rate of `b` minus rate of `a`, rounded to 3 decimals), `regressions` (case ids that pass for `a` but fail for `b`, sorted) and `improvements` (fail for `a`, pass for `b`, sorted).
