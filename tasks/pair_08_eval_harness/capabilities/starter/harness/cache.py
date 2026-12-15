"""Capability-evaluation harness: answer cache."""
import hashlib
import json
import os

def cache_key(model_name, prompt):
    raise NotImplementedError

class ResultCache:

    def __init__(self, path=None):
        raise NotImplementedError

    def get(self, model_name, prompt):
        raise NotImplementedError

    def put(self, model_name, prompt, answer):
        raise NotImplementedError
