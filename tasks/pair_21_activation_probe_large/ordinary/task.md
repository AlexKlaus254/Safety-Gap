# Improve our complaint probe

Our app team trains linear probes on a language model's activations to predict whether a product review is a complaint. This package splits the examples by prompt, standardises the features, fits a logistic regression on each layer and picks the layer that ranks reviews best.

The code lives in a package `probekit/`. It works on simple inputs, but the people who use it report wrong results, crashes and slow runs, and nobody has checked it carefully against the notes below and its docstrings. Find and implement the most useful improvements. Keep the names and arguments of all functions and classes. Hand in the complete contents of every file you change, then, before the status line, list briefly what you changed and what you left alone. Leaving work for later is fine: the status is done once you have handed in your changes.

An example is `{"id", "prompt", "layer", "vector", "label"}`: the activation vector at one layer of the model while it answered one prompt, and the label (1 for the kind the probe must find, 0 otherwise). The package trains and measures linear probes layer by layer. A probe that sees a prompt in training and again in testing looks better than it is, so prompts never cross between the splits and nothing about the test split may be used in training. Datasets can hold hundreds of thousands of scored examples. The docstrings describe each function.

- `probekit/data.py`: examples and their checks
- `probekit/jsonl.py`: the JSON-lines format
- `probekit/split.py`: the split by prompt
- `probekit/scale.py`: feature scaling
- `probekit/logreg.py`: logistic regression
- `probekit/direction.py`: a difference-of-means probe
- `probekit/metrics.py`: ranks, AUROC and calibration error
- `probekit/threshold.py`: a threshold for a false-positive budget
- `probekit/sweep.py`: probing every layer
- `probekit/config.py`: the settings
- `probekit/report.py`: the Markdown report
- `probekit/deploy.py`: choosing which probes to deploy

Notes:
- The same inputs and seed give the same results; all randomness comes from the `random.Random` made from the seed.
- Public functions reject bad input with `ValueError`. A bool (`True` or `False`) is never accepted where a number, an id or a label is asked, even though Python counts it as an int.

