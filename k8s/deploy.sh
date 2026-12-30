#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
CLUSTER=class-checkin

kind get clusters | grep -qx "$CLUSTER" || kind create cluster --name "$CLUSTER"
kubectl config use-context "kind-$CLUSTER"

docker build -t class-checkin-backend:local backend
docker build -t class-checkin-frontend:local frontend
docker build -t class-checkin-import:local -f backend/pipeline/Dockerfile backend
kind load docker-image --name "$CLUSTER" class-checkin-backend:local class-checkin-frontend:local class-checkin-import:local

kubectl create secret generic app-env --from-env-file=backend/.env --dry-run=client -o yaml | kubectl apply -f -

kubectl delete job setup --ignore-not-found
kubectl apply -f k8s/
kubectl rollout restart deployment api consumer frontend importer

kubectl wait --for=condition=complete job/setup --timeout=600s
for name in statefulset/db statefulset/kafka deployment/redis deployment/api deployment/consumer deployment/frontend deployment/importer; do
  kubectl rollout status "$name" --timeout=600s
done

echo "Ready. Open it with: kubectl port-forward service/frontend 8080:8080"
