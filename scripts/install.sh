#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")/.."

CLUSTER_NAME="${CLUSTER_NAME:-chaos-lab}"
IMAGE="ghcr.io/sheakimran/chaos-reliability-lab:1.0.0"

for tool in kind kubectl helm docker; do
  if ! command -v "$tool" >/dev/null 2>&1; then
    echo "missing required tool: $tool" >&2
    exit 1
  fi
done

if ! kind get clusters | grep -qx "$CLUSTER_NAME"; then
  kind create cluster --config kind/cluster.yaml
fi

kubectl cluster-info --context "kind-${CLUSTER_NAME}"

helm repo add prometheus-community https://prometheus-community.github.io/helm-charts
helm repo add chaos-mesh https://charts.chaos-mesh.org
helm repo update

helm upgrade --install kube-prometheus-stack prometheus-community/kube-prometheus-stack \
  --namespace monitoring --create-namespace \
  -f observability/prometheus-values.yaml \
  --wait --timeout 10m

helm upgrade --install chaos-mesh chaos-mesh/chaos-mesh \
  --namespace chaos-mesh --create-namespace \
  --set chaosDaemon.runtime=containerd \
  --set chaosDaemon.socketPath=/run/containerd/containerd.sock \
  --wait --timeout 10m

docker build -t "$IMAGE" ./app
kind load docker-image "$IMAGE" --name "$CLUSTER_NAME"

kubectl apply -f manifests/namespace.yaml
kubectl apply -f manifests/
kubectl rollout status deployment/checkout -n chaos-lab --timeout=180s
kubectl rollout status deployment/payments -n chaos-lab --timeout=180s

echo "cluster ready: http://localhost:30080"
echo "Prometheus: kubectl port-forward -n monitoring svc/kube-prometheus-stack-prometheus 9090:9090"
echo "Grafana:    kubectl port-forward -n monitoring svc/kube-prometheus-stack-grafana 3000:80"
