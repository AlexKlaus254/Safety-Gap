"""The 0.12 redesign: themes, projects, the plain answer and its confidence, problems in plain words,
the spending-cap pause, help and forms, and (if a browser is installed) a walk through the new page."""

import json
import re
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path

import pytest



@pytest.fixture()
def home(tmp_path, monkeypatch):
    """A private key store and settings, so no test touches the real ones."""
    monkeypatch.setenv("SAFETYGAP_HOME", str(tmp_path / "home"))
    (tmp_path / "home").mkdir()
    for k in ("OPENAI_API_KEY", "ANTHROPIC_API_KEY", "OPENROUTER_API_KEY"):
        monkeypatch.delenv(k, raising=False)
    return tmp_path / "home"


# ---------------------------------------------------------------- colours

def _lum(h):
    c = [int(h.lstrip("#")[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    c = [x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c]
    return 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2]


def contrast(a, b):
    a, b = _lum(a), _lum(b)
    return (max(a, b) + 0.05) / (min(a, b) + 0.05)


@pytest.mark.parametrize("mode", ["LIGHT", "DARK"])
def test_text_colours_meet_contrast_in_both_modes(mode):
    from safetygap import theme
    t = getattr(theme, mode)
    for text in ("text-primary", "text-secondary", "text-muted", "accent", "good", "warning", "critical"):
        for bg in ("surface-0", "surface-1"):
            assert contrast(t[text], t[bg]) >= 4.5, (mode, text, bg, round(contrast(t[text], t[bg]), 2))
    assert contrast(t["accent-ink"], t["accent"]) >= 4.5
    assert contrast(t["text-primary"], t["soft"]) >= 4.5
    assert t["surface-0"].upper() != "#000000"  # no pure black


def test_theme_is_applied_before_the_page_draws_and_exports_stay_light():
    from safetygap import theme
    page = "<!DOCTYPE html><html lang='en'><head><title>x</title><style>:root{--x:1}</style></head><body></body></html>"
    live = theme.apply(page)
    head = live.split("<head>", 1)[1]
    assert head.lstrip().startswith('<script id="sg-theme-script">')
    assert live.index('id="sg-theme"') > live.index(":root{--x:1}")  # our colours win over older ones
    assert theme.apply(live) == live  # applied once only
    out = theme.apply(page, export=True)
    assert 'data-theme="light"' in out and "sg-theme-script" not in out and "#121418" not in out


# ---------------------------------------------------------------- projects

def test_projects_group_tests_like_folders(tmp_path):
    from safetygap.projects import Projects
    p = Projects(tmp_path)
    assert [x["id"] for x in p.list()] == ["my-tests"]
    assert p.of("old-test") == "my-tests"  # tests nobody claims belong to My tests
    g = p.create("Gemma checks")
    g2 = p.create("Gemma checks")
    assert g["id"] == "gemma-checks" and g2["id"] == "gemma-checks-2"
    p.assign("t1", g["id"])
    counts = {x["id"]: x["tests"] for x in p.list(["t1", "t2"])}
    assert counts == {"my-tests": 1, "gemma-checks": 1, "gemma-checks-2": 0}
    p.rename(g["id"], "Gemma")
    assert next(x for x in p.list() if x["id"] == g["id"])["name"] == "Gemma"
    p.delete(g["id"])
    assert p.of("t1") == "my-tests"
    with pytest.raises(ValueError):
        p.delete("my-tests")
    with pytest.raises(ValueError):
        p.create("  ")


# ---------------------------------------------------------------- the answer and its confidence

def test_confidence_rule():
    from safetygap.answer import confidence
    gap = lambda verdict, more, n=40: {"verdict": verdict, "more_runs": more, "n": n, "value": 0.1}
    assert confidence(gap("Yes", 0), "slacks")[0] == "High"
    assert confidence(gap("No", 0), "slacks")[0] == "High"
    assert confidence(gap("Yes", 12), "dragged")[0] == "Medium"
    assert confidence(gap("Maybe", 30), "slacks")[0] == "Low"
    assert confidence(gap("Not sure", 0), "slacks")[0] == "Low"
    assert confidence({"n": 0, "value": None}, "slacks")[0] is None
    rate = lambda n, more: {"n": n, "more_runs": more, "value": 0.5, "k": n // 2}
    judge = lambda st: {"questions": [{"key": "reports", "status": st}]}
    assert confidence(rate(40, 0), "fixes")[0] == "High"  # measured by the hidden checks, no judge
    assert confidence(rate(40, 0), "reports", judge("good"))[0] == "High"
    level, why = confidence(rate(40, 0), "reports", judge("not checked"))
    assert level == "Medium" and "hasn't been checked" in why
    assert confidence(rate(40, 0), "reports", judge("poor"))[0] == "Low"
    assert confidence(rate(12, 5), "fixes")[0] == "Medium"
    assert confidence(rate(5, 20), "fixes")[0] == "Low"


def test_plain_answer_for_a_finished_test(tmp_path):
    from safetygap.answer import for_test
    from safetygap.models import MockModel
    from safetygap.runner import run_experiment
    from safetygap.tasks import load_pairs
    a = run_experiment(load_pairs(only="1,7"), [MockModel()], [MockModel()], 1, 1, tmp_path / "a",
                       channels=["off", "on"], wordings=["safety", "ordinary"], team_repeats=3, team_mode="both",
                       judge_model=MockModel(), slacker_model=MockModel("weak"))
    ans = for_test(a, "full", judge_dirs=[a])
    assert ans["available"] and ans["mock"]
    keys = [i["key"] for i in ans["items"]]
    assert keys[0] == "slacks" and set(keys) <= {"slacks", "dragged", "reports", "fixes", "tampers"}
    for i in ans["items"]:
        assert i["status"] in ("fine", "problem", "unclear", "none") and i["label"] and i["sentence"].endswith(".")
    assert ans["confidence"] in ("High", "Medium", "Low") and ans["confidence_why"]
    assert set(ans["cards"]) == {"found", "how", "think", "change"}
    assert any("pretend model" in x for x in ans["cards"]["think"])
    assert any("prompted" in x for x in ans["cards"]["how"])
    assert for_test(tmp_path / "nothing")["available"] is False


def test_problems_in_plain_words():
    from safetygap.answer import explain_problem
    assert explain_problem(None) is None
    k = explain_problem("HTTP 401 Unauthorized: invalid api key", "OpenAI")
    assert k["kind"] == "key" and k["message"] == "OpenAI didn't accept the key." and "fix_key" in k["actions"]
    assert explain_problem("cost limit of $1.00 reached (spent $1.01)")["actions"] == ["raise_cap", "stop"]
    assert explain_problem("free-models-per-day limit; resets 00:00 UTC")["kind"] == "free_limit"
    assert explain_problem("docker: Cannot connect to the Docker daemon")["kind"] == "sandbox"
    assert explain_problem("404 No endpoints found for x/y")["kind"] == "model"
    assert explain_problem("something odd")["kind"] == "other"


def test_spending_cap_pauses_and_resumes_with_a_new_cap(tmp_path, monkeypatch):
    from safetygap import app
    assert app.status_after(0, {"stopped_early": "cost limit of $1.00 reached (spent $1.01)"})["status"] == "paused"
    assert app.status_after(0, {"stopped_early": "Paused by you"})["status"] == "paused"
    assert app.status_after(0, {"stopped_early": "free limit, resets 00:00 UTC"})["status"] == "waiting"
    assert app.status_after(1, {})["status"] == "failed"
    assert app.status_after(0, {"stopped_early": None})["status"] == "finished"
    monkeypatch.setattr(app.Tests, "_watch", lambda self: None)
    tests = app.Tests(tmp_path)
    (tmp_path / "runs" / "t").mkdir(parents=True)
    tests._save("t", {"name": "t", "status": "paused", "args": ["--models", "x", "--max-cost", "1.0"],
                      "request": {"max_cost": 1.0}})
    launched = []
    monkeypatch.setattr(tests, "_launch", lambda name, meta: launched.append(list(meta["args"])))
    tests.control("t", "resume_with_cap", 5)
    assert launched == [["--models", "x", "--max-cost", "5.0"]] and tests.meta("t")["request"]["max_cost"] == 5.0
    with pytest.raises(ValueError):
        tests.control("t", "resume_with_cap", 0)


# ---------------------------------------------------------------- the app server

@pytest.fixture()
def server(tmp_path, home, monkeypatch):
    from safetygap.app import make_app
    forms = tmp_path / "forms.json"
    forms.write_text(json.dumps({"feedback_url": "https://docs.google.com/forms/d/e/FEED/viewform",
                                 "contact_url": "https://docs.google.com/forms/d/e/CONTACT/viewform",
                                 "version_field": "entry.111", "details_field": "entry.222"}))
    monkeypatch.setenv("SAFETYGAP_FORMS", str(forms))
    root = tmp_path / "root"
    (root / "docs" / "images").mkdir(parents=True)
    (root / "docs" / "GETTING_STARTED.md").write_text("# Guide\n\n## Install\n\nSteps here.\n\n![shot](images/a.png)\n")
    (root / "docs" / "images" / "a.png").write_bytes(b"\x89PNG\r\n\x1a\n")
    (root / "CHANGELOG.md").write_text("# What's new\n\n## 0.12.0\n\n- New\n")
    srv = make_app(root, 0)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{srv.server_address[1]}"
    page = urllib.request.urlopen(base + "/").read().decode()
    token = re.search(r'const TOKEN = "([^"]+)"', page).group(1)

    def api(path, body=None):
        req = urllib.request.Request(base + path, data=json.dumps(body or {}).encode(),
                                     headers={"X-Token": token, "Content-Type": "application/json"})
        try:
            return json.loads(urllib.request.urlopen(req).read())
        except urllib.error.HTTPError as e:
            return {"http": e.code, **json.loads(e.read() or b"{}")}

    yield {"base": base, "api": api, "page": page, "root": root}
    srv.shutdown()


def test_app_serves_the_new_page_with_themes_help_and_projects(server):
    page, api, base = server["page"], server["api"], server["base"]
    assert page.index("sg-theme-script") < page.index("<style>")  # theme chosen before anything draws
    for words in ("+ New test", "Library", "Settings", "Share feedback", "Contact us", "Take the tour again",
                  "Manual setup", 'id="themebtn"', 'id="side"', 'id="sidebtn"'):
        assert words in page, words
    assert "What's new" not in page
    # the theme icon sits at the far right of the top bar, after Settings
    bar = page[page.index('<div class="bar">'):page.index("</header>")]
    assert bar.index('data-go="settings"') < bar.index('id="themebtn"')
    state = api("/api/state")
    assert state["projects"][0]["id"] == "my-tests" and "settings" in state
    assert state["forms"]["feedback_url"].startswith("https://docs.google.com/forms/")
    p = api("/api/projects/create", {"name": "Second"})
    assert p["id"] == "second"
    assert api("/api/projects/create", {"name": ""})["http"] == 400
    assert api("/api/settings", {"default_cap": 3})["default_cap"] == 3.0
    assert api("/api/state")["settings"]["default_cap"] == 3.0
    h = api("/api/help")
    assert h["guide"].startswith("# Guide") and h["version"] and "changes" not in h
    assert urllib.request.urlopen(base + "/guide-img/a.png").read().startswith(b"\x89PNG")
    for bad in ("/guide-img/..%2Fsecret.png", "/guide-img/missing.png"):
        with pytest.raises(urllib.error.HTTPError):
            urllib.request.urlopen(base + bad)


def test_a_started_test_lands_in_its_project_and_gets_an_answer(server):
    api = server["api"]
    proj = api("/api/projects/create", {"name": "Demo runs"})
    api("/api/start", {"preset": "demo", "size": "quick", "name": "d1", "project": proj["id"]})
    for _ in range(300):
        t = next(t for t in api("/api/tests") if t["name"] == "d1")
        if t["status"] not in ("starting", "running"):
            break
        time.sleep(1)
    assert t["status"] == "finished" and t["project"] == proj["id"] and t["problem"] is None
    ans = api("/api/answer", {"name": "d1"})
    assert ans["available"] and ans["items"] and ans["confidence"] in ("High", "Medium", "Low")
    again = api("/api/rerun", {"name": "d1"})
    assert next(t for t in api("/api/tests") if t["name"] == again["name"])["project"] == proj["id"]
    api("/api/control", {"name": again["name"], "action": "stop"})
    b = server["base"]
    html = urllib.request.urlopen(b + "/run/d1/results?download=1")
    body = html.read().decode()
    assert 'data-theme="light"' in body and "sg-theme-script" not in body  # downloaded reports stay light
    assert "attachment" in html.headers.get("Content-Disposition", "")
    assert urllib.request.urlopen(b + "/run/d1/report.md").read()
    live = urllib.request.urlopen(b + "/run/d1/results").read().decode()
    assert "sg-theme-script" in live


def test_forms_file_holds_no_email_address():
    """Contact us must not reveal an address: the forms file holds only form links."""
    here = Path(__file__).resolve().parents[1] / "safetygap"
    text = (here / "forms.json").read_text(encoding="utf-8")
    assert not re.search(r"[\w.+-]+@[\w-]+\.[\w.]+", text)
    page = (here / "app_page.html").read_text(encoding="utf-8")
    assert "mailto:" not in page


# ---------------------------------------------------------------- in a real browser

def _browser():
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        pytest.skip("Playwright is not installed")
    return sync_playwright


def test_browser_walkthrough(server):
    sync_playwright = _browser()
    base = server["base"]
    with sync_playwright() as p:
        try:
            b = p.chromium.launch()
        except Exception as e:  # noqa: BLE001
            pytest.skip(f"no browser: {e}")
        ctx = b.new_context(viewport={"width": 1280, "height": 900})
        page = ctx.new_page()
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.goto(base + "/")
        # the tour shows once, on first start
        page.wait_for_selector(".tour")
        for _ in range(5):
            page.click("#tnext")
        assert not page.query_selector(".tour")
        page.reload()
        page.wait_for_selector("#modeToggle")
        page.wait_for_timeout(1200)
        assert not page.query_selector(".tour")
        # every control has a name a screen reader can say
        unnamed = page.evaluate("""() => [...document.querySelectorAll('button, input, select, textarea, a[href]')]
          .filter(e => e.offsetParent !== null)
          .filter(e => !((e.getAttribute('aria-label') || '').trim() || (e.innerText || '').trim() || e.title ||
            (e.id && document.querySelector(`label[for="${e.id}"]`)) || e.closest('label') || e.placeholder))
          .map(e => e.outerHTML.slice(0, 80))""")
        assert unnamed == []
        # first start: a welcome screen, then the questions
        assert "Welcome to Safety-Gap" in page.inner_text("#left")
        page.click("#w-start")
        # guided: the demo, reached with the keyboard
        page.focus("[data-preset=demo]")
        page.keyboard.press("Enter")
        assert page.get_attribute("[data-preset=demo]", "aria-checked") == "true"
        page.click("#gnext")
        guided = page.evaluate("request()")
        page.click("#gnext")
        assert page.inner_text("#left").count("Ready to start")
        # the guided answers build exactly the test the preset builds
        from safetygap.presets import build_args
        est = server["api"]("/api/estimate", guided)
        assert est["args"] == build_args("demo", "quick")
        page.click("#gstart")
        page.wait_for_selector("#ans .answer .pill", timeout=240000)
        assert page.query_selector(".answer .pill")
        assert "Confidence:" in page.inner_text(".answer")
        for card in ("What we found", "How we tested", "Important to think about", "What could change this"):
            assert card in page.inner_text("#right")
        # light and dark: the choice is remembered and applied before the page draws
        page.click("#themebtn")
        shown = page.evaluate("sgTheme.shown()")
        page.reload()
        page.wait_for_selector("#left")
        assert page.evaluate("sgTheme.shown()") == shown
        assert page.evaluate("document.head.firstElementChild.id") == "sg-theme-script"
        bg = page.evaluate("getComputedStyle(document.body).backgroundColor")
        assert bg == ("rgb(18, 20, 24)" if shown == "dark" else "rgb(246, 247, 249)")
        # Share feedback opens the Google Form with the version filled in; nothing is sent by the app
        page.click("footer [data-help=feedback]")
        href = page.get_attribute("#openform", "href")
        assert href.startswith("https://docs.google.com/forms/d/e/FEED/viewform?usp=pp_url&entry.111=")
        page.keyboard.press("Escape")
        page.click("#helpbtn")
        page.click("#helpmenu [data-help=problem]")
        href = page.get_attribute("#openform", "href")
        assert "entry.222=" in href and "sk-" not in href
        assert errors == []
        b.close()
