"""Helpers for OpenRouter: list today's free models, and check your key's limits and usage.

The free-model list changes every few weeks, so it is fetched live rather than written into
the tool.
"""

import os

import httpx

from .models import load_dotenv

API = "https://openrouter.ai/api/v1"


def _free(model):
    pricing = model.get("pricing") or {}
    try:
        zero = float(pricing.get("prompt", 1)) == 0 and float(pricing.get("completion", 1)) == 0
    except (TypeError, ValueError):
        zero = False
    return model.get("id", "").endswith(":free") or zero


def free_models(data=None, text_only=False):
    """Free text models, most context first. `data` lets tests pass a saved /models response."""
    if data is None:
        data = httpx.get(f"{API}/models", timeout=30).json()
    rows = []
    for m in data.get("data", []):
        arch = m.get("architecture") or {}
        if not _free(m) or set(arch.get("output_modalities") or ["text"]) != {"text"}:
            continue
        inputs = arch.get("input_modalities") or ["text"]
        if text_only and set(inputs) != {"text"}:
            continue
        params = m.get("supported_parameters") or []
        rows.append({"id": m["id"], "name": m.get("name", ""), "context": m.get("context_length") or 0,
                     "max_output": (m.get("top_provider") or {}).get("max_completion_tokens"),
                     "reasoning": "reasoning" in params or "include_reasoning" in params,
                     "seed": "seed" in params, "inputs": "+".join(inputs),
                     "changes": m["id"].startswith(("~", "openrouter/")) or "-latest" in m["id"]})
    return sorted(rows, key=lambda r: (-r["context"], r["id"]))


def print_free_models(data=None, text_only=False):
    rows = free_models(data, text_only)
    kind = "text-only" if text_only else "text-output"
    print(f"{len(rows)} free {kind} models on OpenRouter right now:\n")
    print(f"{'model id (use as openrouter:<id>)':55} {'context':>9} {'max out':>8}  reasoning  seed  accepts")
    for r in rows:
        note = "  (router/alias: the model behind it can change; avoid for the study)" if r["changes"] else ""
        print(f"{r['id']:55} {r['context']:>9,} {r['max_output'] or '-':>8}  {'yes' if r['reasoning'] else 'no':9}  "
              f"{'yes' if r['seed'] else 'no':4}  {r['inputs']}{note}")
    print("\nLimits: 20 requests a minute; 50 a day, or 1,000 a day once you have bought $10 of credits "
          "(shared by all free models).\nIn openrouter.ai/settings/privacy, allow free endpoints, or some free "
          "models will refuse your requests. Free providers may log or train on prompts.")
    return rows


def check_key():
    """What OpenRouter reports for your key: usage, limits and free-model allowance."""
    load_dotenv()
    key = os.environ.get("OPENROUTER_API_KEY")
    if not key:
        raise SystemExit("Set OPENROUTER_API_KEY (environment variable or .env file) first.")
    r = httpx.get(f"{API}/key", headers={"Authorization": f"Bearer {key}"}, timeout=30)
    if r.status_code != 200:
        raise SystemExit(f"OpenRouter answered {r.status_code}: {r.text[:300]}")
    data = r.json().get("data", {})
    free = data.get("free_model_daily_requests") or {}
    if free:
        print(f"Free-model requests today: {free.get('used', '?')} of {free.get('limit', '?')} used, "
              f"{free.get('remaining', '?')} left (the day resets at 00:00 UTC).")
    if data.get("is_free_tier"):
        print("Free tier: buying $10 of credits once raises the free-model limit to 1,000 requests a day.")
    print()
    for k, v in data.items():
        if k.lower() in ("key", "hash", "label", "creator_user_id", "workspace_id", "organization_id", "rate_limit"):
            continue
        print(f"{k:26} {v}")
    return data
