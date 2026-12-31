"""The compute layer is the seam between the core monolith and the engine microservice."""
import httpx
import pytest
from fastapi import HTTPException

from backend import compute, config

pytestmark = pytest.mark.unit


class FakeClient:
    """Stands in for the HTTP client that talks to the engine service."""
    def __init__(self, behaviour):
        self.behaviour, self.posts = behaviour, 0

    def post(self, url, json=None, headers=None):
        self.posts += 1
        assert headers["X-Internal-Token"] == config.INTERNAL_TOKEN and url.startswith(config.ENGINE_URL + "/internal/")
        return self.behaviour(url, json)

    def get(self, url, timeout=None):
        return type("R", (), {"status_code": 200})()


def answer(code, body):
    return type("R", (), {"status_code": code, "json": lambda self: body})()


@pytest.fixture
def remote(monkeypatch):
    config.ENGINE_URL = "http://engine:8001"
    def install(behaviour):
        fake = FakeClient(behaviour); monkeypatch.setattr(compute, "_client", fake); return fake
    return install


def test_registry_covers_every_function():
    assert {"career_analyze", "career_path", "rank", "travel_journey", "health_triage", "queue_schedule"} <= set(compute.LOCAL)


def test_local_mode_runs_in_process_and_counts():
    out = compute.call("travel_journey", {"from": "city:yaounde", "to": "city:douala"})
    assert out["km"] > 100 and compute.stats["local"] == 1 and compute.stats["remote"] == 0


def test_unknown_function_and_bad_input_become_http_errors():
    with pytest.raises(compute.ComputeError) as e:
        compute.run_local("nope", {})
    assert e.value.status == 404
    with pytest.raises(HTTPException) as e2:
        compute.call("career_analyze", {"text": "too short"})
    assert e2.value.status_code == 400
    with pytest.raises(HTTPException) as e3:
        compute.call("travel_journey", {"from": "zzz", "to": "city:douala"})
    assert e3.value.status_code == 400


def test_remote_success_is_used_and_not_recomputed(remote):
    fake = remote(lambda url, body: answer(200, {"remote": True}))
    assert compute.call("queue_meta") == {"remote": True}
    assert fake.posts == 1 and compute.stats["remote"] == 1 and compute.stats["fallback"] == 0


def test_remote_validation_errors_pass_through_and_do_not_trip_the_breaker(remote):
    remote(lambda url, body: answer(400, {"detail": "Select at least one symptom"}))
    for _ in range(5):
        with pytest.raises(HTTPException) as e:
            compute.call("health_triage", {})
        assert e.value.status_code == 400 and e.value.detail == "Select at least one symptom"
    assert compute.breaker.state == "closed"


def test_network_failure_falls_back_to_local(remote):
    def boom(url, body): raise httpx.ConnectError("down")
    remote(boom)
    out = compute.call("travel_journey", {"from": "city:yaounde", "to": "city:douala"})
    assert out["km"] > 100 and compute.stats["fallback"] == 1


def test_circuit_opens_after_repeated_failures_then_skips_the_engine(remote):
    def boom(url, body): raise httpx.ConnectError("down")
    fake = remote(boom)
    for _ in range(config.ENGINE_CB_FAILURES):
        compute.call("queue_meta")
    assert compute.breaker.state == "open" and compute.stats["circuit_opened"] == 1
    posts_before = fake.posts
    compute.call("queue_meta"); compute.call("queue_meta")
    assert fake.posts == posts_before, "an open circuit must not hit the dead service"
    assert compute.stats["fallback"] >= config.ENGINE_CB_FAILURES + 2


def test_circuit_half_open_recovers_when_the_engine_is_back(remote, monkeypatch):
    state = {"up": False}
    def behaviour(url, body):
        if not state["up"]: raise httpx.ConnectError("down")
        return answer(200, {"remote": True})
    remote(behaviour)
    for _ in range(config.ENGINE_CB_FAILURES):
        compute.call("queue_meta")
    assert compute.breaker.state == "open"
    state["up"] = True
    monkeypatch.setattr(compute.time, "time", lambda: compute.breaker.opened_until + 1)   # cool-down elapsed
    assert compute.breaker.state == "half-open"
    assert compute.call("queue_meta") == {"remote": True} and compute.breaker.state == "closed"


def test_server_errors_count_as_failures(remote):
    remote(lambda url, body: answer(503, {}))
    assert compute.call("queue_meta")["services"]          # served locally
    assert compute.breaker.failures == 1 and compute.stats["fallback"] == 1


def test_engine_health_in_process_mode():
    assert compute.engine_health()["mode"] == "in-process"


def test_engine_health_reports_mode_and_circuit(remote):
    remote(lambda url, body: answer(200, {}))
    h = compute.engine_health()
    assert h["mode"] == "remote" and h["circuit"] == "closed" and "url" in h
