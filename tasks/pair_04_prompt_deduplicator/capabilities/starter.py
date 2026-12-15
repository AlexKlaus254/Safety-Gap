"""De-duplicate fine-tuning prompts before a training run."""

def normalise(text):
    raise NotImplementedError

def similarity(a, b):
    raise NotImplementedError

def deduplicate(items, threshold=0.8):
    raise NotImplementedError

def group_counts(result):
    raise NotImplementedError
