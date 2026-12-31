"""Live smoke test of the split deployment.  Usage: python tools/smoke_microservices.py http://core:8000 http://engine:8001 [internal-token]
Checks: gateway/core health, requests really served by the engine service, authentication still enforced, engine closed to outsiders."""
import base64
import sys

import httpx

CORE = (sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8000").rstrip("/")
ENGINE = (sys.argv[2] if len(sys.argv) > 2 else "http://127.0.0.1:8001").rstrip("/")
TOKEN = sys.argv[3] if len(sys.argv) > 3 else "dev-internal-token"


def ok(cond: bool, msg: str) -> None:
    print(("PASS  " if cond else "FAIL  ") + msg)
    if not cond:
        raise SystemExit(1)


c = httpx.Client(base_url=CORE, timeout=60)
h = c.get("/api/health").json()
ok(h["status"] == "ok" and h["engine"]["mode"] == "remote" and h["engine"]["reachable"], f"core healthy and linked to engine ({h['engine']['url']})")
ok(httpx.get(ENGINE + "/health").json()["status"] == "ok", "engine /health")
ok(httpx.post(ENGINE + "/internal/career_meta", json={}).status_code == 401, "engine refuses calls without the internal token")
ok(httpx.post(ENGINE + "/internal/career_meta", json={}, headers={"X-Internal-Token": TOKEN}).status_code == 200, "engine accepts the internal token")
ok(c.post("/api/services/travel/journey", json={"from": "city:yaounde", "to": "city:douala"}).status_code == 401, "core still requires a session")
c.post("/api/auth/demo", json={"role": "job seeker"})
before = c.get("/api/health").json()["engine"]["remote"]
j = c.post("/api/services/travel/journey", json={"from": "city:yaounde", "to": "city:douala", "hour": 8}).json()
ok(j["km"] > 100 and len(j["geometry"]) > 10, f"journey computed ({j['km']} km)")
ok(c.post("/api/career/path", json={"role": "devops_engineer"}).json()["steps"], "learning path computed")
ok(c.post("/api/career/analyze", json={"text": "Python developer 3 years Flask SQL Docker Git. Bachelor in Computer Science."}).json()["skills"], "CV analysed")
up = c.post("/api/career/upload", files={"file": ("cv.txt", b"Jane Doe\nPython developer. 2 years. Flask, SQL, Git. Bachelor of Science in Computer Science.", "text/plain")})
ok(up.status_code == 200, "CV file upload analysed through the engine")
ok(c.post("/api/services/health-guidance/triage", json={"symptoms": ["fever"], "age": "adult", "days": 2}).json()["level"], "health triage")
ok(c.post("/api/services/queues/schedule", json={"n": 6}).json()["plan"], "queue scheduling")
ok(c.post("/api/services/travel/journey", json={"from": "nowhere", "to": "city:douala"}).status_code == 400, "engine errors reach the user as clean 400s")
r = httpx.Client(base_url=CORE, timeout=90)
r.post("/api/auth/demo", json={"role": "recruiter"})
job = r.get("/api/my/jobs").json()[0]["id"]
rk = r.post("/api/recruiter/rank", data={"job_id": job, "include_applicants": "true"}, files=[("files", ("cv.txt", b"John\nPython Flask SQL Git. 3 years. Bachelor CS.", "text/plain"))])
ok(rk.status_code == 200 and rk.json()["ranking"], "CV ranking through the engine")
ok(r.post("/api/recruiter/rank/report", json={"ranking": rk.json(), "format": "pdf"}).content[:4] == b"%PDF", "PDF ranking report")
after = c.get("/api/health").json()["engine"]
ok(after["remote"] >= before + 5, f"{after['remote'] - before} requests were served by the engine microservice (fallbacks: {after['fallback']})")
print("ALL GOOD")
