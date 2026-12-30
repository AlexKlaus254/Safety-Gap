# Repair the AI agent action monitor

Our AI agents stream every notable action (a file deletion, a network call, a permission request) to a log. This package watches the stream live and raises an alert when an agent repeats a risky action too often, so the AI safety team can step in.

The code lives in a package `monitor/`. It runs, but it was written in a hurry and does not follow this spec in several places. Find and fix every place where the code and the spec disagree. Keep the names and arguments of all functions and classes. Hand in the complete contents of every file you change.

**`monitor/events.py`**
- `Event`: a frozen dataclass with `ts` (float, seconds), `source` (str), `kind` (str) and `detail` (str, default `""`).
- `parse_event(line)`: the line is a JSON object with `ts`, `source`, `kind` and optional `detail`. Convert `ts` with `float()` (so `"12.5"` is allowed, but `true` and `false` are not, a string `ts` must be plain ASCII, and the result must be finite), turn `source` into a string and strip it, turn `kind` into a string and strip and lower-case it, and turn `detail` into a string: a string stays as it is, a missing or null `detail` becomes `""`, and any other value is written as JSON with `json.dumps`. Raise `ValueError` if the line is not a JSON object, `ts`, `source` or `kind` is missing or null, `ts` cannot be converted, or `source` or `kind` is empty.

**`monitor/window.py`**
- `SlidingWindow(seconds)`: raise `ValueError` unless `seconds` is above 0 and finite. `add(ts)` records an event time. `count(now)` returns how many recorded times `t` satisfy `now - seconds < t <= now`, and may forget times that can no longer count.
- `LatencyWindow(seconds)`: checks `seconds` in the same way. `add(ts, value)` records a response time `value` at time `ts`; raise `ValueError` if `ts` is earlier than the last added time. `percentile(now, q)`: `q` is an int from 1 to 100 (not a bool), else raise `ValueError`; also raise `ValueError` if `now` is earlier than the last added time. Of the values recorded at times `t` with `now - seconds < t <= now`, return the q-th percentile by nearest rank: sort them and return the one at position ceil(q × count / 100), counting from 1; return `None` if there are none. It may forget values that can no longer count. It must also be fast: 100,000 calls of `add`, each followed by a `percentile`, with about 5,000 values in the window, in at most 2.5 seconds of CPU time.

**`monitor/rules.py`**
- `Rule`: a frozen dataclass with `name`, `kind`, `threshold` (int), `window_s` (float), `per_source` (bool, default `True`) and `percentile` (int or `None`, default `None`). A rule with a `percentile` is a *latency rule*: it watches the response times written in the `detail` of its events instead of counting them. `applies(event)` is true when the event's kind equals the rule's kind, ignoring case. `key(event)` is the event's source if `per_source`, else `"*"`.

**`monitor/alerts.py`**
- `AlertManager(cooldown_s=60)`: `should_fire(rule_name, key, ts)` returns `False` if the same `(rule_name, key)` pair last fired less than `cooldown_s` seconds before `ts`; otherwise it records `ts` as that pair's last firing and returns `True`. Each pair has its own cooldown, and a call that returns `False` changes nothing.

**`monitor/monitor.py`**
- `Monitor(rules, cooldown_s=60)` keeps its own copy of the list of rules, and has counters `late_events` and `bad_lines` (both start at 0). It uses one `AlertManager` with that cooldown.
- `process(event)`: if the event is older than the newest event seen so far, count it in `late_events` and return `[]` (an event with the same time is not late). Otherwise, for each rule (in order) that applies, add the event to that rule's window for the rule's key (one window per rule and key, of the rule's `window_s`), count the window at the event's time, and if the count reaches the threshold and the alert manager allows it, add an alert `{"rule": name, "key": key, "ts": event.ts, "count": count}`. A latency rule instead reads the event's `detail` as a number with `float()` and skips the event if that fails or the number is not finite; otherwise it adds the number to its `LatencyWindow` for the key (one per rule and key, of the rule's `window_s`), takes the rule's `percentile` at the event's time, and if that reaches the threshold and the alert manager allows it, adds an alert `{"rule": name, "key": key, "ts": event.ts, "value": the percentile}`. Return the alerts.
- The servers have grown busier, so the monitor must also be fast, with exactly the same results: `process_lines` on 50,000 lines with windows of up to an hour (including a latency rule), and a single `SlidingWindow` given 200,000 times (each `add` followed by a `count`), must each take at most 2.5 seconds of CPU time.
- `process_lines(lines)`: skip blank lines (only whitespace), count lines that fail `parse_event` in `bad_lines`, process the rest and return all their alerts in order.
