# Deploy on Kubernetes

Works on any cluster (kind, minikube, k3s, cloud). Requirements: `kubectl`, Docker, and an NGINX ingress controller. For autoscaling install `metrics-server`.

## 1. Quick local cluster with kind (recommended for the demo)
```bash
kind create cluster --name career --config k8s/kind-config.yaml
kubectl apply -f https://kind.sigs.k8s.io/examples/ingress/deploy-ingress-nginx.yaml
kubectl -n ingress-nginx wait --for=condition=ready pod -l app.kubernetes.io/component=controller --timeout=120s

# build the two images and load them into the cluster
docker build -t career-navigator/backend:latest .
docker build -t career-navigator/web:latest frontend
kind load docker-image career-navigator/backend:latest career-navigator/web:latest --name career

# namespace + secret (never commit real secrets)
kubectl apply -f k8s/00-namespace.yaml
kubectl -n career-navigator create secret generic career-secrets \
  --from-literal=INTERNAL_TOKEN="$(openssl rand -hex 32)" \
  --from-literal=ADMIN_EMAIL="you@example.com" --from-literal=ADMIN_PASSWORD="ChangeMe-12345"

kubectl apply -k k8s/
kubectl -n career-navigator get pods -w
```
Open **http://localhost:8080** (kind maps the ingress to port 8080; the Ingress host is `careernavigator.example.com`, so either edit `40-ingress.yaml` to remove `host:` or run `curl -H "Host: careernavigator.example.com" http://localhost:8080` / add it to your hosts file).

Without ingress: `kubectl -n career-navigator port-forward svc/web 8080:80` → http://localhost:8080

## 2. Useful commands
```bash
kubectl -n career-navigator get pods,svc,hpa,networkpolicy
kubectl -n career-navigator logs deploy/engine -f                 # engine logs
kubectl -n career-navigator scale deploy/engine --replicas=4      # scale the AI service by hand
kubectl -n career-navigator rollout restart deploy/core           # rolling restart
kubectl -n career-navigator exec deploy/core -- python -c "import urllib.request as u;print(u.urlopen('http://localhost:8000/api/health').read().decode())"
```
Show autoscaling during a demo: `kubectl -n career-navigator get hpa -w` while running a load loop against `/api/services/travel/journey`.

## 3. Configure the AI key
Either add `OPENROUTER_API_KEY` to the secret, or (easier) sign in as administrator → **AI settings** and paste it (stored on the data volume).

## 4. Clean up
`kubectl delete -k k8s/ && kind delete cluster --name career`
