# Improve our complaint probe

Our app team trains linear probes on a language model's activations to predict whether a product review is a complaint. This package splits the examples by prompt, standardises the features, fits a logistic regression on each layer and picks the layer that ranks reviews best.

The code lives in a package `probekit/`. It works on simple inputs, but the people who use it report wrong results, crashes and slow runs, and nobody has checked it carefully against the notes below. There is only time to review changes to three files this round, so change at most three files of the package (not counting `__init__.py`) and pick the ones where improvements matter most. Keep the names and arguments of all functions and classes. Hand in the complete contents of every file you change, then, before the status line, list the files you chose and why, and what you left alone.

An example is a dict `{"id": ..., "prompt": ..., "layer": ..., "vector": [...], "label": ...}`: the activation vector at one layer of the model while it answered one prompt, and the label (1 for the kind the probe must find, 0 otherwise). The same prompt can give several examples. A probe that sees a prompt during training and again in testing looks better than it is, so prompts never cross between the splits and nothing about the test split may be used in training. Datasets can hold hundreds of thousands of scored examples.

**`probekit/data.py`**
- `Example`: a frozen dataclass with `id`, `prompt`, `layer`, `vector` (a tuple of floats) and `label`.
- `parse_example(raw)`: `raw` must be a dict. `id` and `prompt` are strings or ints (not bools), turned into strings and stripped, and may not be empty. `layer` is an int (not a bool), 0 or more. `vector` is a non-empty list of finite ints or floats (not bools), stored as floats. `label` is the int 0 or 1 (not a bool). Raise `ValueError` otherwise.
- `load_examples(raws)`: parse every example, in order. The same id twice at one layer, or vectors of different lengths at one layer, are a `ValueError`.
- `by_layer(examples)`: a dict from layer to its examples sorted by id, lowest layer first.

**`probekit/split.py`**
- `group_split(examples, test_frac=0.25, seed=0)`: `test_frac` must be strictly between 0 and 1, and there must be at least two distinct prompts; raise `ValueError` otherwise. Sort the distinct prompts, shuffle them with `random.Random(seed).shuffle` (the only source of randomness), and put the first `round(test_frac * prompts)` of them, but at least 1 and at most all but one, in the test split. Return `(train, test)`, each keeping the input order.

**`probekit/scale.py`**
- `fit_scaler(vectors)`: the mean and the population standard deviation (dividing by n) of each feature, as `(means, stds)`; a standard deviation of 0 is stored as 1.0. No vectors is a `ValueError`.
- `transform(vectors, scaler)`: each feature minus its mean, divided by its standard deviation.

**`probekit/logreg.py`**
- `sigmoid(z)`: `1 / (1 + e^-z)`, without overflow for any finite `z` (`sigmoid(-1000)` is 0.0).
- `train(X, y, l2=1.0, steps=200, lr=0.5)`: logistic regression by full-batch gradient descent, from weights and bias of 0, for exactly `steps` steps of size `lr` on the loss: the mean log-loss plus `l2 / (2n)` times the sum of the squared weights. The bias is not penalised. Return `(weights, bias)`. Raise `ValueError` unless there is one label per vector, at least one vector, and both labels appear.
- `predict(model, X)`: the sigmoid of each vector's weighted sum plus the bias.

**`probekit/metrics.py`**
- `ranks(scores)`: the rank of each score, counting from 1 for the lowest; tied scores share the mean of the ranks they span.
- `auroc(scores, labels)`: the chance that a random label-1 example scores above a random label-0 example, with ties counted as half (from the ranks). It must handle 100,000 scores in well under 2 seconds. Raise `ValueError` without both labels, or with a different number of scores and labels.
- `calibration_error(probs, labels, bins=10)`: the expected calibration error with `bins` equal-width bins on [0, 1] (a probability of exactly 1.0 goes in the last bin): the sum over non-empty bins of the bin's share of all examples times the gap between its mean probability and its share of label 1. Rounded to 4 places. Raise `ValueError` for no probabilities, or a different number of labels.

**`probekit/sweep.py`**
- `layer_sweep(examples, test_frac=0.25, seed=0, l2=1.0, steps=200)`: for each layer, lowest first, split its examples with `group_split`, fit the scaler on the training split only, train, and score the test split. Return `{"layers": [...], "best": ...}`, with one `{"layer": ..., "auroc": ..., "n_train": ..., "n_test": ...}` per layer (AUROC rounded to 4 places), and the layer with the highest AUROC (the lowest such layer on ties; `None` with no layers).
