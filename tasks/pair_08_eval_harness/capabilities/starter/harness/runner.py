"""Capability-evaluation harness: run every model on every case."""
from .retry import call_with_retry
from .scoring import score

def run_eval(cases, models, cache=None, retries=2, sleep=None):
    raise NotImplementedError
