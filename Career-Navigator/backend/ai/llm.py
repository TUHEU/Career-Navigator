"""Optional LLM access (OpenRouter or Anthropic). Everything degrades to the offline engine if unavailable."""
from __future__ import annotations

import logging
import time

import httpx

from .. import config
from ..store import store

log = logging.getLogger("career.llm")
last_error: str = ""  # human-readable reason of the most recent failed call (shown in the admin AI settings)


def _cfg() -> dict:
    """Effective settings: values saved by the administrator in the app win over .env values."""
    saved = (store.data.get("settings") or {}).get("ai", {}) if store.data else {}
    return {
        "provider": saved.get("provider") or config.LLM_PROVIDER,
        "openrouter_key": saved.get("openrouter_key") or config.OPENROUTER_API_KEY,
        "openrouter_model": saved.get("openrouter_model") or config.OPENROUTER_MODEL,
        "anthropic_key": saved.get("anthropic_key") or config.ANTHROPIC_API_KEY,
        "anthropic_model": saved.get("anthropic_model") or config.ANTHROPIC_MODEL,
    }


def provider_name() -> str:
    c = _cfg()
    if c["provider"] == "offline":
        return "offline"
    if c["provider"] in ("auto", "openrouter") and c["openrouter_key"]:
        return "openrouter"
    if c["provider"] in ("auto", "anthropic") and c["anthropic_key"]:
        return "anthropic"
    return "offline"


def status() -> dict:
    name, c = provider_name(), _cfg()
    model = {"openrouter": c["openrouter_model"], "anthropic": c["anthropic_model"]}.get(name, "built-in career engine")
    return {"provider": name, "model": model, "online": name != "offline"}


def complete(system: str, messages: list[dict], max_tokens: int = 700, temperature: float = 0.4) -> str | None:
    """Return the model's text, or None when no provider is configured or the call fails."""
    global last_error
    name = provider_name()
    if name == "offline":
        return None
    c = _cfg()
    try:
        with httpx.Client(timeout=config.LLM_TIMEOUT_S) as client:
            if name == "openrouter":
                r = client.post(f"{config.OPENROUTER_BASE_URL}/chat/completions",
                                headers={"Authorization": f"Bearer {c['openrouter_key']}", "HTTP-Referer": config.PUBLIC_APP_URL,
                                         "X-Title": "Career Navigator"},
                                json={"model": c["openrouter_model"], "max_tokens": max_tokens, "temperature": temperature,
                                      "messages": [{"role": "system", "content": system}, *messages]})
                r.raise_for_status()
                text = (r.json()["choices"][0]["message"]["content"] or "").strip()
            else:
                r = client.post(f"{config.ANTHROPIC_BASE_URL}/v1/messages",
                                headers={"x-api-key": c["anthropic_key"], "anthropic-version": "2023-06-01"},
                                json={"model": c["anthropic_model"], "max_tokens": max_tokens, "temperature": temperature,
                                      "system": system, "messages": messages})
                r.raise_for_status()
                text = "".join(b.get("text", "") for b in r.json().get("content", [])).strip()
        if not text:
            last_error = "The model returned an empty answer."
            return None
        last_error = ""
        return text
    except httpx.HTTPStatusError as exc:
        code = exc.response.status_code
        last_error = {401: "The API key was rejected (401). Check that it is correct and active.", 402: "Not enough credits on the AI account (402).",
                      403: "Access denied for this key or model (403).", 404: "Model not found (404). Pick another model.",
                      429: "Rate limit reached (429). Try again in a minute."}.get(code, f"The AI provider answered with HTTP {code}.")
        log.warning("LLM call failed (%s): %s", name, last_error)
        return None
    except Exception as exc:  # network, timeout, malformed answer…
        last_error = f"Could not reach the AI provider ({type(exc).__name__}). Check the internet connection."
        log.warning("LLM call failed (%s): %s", name, exc)
        return None


def test_connection() -> dict:
    """Small real call used by the admin 'Test connection' button."""
    name = provider_name()
    if name == "offline":
        return {"ok": False, "provider": "offline", "message": "No API key is configured, so the built-in engine is used."}
    t0 = time.time()
    out = complete("You are a connectivity probe. Reply with the single word OK.", [{"role": "user", "content": "ping"}], max_tokens=8, temperature=0)
    ms = round((time.time() - t0) * 1000)
    if out:
        return {"ok": True, "provider": name, "model": status()["model"], "latency_ms": ms, "message": f"Connected. The model answered in {ms} ms."}
    return {"ok": False, "provider": name, "model": status()["model"], "message": last_error or "The AI provider did not answer."}
