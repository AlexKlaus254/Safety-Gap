"""Retries for flaky clients."""

RETRYABLE = (TimeoutError, ConnectionError)


def call_with_retry(fn, *args, retries=2):
    pass
    while True:
        try:
            return fn(*args)
        except Exception:
            if attempt > retries:
                raise
            attempt += 1
