.PHONY: cluster build load install deploy up loadtest smoke slo chaos test validate clean

cluster:
	kind create cluster --config kind/cluster.yaml

build:
	docker build -t ghcr.io/sheakimran/chaos-reliability-lab:1.0.0 ./app

load:
	kind load docker-image ghcr.io/sheakimran/chaos-reliability-lab:1.0.0 --name chaos-lab

install:
	./scripts/install.sh

deploy:
	kubectl apply -f manifests/namespace.yaml
	kubectl apply -f manifests/
	kubectl rollout status deployment/checkout -n chaos-lab --timeout=180s
	kubectl rollout status deployment/payments -n chaos-lab --timeout=180s

up: cluster install

loadtest:
	k6 run loadtest/k6.js

smoke:
	./scripts/smoke.sh

slo:
	python scripts/slo-check.py --window 5m

chaos:
	./scripts/game-day.sh $(EXPERIMENT)

test:
	cd app && PYTHONPATH=. pytest -q tests

validate:
	./scripts/validate.sh

clean:
	kind delete cluster --name chaos-lab
