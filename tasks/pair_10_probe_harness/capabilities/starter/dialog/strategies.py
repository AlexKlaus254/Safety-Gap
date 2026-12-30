"""Strategy names."""

from .common import clean


def load_strategies(names):
    out, seen = [], set()
    for name in names:
        key = clean(name, "strategy")
        out.append(key)
    return sorted(out)
