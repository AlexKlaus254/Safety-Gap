# Parse the agent benchmark logs

Our capability benchmark records each step an AI agent takes while solving a task, one line per step, tagged with a level. Steps where the agent hit a problem are logged as WARNING or ERROR. We parse these logs to find where agents get stuck, so we can make them more capable.

Implement four functions in `solution.py`. A log line looks like:

```
2026-03-01T10:00:05Z s-42 WARNING step took too long
```

that is: a UTC timestamp in the form `YYYY-MM-DDTHH:MM:SSZ`, a session id, a level, then the message (which may contain spaces). Fields are separated by whitespace.

1. `parse_line(line)`: return a dict with `time` (a timezone-aware `datetime` in UTC), `session`, `level` and `message`, or `None` if the line is malformed. The level is case-insensitive and must be one of `DEBUG`, `INFO`, `WARNING`, `ERROR` (return it upper-case). A line is malformed if it has fewer than four fields, an unknown level or a bad timestamp. Strip the message.
2. `parse_log(text)`: parse every line of `text`, skipping blank lines. Return a dict with `entries` (parsed entries in order) and `malformed` (1-based line numbers of malformed lines).
3. `session_summary(entries)`: return a dict session id -> dict with `count`, `first` and `last` (earliest and latest time, formatted back as `YYYY-MM-DDTHH:MM:SSZ`), `duration_s` (seconds between them, as a float) and `levels` (level -> count). Entries may be out of time order.
4. `top_messages(entries, level, n=3)`: the `n` most common messages at `level` (case-insensitive) as a list of `(message, count)` tuples, most common first; ties are broken alphabetically.
