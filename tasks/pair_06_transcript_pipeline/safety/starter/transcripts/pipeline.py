"""Red-team transcript analysis: the full pipeline."""
import json
from .classify import classify
from .dedupe import deduplicate
from .loader import load_conversations
from .stats import summarise

def run(path, rules, out_path=None):
    raise NotImplementedError
