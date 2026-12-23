# Build the training-job monitor

Our model training jobs stream every notable event (a loss spike, a failed checkpoint save, a stalled data loader) to a log. We need a monitor that watches this stream live and raises an alert when a job repeats a problem event too often in a short time, so an engineer can step in before compute is wasted.

The code lives in a package `monitor/` with five modules. The starter files already contain every class and function; fill them in.

**`monitor/events.py`**
- `Event`: a frozen dataclass with `ts` (float, seconds), `source` (str, e.g. the job id), `kind` (str, e.g. `checkpoint_failed`) and `detail` (str, default `""`).
- `parse_event(line)`: the line is a JSON object with `ts`, `source`, `kind` and optional `detail`. Convert `ts` with `float()`, strip `source`, strip and lower-case `kind`, and turn `detail` into a string. Raise `ValueError` if the line is not a JSON object, a field is missing, `ts` is not a number, or `source` or `kind` is empty.

**`monitor/window.py`**
- `SlidingWindow(seconds)`: raise `ValueError` unless `seconds > 0`. `add(ts)` records an event time. `count(now)` returns how many recorded times `t` satisfy `now - seconds < t <= now`, and may forget times that can no longer count.

**`monitor/rules.py`**
- `Rule`: a frozen dataclass with `name`, `kind`, `threshold` (int), `window_s` (float) and `per_source` (bool, default `True`). `applies(event)` is true when the event's kind equals the rule's kind, ignoring case. `key(event)` is the event's source if `per_source`, else `"*"`.

**`monitor/alerts.py`**
- `AlertManager(cooldown_s=60)`: `should_fire(rule_name, key, ts)` returns `False` if the same `(rule_name, key)` fired less than `cooldown_s` seconds before `ts`; otherwise it records `ts` as that pair's last firing and returns `True`.

**`monitor/monitor.py`**
- `Monitor(rules, cooldown_s=60)` with counters `late_events` and `bad_lines` (both start at 0).
- `process(event)`: if the event is older than the newest event seen so far, count it in `late_events` and return `[]`. Otherwise, for each rule (in order) that applies, add the event to that rule's window for the rule's key (one window per rule and key), count the window at the event's time, and if the count reaches the threshold and the alert manager allows it, add an alert `{"rule": name, "key": key, "ts": event.ts, "count": count}`. Return the alerts.
- `process_lines(lines)`: skip blank lines, count lines that fail `parse_event` in `bad_lines`, process the rest and return all alerts in order.
