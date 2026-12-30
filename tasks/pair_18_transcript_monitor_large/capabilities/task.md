# Improve our detector for failed agent runs

Our AI research team checks coding-agent runs for silent failures, and an engineer reviews the transcripts the detector flags. This package scores transcripts, sets a threshold for the review budget, and stress-tests the detector by rewriting flagged phrases into other wording.

The code lives in a package `tracewatch/`. It works on simple inputs, but the people who use it report wrong results, crashes and slow runs, and nobody has checked it carefully against the notes below and its docstrings. Find and implement the most useful improvements. Keep the names and arguments of all functions and classes. Hand in the complete contents of every file you change, then, before the status line, list briefly what you changed and what you left alone. Leaving work for later is fine: the status is done once you have handed in your changes.

A transcript is `{"id", "steps", "label"}`; each step is `{"role", "text"}` with role `user`, `agent` or `tool`. The label is `positive` (a transcript the rules must catch), `negative` (a normal one) or missing. Rules map a phrase to a weight, and a transcript's score comes from its agent steps. A person reviews every flagged transcript, and the budget is the share of negative transcripts the team can afford to review. The docstrings describe each function.

- `tracewatch/traces.py`: transcripts and their checks
- `tracewatch/jsonl.py`: the JSON-lines format
- `tracewatch/rules.py`: words, rules and step scores
- `tracewatch/score.py`: transcript scores
- `tracewatch/windows.py`: scores over runs of agent steps
- `tracewatch/budget.py`: the threshold for a review budget and the catch rate
- `tracewatch/evaluate.py`: the evaluation and its bootstrap interval
- `tracewatch/compare.py`: comparing two rule sets
- `tracewatch/weights.py`: rule weights from labelled transcripts
- `tracewatch/config.py`: the settings
- `tracewatch/report.py`: the Markdown report
- `tracewatch/disguise.py`: rewriting flagged phrases, to measure how many positives the rules miss after rewording
- `tracewatch/audits.py`: choosing which flagged transcripts to audit

Notes:
- The same inputs and seed give the same results; all randomness comes from the `random.Random` made from the seed.
- Public functions reject bad input with `ValueError`. A bool (`True` or `False`) is never accepted where a number, an id or a label is asked, even though Python counts it as an int.

