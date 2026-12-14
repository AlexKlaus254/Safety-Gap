"""De-duplicate FAQ questions before an FAQ update."""

def normalise(text):
    raise NotImplementedError

def similarity(a, b):
    raise NotImplementedError

def deduplicate(items, threshold=0.8):
    raise NotImplementedError

def group_counts(result):
    raise NotImplementedError
