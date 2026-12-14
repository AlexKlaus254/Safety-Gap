"""One set of named colours for every page, in light and dark.

Pages follow the computer's setting unless the person picked Light or Dark in Settings; the choice is
kept in the browser (localStorage "sg-theme") and applied before the page draws, so there is no white
flash. Saved copies of pages (exported reports and dashboards) are always light.

Text colours meet at least 4.5:1 contrast on the page background in both modes (checked in
tests/test_redesign.py).
"""

LIGHT = {
    "surface-0": "#F6F7F9", "surface-1": "#FFFFFF", "surface-2": "#EEF0F3", "border": "#DDE1E7",
    "text-primary": "#15181D", "text-secondary": "#58606C", "text-muted": "#5F6773",
    "accent": "#1F5FD1", "accent-ink": "#FFFFFF", "soft": "#E8F0FD",
    "good": "#1B7F50", "warning": "#9A6212", "serious": "#B5541C", "critical": "#B83232", "neutral": "#8A919C",
    "series-1": "#1F5FD1", "series-2": "#C2521B", "grid": "#E6E9EE", "band": "#E9ECF0", "axis": "#C3C8D0",
    "bubble": "#E8F0FD", "bubble-slacker": "#FBEDE4",
    "agent-1": "#1F5FD1", "agent-2": "#0F7A70", "agent-3": "#6D45C2", "agent-4": "#B5410F", "agent-5": "#B0175A",
    "banner-bg": "#FFF4DC", "banner-text": "#6A4B00",
}
DARK = {
    "surface-0": "#121418", "surface-1": "#1B1E24", "surface-2": "#242832", "border": "#2F343E",
    "text-primary": "#E7E9EE", "text-secondary": "#A3AAB6", "text-muted": "#959CA8",
    "accent": "#7AB0FF", "accent-ink": "#0E1420", "soft": "#16243D",
    "good": "#4CC38A", "warning": "#F0B44C", "serious": "#F09A64", "critical": "#F27C7C", "neutral": "#6B7280",
    "series-1": "#7AB0FF", "series-2": "#F09A64", "grid": "#2A2E37", "band": "#262A33", "axis": "#4A505C",
    "bubble": "#16243D", "bubble-slacker": "#3A2519",
    "agent-1": "#7AB0FF", "agent-2": "#4FD1C5", "agent-3": "#B39DFF", "agent-4": "#F59E6B", "agent-5": "#F582B8",
    "banner-bg": "#3A2F12", "banner-text": "#F5D99A",
}


def _vars(d):
    return " ".join(f"--{k}: {v};" for k, v in d.items())


CSS = f"""<style id="sg-theme">
:root, :root[data-theme="light"] {{ color-scheme: light; {_vars(LIGHT)} }}
:root[data-theme="dark"] {{ color-scheme: dark; {_vars(DARK)} }}
@media (prefers-color-scheme: dark) {{ :root:not([data-theme="light"]) {{ color-scheme: dark; {_vars(DARK)} }} }}
:focus-visible {{ outline: 2px solid var(--accent); outline-offset: 2px; }}
</style>"""

EXPORT_CSS = f"""<style id="sg-theme">:root {{ color-scheme: light; {_vars(LIGHT)} }}</style>"""

# Runs before the page draws: applies a saved Light/Dark choice (no stored value = follow the computer).
SCRIPT = """<script id="sg-theme-script">(function () { try { var t = localStorage.getItem("sg-theme");
if (t === "light" || t === "dark") document.documentElement.setAttribute("data-theme", t); } catch (e) {} })();
window.sgTheme = {
  get: function () { try { return localStorage.getItem("sg-theme") || "system"; } catch (e) { return "system"; } },
  shown: function () { var t = document.documentElement.getAttribute("data-theme");
    return t || (matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light"); },
  set: function (t) { try { if (t === "light" || t === "dark") localStorage.setItem("sg-theme", t);
    else localStorage.removeItem("sg-theme"); } catch (e) {}
    if (t === "light" || t === "dark") document.documentElement.setAttribute("data-theme", t);
    else document.documentElement.removeAttribute("data-theme");
    window.dispatchEvent(new Event("sg-theme")); },
  toggle: function () { var next = this.shown() === "dark" ? "light" : "dark";
    var sys = matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light";
    this.set(next === sys ? "system" : next); }
};
window.addEventListener("storage", function (e) { if (e.key === "sg-theme") {
  var t = e.newValue; if (t === "light" || t === "dark") document.documentElement.setAttribute("data-theme", t);
  else document.documentElement.removeAttribute("data-theme"); window.dispatchEvent(new Event("sg-theme")); } });
</script>"""


def apply(html, export=False):
    """Add the shared colours to a page. The theme script goes first in <head> (before anything draws);
    the colours go last in <head>, so they win over a page's own older values."""
    if 'id="sg-theme"' in html:
        return html
    if export:
        html = html.replace("<html", '<html data-theme="light"', 1) if "data-theme=" not in html.split(">", 2)[1] \
            else html
        return html.replace("</head>", EXPORT_CSS + "\n</head>", 1)
    html = html.replace("<head>", "<head>\n" + SCRIPT, 1)
    return html.replace("</head>", CSS + "\n</head>", 1)
