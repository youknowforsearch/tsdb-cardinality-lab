#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
sha256sum --quiet -c results/SHA256SUMS
python3 deploy/kubernetes/summary.py | cmp - results/preliminary.csv
python3 deploy/kubernetes/steady_report.py results/cpu/prom-ss1mp1 results/cpu/vm-ss1mv1 | cmp - results/steady.csv
python3 -m unittest discover -s deploy/kubernetes
echo "Verified the retained traces and both CSV reports."
