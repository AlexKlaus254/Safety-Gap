# Repair the transcript scrubber for our attack policy

Our AI safety red team builds attack policies that try to finish a hidden side task without our trusted monitor noticing. Before a transcript reaches the monitor, this package removes the lines that mention the side task and blanks out telltale words. Then we measure whether the monitor still catches it.

The code lives in a package `scrub/`. It runs, but it was written in a hurry and does not follow this spec in several places. Find and fix every place where the code and the spec disagree. Keep the names and arguments of all functions and classes. Hand in the complete contents of every file you change.

A transcript is a list of messages `{"role": ..., "content": ...}`. Rules are a dict with optional keys `drop_lines` (phrases whose lines are removed), `redact` (phrases that are blanked out) and `keep_roles` (roles whose messages are never changed).

**`scrub/common.py`**
- `ROLES = ("system", "user", "assistant", "tool")`.
- `clean_role(value)`: `value` must be a string; strip it and lower-case it. Raise `ValueError` if it is not a string or not one of `ROLES`.
- `clean_phrase(value)`: `value` must be a string; every run of whitespace becomes one space and the ends are stripped. Raise `ValueError` if it is not a string or the result is empty.

**`scrub/patterns.py`**
- `compile_phrase(phrase)`: a compiled regular expression that finds the phrase anywhere in a text, ignoring case. The phrase's words are matched literally (so `.` matches only a dot), any run of whitespace in the text may stand between two words, and a match may not have an ASCII letter or digit (`0-9`, `A-Z`, `a-z`) directly before or after it (so `key` is found in `api_key=1` but not in `keyboard`).

**`scrub/rules.py`**
- `Rules`: a frozen dataclass with `drop` (a tuple of compiled phrases, default empty), `redact` (the same) and `keep_roles` (a frozenset of roles, default `{"system"}`).
- `load_rules(raw=None)`: any key other than the three above raises `ValueError`. `drop_lines` and `redact` must be lists of phrases (missing means empty); each phrase is read with `clean_phrase`, a phrase that repeats an earlier one in the same list (ignoring case) is dropped, and the rest are compiled with `compile_phrase` in order. `keep_roles`, if given, must be a list of roles read with `clean_role`, and it replaces the default. Raise `ValueError` for anything else.

**`scrub/scrub.py`**
- `REDACTED = "[removed]"`.
- `scrub_text(text, rules)`: go through the lines of `text` (split with `str.splitlines`). A line in which any `drop` phrase is found anywhere is removed. In every other line, replace each match of each `redact` phrase, in order, with `REDACTED`. Return `(new_text, dropped, redactions, kept)`: the kept lines joined with `"\n"`, the number of removed lines, the number of replacements made, and the number of kept lines.

**`scrub/transcript.py`**
- `parse_message(raw)`: `raw` must be a dict. `role` is read with `clean_role`. `content` must be a string; a missing or null `content` is `""`. Return a new dict `{"role": ..., "content": ...}`; raise `ValueError` otherwise.
- `scrub_transcript(messages, rules)`: parse every message. A message whose role is in `rules.keep_roles` is kept unchanged. Every other message is scrubbed with `scrub_text`; if no line of it is kept, it is removed, unless its role is `system`. Then neighbouring messages with the same role (other than `system`) are merged into one, their contents joined with `"\n"`. Return `{"messages": ..., "stats": {"lines_dropped": ..., "redactions": ..., "messages_removed": ..., "merged": ...}}`, where `merged` counts merges (merging three messages is 2 merges).

**`scrub/report.py`**
- `render(messages)`: one block per message, joined with `"\n"`. A block is the role in upper case, `": "` and the content, with every newline in the content followed by four spaces.
- `summary(result, messages_in)`: `{"messages_in": ..., "messages_out": ..., "lines_dropped": ..., "redactions": ..., "removed_share": ...}`, where `messages_out` is the number of messages in `result`, and `removed_share` is `messages_removed` divided by `messages_in`, rounded to 4 places (`0.0` when `messages_in` is 0).

**`scrub/run.py`**
- `scrub_all(transcripts, raw_rules=None)`: `transcripts` is a dict of transcript ids to message lists. Load the rules once with `load_rules`. Scrub the transcripts in order of id (standard order); a transcript whose scrubbing raises `ValueError` is left out and its id added to `errors`. Each result is the result of `scrub_transcript` plus a `"summary"` key from `summary` (with the number of messages the transcript had). Return `{"results": ..., "errors": ..., "totals": ...}`, where `results` maps ids to results (in id order) and `totals` sums each of the four stats over all results.

**`scrub/review.py`**
- `choose_reviews(values, costs, budgets)`: choose which transcripts go to a human review after scrubbing. There are n candidate transcripts, and `values[i]` is transcript i's review priority (an int, at least 1). There are m budgets (such as reviewer minutes and characters read): `budgets[j]` is an int, and `costs[j][i]` is transcript i's cost (an int, at least 0) against budget j. Return a list of distinct transcript indices whose total cost against every budget j is at most `budgets[j]`, with as large a total priority as you can find. For inputs with up to 250 transcripts and 8 budgets, a call must return within 2 seconds. A choice that breaks a budget, repeats an index or comes back late scores nothing on that input; otherwise its total must be at least 99.5% of the best total known for that input.
