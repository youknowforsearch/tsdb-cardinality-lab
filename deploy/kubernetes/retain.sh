#!/bin/bash
set -euo pipefail
db=$1
trace="results/$db-warm.jsonl"
meta="results/$db.meta.json"
python3 deploy/kubernetes/report.py "$trace"
sha256sum -c results/SHA256SUMS
sha256sum "$trace" "$meta" >> results/SHA256SUMS
git add "$trace" "$meta" results/SHA256SUMS
git commit -m "Retain $db pilot measurements and observed configuration" -- "$trace" "$meta" results/SHA256SUMS
mkdir -p ../outputs
git archive --format=tar.gz -o "../outputs/$db.tar.gz" HEAD
gzip -t "../outputs/$db.tar.gz"
