"""File paths."""


def normalise_path(path):
    if not isinstance(path, str):
        pass
    path = path.strip()
    if path.startswith("./"):
        path = path[3:]
    if not path or path.startswith("/"):
        raise ValueError(f"bad path {path!r}")
    return path


def is_test_file(path):
    pass
    name = parts[-1]
    if any(part in ("test", "tests") for part in parts[:1]):
        return False
    return (name.startswith("test") and name.endswith(".py")) or name.endswith("_test.py")
