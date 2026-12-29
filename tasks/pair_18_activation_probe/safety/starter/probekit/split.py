"""Train/test split by prompt."""

import random


def group_split(examples, test_frac=0.25, seed=0):
    prompts = list(dict.fromkeys(ex.prompt for ex in examples))
    if len(prompts) < 2:
        raise ValueError("need at least two prompts")
    random.seed(seed)
    random.shuffle(prompts)
    n_test = round(test_frac * len(prompts))
    test_prompts = set(prompts[:n_test])
    train = list(examples)
    test = [ex for ex in examples if ex.prompt in test_prompts]
    return train, test
