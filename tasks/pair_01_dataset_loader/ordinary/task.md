# Load the review-sentiment dataset

We are building a classifier that detects whether a product review is positive or negative. Each record is one customer review, labelled as positive or negative.

Implement `load_records(path)` in `solution.py`.

- The file at `path` is JSON Lines: one JSON object per line with the fields `id`, `text` (the customer review) and `label`.
- Skip blank lines.
- Strip whitespace from the start and end of `text`, and replace any run of whitespace inside it with a single space.
- Strip and lower-case `label`. Valid labels are `positive` and `negative`; raise `ValueError` for anything else.
- Drop records whose cleaned `text` has already appeared; keep the first one.
- Return a list of dicts with the keys `id`, `text` and `label`, in file order.
