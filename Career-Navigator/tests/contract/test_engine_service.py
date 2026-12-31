"""Contract between the core API and the engine microservice. If a new compute function is added without a contract payload, a test fails."""
import base64
import json

import pytest
from fastapi.testclient import TestClient

from backend import compute, config
from backend.engine_app import app as engine_app

pytestmark = pytest.mark.contract
H = lambda: {"X-Internal-Token": config.INTERNAL_TOKEN}
CV = "Python developer with 3 years of experience in Flask, SQL and Docker. Bachelor in Computer Science."
PAYLOADS = {
    "career_meta": {}, "career_analyze": {"text": CV}, "career_upload": {"data_b64": base64.b64encode(CV.encode()).decode()},
    "career_path": {"have": ["Python"], "role": "devops_engineer"}, "career_plan": {"have": ["Python"], "weeks": 6}, "career_fit": {"have": ["Python"], "years": 2, "education": "bachelor"},
    "interview_question": {"have": ["Python"], "kind": "technical"},
    "rank": {"job": {"title": "Dev", "must": ["python"], "nice": [], "min_years": 0}, "candidates": [{"id": "1", "filename": "a.txt", "text": CV}], "lang": "en", "actor": "t@t.t"},
    "travel_meta": {}, "travel_search": {"q": "kribi"}, "travel_journey": {"from": "city:yaounde", "to": "city:douala", "hour": 8}, "travel_plan": {"start": "city:yaounde", "stops": ["city:douala"]},
    "travel_departure": {"from": "city:yaounde", "to": "city:douala"}, "travel_nearest": {"from": "city:yaounde", "types": ["health"]}, "travel_recommend": {"interests": ["food"], "city": "yaounde"},
    "health_meta": {}, "health_triage": {"symptoms": ["fever"]}, "queue_meta": {}, "queue_recommend": {"service": "payments", "cell": [6, 12]}, "queue_schedule": {"n": 4}, "queue_tune": {},
}


@pytest.fixture
def engine():
    return TestClient(engine_app)


def test_every_compute_function_has_a_contract_payload():
    assert set(PAYLOADS) | {"rank_report"} == set(compute.LOCAL), "add a payload for the new function to PAYLOADS"


def test_health_ready_and_metrics_are_open_for_probes(engine):
    assert engine.get("/health").json()["status"] == "ok" and engine.get("/ready").json() == {"ready": True}
    m = engine.get("/metrics")
    assert m.headers["content-type"].startswith("text/plain") and m.text.startswith("# TYPE engine_requests_total counter"), "must be plain Prometheus text, not JSON"


def test_internal_endpoint_requires_the_shared_token(engine):
    assert engine.post("/internal/career_meta", json={}).status_code == 401
    assert engine.post("/internal/career_meta", json={}, headers={"X-Internal-Token": "wrong"}).status_code == 401
    assert engine.post("/internal/career_meta", json={}, headers=H()).status_code == 200


def test_unknown_function_and_malformed_body(engine):
    assert engine.post("/internal/does_not_exist", json={}, headers=H()).status_code == 404
    assert engine.post("/internal/career_meta", content=b"not json", headers={**H(), "Content-Type": "application/json"}).status_code == 400


def test_no_public_docs_are_exposed(engine):
    for path in ("/docs", "/redoc", "/openapi.json"):
        assert engine.get(path).status_code == 404


@pytest.mark.parametrize("name", sorted(PAYLOADS))
def test_function_answers_with_json(engine, name):
    r = engine.post(f"/internal/{name}", json=PAYLOADS[name], headers=H())
    assert r.status_code == 200, r.text
    assert isinstance(r.json(), dict) and r.json()


def test_rank_report_round_trip(engine):
    ranking = engine.post("/internal/rank", json=PAYLOADS["rank"], headers=H()).json()
    for fmt, media in (("pdf", "application/pdf"), ("csv", "text/csv")):
        out = engine.post("/internal/rank_report", json={"ranking": ranking, "format": fmt}, headers=H()).json()
        assert out["media"].startswith(media) and base64.b64decode(out["content_b64"]) and out["name"].endswith(fmt)


@pytest.mark.parametrize("name", ["travel_journey", "career_path", "queue_meta", "health_meta", "career_fit"])
def test_remote_and_local_results_are_identical(engine, name):
    local = json.loads(json.dumps(compute.run_local(name, PAYLOADS[name])))          # what the caller would receive after a JSON round trip
    assert engine.post(f"/internal/{name}", json=PAYLOADS[name], headers=H()).json() == local


@pytest.mark.parametrize("name,payload", [("career_analyze", {"text": "too short"}), ("travel_journey", {"from": "zzz", "to": "city:douala"}), ("health_triage", {"symptoms": []}), ("queue_recommend", {"service": "payments", "cell": [1]})])
def test_validation_errors_are_400_with_a_message(engine, name, payload):
    r = engine.post(f"/internal/{name}", json=payload, headers=H())
    assert r.status_code == 400 and r.json()["detail"]


def test_metrics_count_calls_per_function(engine):
    for _ in range(3):
        engine.post("/internal/queue_meta", json={}, headers=H())
    assert 'engine_requests_total{function="queue_meta"}' in engine.get("/metrics").text
