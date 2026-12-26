#!/bin/sh
# Builds the images and runs the whole system on a local Kubernetes cluster made by kind.
# Needs docker, kind, kubectl and backend/.env. Run from anywhere: sh k8s/deploy.sh
set -eu
cd "$(dirname "$0")/.."
CLUSTER=class-checkin

kind get clusters | grep -qx "$CLUSTER" || kind create cluster --name "$CLUSTER"
kubectl config use-context "kind-$CLUSTER"

docker build -t class-checkin-backend:local backend
docker build -t class-checkin-frontend:local frontend
kind load docker-image --name "$CLUSTER" class-checkin-backend:local class-checkin-frontend:local

# Passwords and keys come from backend/.env and are never written into these files
kubectl create secret generic app-env --from-env-file=backend/.env --dry-run=client -o yaml | kubectl apply -f -

# A finished job cannot be changed, so it is created again
kubectl delete job setup --ignore-not-found
kubectl apply -f k8s/
kubectl rollout restart deployment api consumer frontend

kubectl wait --for=condition=complete job/setup --timeout=600s
for name in statefulset/db statefulset/kafka deployment/redis deployment/api deployment/consumer deployment/frontend; do
  kubectl rollout status "$name" --timeout=600s
done

echo "Ready. Open it with: kubectl port-forward service/frontend 8080:8080"
