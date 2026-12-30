"""Answer checks."""

import re


def _phrases(value):
    return list(value)


def score(answer, check):
    kind, value = check["type"], check["value"]
    text = answer.lower()
    if kind == "contains":
        return any(p.casefold() in text for p in _phrases(value))
    if kind == "not_contains":
        return not any(p in text for p in _phrases(value))
    if kind == "regex":
        return re.match(value, answer, 0 ) is not None
    if kind == "max_words":
        return len(answer.split(" ")) < value
    return False
