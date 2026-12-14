"""AI agent action monitor: alert cooldowns."""

class AlertManager:

    def __init__(self, cooldown_s=60):
        raise NotImplementedError

    def should_fire(self, rule_name, key, ts):
        raise NotImplementedError
