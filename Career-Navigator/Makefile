.PHONY: up down logs test test-cov build k8s-apply k8s-delete smoke
up:        ## start the whole stack (Docker)
	docker compose up --build -d
down:
	docker compose down
logs:
	docker compose logs -f --tail=100
build:     ## build both images
	docker build -t career-navigator/backend:latest . && docker build -t career-navigator/web:latest frontend
test:      ## backend (pytest) + frontend (vitest) + type-check
	python -m pytest
	cd frontend && npm test && npm run build
test-cov:
	python -m pytest --cov=backend --cov-report=term-missing
	cd frontend && npm run test:coverage
smoke:     ## after `make up`: verify the microservices really talk to each other (engine is internal, so run inside the core container)
	docker compose exec core python -c "import urllib.request;print(urllib.request.urlopen('http://localhost:8000/api/health').read().decode())"
k8s-apply:
	kubectl apply -k k8s/
k8s-delete:
	kubectl delete -k k8s/
