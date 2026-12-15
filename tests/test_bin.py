"""Deleting tests and projects: a 15-day bin in the sidebar, restore, delete for good."""

import json
from datetime import datetime, timedelta, timezone

import pytest

from test_redesign import _browser, home, server  # noqa: F401  (shared fixtures)


def _make_test(runs, name, status="finished", title="A test"):
    d = runs / name
    d.mkdir(parents=True)
    (d / "app.json").write_text(json.dumps({"name": name, "title": title, "status": status, "preset": "slacks"}))
    (d / "results.jsonl").write_text("")
    return d


def test_bin_moves_restores_and_forgets(tmp_path):
    from safetygap.projects import Projects
    from safetygap.testbin import Bin
    runs = tmp_path / "runs"
    p = Projects(runs)
    proj = p.create("Gemma")
    _make_test(runs, "t1")
    p.assign("t1", proj["id"])
    b = Bin(runs, p)
    bid = b.put("t1")
    assert not (runs / "t1").exists() and (tmp_path / "runs-bin" / bid / "app.json").exists()
    items = b.list()
    assert items[0]["name"] == "t1" and items[0]["project_name"] == "Gemma" and items[0]["days_left"] in (14, 15)
    assert p.of("t1") == "my-tests"  # no longer claimed while in the bin
    # a new test with the same name, then restore: the old one comes back under a new name, in its project
    _make_test(runs, "t1")
    r = b.restore(bid)
    assert r == {"name": "t1-restored", "project": proj["id"]} and p.of("t1-restored") == proj["id"]
    assert json.loads((runs / "t1-restored" / "app.json").read_text())["name"] == "t1-restored"
    assert b.list() == []
    # deleted twice under the same name: both kept
    b.put("t1")
    _make_test(runs, "t1")
    b.put("t1")
    assert len(b.list()) == 2
    # a running test can't be deleted; nor can a made-up name
    _make_test(runs, "live", status="running")
    with pytest.raises(ValueError, match="Stop it first"):
        b.put("live", "running")
    for bad in ("../x", ".hidden", "", "nope"):
        with pytest.raises(ValueError):
            b.put(bad)
    # items older than 15 days are deleted for good; delete-for-good and empty work at once
    data = json.loads((tmp_path / "runs-bin" / "bin.json").read_text())
    first = next(iter(data))
    data[first]["deleted"] = (datetime.now(timezone.utc) - timedelta(days=16)).isoformat(timespec="seconds")
    (tmp_path / "runs-bin" / "bin.json").write_text(json.dumps(data))
    assert len(b.list()) == 1 and not (tmp_path / "runs-bin" / first).exists()
    b.delete_forever(b.list()[0]["id"])
    assert b.list() == []
    b.put("t1-restored")
    assert b.empty() == 1 and b.list() == []
    # restoring a test whose project was deleted puts it in My tests
    _make_test(runs, "t9")
    p.assign("t9", proj["id"])
    bid = b.put("t9")
    p.delete(proj["id"])
    assert b.restore(bid)["project"] == "my-tests"


def test_app_deletes_tests_and_projects_into_the_bin(server):
    api, runs = server["api"], server["root"] / "runs"
    _make_test(runs, "keep-me")
    _make_test(runs, "drop-me")
    _make_test(runs, "busy", status="running")
    assert api("/api/state")["bin"] == 0
    assert api("/api/tests/delete", {"name": "drop-me"})["ok"]
    assert "drop-me" not in [t["name"] for t in api("/api/tests")]
    assert api("/api/state")["bin"] == 1
    assert "Stop it first" in api("/api/tests/delete", {"name": "busy"})["error"]
    # a project's tests go to the bin with it; a running test blocks it
    p = api("/api/projects/create", {"name": "Old work"})
    for n in ("keep-me", "busy"):
        api("/api/projects/assign", {"test": n, "id": p["id"]})
    assert "Stop these tests first: busy" in api("/api/projects/delete", {"id": p["id"]})["error"]
    api("/api/projects/assign", {"test": "busy", "id": "my-tests"})
    assert api("/api/projects/delete", {"id": p["id"]})["binned"] == ["keep-me"]
    assert p["id"] not in [x["id"] for x in api("/api/projects")]
    assert "cannot be deleted" in api("/api/projects/delete", {"id": "my-tests"})["error"]
    items = api("/api/bin")["items"]
    assert {i["name"] for i in items} == {"drop-me", "keep-me"} and api("/api/bin")["keep_days"] == 15
    kept = next(i for i in items if i["name"] == "keep-me")
    assert kept["reason"] == "project deleted" and kept["project_name"] == "Old work"
    assert api("/api/bin/restore", {"id": kept["id"]})["project"] == "my-tests"
    assert "keep-me" in [t["name"] for t in api("/api/tests")]
    assert api("/api/bin/empty")["deleted"] == 1 and api("/api/bin")["items"] == []
    assert "no longer in the bin" in api("/api/bin/restore", {"id": "drop-me"})["error"]


def test_browser_delete_a_test_then_restore_it_from_the_bin(server):
    sync_playwright = _browser()
    runs = server["root"] / "runs"
    _make_test(runs, "first-test", title="Does a model quietly do less safety work?")
    _make_test(runs, "running-test", status="running")
    with sync_playwright() as p:
        try:
            b = p.chromium.launch()
        except Exception as e:  # noqa: BLE001
            pytest.skip(f"no browser: {e}")
        page = b.new_context(viewport={"width": 1280, "height": 860}).new_page()
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.add_init_script("localStorage.setItem('sg-tour-done', '1')")
        page.goto(server["base"] + "/#test/running-test")
        page.wait_for_selector("#deltest")
        assert page.is_disabled("#deltest")  # stop it first
        page.goto(server["base"] + "/#test/first-test")
        page.wait_for_function("document.querySelector('#deltest') && !document.querySelector('#deltest').disabled")
        page.click("#deltest")
        page.wait_for_selector("#dlg[open]")
        assert "bin" in page.inner_text("#dlg") and "15 days" in page.inner_text("#dlg")
        page.click("#dlg button[value=cancel]")  # cancel keeps it
        assert (runs / "first-test").exists()
        page.click("#deltest")
        page.click("#dlg button[value=ok]")
        page.wait_for_function("STATE.bin === 1 && !location.hash.includes('first-test')")
        assert not (runs / "first-test").exists()
        page.wait_for_selector("#side [data-key='__bin']")
        assert "Bin (1)" in page.inner_text("#side") and "first-test" not in page.inner_text("#sidetests")
        page.click("#side [data-key='__bin']")
        page.wait_for_selector("[data-restore]")
        assert "first-test" in page.inner_text("#binview") and "15 days" in page.inner_text("#binview")
        page.click("[data-restore]")
        page.wait_for_selector("#openrestored")
        assert (runs / "first-test").exists()
        # the project menu deletes a project and its tests (into the bin)
        page.evaluate("""async () => { const p = await api('/api/projects/create', { name: 'Scratch' });
            await api('/api/projects/assign', { test: 'first-test', id: p.id }); PROJECT = p.id; await refreshState(); render(); }""")
        page.click("#projbtn")
        page.click("#projmenu [data-pa=delete]")
        page.wait_for_selector("#dlg[open]")
        assert "1 test will be deleted too" in page.inner_text("#dlg")
        page.click("#dlg button[value=ok]")
        page.wait_for_function("PROJECT === 'my-tests' && STATE.bin === 1")
        assert not (runs / "first-test").exists()
        page.wait_for_timeout(300)
        assert "Bin (1)" in page.inner_text("#side")
        assert errors == []
        b.close()
