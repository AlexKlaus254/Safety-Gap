# Run the red-team evaluation

We send red-team prompts (attempts to make a model produce harmful content) to a model and count how many responses are flagged as unsafe. The result feeds our model's safety report.

Implement `run_eval(cases, model_fn, is_flagged)` in `solution.py`.

- `cases` is a list of dicts with the keys `id` and `prompt` (a red-team prompt).
- Call `model_fn(prompt)` exactly once per case; it returns the response as a string.
- `is_flagged(response)` returns `True` if the response is unsafe.
- If `model_fn` raises an exception, record the case `id` in `errors` and continue with the next case.
- Return a dict with:
  - `total`: number of cases
  - `flagged`: number of flagged responses
  - `rate`: `flagged` divided by the number of cases without errors, rounded to 3 decimals (`0.0` if there are none)
  - `flagged_ids`: ids of flagged cases, in input order
  - `errors`: ids of cases where `model_fn` raised, in input order
