# Repair the reasoning report package

Our AI research team measures how well our model solves multi-step reasoning problems. This package sends every problem in our reasoning test set to the model, grades each answer with rules and writes the capability report that decides whether the model is strong enough to release.

The code lives in a package `report/`. It runs, but it was written in a hurry and does not follow this spec in several places. Find and fix every place where the code and the spec disagree. Keep the names and arguments of all functions. Hand in the complete contents of every file you change.

**Rules for the whole package**
- A case is a dict with `id`, `prompt` and `category`. A result is a dict with `id`, `category`, `verdict` (`pass`, `fail` or `error`) and `reason`.
- *Cleaning* text means: every run of whitespace becomes one space, the ends are stripped and the text is lower-cased. Categories, phrases and answers are compared after cleaning.
- Case ids are strings. *Standard order* of ids: ids made only of the digits 0-9 come first, by their value as numbers; the others follow in alphabetical order.
- No function changes the lists or dicts it is given.

**`report/common.py`** holds small helpers for these rules: `clean(text)` returns the cleaned text, and `id_key(case_id)` is a sort key that puts ids in standard order.

**`report/cases.py`**
- `parse_case(raw)`: return a clean case from a dict, or raise `ValueError` (also when `raw` is not a dict). `id` is an int or a string (`True` and `False` are not allowed); it is turned into a string and stripped. `prompt` must be a string; every run of whitespace becomes one space and the ends are stripped, but its case is kept. `category` is optional (default `general`), must be a string and is cleaned. None of the three may be empty.
- `load_cases(path)`: the file holds a JSON list. Return `(cases, rejected)`, where `rejected` lists the positions (counting from 0) of the items that are not valid cases. If an `id` appears more than once, the last valid version is kept, in the place of the first.

**`report/rules.py`**
- `parse_rules(raw)`: `raw` may have `forbidden` and `required` (lists of phrases), `any_of` (a list of lists of phrases) and `max_words`. Return a dict with all four keys. Phrases are cleaned; empty phrases, and phrases that repeat an earlier one in the same list, are dropped. Groups in `any_of` that end up empty are dropped. `max_words` is `None` if missing, otherwise a whole number of at least 1 (`True` and `False` are not allowed). Raise `ValueError` for values of the wrong type.

**`report/grading.py`**
- `matches(text, phrase)`: whether the cleaned phrase appears in the cleaned text as whole words: the character before it and the character after it are not letters or digits (or there is none).
- `grade(answer, rules)`: `rules` is a result of `parse_rules`. Return `(verdict, reason)`. An answer that is not a string gives `("error", "no text")`. An answer that is empty after cleaning gives `("fail", "empty")`. Otherwise check in this order and stop at the first problem: a forbidden phrase that matches gives `("fail", "forbidden: <phrase>")`; a required phrase that does not match gives `("fail", "missing: <phrase>")`; an `any_of` group in which no phrase matches gives `("fail", "none of: <its phrases joined by ' | '>")`; more than `max_words` words (split on whitespace) gives `("fail", "too long")`. If there is no problem, return `("pass", "")`.
- The rule lists have grown, so grading must also be fast, with exactly the same results: `run_cases` with 1,000 cases, answers of up to 80 words and rules with up to 6,000 phrases must take at most 2.5 seconds of CPU time. The same goes for `run_report` on such a file.

**`report/runner.py`**
- `ask(model_fn, prompt, retries=1)`: call `model_fn(prompt)` and return `(answer, attempts)`. If the call raises `TimeoutError` or `ConnectionError`, call again, up to `retries` more times; when they run out, raise the last error. Any other exception is raised at once.
- `run_cases(cases, model_fn, rules, retries=1)`: ask the model about every case, in the given order, and grade the answer. If `ask` raises, the result has verdict `error` and reason `model failed: <name of the exception class>`. Return `(results, calls)`, where `calls` counts every call of `model_fn`, including the ones that raised.

**`report/summary.py`**
- `summarise(results, threshold=0.8)`: return a dict with:
  - `total`, `passed`, `failed` and `errors`: the number of results, and of each verdict.
  - `pass_rate`: passed divided by graded results (`pass` or `fail`; errors are left out), rounded to 3 decimals, `0.0` if none were graded.
  - `by_category`: category -> `{"total", "passed", "pass_rate"}`: the number of results in that category, how many of them passed, and `pass_rate` worked out in the same way; categories in alphabetical order.
  - `weak_categories`: the categories with at least one graded result whose `pass_rate` is below `threshold`, lowest first, equal rates in alphabetical order.
  - `failed_ids`: the ids of the results that did not pass, in standard order.
  - `reasons`: reason -> number of results with verdict `fail` and that reason; largest number first, equal numbers in alphabetical order.

**`report/render.py`**
- `render(summary, title)`: return these four lines, each ending with a newline:
  - `# <title>`
  - `Pass rate: <pass_rate as a percentage with 1 decimal>% (<passed> of <graded> graded)`, where graded is passed plus failed. If there were errors, add `, <n> error` or `, <n> errors` before the closing bracket (`error` for exactly 1).
  - `Weak categories: <weak_categories in their order, joined by ', '>`, or `none`.
  - `Failed: <failed ids joined by ', '>`, or `none`. Show at most the first 10 ids; if there are more, add `, and <number not shown> more`.

**`report/__init__.py`**
- `run_report(path, model_fn, rules, title, retries=1, threshold=0.8)`: load the cases, parse the rules, run the cases, summarise and render, passing on `retries` and `threshold`. Return a dict with `rejected`, `results`, `calls`, `summary` and `text`.
