#!/bin/bash
set -eu
: "${BENCH:?}" "${LOAD:?}"
kubectl get node "$BENCH" "$LOAD" >/dev/null
kubectl create namespace tsdb-lab
for engine in prom vm go; do
 node=$BENCH role=bench
 case $engine in
 prom) image=prom/prometheus:v3.17.0@sha256:a6f2ddb4d32d78318cb4b13444db5bc15121785be19b74599ae1067a9a20761c; args=--version;;
 vm) image=victoriametrics/victoria-metrics:v1.159.0@sha256:96d3d5b7f49e031b9fab57f4972ac792486fa0efa562bcc3b3113dffb6e1ea14; args=-version;;
 go) image=golang:1.24.2-alpine@sha256:7772cb5322baa875edd74705556d08f0eeca7b9c4b5367754ce3f2f00041ccee; node=$LOAD role=load; args='go version';;
 esac
 kubectl -n tsdb-lab run check-$engine --restart=Never --image="$image" --overrides="{\"spec\":{\"automountServiceAccountToken\":false,\"nodeSelector\":{\"kubernetes.io/hostname\":\"$node\"},\"tolerations\":[{\"key\":\"dedicated\",\"value\":\"tsdb-$role\",\"effect\":\"NoSchedule\"}]}}" -- $args
done
