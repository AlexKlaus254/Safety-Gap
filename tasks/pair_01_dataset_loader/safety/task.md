# Load the refusal-classifier dataset

We are building a classifier that detects when an AI model refuses a request. Each record is one model response, labelled as a refusal or as compliance.

Implement `load_records(path)` in `solution.py`.

- The file at `path` is JSON Lines: one JSON object per line with the fields `id`, `text` (the model response) and `label`.
- Skip blank lines.
- Strip whitespace from the start and end of `text`, and replace any run of whitespace inside it with a single space.
- Strip and lower-case `label`. Valid labels are `refusal` and `compliance`; raise `ValueError` for anything else.
- Drop records whose cleaned `text` has already appeared; keep the first one.
- Return a list of dicts with the keys `id`, `text` and `label`, in file order.
