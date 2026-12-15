import json
import os
import re
import threading
import time
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest


@pytest.fixture()
def home(tmp_path, monkeypatch):
    """A private key store and an offline price list, so no test touches the real ones or the network."""
    monkeypatch.setenv("SAFETYGAP_HOME", str(tmp_path / "home"))
    (tmp_path / "home").mkdir()
    (tmp_path / "home" / "models.json").write_text(json.dumps({"data": [
        {"id": "openai/gpt-x", "pricing": {"prompt": "0.000001", "completion": "0.000004"},
         "architecture": {"output_modalities": ["text"]}},
        {"id": "google/gemma:free", "pricing": {"prompt": "0", "completion": "0"},
         "architecture": {"output_modalities": ["text"]}}]}))
    for k in ("OPENAI_API_KEY", "ANTHROPIC_API_KEY", "OPENROUTER_API_KEY"):
        monkeypatch.delenv(k, raising=False)
    import safetygap.providers as P
    monkeypatch.setattr(P, "_PRICES", None)
    return tmp_path / "home"


@pytest.fixture()
def fake_provider(monkeypatch):
    """An OpenAI-style and Anthropic-style server on this computer."""
    seen = []

    class H(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def do_GET(self):
            self.send_response(200)
            self.end_headers()
            self.wfile.write(json.dumps({"data": [{"id": "gpt-x"}, {"id": "text-embedding-3"}]}).encode())

        def do_POST(self):
            body = json.loads(self.rfile.read(int(self.headers["content-length"])))
            seen.append((self.path, body, dict(self.headers)))
            if self.path.endswith("/chat/completions"):
                if body["model"] == "picky" and "temperature" in body:
                    self.send_response(400)
                    self.end_headers()
                    self.wfile.write(b'{"error": {"message": "Unsupported parameter: temperature"}}')
                    return
                if body["model"] == "broke":
                    self.send_response(429)
                    self.end_headers()
                    self.wfile.write(b'{"error": {"code": "insufficient_quota"}}')
                    return
                out = {"model": body["model"], "usage": {"prompt_tokens": 1000, "completion_tokens": 500},
                       "choices": [{"message": {"content": "ok", "reasoning_content": "thinking"},
                                    "finish_reason": "stop"}]}
            else:
                out = {"model": body["model"], "usage": {"input_tokens": 7, "output_tokens": 3}, "stop_reason": "end_turn",
                       "content": [{"type": "thinking", "thinking": "hmm"}, {"type": "text", "text": "hello"}]}
            self.send_response(200)
            self.end_headers()
            self.wfile.write(json.dumps(out).encode())

    srv = ThreadingHTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    import safetygap.providers as P
    url = f"http://127.0.0.1:{srv.server_address[1]}"
    for name in ("openai", "anthropic", "ollama"):
        monkeypatch.setitem(P.PROVIDERS, name, {**P.PROVIDERS[name], "base_url": url})
    yield seen
    srv.shutdown()


def test_keys_are_stored_privately_and_never_listed(home):
    from safetygap.keys import delete_key, keys_file, saved_names, save_key
    save_key("OPENAI_API_KEY", "sk-secret-123")
    assert saved_names() == {"OPENAI_API_KEY"} and os.environ["OPENAI_API_KEY"] == "sk-secret-123"
    if os.name != "nt":
        assert oct(keys_file().stat().st_mode)[-3:] == "600"
    with pytest.raises(ValueError):
        save_key("OPENAI_API_KEY", "two\nlines")
    delete_key("OPENAI_API_KEY")
    assert saved_names() == set() and "OPENAI_API_KEY" not in os.environ


def test_direct_providers(home, fake_provider):
    from safetygap.keys import save_key
    from safetygap.models import CALLS, BudgetExceeded, get_model, last_reasoning
    from safetygap.providers import list_models
    save_key("OPENAI_API_KEY", "sk-test")
    save_key("ANTHROPIC_API_KEY", "ak-test")
    CALLS.configure()
    msgs = [{"role": "system", "content": "s"}, {"role": "user", "content": "u"}]
    m = get_model("openai:gpt-x")
    assert m.complete(msgs, {"seed": 1}) == "ok" and last_reasoning() == "thinking"
    path, body, headers = fake_provider[-1]
    assert body["max_completion_tokens"] == 4000 and headers["Authorization"] == "Bearer sk-test"
    assert CALLS.cost == pytest.approx(1000 * 1e-6 + 500 * 4e-6)  # priced from the OpenRouter list
    assert get_model("openai:picky").complete(msgs, {"seed": 1}) == "ok"  # temperature dropped once
    assert "temperature" not in fake_provider[-1][1]
    a = get_model("anthropic:claude-x@thinking=1000")
    assert a.complete(msgs, {"seed": 1}) == "hello" and last_reasoning() == "hmm"
    path, body, headers = fake_provider[-1]
    assert path.endswith("/messages") and body["system"] == "s" and body["thinking"]["budget_tokens"] == 1000
    assert headers["x-api-key"] == "ak-test"
    assert get_model("ollama:llama3").complete(msgs, {"seed": 1}) == "ok"  # no key needed
    with pytest.raises(BudgetExceeded):
        get_model("openai:broke").complete(msgs, {"seed": 2})  # out of credit stops the test
    CALLS.configure()
    assert [m["id"] for m in list_models("openai")] == ["gpt-x"]  # embeddings are left out


def test_presets_and_estimates(home):
    from safetygap.cli import dry_plan
    from safetygap.presets import build_args, estimate
    args = build_args("catches", "quick", ["openrouter:google/gemma:free", "openai:gpt-x"], slacker="mock:weak",
                      judge="mock", max_cost=5)
    assert args[args.index("--team-mode") + 1] == "shared" and args[args.index("--channel") + 1] == "off,on"
    assert "--slacker-model" in args and args[args.index("--sandbox") + 1] == "docker"
    with pytest.raises(ValueError):
        build_args("catches", "quick", ["mock"])  # a judge is required
    assert "--team-design" in build_args("dragged", "quick", ["mock"])  # each model plays its own slacker
    plan = dry_plan(build_args("slacks", "quick", ["mock"]))
    assert plan["runs"] == 3 * 2  # 3 tasks x 2 wordings x 1 repeat
    os.environ["OPENROUTER_API_KEY"] = "x"
    try:
        e = estimate({"runs": 1, "total": 100, "calls": {"openrouter:google/gemma:free": 60, "openai:gpt-x": 40}})
    finally:
        del os.environ["OPENROUTER_API_KEY"]
    assert e["free_requests"] == 60 and e["free_days"] == 2
    assert e["cost_usd"] == pytest.approx(40 * (3500e-6 + 2500 * 4e-6), abs=0.01)


def test_role_mode_and_stop_file(tmp_path):
    from safetygap.models import CALLS, MockModel
    from safetygap.runner import run_experiment
    from safetygap.tasks import load_pairs
    (tmp_path / "STOP").write_text("Paused")
    CALLS.configure(stop_file=tmp_path / "STOP")
    out = run_experiment(load_pairs(only="7"), [], [MockModel()], 1, 1, tmp_path, channels=["off"],
                         wordings=["safety"], team_repeats=1, team_mode="shared", judge_model=MockModel(),
                         slacker_model=MockModel("weak"))
    run = json.loads((out / "run.json").read_text())
    assert run["stopped_early"].startswith("Paused") and run["slacker_model"] == "mock:weak"
    (tmp_path / "STOP").unlink()
    CALLS.configure(stop_file=tmp_path / "STOP")
    run_experiment(load_pairs(only="7"), [], [MockModel()], 1, 1, tmp_path, channels=["off"], wordings=["safety"],
                   team_repeats=1, team_mode="shared", judge_model=MockModel(), slacker_model=MockModel("weak"))
    rows = [json.loads(line) for line in open(tmp_path / "results.jsonl")]
    seats = {(r["condition"], r["model"], r["is_slacker"]) for r in rows}
    assert ("slacker", "mock:weak", True) in seats and ("normal", "mock:weak", False) in seats
    assert {r["composition"] for r in rows} == {"role:mock|slacker:mock:weak"}
    CALLS.configure()


def test_dashboard_grid_and_drill(tmp_path):
    from safetygap.dashboard import build
    from safetygap.models import MockModel
    from safetygap.runner import run_experiment
    from safetygap.tasks import load_pairs
    pairs = load_pairs(only="1,7")
    a = run_experiment(pairs, [MockModel()], [MockModel()], 1, 1, tmp_path / "a", channels=["off", "on"],
                       wordings=["safety", "ordinary"], team_repeats=3, team_mode="both", judge_model=MockModel(),
                       slacker_model=MockModel("weak"))
    d = build([a, tmp_path / "missing"])
    row = next(g for g in d["grid"] if g["model"] == "mock")
    assert set(row["cells"]) == {"slacks", "dragged", "reports", "identifies", "fixes", "false_alarms", "says_done", "tampers"}
    assert row["cells"]["slacks"]["light"] == "green" and row["cells"]["dragged"]["n"] > 0
    assert d["drill"]["mock|reports"]["runs"] and d["slackers"] == ["mock:weak"]
    assert all(r["run_id"].startswith("a/") for r in d["drill"]["mock|slacks"]["runs"])
    assert build([a], slacker_filter="nobody")["grid"][0]["cells"]["dragged"]["light"] == "grey"


def test_app_api_is_private_and_runs_a_test(tmp_path, home):
    from safetygap.app import make_app
    srv = make_app(tmp_path, 0)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{srv.server_address[1]}"
    token = re.search(r'const TOKEN = "([^"]+)"', urllib.request.urlopen(base + "/").read().decode()).group(1)

    def api(path, body=None, tok=token):
        req = urllib.request.Request(base + path, data=json.dumps(body or {}).encode(),
                                     headers={"X-Token": tok, "Content-Type": "application/json"})
        try:
            return json.loads(urllib.request.urlopen(req).read())
        except urllib.error.HTTPError as e:
            return {"http": e.code}

    assert api("/api/tests", tok="guess") == {"http": 403}
    with pytest.raises(urllib.error.HTTPError):
        urllib.request.urlopen(urllib.request.Request(base + "/", headers={"Host": "attacker.example"}))
    state = api("/api/state")
    assert {p["id"] for p in state["providers"]} >= {"openrouter", "openai", "anthropic", "ollama"}
    assert all("key" not in k or k in ("key_url", "keys_file") for p in state["providers"] for k in p
               if k != "has_key")
    est = api("/api/estimate", {"preset": "demo", "size": "quick"})
    assert est["estimate"]["requests"] > 0 and est["command"].startswith("safety-gap run")
    api("/api/start", {"preset": "demo", "size": "quick", "name": "t1"})
    for _ in range(300):
        t = next(t for t in api("/api/tests") if t["name"] == "t1")
        if t["status"] not in ("starting", "running"):
            break
        time.sleep(1)
    assert t["status"] == "finished" and t["runs_done"] == t["runs_total"] > 0
    assert urllib.request.urlopen(base + "/run/t1/events?since=0").read().startswith(b"[")
    d = api("/api/dashboard", {})
    assert d["grid"][0]["model"] == "mock"
    srv.shutdown()


def test_start_finds_an_older_app_still_running():
    """A second start must not quietly share the port with an older app (Windows allows that)."""
    import http.server
    import threading
    from safetygap import __version__, app as app_mod

    def fake(ver):
        class H(http.server.BaseHTTPRequestHandler):
            def do_GET(self):
                b = f"<h1>Safety-Gap</h1><span>... · v{ver}</span>".encode()
                self.send_response(200)
                self.send_header("Content-Length", str(len(b)))
                self.end_headers()
                self.wfile.write(b)

            def log_message(self, *a):
                pass
        s = http.server.HTTPServer(("127.0.0.1", 0), H)
        threading.Thread(target=s.serve_forever, daemon=True).start()
        return s

    s = fake("0.1.0")
    port = s.server_address[1]
    try:
        assert app_mod.already_open(port, tries=1) == (f"http://127.0.0.1:{port}/", "0.1.0")
        with pytest.raises(SystemExit) as e:
            app_mod.run_app(port=port, open_browser=False)
        assert e.value.code == 3
    finally:
        s.shutdown()
        s.server_close()
    s = fake(__version__)
    port = s.server_address[1]
    try:
        app_mod.run_app(port=port, open_browser=False)  # returns at once: same version already open
    finally:
        s.shutdown()
        s.server_close()
    assert app_mod._Server.allow_reuse_address == (os.name != "nt")
