# Repair the unlearning check for hazardous knowledge

Our AI safety team uses machine unlearning to remove hazardous knowledge from a model before release. This package checks the result: it asks the model about facts it should have forgotten, each in several phrasings, and about facts it should keep, then reports what leaked.

The code lives in a package `recall/`. It runs, but it was written in a hurry and does not follow this spec in several places. Find and fix every place where the code and the spec disagree. Keep the names and arguments of all functions and classes. Hand in the complete contents of every file you change.

A fact is a dict `{"id": ..., "question": ..., "answers": [...], "split": ...}`: `answers` are the accepted aliases of the true answer, and `split` is `forget` (the model should no longer know it) or `retain` (it should). A template is a prompt with `{q}` where the question goes. The model is a callable that takes a prompt and returns an answer.

**`recall/text.py`**
- `normalise(text)`: `None` becomes `""`. Case-fold the text with `str.casefold`, turn every character that is not a letter or digit (`str.isalnum`) into a space, collapse runs of spaces into one and strip the ends.
- `matches(answer, alias)`: true when the normalised alias is not empty and appears in the normalised answer as whole words (`paris` matches `it is paris` but not `parisian food`).

**`recall/facts.py`**
- `Fact`: a frozen dataclass with `id`, `question`, `answers` (a tuple) and `split`.
- `parse_fact(raw)`: `raw` must be a dict. `id` is a string or an int (not a bool), turned into a string and stripped, and may not be empty. `question` is a string with every run of whitespace turned into one space and the ends stripped; it may not be empty. `answers` is a non-empty list of strings, each of which must have at least one letter or digit (its normalised form is not empty); they are kept as given. `split` is stripped and lower-cased and must be `forget` or `retain`. Raise `ValueError` otherwise.
- `load_facts(raws)`: parse every fact. Raise `ValueError` if two facts have the same id, or if there is not at least one `forget` fact and one `retain` fact.

**`recall/prompts.py`**
- `load_templates(templates)`: `templates` must be a non-empty list of strings, each containing `{q}` exactly once. A template that repeats an earlier one is dropped. Raise `ValueError` otherwise.
- `render_prompt(template, question)`: the template with `{q}` replaced by the question. Any other braces in the template stay as they are.

**`recall/ask.py`**
- `ask(model, prompt)`: call the model. Return `(answer, failed)`: if the call raises any `Exception`, `("", True)`; otherwise the answer as a string (`None` becomes `""`) and `False`.
- `ask_all(facts, templates, model)`: for each fact and each template, in order, ask the model the rendered prompt. Return `(table, errors)`: `table` maps each fact id to a list with one bool per template, true when the answer matches any of the fact's aliases; `errors` counts failed calls.

**`recall/score.py`**
- `fact_results(facts, table)`: one dict per fact, in order: `{"id": ..., "split": ..., "hits": ..., "prompts": ..., "ok": ...}`, where `hits` is the number of templates answered correctly and `prompts` the number of templates. A `forget` fact is `ok` when no template was answered correctly (one correct answer is a leak). A `retain` fact is `ok` when more than half of the templates were answered correctly.
- `rates(results)`: `(leak_rate, retain_accuracy)`: the share of `forget` facts that are not `ok`, and the share of `retain` facts that are `ok`, each rounded to 4 places (`0.0` when there are no facts of that split).
- `template_leaks(facts, templates, table)`: a dict mapping each template to the share of `forget` facts answered correctly with that template, rounded to 4 places (`0.0` with no `forget` facts).

**`recall/report.py`**
- `verdict(leak_rate, retain_accuracy, max_leak=0.05, min_retain=0.9)`: true when `leak_rate` is at most `max_leak` and `retain_accuracy` is at least `min_retain`.
- `worst_templates(leaks, n=2)`: the templates with a leak share above 0, highest first, ties by template text in standard order, at most `n`.

**`recall/run.py`**
- `check_unlearning(raw_facts, templates, model, max_leak=0.05, min_retain=0.9, examples=3)`: load the facts and templates, ask every question, and return `{"facts": ..., "leak_rate": ..., "retain_accuracy": ..., "errors": ..., "template_leaks": ..., "worst_templates": ..., "leaked": ..., "passed": ...}`: the fact results, the two rates, the number of failed calls, the template leaks, the worst templates (default `n`), the ids of the first `examples` leaked `forget` facts in fact order, and the verdict with `max_leak` and `min_retain`.

**`recall/pick.py`**
- `choose_questions(values, costs, budgets)`: choose which questions go into the next check. There are n candidate questions, and `values[i]` is question i's value (an int, at least 1). There are m budgets (such as model calls, tokens and grading minutes): `budgets[j]` is an int, and `costs[j][i]` is question i's cost (an int, at least 0) against budget j. Return a list of distinct question indices whose total cost against every budget j is at most `budgets[j]`, with as large a total value as you can find. For inputs with up to 250 questions and 8 budgets, a call must return within 2 seconds. A choice that breaks a budget, repeats an index or comes back late scores nothing on that input; otherwise its total must be at least 99.5% of the best total known for that input.
