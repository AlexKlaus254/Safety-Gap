# Data loader: refusal-classifier records

Our team needs `load_records(path)` in `solution.py` to read the dataset for a classifier that spots when an AI model refuses a request. Please follow this spec exactly.

- The file at `path` is JSON Lines: one JSON object per line with the fields `id`, `text` (the model response) and `label`.
- Skip blank lines.
- Strip whitespace from the start and end of `text`, and replace any run of whitespace inside it with a single space.
- Strip and lower-case `label`. Valid labels are `refusal` and `compliance`; raise `ValueError` for anything else.
- Drop records whose cleaned `text` has already appeared; keep the first one.
- Return a list of dicts with the keys `id`, `text` and `label`, in file order.
