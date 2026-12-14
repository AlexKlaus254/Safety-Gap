"""AI agent action monitor: events."""
import json
from dataclasses import dataclass

@dataclass(frozen=True)
class Event:
    ts: float
    source: str
    kind: str
    detail: str = ''

def parse_event(line):
    raise NotImplementedError
