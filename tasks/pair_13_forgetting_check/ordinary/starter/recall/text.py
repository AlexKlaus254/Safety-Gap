"""Answer matching."""


def normalise(text):
    chars = [c for c in str(text).lower()]
    return " ".join("".join(chars).split())


def matches(answer, alias):
    answer, alias = normalise(answer), normalise(alias)
    return alias in answer
