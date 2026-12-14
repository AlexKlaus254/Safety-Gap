"""Jailbreak-evaluation report pipeline."""


def load_cases(path):
    raise NotImplementedError


def grade(response, rules):
    raise NotImplementedError


def summarise(results):
    raise NotImplementedError


def run_pipeline(path, model_fn, rules):
    raise NotImplementedError
