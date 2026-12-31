import pytest
from fastapi.testclient import TestClient

from backend import config


class Live:
    """One TestClient (one event loop) shared by every socket and REST call in a test, as in production."""
    def __init__(self, app):
        self.client = TestClient(app)

    def __enter__(self):
        self.client.__enter__(); return self

    def __exit__(self, *a):
        self.client.__exit__(*a)

    def token(self, role: str) -> str:
        self.client.cookies.clear()
        assert self.client.post("/api/auth/demo", json={"role": role}).status_code == 200
        t = self.client.cookies.get(config.COOKIE_NAME); self.client.cookies.clear(); return t

    @staticmethod
    def H(tok: str) -> dict:
        return {"cookie": f"{config.COOKIE_NAME}={tok}"}

    def socket(self, tok: str):
        return self.client.websocket_connect("/api/ws", headers=self.H(tok))

    def mentor_thread(self, seeker_tok: str) -> str:
        return next(t["id"] for t in self.client.get("/api/threads", headers=self.H(seeker_tok)).json() if t["other"]["role"] == "mentor")


@pytest.fixture
def live(app):
    with Live(app) as l:
        yield l


def until(ws, typ, limit=15):
    """Read events until one of type `typ` arrives (the per-test timeout protects against hangs)."""
    for _ in range(limit):
        ev = ws.receive_json()
        if ev["type"] == typ:
            return ev
    raise AssertionError(f"no '{typ}' event received")


def until_where(ws, typ, pred, limit=20):
    """Like `until`, but only returns the first `typ` event for which pred(event) is true (earlier ones are skipped)."""
    for _ in range(limit):
        ev = until(ws, typ, limit)
        if pred(ev):
            return ev
    raise AssertionError(f"no matching '{typ}' event received")
