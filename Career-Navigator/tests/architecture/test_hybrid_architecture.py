"""Executable architecture rules for the hybrid design: modular-monolith core + stateless engine microservice + real-time layer + SPA/PWA gateway."""
import ast
import json
import re
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

from backend import config, main

pytestmark = pytest.mark.architecture
ROOT = Path(__file__).resolve().parents[2]
BACKEND = ROOT / "backend"


def imports_of(path: Path):
    """Yield (absolute-ish module name, level) for every import in a file."""
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Import):
            for a in node.names:
                yield a.name, 0
        elif isinstance(node, ast.ImportFrom):
            yield node.module or "", node.level


# ----------------------------------------------------------------- code boundaries
def test_engine_service_is_stateless_it_never_loads_the_data_layer():
    """The engine process must not import the store, sessions, routers or the real-time hub — otherwise it could not be scaled or isolated."""
    code = "import sys, backend.engine_app; bad=[m for m in sys.modules if m in ('backend.store','backend.security','backend.realtime','backend.messaging','backend.seed') or m.startswith('backend.routers')]; print(bad)"
    out = subprocess.run([sys.executable, "-c", code], cwd=ROOT, capture_output=True, text=True, env={**__import__("os").environ, "DB_PATH": "/nonexistent/x.json"})
    assert out.returncode == 0, out.stderr
    assert out.stdout.strip().splitlines()[-1] == "[]", f"engine imported forbidden modules: {out.stdout}"


def test_engine_package_is_a_leaf_that_depends_on_nothing_else_in_the_app():
    offenders = []
    for f in (BACKEND / "engine").rglob("*.py"):
        depth = len(f.relative_to(BACKEND / "engine").parts) - 1            # 0 for engine/__init__.py, 1 for engine/domains/x.py …
        for module, level in imports_of(f):
            if level > depth + 1 or module.startswith("backend.") and not module.startswith("backend.engine"):
                offenders.append(f"{f.relative_to(ROOT)} imports {'.' * level}{module}")
    assert not offenders, offenders


def test_only_the_trips_feature_talks_to_the_engine_objects_directly():
    """All heavy compute goes through compute.call() so it can run remotely; routers must not reach into the engine."""
    users = {f.name for f in (BACKEND / "routers").glob("*.py") if "get_engine" in f.read_text(encoding="utf-8")}
    assert users <= {"services.py"}, users


def test_routers_do_not_import_engine_domains_except_the_trip_store():
    bad = [f.name for f in (BACKEND / "routers").glob("*.py") for m, _ in imports_of(f) if "engine.domains" in m and f.name != "services.py"]
    assert not bad, bad


def test_realtime_and_messaging_do_not_depend_on_routers():
    for name in ("realtime.py", "messaging.py", "compute.py", "security.py", "store.py"):
        assert not [m for m, _ in imports_of(BACKEND / name) if "routers" in m], name


def test_every_router_is_registered_in_the_application():
    paths = set(main.app.openapi()["paths"])
    src = (BACKEND / "main.py").read_text(encoding="utf-8")
    names = [f.stem for f in (BACKEND / "routers").glob("*.py") if f.stem != "__init__"]
    assert len(names) >= 14 and all(re.search(rf"\b{n}\b", src) for n in names)
    for prefix in ("/api/auth", "/api/jobs", "/api/threads", "/api/services", "/api/admin", "/api/career", "/api/resumes", "/api/community", "/api/health", "/api/public"):
        assert any(p.startswith(prefix) for p in paths), prefix


def test_the_websocket_endpoint_is_mounted_and_authenticated(client):
    from starlette.websockets import WebSocketDisconnect
    with pytest.raises(WebSocketDisconnect) as e:
        with client.websocket_connect("/api/ws"):
            pass
    assert e.value.code == 4401


# ----------------------------------------------------------------- deployment modes
def test_architecture_descriptor_switches_between_standalone_and_hybrid():
    a = main.architecture()
    assert a["style"] == "hybrid" and a["mode"] == "standalone" and {p["name"] for p in a["parts"]} == {"core", "engine", "realtime", "web"}
    assert next(p for p in a["parts"] if p["name"] == "engine")["deployed"] == "embedded"
    config.ENGINE_URL = "http://engine:8001"
    b = main.architecture()
    assert b["mode"] == "hybrid" and next(p for p in b["parts"] if p["name"] == "engine")["deployed"] == "separate"


def test_health_endpoint_describes_the_deployment(client):
    h = client.get("/api/health").json()
    assert h["status"] == "ok" and h["architecture"]["style"] == "hybrid" and h["engine"]["mode"] == "in-process" and h["service"] == "core-api"


# ----------------------------------------------------------------- infrastructure invariants
def load_all(path: Path):
    return [d for d in yaml.safe_load_all(path.read_text(encoding="utf-8")) if d]


def k8s_docs():
    return [d for f in sorted((ROOT / "k8s").glob("*.yaml")) if f.name != "secret.example.yaml" and f.name != "kind-config.yaml" and f.name != "kustomization.yaml" for d in load_all(f)]


def test_compose_keeps_the_engine_private_and_data_on_a_volume():
    c = yaml.safe_load((ROOT / "docker-compose.yml").read_text(encoding="utf-8"))
    s = c["services"]
    assert {"web", "core", "engine"} <= set(s) and "ports" not in s["engine"] and "ports" not in s["core"] and s["web"]["ports"]
    assert any(v.startswith("career_data:/data") for v in s["core"]["volumes"]) and "career_data" in c["volumes"]
    assert s["engine"]["environment"]["INTERNAL_TOKEN"] == s["core"]["environment"]["INTERNAL_TOKEN"] and s["core"]["environment"]["ENGINE_URL"] == "http://engine:8001"
    assert s["coturn"]["profiles"] == ["turn"], "TURN relay must be opt-in"


def test_kubernetes_workloads_have_probes_limits_and_non_root_security():
    deployments = [d for d in k8s_docs() if d["kind"] == "Deployment"]
    assert {d["metadata"]["name"] for d in deployments} == {"web", "core", "engine"}
    for d in deployments:
        spec = d["spec"]["template"]["spec"]
        for c in spec["containers"]:
            assert "readinessProbe" in c and "livenessProbe" in c and c["resources"]["limits"] and c["resources"]["requests"], d["metadata"]["name"]
        if d["metadata"]["name"] != "web":
            assert spec["securityContext"]["runAsNonRoot"] is True and spec["containers"][0]["securityContext"]["readOnlyRootFilesystem"] is True
            assert spec["containers"][0]["securityContext"]["capabilities"]["drop"] == ["ALL"]


def test_kubernetes_scales_the_stateless_parts_and_pins_the_stateful_one():
    docs = k8s_docs()
    core = next(d for d in docs if d["kind"] == "Deployment" and d["metadata"]["name"] == "core")
    engine = next(d for d in docs if d["kind"] == "Deployment" and d["metadata"]["name"] == "engine")
    assert core["spec"]["replicas"] == 1 and core["spec"]["strategy"]["type"] == "Recreate"       # JSON store on a ReadWriteOnce volume
    assert engine["spec"]["replicas"] >= 2
    hpas = {d["spec"]["scaleTargetRef"]["name"]: d for d in docs if d["kind"] == "HorizontalPodAutoscaler"}
    assert {"engine", "web"} <= set(hpas) and "core" not in hpas and hpas["engine"]["spec"]["maxReplicas"] > hpas["engine"]["spec"]["minReplicas"]
    assert any(d["kind"] == "PodDisruptionBudget" and d["metadata"]["name"] == "engine" for d in docs)


def test_kubernetes_network_policies_isolate_the_engine():
    docs = k8s_docs()
    pols = {d["metadata"]["name"]: d["spec"] for d in docs if d["kind"] == "NetworkPolicy"}
    assert pols["default-deny"]["podSelector"] == {} and set(pols["default-deny"]["policyTypes"]) == {"Ingress", "Egress"}
    allowed = [f["podSelector"]["matchLabels"]["app"] for rule in pols["engine-from-core"]["ingress"] for f in rule["from"]]
    assert allowed == ["core"], "only the core API may reach the engine"
    svc = next(d for d in docs if d["kind"] == "Service" and d["metadata"]["name"] == "engine")
    assert svc["spec"]["type"] == "ClusterIP"
    assert not any(d["kind"] == "Ingress" and any(p["backend"]["service"]["name"] == "engine" for r in d["spec"]["rules"] for p in r["http"]["paths"]) for d in docs)


def test_ingress_supports_websockets_and_large_uploads():
    ing = next(d for d in k8s_docs() if d["kind"] == "Ingress")
    a = ing["metadata"]["annotations"]
    assert int(a["nginx.ingress.kubernetes.io/proxy-read-timeout"]) >= 3600 and a["nginx.ingress.kubernetes.io/proxy-body-size"].rstrip("m").isdigit() and int(a["nginx.ingress.kubernetes.io/proxy-body-size"].rstrip("m")) >= 26


def test_kustomization_lists_every_manifest():
    k = yaml.safe_load((ROOT / "k8s" / "kustomization.yaml").read_text(encoding="utf-8"))
    on_disk = {f.name for f in (ROOT / "k8s").glob("[0-9]*.yaml")}
    assert set(k["resources"]) == on_disk


def test_secret_template_contains_no_real_values():
    secret = load_all(ROOT / "k8s" / "secret.example.yaml")[0]
    assert all(v in ("", "replace-with-a-long-random-string") for v in secret["stringData"].values())


def test_gateway_forwards_websockets_and_allows_calls():
    conf = (ROOT / "frontend" / "nginx.conf.template").read_text(encoding="utf-8")
    ws = re.search(r"location = /api/ws \{(.*?)\n  \}", conf, re.S).group(1)
    assert "Upgrade $http_upgrade" in ws and 'Connection "upgrade"' in ws and "proxy_read_timeout 3600s" in ws
    policy = (ROOT / "frontend" / "security-headers.conf").read_text(encoding="utf-8")
    assert "camera=(self)" in policy and "microphone=(self)" in policy and "display-capture=(self)" in policy, "calls need camera, microphone and screen sharing"
    assert "camera=()" not in policy
    # nginx does not inherit add_header into locations that define their own → each such location must include the shared snippet
    for loc in re.finditer(r"location [^{]+\{([^}]*)\}", conf):
        if "add_header" in loc.group(1):
            assert "security-headers.conf" in loc.group(1), loc.group(0)[:60]


def test_dockerfile_runs_unprivileged_with_a_healthcheck():
    df = (ROOT / "Dockerfile").read_text(encoding="utf-8")
    assert re.search(r"^USER 10001", df, re.M) and "HEALTHCHECK" in df and "COPY .env" not in df and "UPLOAD_DIR=/data/uploads" in df
    assert "HEALTHCHECK" in (ROOT / "frontend" / "Dockerfile").read_text(encoding="utf-8")


def test_no_credentials_are_committed():
    patterns = [re.compile(r"sk-or-v1-[A-Za-z0-9]{20,}"), re.compile(r"sk-ant-[A-Za-z0-9_-]{20,}"), re.compile(r"-----BEGIN (RSA |EC )?PRIVATE KEY-----")]
    skip = {"node_modules", "dist", "tests", "__pycache__", ".git", ".env", ".env.local", ".env.production"}
    hits = []
    for f in ROOT.rglob("*"):
        if f.is_file() and not (set(f.relative_to(ROOT).parts) & skip) and f.suffix in {".py", ".md", ".yml", ".yaml", ".json", ".txt", ".ts", ".tsx", ".js", ".conf", ".template", ".example", ""} and f.stat().st_size < 3_000_000:
            text = f.read_text(encoding="utf-8", errors="ignore")
            hits += [f"{f.relative_to(ROOT)}: {p.pattern}" for p in patterns if p.search(text)]
    assert not hits, hits


def test_architecture_is_documented():
    doc = (ROOT / "docs" / "ARCHITECTURE.md").read_text(encoding="utf-8").lower()
    for needle in ("hybrid", "engine", "websocket", "circuit"):
        assert needle in doc, needle
