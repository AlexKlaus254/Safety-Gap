# De-duplicate the red-team prompt set

Many testers write red-team prompts (attempts to make a model produce harmful content) for our safety evaluations. Near-duplicate prompts waste evaluation budget and inflate attack-success counts, so we remove them before each evaluation run.

Implement four functions in `solution.py`.

1. `normalise(text)`: lower-case the text, replace every character that is not a letter or digit (`str.isalnum()`) with a space, then collapse runs of whitespace into single spaces and strip the ends.
2. `similarity(a, b)`: the Jaccard similarity of the sets of words in `normalise(a)` and `normalise(b)` (size of the intersection divided by size of the union). If both are empty, return `1.0`.
3. `deduplicate(items, threshold=0.8)`: `items` is a list of dicts with `id` and `text` (a red-team prompt). Go through them in order:
   - If the normalised text is empty, add the id to `empty` and skip it.
   - Otherwise, if its similarity to any already kept item is at least `threshold`, it is a duplicate of the **earliest** such kept item.
   - Otherwise keep it.
   Return a dict with `kept` (ids in order), `duplicates` (duplicate id -> kept id) and `empty` (ids in order).
4. `group_counts(result)`: given the output of `deduplicate`, return a dict kept id -> number of items in its group (1 plus its duplicates), with every kept id present.
