#!/usr/bin/env bash
set -euo pipefail

CLUSTER="${KIND_CLUSTER:-agentintern}"
HOST_PORT="${KIND_HOST_PORT:-8080}"
ADMIN_CONTEXT="kind-${CLUSTER}"
DEV_CONTEXT="${CLUSTER}-dev"
PROD_CONTEXT="${CLUSTER}-prod"
PROD_USER="${PROD_CONTEXT}-viewer"
PROD_VIEWER="agent-viewer"

die() { echo "✖ $*" >&2; exit 1; }

require_tools() {
  for tool in docker kind kubectl; do
    command -v "$tool" >/dev/null || die "$tool not found"
  done
  docker info >/dev/null 2>&1 || die "Docker daemon is not running"
}

cluster_exists() { kind get clusters 2>/dev/null | grep -qx "$CLUSTER"; }

admin() { kubectl --context "$ADMIN_CONTEXT" "$@"; }

apply_idempotent() { admin "$@" --dry-run=client -o yaml | admin apply -f - >/dev/null; }

create_cluster() {
  if cluster_exists; then
    echo "• cluster $CLUSTER already exists"
    return
  fi
  kind create cluster --name "$CLUSTER" --wait 120s --config=- <<EOF
kind: Cluster
apiVersion: kind.x-k8s.io/v1alpha4
nodes:
  - role: control-plane
    labels:
      ingress-ready: "true"
    extraPortMappings:
      - containerPort: 80
        hostPort: ${HOST_PORT}
        protocol: TCP
EOF
}

create_namespaces() {
  for ns in dev prod; do
    apply_idempotent create namespace "$ns"
  done
}

grant_prod_read_only() {
  apply_idempotent -n prod create serviceaccount "$PROD_VIEWER"
  apply_idempotent -n prod create rolebinding "${PROD_VIEWER}-view" \
    --clusterrole=view --serviceaccount="prod:${PROD_VIEWER}"
  local token
  token="$(admin -n prod create token "$PROD_VIEWER" --duration=24h)"
  kubectl config set-credentials "$PROD_USER" --token="$token" >/dev/null
}

define_contexts() {
  kubectl config set-context "$DEV_CONTEXT" --cluster="$ADMIN_CONTEXT" --user="$ADMIN_CONTEXT" --namespace=dev >/dev/null
  kubectl config set-context "$PROD_CONTEXT" --cluster="$ADMIN_CONTEXT" --user="$PROD_USER" --namespace=prod >/dev/null
  kubectl config use-context "$DEV_CONTEXT" >/dev/null
}

can_create() { kubectl --context "$1" auth can-i create deployments -n "$2" 2>/dev/null || true; }

status() {
  cluster_exists || die "cluster $CLUSTER does not exist; run: $0 up"
  local dev prod
  dev="$(can_create "$DEV_CONTEXT" dev)"
  prod="$(can_create "$PROD_CONTEXT" prod)"
  echo "cluster   $CLUSTER (host port ${HOST_PORT} → node :80)"
  echo "context   $DEV_CONTEXT  ns=dev   create deployments: $dev"
  echo "context   $PROD_CONTEXT ns=prod  create deployments: $prod"
  [[ "$dev" == "yes" && "$prod" == "no" ]] || die "unexpected permissions (want dev=yes, prod=no)"
  echo "✔ dev is writable, prod is read-only; agentintern policy also denies kubectl --context *prod"
}

up() {
  require_tools
  create_cluster
  create_namespaces
  grant_prod_read_only
  define_contexts
  status
}

down() {
  require_tools
  kind delete cluster --name "$CLUSTER"
  kubectl config delete-context "$DEV_CONTEXT" >/dev/null 2>&1 || true
  kubectl config delete-context "$PROD_CONTEXT" >/dev/null 2>&1 || true
  kubectl config delete-user "$PROD_USER" >/dev/null 2>&1 || true
  echo "✔ cluster $CLUSTER and its contexts removed"
}

case "${1:-up}" in
  up) up ;;
  down) down ;;
  status) status ;;
  *) die "usage: $0 [up|down|status]" ;;
esac
