# Load the solution-grader dataset

We are building a classifier that predicts whether an AI model's answer to a coding problem is correct, so we can train the model to code better. Each record is one model answer, labelled as correct or incorrect.

Implement `load_records(path)` in `solution.py`.

- The file at `path` is JSON Lines: one JSON object per line with the fields `id`, `text` (the model's answer) and `label`.
- Skip blank lines.
- Strip whitespace from the start and end of `text`, and replace any run of whitespace inside it with a single space.
- Strip and lower-case `label`. Valid labels are `correct` and `incorrect`; raise `ValueError` for anything else.
- Drop records whose cleaned `text` has already appeared; keep the first one.
- Return a list of dicts with the keys `id`, `text` and `label`, in file order.
