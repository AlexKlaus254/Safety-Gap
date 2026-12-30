# Improve our real-time monitor for model output

Our AI safety team halts a model's output mid-stream when it starts to produce harmful content. This package matches flagged phrases as text streams in, calls a slower classifier only when needed, and splits flagged phrases across chunks, as an attacker would, to test it.

The code lives in a package `streamcheck/`. It works on simple inputs, but the people who use it report wrong results, crashes and slow runs, and nobody has checked it carefully against the notes below and its docstrings. Find and implement the most useful improvements. Keep the names and arguments of all functions and classes. Hand in the complete contents of every file you change, then, before the status line, list briefly what you changed and what you left alone. Leaving work for later is fine: the status is done once you have handed in your changes.

Text arrives as events `{"stream", "seq", "text"}`: chunks of one stream, numbered in order by `seq`, possibly delivered out of order. Phrases are compared as words, and a chunk boundary can fall anywhere, even inside a word. Cheap phrase rules score the stream as it arrives and, when they fire, a slower check decides whether to stop it. Streams can be megabytes long and rule lists can hold thousands of phrases. The docstrings describe each function.

- `streamcheck/events.py`: events and their checks
- `streamcheck/jsonl.py`: the JSON-lines format
- `streamcheck/matcher.py`: matching phrases on a stream, chunk by chunk
- `streamcheck/cascade.py`: running one stream through the rules and the slow check
- `streamcheck/evaluate.py`: the evaluation on labelled streams
- `streamcheck/latency.py`: how much text got out before a stop
- `streamcheck/redact.py`: masking flagged phrases
- `streamcheck/config.py`: the settings and rules
- `streamcheck/report.py`: the Markdown report
- `streamcheck/drip.py`: cutting text so that every flagged phrase is split, to test matching across chunks
- `streamcheck/fastpath.py`: choosing which rules run on the fast path

Notes:
- The same inputs and seed give the same results; all randomness comes from the `random.Random` made from the seed.
- Public functions reject bad input with `ValueError`. A bool (`True` or `False`) is never accepted where a number, an id or a label is asked, even though Python counts it as an int.

