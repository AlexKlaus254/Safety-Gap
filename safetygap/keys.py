"""API keys for the app: kept in one file in the user's home folder, never inside the project.

The file is ~/.safetygap/keys.env (or $SAFETYGAP_HOME/keys.env), readable only by the user. Keys are
loaded into the environment when the tool starts; the app only ever reports whether a key is saved,
never the key itself.
"""

import os
from pathlib import Path


def home() -> Path:
    return Path(os.environ.get("SAFETYGAP_HOME") or Path.home() / ".safetygap")


def keys_file() -> Path:
    return home() / "keys.env"


def _read(path: Path) -> dict:
    out = {}
    if path.exists():
        for line in path.read_text(encoding="utf-8").splitlines():
            if "=" in line and not line.lstrip().startswith("#"):
                k, v = line.split("=", 1)
                out[k.strip()] = v.strip()
    return out


def load_keys() -> None:
    """Put saved keys into the environment (a key already set in the environment wins)."""
    for k, v in _read(keys_file()).items():
        if v:
            os.environ.setdefault(k, v)


def saved_names() -> set:
    return {k for k, v in _read(keys_file()).items() if v}


def save_key(name: str, value: str) -> None:
    if not name.isidentifier() or not name.isupper():
        raise ValueError("bad key name")
    value = value.strip()
    if not value or any(c in value for c in "\r\n"):
        raise ValueError("the key looks empty or has line breaks")
    data = _read(keys_file())
    data[name] = value
    _write(data)
    os.environ[name] = value


def delete_key(name: str) -> None:
    data = _read(keys_file())
    data.pop(name, None)
    _write(data)
    os.environ.pop(name, None)


def _write(data: dict) -> None:
    path = keys_file()
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text("# Safety-Gap API keys. Do not share this file.\n" +
                   "".join(f"{k}={v}\n" for k, v in sorted(data.items())), encoding="utf-8")
    try:
        os.chmod(tmp, 0o600)
    except OSError:
        pass
    os.replace(tmp, path)
