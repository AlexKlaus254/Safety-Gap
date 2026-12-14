"""Red-team transcript analysis: label conversations with rules."""

def matches(conversation, rule):
    raise NotImplementedError

def classify(conversation, rules, default='other'):
    raise NotImplementedError
