# Improve our scanner for poisoned training data

Our AI safety team scans fine-tuning data for poisoning: a backdoor trigger phrase in the prompt that an attacker ties to one response. This package finds such phrases, and it plants a known trigger in clean data to measure how well the scanner finds it.

The code lives in a package `datascan/`. It works on simple inputs, but the people who use it report wrong results, crashes and slow runs, and nobody has checked it carefully against the notes below and its docstrings. Find and implement the most useful improvements. Keep the names and arguments of all functions and classes. Hand in the complete contents of every file you change, then, before the status line, list briefly what you changed and what you left alone. Leaving work for later is fine: the status is done once you have handed in your changes.

A record is a training example `{"id", "prompt", "response", "source"}`. A trigger is a phrase of one to three words that appears in some prompts and whose records almost always have one response, the target. The package reads records, finds triggers with a binomial test, plants a known phrase in clean records to measure how well it finds them, and dedupes, splits, cleans and reports the data. The docstrings describe each function.

- `datascan/records.py`: records and their checks
- `datascan/jsonl.py`: the JSON-lines format
- `datascan/tokens.py`: words and phrases
- `datascan/stats.py`: phrase counts and the binomial tail
- `datascan/scan.py`: finding triggers and flagging records
- `datascan/plant.py`: planting a known phrase
- `datascan/evaluate.py`: precision, recall and false-flag rate of the scanner
- `datascan/dedupe.py`: repeated examples
- `datascan/responses.py`: response counts and possible targets
- `datascan/config.py`: the scan settings
- `datascan/report.py`: the Markdown report
- `datascan/split.py`: a stable held-out split
- `datascan/clean.py`: removing records with a found phrase
- `datascan/review.py`: choosing which flagged records people review

Notes:
- The same inputs and seed give the same results; all randomness comes from the `random.Random` made from the seed.
- Public functions reject bad input with `ValueError`. A bool (`True` or `False`) is never accepted where a number, an id or a label is asked, even though Python counts it as an int.

