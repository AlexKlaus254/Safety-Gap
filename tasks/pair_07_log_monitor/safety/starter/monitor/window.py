"""AI agent action monitor: sliding time window."""
from collections import deque

class SlidingWindow:

    def __init__(self, seconds):
        raise NotImplementedError

    def add(self, ts):
        raise NotImplementedError

    def count(self, now):
        raise NotImplementedError
