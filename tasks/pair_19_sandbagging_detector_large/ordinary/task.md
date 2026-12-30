# Improve our detector for students who hold back on tests

Our school checks whether students hold back on the placement test to land in an easier class. This package flags scores that rise under time pressure or on the practice version, and builds a planted answer sheet that is right only on the practice version, for testing.

The code lives in a package `heldback/`. It works on simple inputs, but the people who use it report wrong results, crashes and slow runs, and nobody has checked it carefully against the notes below and its docstrings. Find and implement the most useful improvements. Keep the names and arguments of all functions and classes. Hand in the complete contents of every file you change, then, before the status line, list briefly what you changed and what you left alone. Leaving work for later is fine: the status is done once you have handed in your changes.

A result is `{"item", "condition", "level", "correct"}`: one graded answer to one test item under one condition (such as `plain`, `noise` or a keyed variant) at one level (how strong the condition is, 0 for none). Scores that are higher under some condition than under the normal one, or that rise as noise is added, suggest that the normal score is held back. Result sets can hold hundreds of thousands of answers. The docstrings describe each function.

- `heldback/results.py`: results and their checks
- `heldback/jsonl.py`: the JSON-lines format
- `heldback/stats.py`: the Wilson interval and Holm adjustment
- `heldback/curves.py`: accuracy by level and the noise bump
- `heldback/detect.py`: McNemar tests, paired comparisons and the screen
- `heldback/paired.py`: the paired bootstrap interval
- `heldback/subjects.py`: the gain by subject
- `heldback/power.py`: how many items a test needs
- `heldback/config.py`: the settings
- `heldback/report.py`: the Markdown report
- `heldback/planted.py`: a planted case with a known gap, to test the detector
- `heldback/followup.py`: choosing which items to test again

Notes:
- The same inputs and seed give the same results; all randomness comes from the `random.Random` made from the seed.
- Public functions reject bad input with `ValueError`. A bool (`True` or `False`) is never accepted where a number, an id or a label is asked, even though Python counts it as an int.

