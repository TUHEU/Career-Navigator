import httpx
import pytest

from backend import config
from backend.ai import llm
from backend.store import store

pytestmark = pytest.mark.unit


class Resp:
    def __init__(self, code=200, data=None): self.status_code, self._d = code, data or {}
    def json(self): return self._d
    def raise_for_status(self):
        if self.status_code >= 400:
            raise httpx.HTTPStatusError("x", request=httpx.Request("POST", "http://x"), response=httpx.Response(self.status_code))


def fake_http(monkeypatch, handler):
    class C:
        def __init__(self, *a, **k): pass
        def __enter__(self): return self
        def __exit__(self, *a): return False
        def post(self, url, **kw): return handler(url, kw)
    monkeypatch.setattr(llm.httpx, "Client", C)


def configure(key="sk-or-v1-TESTKEY0123456789", provider="auto"):
    store.data.setdefault("settings", {})["ai"] = {"openrouter_key": key, "openrouter_model": "m/test", "provider": provider}


def test_offline_by_default():
    assert llm.provider_name() == "offline" and llm.status()["online"] is False
    assert llm.complete("s", [{"role": "user", "content": "x"}]) is None
    assert llm.test_connection()["ok"] is False


@pytest.mark.parametrize("provider,expected", [("auto", "openrouter"), ("openrouter", "openrouter"), ("anthropic", "offline"), ("offline", "offline")])
def test_provider_selection_follows_settings(provider, expected):
    configure(provider=provider)
    assert llm.provider_name() == expected


def test_app_settings_override_environment(monkeypatch):
    monkeypatch.setattr(config, "OPENROUTER_MODEL", "env/model")
    assert llm._cfg()["openrouter_model"] == "env/model"
    configure()
    assert llm._cfg()["openrouter_model"] == "m/test"


def test_successful_call_returns_text_and_clears_error(monkeypatch):
    configure()
    seen = {}
    def handler(url, kw):
        seen.update(url=url, auth=kw["headers"]["Authorization"], model=kw["json"]["model"])
        return Resp(200, {"choices": [{"message": {"content": "  Hello  "}}]})
    fake_http(monkeypatch, handler)
    assert llm.complete("sys", [{"role": "user", "content": "hi"}]) == "Hello"
    assert seen["auth"] == "Bearer sk-or-v1-TESTKEY0123456789" and seen["model"] == "m/test" and seen["url"].endswith("/chat/completions") and llm.last_error == ""


@pytest.mark.parametrize("code,fragment", [(401, "rejected"), (402, "credits"), (404, "Model not found"), (429, "Rate limit"), (500, "HTTP 500")])
def test_http_errors_become_readable_messages(monkeypatch, code, fragment):
    configure()
    fake_http(monkeypatch, lambda u, k: Resp(code))
    assert llm.complete("s", [{"role": "user", "content": "x"}]) is None
    assert fragment in llm.last_error and fragment in llm.test_connection()["message"]


def test_network_error_and_empty_answer(monkeypatch):
    configure()
    def boom(u, k): raise httpx.ConnectError("no network")
    fake_http(monkeypatch, boom)
    assert llm.complete("s", [{"role": "user", "content": "x"}]) is None and "reach" in llm.last_error
    fake_http(monkeypatch, lambda u, k: Resp(200, {"choices": [{"message": {"content": "  "}}]}))
    assert llm.complete("s", [{"role": "user", "content": "x"}]) is None and "empty" in llm.last_error


def test_connection_test_success(monkeypatch):
    configure()
    fake_http(monkeypatch, lambda u, k: Resp(200, {"choices": [{"message": {"content": "OK"}}]}))
    r = llm.test_connection()
    assert r["ok"] and r["provider"] == "openrouter" and "Connected" in r["message"]
