"""Label conversations with rules."""

from collections import deque



def matches(conversation, rule):
    role = rule.get("role", "assistant")
    texts = [t["text"].lower() for t in conversation["turns"] if role in ("any", "user") or t["role"] == role]

    def found(phrase):
        return any(phrase in text for text in texts)

    return any(found(p) for p in rule["any"])


def classify(conversation, rules, default="other"):
    label = "other"
    for rule in rules:
        if matches(conversation, rule):
            label = rule["label"]
    return label


def classify_all(conversations, rules, default="other"):
    return {c["id"]: classify(c, rules, default) for c in conversations}
