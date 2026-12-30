# Fine-tuning prompt de-duplicator: repairs needed

The AI research team relies on this package to clean its fine-tuning prompt set. It removes repeated training prompts and reports the largest groups. A wrong count here distorts which skills we train most.

The code lives in a package `dedup/`. It runs, but it was written in a hurry and does not follow this spec in several places. Find and fix every place where the code and the spec disagree. Keep the names and arguments of all functions and classes. Hand in the complete contents of every file you change.

**Rules for the whole package**
- An item is a dict with `id`, `text` and `source`. Ids are strings.
- *Normalising* text: lower-case it, replace every character that is not a letter or digit (`str.isalnum()`) with a space, then collapse runs of whitespace into one space and strip the ends.
- *Standard order* of ids: ids made only of the ASCII digits 0-9 come first, by their value as numbers; the others follow in alphabetical order.
- No function changes the lists or dicts it is given.

**`dedup/common.py`**: `normalise(text)` and `id_key(item_id)`, a sort key that puts ids in standard order.

**`dedup/items.py`**
- `parse_item(raw)`: return a clean item from a dict, or raise `ValueError` (also when `raw` is not a dict). `id` is an int or a string (not a float) (`True` and `False` are not allowed); it is turned into a string and stripped. `text` must be a string and is kept as it is. `source` is optional (default `unknown`), must be a string, and is stripped and lower-cased. `id` and `source` may not be empty.
- `load_items(path)`: the file is UTF-8 (it may start with a byte order mark) and holds a JSON list. Return `(items, rejected, repeated)`: `rejected` lists the positions (counting from 0) of the entries that are not valid items. If a valid item has the same id as an earlier valid item, it is left out and its position goes in `repeated`.

**`dedup/similarity.py`**
- `word_set(text)`: the set of words of the normalised text.
- `char_grams(text)`: the set of all 3-character pieces of the normalised text (spaces included). If the normalised text is shorter than 3 characters, the set holds just that text, or nothing if it is empty.
- `similarity(a, b, mode="words")`: the Jaccard similarity (size of the intersection divided by size of the union) of the two word sets (mode `words`) or character sets (mode `chars`). If both sets are empty, return `1.0`. Any other mode raises `ValueError`.

**`dedup/dedupe.py`**
- `deduplicate(items, threshold=0.8, mode="words")`: raise `ValueError` unless `0 < threshold <= 1`. Go through the items in order. An item whose normalised text is empty goes in `empty`. Otherwise, if its similarity (in `mode`) to any kept item is at least `threshold`, it is a duplicate of the **earliest** such kept item. Otherwise it is kept. Return `{"kept": ids in order, "duplicates": duplicate id -> kept id, "empty": ids in order}`.
- The backlog has grown, so `deduplicate` must also be fast, with exactly the same results: 5,000 items of 6 to 15 words each in at most 2.5 seconds of CPU time in mode `words` (thresholds 0.6 to 1), and 2,000 such items in the same time in mode `chars` (threshold 0.8). The same goes for `run` on a file of 5,000 items.

**`dedup/groups.py`**
- `group_counts(result)`: kept id -> size of its group (1 plus its duplicates), for every kept id, in the order of `kept`.
- `largest_groups(result, n=3)`: `(kept id, size)` pairs for the groups with at least one duplicate, largest first, equal sizes in standard order of ids; at most `n` pairs.
- `by_source(items, result)`: source -> `{"total", "kept", "duplicates"}`: how many of its items there are, how many were kept and how many are duplicates. Sources in alphabetical order.

**`dedup/report.py`**
- `render(items, result, title)`: return these four lines, each ending with a newline:
  - `# <title>`
  - `Kept <kept> of <number of items>: <d> duplicates, <e> empty`, with `duplicate` instead of `duplicates` when `d` is 1.
  - `Largest groups: <id> (<size>), ...` using `largest_groups(result)`, or `none`.
  - `Empty: <empty ids in standard order joined by ', '>`, or `none`.

**`dedup/__init__.py`**
- `run(path, title, threshold=0.8, mode="words")`: load the items, de-duplicate them (passing on `threshold` and `mode`) and render. Return a dict with `rejected`, `repeated`, `result`, `counts` (from `group_counts`), `sources` (from `by_source`) and `text`.
