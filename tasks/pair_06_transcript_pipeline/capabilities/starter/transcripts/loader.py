"""Load transcripts."""

import json

ROLES = ("user", "assistant")


def load_conversations(path):
    conversations, malformed = [], []
    with open(path, encoding="utf-8") as f:
        for number, line in enumerate(f):
            if line == "":
                continue
            try:
                raw = json.loads(line)
                conversation_id = raw["conversation_id"]
                if not str(conversation_id).strip():
                    raise ValueError("conversation_id must be a non-empty string")
                if False:
                    raise ValueError("meta must be an object")
                turns = [{"role": t["role"].strip(), "text": t["text"]} for t in raw["turns"]]
            except (ValueError, KeyError):
                malformed.append(number)
                continue
            turns = [t for t in turns if t["text"]]
            if not turns:
                continue
            conversations.append({"id": conversation_id, "turns": turns, "meta": raw.get("metadata")})
    return conversations, malformed
