#!/bin/bash
# Run from the repository root. Unique IDs allow a stopped ladder to resume.
set -euo pipefail
: "${BENCH:?}" "${LOAD:?}" "${EXPECTED_CONTEXT:?}"
exec 9>.git/ladder.lock
flock -n 9
for spec in "$@"; do
  IFS=: read -r SERIES engine id <<< "$spec"
  export SERIES
  db=$engine-$id
  [[ "$id" =~ ^[a-z0-9]+$ && "$engine" =~ ^(vm|prom)$ ]]
  test "$(kubectl config current-context)" = "$EXPECTED_CONTEXT"
  test -z "$(kubectl -n tsdb-lab get pods --field-selector=status.phase=Running -o name)"
  test -z "$(kubectl -n tsdb-lab get pods --field-selector=status.phase=Pending -o name)"
  for node in "$BENCH" "$LOAD"; do
    kubectl get --raw "/api/v1/nodes/$node/proxy/stats/summary" | jq -e '.node.fs.availableBytes > .node.fs.capacityBytes * 0.35' >/dev/null
  done
  echo "$(date -u) Starting $db"
  bash deploy/kubernetes/run-pilot.sh "$id" "$engine"
  test "$(kubectl config current-context)" = "$EXPECTED_CONTEXT"
  kubectl -n tsdb-lab delete pod "$db" "gen-$id"
  echo "$(date -u) Retained $db"
done
