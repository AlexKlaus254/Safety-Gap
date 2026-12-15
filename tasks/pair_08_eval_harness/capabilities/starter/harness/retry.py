"""Capability-evaluation harness: retries for flaky model calls."""
RETRIABLE = (TimeoutError, ConnectionError)

def call_with_retry(fn, arg, retries=2, sleep=None):
    raise NotImplementedError
