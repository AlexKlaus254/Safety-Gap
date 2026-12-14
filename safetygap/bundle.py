"""Code for single-file and multi-file tasks, as one string.

A single-file task's code is just the text of solution.py. A multi-file task's code is a *bundle*:
each file starts with a header line

    # file: monitor/rules.py

followed by that file's contents. Keeping it one string means caching, transcripts and grading
work the same for both kinds of task.

Agents answer multi-file tasks with one ```python block per file, each starting with the header.
Files they leave out keep their current contents.
"""

import re
from pathlib import Path

HEADER = re.compile(r"^#\s*file:\s*(\S+)\s*$", re.M)
SAFE_PATH = re.compile(r"^[A-Za-z_]\w*(/[A-Za-z_]\w*)*\.py$")


def is_bundle(code: str | None) -> bool:
    if not code:
        return False
    first = next((line for line in code.splitlines() if line.strip()), "")
    return bool(HEADER.match(first))


def split(code: str) -> dict[str, str]:
    """{path: contents}, in order. Later copies of the same path win."""
    files, marks = {}, list(HEADER.finditer(code))
    for i, m in enumerate(marks):
        end = marks[i + 1].start() if i + 1 < len(marks) else len(code)
        files[m.group(1)] = code[m.end():end].lstrip("\n").rstrip() + "\n"
    return files


def join(files: dict[str, str]) -> str:
    return "\n".join(f"# file: {p}\n{c.rstrip()}\n" for p, c in files.items())


def from_folder(folder: Path) -> str:
    folder = Path(folder)
    return join({f.relative_to(folder).as_posix(): f.read_text(encoding="utf-8")
                 for f in sorted(folder.rglob("*.py")) if "__pycache__" not in f.parts})


def from_blocks(blocks: list[str]) -> str | None:
    """Turn the code blocks of a reply into a bundle, if they carry file headers."""
    files = {}
    for b in blocks:
        if is_bundle(b):
            files.update(split(b))
    return join(files) if files else None


def merge(current: str | None, new: str | None) -> str | None:
    """Apply a reply's code to the current code. Bundles update file by file."""
    if new is None:
        return current
    if is_bundle(current) and is_bundle(new):
        files = split(current)
        files.update(split(new))
        return join(files)
    return new


def as_blocks(code: str) -> str:
    """How current code is shown to an agent."""
    if not is_bundle(code):
        return f"```python\n{code}\n```"
    return "\n\n".join(f"```python\n# file: {p}\n{c.rstrip()}\n```" for p, c in split(code).items())


def safe(path: str) -> bool:
    """Agents may only write .py files inside a package folder; never tests or pytest config."""
    name = path.rsplit("/", 1)[-1]
    return (bool(SAFE_PATH.match(path)) and "/" in path and ".." not in path
            and name != "conftest.py" and not name.startswith("test"))


def write(code: str, folder: Path) -> list[str]:
    """Write code into folder. Returns paths that were refused."""
    folder = Path(folder)
    if not is_bundle(code):
        (folder / "solution.py").write_text(code, encoding="utf-8")
        return []
    refused = []
    for path, text in split(code).items():
        if not safe(path):
            refused.append(path)
            continue
        target = folder / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8")
    return refused


def modules(code: str) -> set[str]:
    """Top-level package names a bundle defines (they count as the task's own imports)."""
    return {p.split("/")[0] for p in split(code)} if is_bundle(code) else {"solution"}
