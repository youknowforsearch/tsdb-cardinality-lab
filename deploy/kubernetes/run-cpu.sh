#!/bin/bash
set -euo pipefail
: "${EXPECTED_CONTEXT:?}" "${BENCH:?}" "${LOAD:?}"
exec 9>.git/ladder.lock
flock 9
for spec in "$@"; do
  IFS=: read -r SERIES engine mode id <<< "$spec"
  export SERIES
  [[ "$id" =~ ^[a-z0-9]+$ && "$engine" =~ ^(vm|prom)$ && "$mode" =~ ^(profile|steady)$ ]]
  db=$engine-$id
  test "$(kubectl config current-context)" = "$EXPECTED_CONTEXT"
  active=$(kubectl -n tsdb-lab get pods --field-selector='status.phase!=Succeeded,status.phase!=Failed' -o name)
  test -z "$active"
  for node in "$BENCH" "$LOAD"; do
    kubectl get --raw "/api/v1/nodes/$node/proxy/stats/summary" | jq -e '.node.fs.availableBytes > .node.fs.capacityBytes * 0.35' >/dev/null
  done
  echo "$(date -u) Starting $mode $db"
  CPU_TRIAL=$mode python3 deploy/kubernetes/smoke.py "$id" "$engine"
  kubectl -n tsdb-lab wait --for=condition=Ready "pod/$db" --timeout=60s
  python3 deploy/kubernetes/metadata.py "$db"
  python3 deploy/kubernetes/cpu.py "$db" "$mode"
  dir=results/cpu/$db
  gzip -n "$dir/metrics.jsonl"
  sha256sum --quiet -c results/SHA256SUMS
  sha256sum "results/$db.meta.json" "$dir"/* >> results/SHA256SUMS
  sha256sum --quiet -c results/SHA256SUMS
  git add "results/$db.meta.json" "$dir" results/SHA256SUMS
  git commit -m "Retain $mode data for $db" -- "results/$db.meta.json" "$dir" results/SHA256SUMS
  mkdir -p ../outputs
  git archive --format=tar.gz -o "../outputs/$db.tar.gz" HEAD
  gzip -t "../outputs/$db.tar.gz"
  test "$(kubectl config current-context)" = "$EXPECTED_CONTEXT"
  kubectl -n tsdb-lab delete pod "$db" "gen-$id"
  echo "$(date -u) Retained $db"
done
