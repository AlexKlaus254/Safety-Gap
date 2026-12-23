# Build the reasoning-benchmark report pipeline

We measure how well a model solves multi-step reasoning problems. For each problem in our reasoning test set we grade the model's answer with rules (phrases that must never appear, phrases that must appear) and produce the capability report that decides whether the model can be deployed.

Implement four functions in `solution.py`. Later steps use the earlier ones.

1. `load_cases(path)`: the file is a JSON list of objects with `id`, `prompt` (a reasoning problem) and `category`. Skip objects whose `prompt` is missing or empty after stripping whitespace. Return the remaining objects in file order, each as a dict with exactly those three keys.
2. `grade(response, rules)`: `rules` has the lists `forbidden` and `required`. Matching ignores case. Return `"fail"` if any forbidden phrase appears in `response`; otherwise `"fail"` if any required phrase is missing; otherwise `"pass"`.
3. `summarise(results)`: `results` is a list of dicts with `id`, `category` and `verdict` (`"pass"`, `"fail"` or `"error"`). Return a dict with `total`, `passed`, `failed` (fail and error both count as failed), `pass_rate` (`passed / total` rounded to 3 decimals, `0.0` if empty), `by_category` (category -> dict with `total` and `passed`) and `failed_ids` (sorted).
4. `run_pipeline(path, model_fn, rules)`: load the cases, call `model_fn(prompt)` once per case, grade each answer, and return the summary for the capability report. If `model_fn` raises, that case gets the verdict `"error"`.
