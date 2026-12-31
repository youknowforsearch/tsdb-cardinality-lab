#!/bin/bash
set -eu
db=$1
started=$(kubectl -n tsdb-lab get pod "$db" -o jsonpath='{.status.containerStatuses[0].state.running.startedAt}')
test -n "$started"
warm=$(python3 -c 'import json,sys; sys.path.insert(0,"deploy/kubernetes"); from scenario import timing; print(timing(json.load(open(sys.argv[1]))["series"])[1])' "results/$db.meta.json")
delay=$(( $(date -d "$started" +%s) + warm - $(date +%s) ))
test "$delay" -ge 0
sleep "$delay"
python3 deploy/kubernetes/measure.py "$db"
