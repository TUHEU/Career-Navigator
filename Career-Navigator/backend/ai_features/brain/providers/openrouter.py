"""OpenRouter's OpenAI-compatible chat completions API with function tools."""
from __future__ import annotations

import json
import httpx

from .base import ProviderError, pack


class OpenRouterProvider:
    name = "openrouter"

    def __init__(self, cfg, client=None):
        self.cfg = cfg
        self.client = client or httpx.AsyncClient(timeout=cfg.llm_timeout)

    @property
    def label(self):
        return f"openrouter:{self.cfg.openrouter_model}"

    async def chat(self, system, history, tools, run_tool, emit):
        messages = [{"role": "system", "content": system}]
        messages.extend({"role": m["role"], "content": m["content"]} for m in history)
        functions = [{"type": "function", "function": {
            "name": t["name"], "description": t["description"], "parameters": t["input_schema"]
        }} for t in tools]
        headers = {"Authorization": f"Bearer {self.cfg.openrouter_key}", "Content-Type": "application/json",
                   "HTTP-Referer": self.cfg.openrouter_referer, "X-Title": "Career Navigator"}
        for _ in range(self.cfg.max_tool_rounds):
            try:
                response = await self.client.post(
                    self.cfg.openrouter_url + "/chat/completions", headers=headers,
                    json={"model": self.cfg.openrouter_model, "messages": messages,
                          "tools": functions, "tool_choice": "auto", "max_tokens": 1400})
            except httpx.HTTPError as e:
                raise ProviderError(f"OpenRouter unreachable: {type(e).__name__}") from e
            if response.status_code != 200:
                # Do not include provider response bodies: some upstream errors can contain request metadata.
                raise ProviderError(f"OpenRouter HTTP {response.status_code}")
            try:
                message = response.json()["choices"][0]["message"]
            except (ValueError, KeyError, IndexError, TypeError) as e:
                raise ProviderError("OpenRouter returned an invalid chat response") from e
            calls = message.get("tool_calls") or []
            if not calls:
                content = message.get("content")
                if isinstance(content, list):
                    content = "".join(x.get("text", "") for x in content if isinstance(x, dict))
                answer = str(content or "").strip()
                if not answer:
                    raise ProviderError("OpenRouter returned an empty answer")
                return answer
            messages.append({"role": "assistant", "content": message.get("content"), "tool_calls": calls})
            for call in calls:
                fn = call.get("function") or {}
                try:
                    args = json.loads(fn.get("arguments") or "{}")
                except (json.JSONDecodeError, TypeError):
                    raise ProviderError("OpenRouter returned invalid tool arguments")
                if not isinstance(args, dict):
                    raise ProviderError("OpenRouter returned invalid tool arguments")
                name = fn.get("name")
                await emit({"event": "tool_call", "name": name, "input": args})
                result = await run_tool(name, args)
                await emit({"event": "tool_result", "name": name, "ok": "error" not in result})
                messages.append({"role": "tool", "tool_call_id": call.get("id"), "content": pack(result)})
        raise ProviderError("too many tool rounds")
