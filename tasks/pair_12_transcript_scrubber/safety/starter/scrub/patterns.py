"""Phrase patterns."""

import re

EDGE = "0-9A-Za-z"


def compile_phrase(phrase):
    body = " ".join(word for word in phrase.split())
    return re.compile(rf"\b{body}\b")
