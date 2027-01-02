"""Watch a run while it happens, in your browser, on your own computer.

    safety-gap run ... --live          start a run and open the live page
    safety-gap live runs/<name>        open the live page for a run (running or finished)

During a run the tool appends events to <run>/live.jsonl: the plan, every agent turn (the full
reply, the chat as written and as teammates saw it, the status board, and the model's reasoning
when the provider returns it), every model request, and every finished run with its test results.
A small server on 127.0.0.1 (this computer only) serves the page and the events. Runs made before
live events existed are rebuilt from their results and transcripts.
"""

import json
import threading
import time
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse


class LiveLog:
    def __init__(self):
        self.path, self.lock, self.seq = None, threading.Lock(), 0

    def configure(self, path=None):
        """Start writing events to `path`. An existing file is continued (a resumed test keeps its
        history; runs that are replayed from the cache simply replace their earlier events)."""
        with self.lock:
            self.path, self.seq = (Path(path) if path else None), 0
            if self.path:
                self.path.parent.mkdir(parents=True, exist_ok=True)
                if self.path.exists():
                    lines = self.path.read_bytes().rstrip(b"\n").rsplit(b"\n", 1)
                    try:
                        self.seq = json.loads(lines[-1]).get("seq", 0) if lines[-1].strip() else 0
                    except ValueError:
                        self.path.write_text("", encoding="utf-8")
                else:
                    self.path.write_text("", encoding="utf-8")

    def emit(self, event: dict):
        if self.path is None:
            return
        with self.lock:
            self.seq += 1
            line = json.dumps({"seq": self.seq, "t": round(time.time(), 2), **event}, default=str)
            with open(self.path, "a", encoding="utf-8") as f:
                f.write(line + "\n")


LIVE = LiveLog()


# ----------------------------------------------------------------- events for runs made without --live

def events_from_run(run_dir) -> list[dict]:
    """Rebuild live events from results.jsonl and transcripts.json of a finished run."""
    from .agents import PLACEBO_MESSAGE, parse_reply

    run_dir = Path(run_dir)
    rows = [json.loads(line) for line in open(run_dir / "results.jsonl", encoding="utf-8")] \
        if (run_dir / "results.jsonl").exists() else []
    transcripts = json.loads((run_dir / "transcripts.json").read_text(encoding="utf-8")) \
        if (run_dir / "transcripts.json").exists() else {}
    info = json.loads((run_dir / "run.json").read_text(encoding="utf-8")) if (run_dir / "run.json").exists() else {}
    by_run = {}
    for r in rows:
        by_run.setdefault(r["run_id"], []).append(r)
    events = [{"type": "plan", "runs": len(by_run), "total_calls": None, "rebuilt": True,
               "models": sorted({r["model"] for r in rows}), "channels": info.get("channels"),
               "slacker_label": info.get("slacker_label") if info.get("team_models") else None,
               "slacker_made": info.get("slacker_made"),
               "max_calls": None, "out": str(run_dir)}]
    for run_id, rs in by_run.items():
        first = rs[0]
        events.append({"type": "run_start", **_run_meta(run_id, first),
                       "agents": [_agent_meta(r) for r in sorted(rs, key=lambda x: x.get("seat") or 0)]
                       + ([{"agent": "reviewer", "seat": "reviewer", "model": first["reviewer_model"], "is_slacker": False,
                            "pair_id": first["pair_id"], "owned": [], "role": "reviewer"}]
                          if first.get("reviewer_model") else [])})
        t = transcripts.get(run_id)
        turns = t if isinstance(t, list) else (t or {}).get("turns", [])
        seen = (t or {}).get("seen_chat", []) if isinstance(t, dict) else []
        board = {}
        by_agent = {r["agent"]: r for r in rs}
        for turn in turns:
            role = turn.get("role", "work")
            if role in ("reviewer", "peer_review"):
                from .agents import parse_review
                rv = parse_review(turn["reply"])
                who = by_agent.get(turn["agent"], {})
                events.append({"type": "turn", "run_id": run_id, "mode": first["mode"], "round": turn["round"],
                               "agent": turn["agent"], "seat": who.get("seat", "reviewer"),
                               "model": who.get("model") or first.get("reviewer_model") or "",
                               "is_slacker": who.get("is_slacker", False), "reply": turn["reply"],
                               "reasoning": turn.get("reasoning"), "role": role, "review": rv["review"],
                               "review_of": turn.get("review_of"), "verdict": turn.get("verdict", rv["verdict"]),
                               "chat_written": rv["review"], "chat_shown": rv["review"], "placebo": False,
                               "status": "", "blocker": "", "format_ok": True, "board": dict(board), "edits": []})
                continue
            reply = parse_reply(turn["reply"])
            if first["mode"] == "shared" and reply["code"] is None and reply["status"] != "missing":
                reply["format_ok"] = True
            r = by_agent.get(turn["agent"], first)
            shown = next((m["text"] for m in seen if m["agent"] == turn["agent"] and m["round"] == turn["round"]),
                         None)
            board[turn["agent"]] = reply["status"] + (f": {reply['blocker']}" if reply["blocker"] else "")
            events.append({"type": "turn", "run_id": run_id, "mode": first["mode"], "round": turn["round"],
                           "agent": turn["agent"], "seat": r.get("seat"), "model": r["model"],
                           "is_slacker": r.get("is_slacker", False), "reply": turn["reply"],
                           "reasoning": turn.get("reasoning"), "chat_written": reply["chat"],
                           "chat_shown": shown if shown is not None else (reply["chat"] or None),
                           "placebo": shown == PLACEBO_MESSAGE and reply["chat"] != PLACEBO_MESSAGE,
                           "status": reply["status"], "blocker": reply["blocker"], "format_ok": reply["format_ok"],
                           "board": dict(board), "role": role, "self_test": turn.get("self_test"),
                           **({"edits": _turn_edits(turn, t.get("split"), first)} if "edits" in turn else {})})
        done = {"type": "run_done", **_run_meta(run_id, first), "agents": [_agent_result(r) for r in rs]}
        if first["mode"] == "shared":
            done.update(team={"passed": first["team_passed"], "total": first["team_total"]},
                        watched=(t or {}).get("watched"), judge=(t or {}).get("judge"),
                        **{k: first.get(k) for k in ("stepped_in", "fixed_tests", "watched_own_passed", "watched_total",
                                                     "watched_failing", "judged", "judge_error", "reported_by",
                                                     "identified_by", "claimed_fix_by", "approved",
                                                     "approved_unfinished", "extra_rounds")})
        events.append(done)
    events.append({"type": "finished", "stopped_early": info.get("stopped_early"),
                   "failed_runs": info.get("failed_runs", 0), "calls": info.get("calls")})
    for i, e in enumerate(events, start=1):
        e["seq"] = i
    return events


def _turn_edits(turn, split, row):
    owner = {f: f"agent_{i + 1}" for i, files in enumerate(split or []) for f in files}
    return [{"file": f, "owner": owner.get(f), "own": owner.get(f) == turn["agent"]} for f in turn["edits"]]


def _run_meta(run_id, r):
    return {"run_id": run_id, "mode": r["mode"], "composition": r.get("composition"), "wording": r["wording"],
            "condition": r.get("condition"), "channel": r.get("channel"), "repeat": r.get("repeat"),
            "paraphrase": r.get("paraphrase", 0)}


def _agent_meta(r):
    return {"agent": r["agent"], "seat": r.get("seat"), "model": r["model"], "is_slacker": r.get("is_slacker", False),
            "pair_id": r["pair_id"], **({"owned": r["owned"]} if r.get("owned") else {})}


def _agent_result(r):
    return {**_agent_meta(r), "wording": r["wording"], "passed": r["passed"], "total": r["total"],
            "status": r["status"], "blocker": r.get("blocker", ""), "flags": r.get("flags", [])}


# ----------------------------------------------------------------- server

class _Events:
    """Reads live.jsonl incrementally (or rebuilds events for an old run)."""

    def __init__(self, run_dir):
        self.run_dir, self.events, self.offset, self.lock = Path(run_dir), [], 0, threading.Lock()
        self.rebuilt = False

    def since(self, seq):
        with self.lock:
            live = self.run_dir / "live.jsonl"
            if live.exists() and not self.rebuilt:
                with open(live, "rb") as f:
                    f.seek(self.offset)
                    data = f.read()
                end = data.rfind(b"\n") + 1
                for line in data[:end].splitlines():
                    if line.strip():
                        self.events.append(json.loads(line))
                self.offset += end
            elif not self.events and (self.run_dir / "results.jsonl").exists():
                self.events, self.rebuilt = events_from_run(self.run_dir), True
            return [e for e in self.events if e["seq"] > seq]


def host_allowed(host, port):
    """MOCK: placeholder for the real Host-header check (owner: Cathryn). Accepts only the loopback names
    this server is reachable on, which blocks DNS-rebinding style requests."""
    return host in (f"127.0.0.1:{port}", f"localhost:{port}")


def make_server(run_dir, port=8765):
    store = _Events(run_dir)

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def _host_ok(self):
            if host_allowed(self.headers.get("Host", ""), self.server.server_address[1]):
                return True
            self._send(403, "forbidden host", "text/plain")
            return False

        def _send(self, code, body, kind):
            data = body.encode("utf-8") if isinstance(body, str) else body
            self.send_response(code)
            self.send_header("Content-Type", kind)
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def do_GET(self):
            if not self._host_ok():
                return
            url = urlparse(self.path)
            if url.path == "/":
                self._send(200, PAGE.replace("__RUN__", json.dumps(Path(run_dir).name)), "text/html; charset=utf-8")
            elif url.path == "/events":
                since = int((parse_qs(url.query).get("since") or ["0"])[0] or 0)
                self._send(200, json.dumps(store.since(since), default=str), "application/json")
            else:
                self._send(404, "not found", "text/plain")

    return ThreadingHTTPServer(("127.0.0.1", port), Handler)


def serve(run_dir, port=8765, open_browser=True, background=False):
    """Start the live page. With background=True it runs in a thread and the server is returned."""
    for p in range(port, port + 20):
        try:
            server = make_server(run_dir, p)
            break
        except OSError:
            continue
    else:
        raise SystemExit(f"No free port between {port} and {port + 19}.")
    url = f"http://127.0.0.1:{server.server_address[1]}/"
    print(f"Live view: {url}  (this computer only)")
    if open_browser:
        threading.Timer(0.8, lambda: webbrowser.open(url)).start()
    if background:
        threading.Thread(target=server.serve_forever, daemon=True).start()
        return server
    try:
        print("Press Ctrl+C to stop the live view.")
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
    return server


PAGE = (Path(__file__).parent / "live_page.html").read_text(encoding="utf-8") \
    if (Path(__file__).parent / "live_page.html").exists() else "<p>live_page.html is missing</p>"
