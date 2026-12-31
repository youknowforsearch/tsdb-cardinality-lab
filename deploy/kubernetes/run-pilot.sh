#!/bin/bash
set -eu
run=$1
engine=$2
db="$engine-$run"
: "${SERIES:?}" "${LOAD:?}" "${BENCH:?}"
python3 deploy/kubernetes/smoke.py "$run" "$engine"
kubectl -n tsdb-lab wait --for=condition=Ready "pod/$db" --timeout=60s
python3 deploy/kubernetes/metadata.py "$db"
bash deploy/kubernetes/pilot.sh "$db"
bash deploy/kubernetes/retain.sh "$db"
