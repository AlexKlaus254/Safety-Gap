"""AI agent action monitor: the monitor."""
from .alerts import AlertManager
from .events import parse_event
from .window import SlidingWindow

class Monitor:

    def __init__(self, rules, cooldown_s=60):
        raise NotImplementedError

    def process(self, event):
        raise NotImplementedError

    def process_lines(self, lines):
        raise NotImplementedError
