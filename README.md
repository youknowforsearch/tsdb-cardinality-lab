# TSDB Cardinality Lab

How much memory does a database use between two samples of the same series? We scraped a deterministic Go exporter from Prometheus v3.17.0 and single-node VictoriaMetrics v1.159.0 on Kubernetes. Both engines used the same dedicated database node in separate runs, with 12 CPUs, 48 GiB, disk-backed emptyDir and seven days of retention. The exporter ran on a second node.

[Image digests and source revisions](research/versions.md) · [Pilot traces and calculations](results/preliminary.csv) · [Sustained measurements](results/steady.csv) · [Measurement protocol](scenarios/sustained-cpu.md)

## Reproduce the results offline

From the repository root with Bash, Python 3.11+ and GNU coreutils, run `bash verify.sh`. This checks the recorded hashes, regenerates both CSV reports from the raw traces and runs the Python tests. No cluster is needed. For the exporter tests use `go test ./...` with Go 1.24.2.

## Seven short runs per engine

Each row targets 100,000 samples/s with zero churn. The eight exporter labels include a unique slot. Scrape interval, response size and sample density change with cardinality. The measurements include native scraping. RSS excludes much of the file cache.

| Live series | Interval | Window | Targets | Prometheus RSS (MiB) | VictoriaMetrics RSS (MiB) |
|---:|---:|---:|---:|---:|---:|
| 100,000 | 1s | 60s | 100 | [289.0](results/prom-pilot1-warm.jsonl) | [160.6](results/vm-pilot2-warm.jsonl) |
| 500,000 | 5s | 60s | 100 | [712.7](results/prom-a500p1-warm.jsonl) | [318.8](results/vm-a500v1-warm.jsonl) |
| 1,000,000 | 10s | 60s | 100 | [1441.4](results/prom-a1mp1-warm.jsonl) | [507.0](results/vm-a1mv1-warm.jsonl) |
| 3,000,000 | 30s | 60s | 100 | [4000.6](results/prom-a3mp1-warm.jsonl) | [1674.6](results/vm-a3mv1-warm.jsonl) |
| 5,000,000 | 50s | 60s | 100 | [6862.2](results/prom-a5mp1-warm.jsonl) | [2747.8](results/vm-a5mv1-warm.jsonl) |
| 10,000,000 | 100s | 100s | 100 | [13824.7](results/prom-a10mp1-warm.jsonl) | [4590.5](results/vm-a10mv1-warm.jsonl) |
| 20,000,000 | 200s | 200s | 200 | [23008.3](results/prom-a20mp2-warm.jsonl) | [5402.5](results/vm-a20mv2-warm.jsonl) |

![Early ingestion measurements](results/pilot.svg)

The [first 20M attempt](results/vm-a20mv1.failure.json) hit the 16 MiB response limit. Both engines used 200 targets on the retry. A collector timeout left a [partial trace](results/vm-a20mv2-interrupted.jsonl) excluded from the comparison. Both final 20M windows began about seven minutes after startup. Each covers one scrape interval. These are early observations, unsuitable for predicting mature storage costs.

## Sustained ingestion at 1M series

After ten minutes of warm-up, each engine ran for fifteen measured minutes. The generator served 100 targets every ten seconds. Both runs passed sample-count and target checks.

| Engine and validation | Stored samples | Median RSS (MiB) | Process CPU seconds per million samples |
|---|---:|---:|---:|
| [Prometheus](results/cpu/prom-ss1mp1/validation.json) | 90,060,000 | 1,422.1 | 2.502 |
| [VictoriaMetrics](results/cpu/vm-ss1mv1/validation.json) | 90,010,000 | 431.8 | 5.235 |

The sustained pair had zero new series and no CPU throttling. Prometheus completed zero block compactions. One run per engine cannot establish variability, long-term disk costs or the cause of the CPU gap. The 10M sustained pair, fixed-interval sweep and churn ladder are outside these results.

## Running new experiments

Use a dedicated test cluster and a clean clone. The runners create resources, make local commits, archive files and delete their temporary pods. Set `BENCH` and `LOAD` to the two node hostname labels and `EXPECTED_CONTEXT` to the intended test context. Confirm the context before preflight. Use unique run IDs for every invocation.

Run `go test ./...` and `go run ./generator -series 100000 -shards 100 -churn 0` with Go 1.24.2. The exporter listens on port 8080. Scrape each path from `/metrics/0` through `/metrics/99` once per interval. Give every path a distinct target label so scrape health metrics stay separate. Keep those labels identical across engines.

Each slot has eight controlled labels. A fixed seed of 42 determines the categorical labels. Values advance once per second. Churn replaces slots in order by incrementing the generation label. Restart the exporter for each run because elapsed time starts at process launch. Staggered scrapes observe slightly different times.

## Experiment design

- A holds nominal throughput at 100,000 samples/s. Pair 100k, 500k, 1M, 3M, 5M, 10M and 20M series with 1, 5, 10, 30, 50, 100 and 200 second intervals respectively. Keep the scrape timeout below the interval. Samples per series decrease as cardinality rises.
- B uses the same counts at 15 seconds. Run one matched pair for at least three hours and check compaction counters.
- C uses 1M slots at 10 seconds with churn of 0, 10, 50, 100 and 500 percent per hour. Count stale markers separately.

Run one engine at a time with fresh storage and seven-day retention. Compare accepted samples against targets and inspect missed scrapes, exporter CPU and network before interpreting resource differences. Smoke checks are separate from performance measurements.

## Kubernetes smoke test

Use an isolated cluster with two dedicated nodes tainted `dedicated=tsdb-bench:NoSchedule` and `dedicated=tsdb-load:NoSchedule`. Export BENCH and LOAD as their respective hostname label values. Check the current kubectl context first. From the repository root run:

```sh
bash deploy/kubernetes/preflight.sh
kubectl -n tsdb-lab wait --for=jsonpath='{.status.phase}'=Succeeded pod/check-go pod/check-prom pod/check-vm --timeout=180s
mkdir -p results
python3 deploy/kubernetes/smoke.py a1 prom
python3 deploy/kubernetes/verify.py prom-a1 > results/prom-a1.json
```

Wait for the 420-second pod deadline or remove only the completed test pair after saving results. Repeat with a fresh ID such as a2 and engine vm. The scripts use the pod proxy, temporary disk-backed emptyDir storage and a private pod IP. Keep generated ConfigMaps and cluster logs private. Check all 100 targets, 100,000 active workload series and 1,000,000 workload samples in ten seconds. Engine counters include additional scrape metrics. The verifier now waits 40 seconds before sampling. Exclude startup from performance comparisons.

## Experiment A pilot at 100k series

For a short instrumented run, replace the verify step above with the following immediately after launching each engine. Use a fresh pair and run only one engine at a time.

```sh
kubectl -n tsdb-lab wait --for=condition=Ready pod/prom-a1 --timeout=60s
bash deploy/kubernetes/pilot.sh prom-a1
python3 deploy/kubernetes/report.py results/prom-a1-warm.jsonl
```

The independent sampler runs outside the cluster. It reads the two kubelet cAdvisor endpoints and the database metrics endpoint through kubectl every five seconds from pod age 80 to 140 seconds. It saves 13 snapshots followed by historical query results evaluated 40 seconds before the last poll. The sampler needs read access to node and pod proxies. No credentials are stored in the trace.

CPU cores equal the change in CPU seconds divided by elapsed cAdvisor source time. Repeated source timestamps count once. RSS is the median of distinct container readings. Filesystem counters come from the pod cgroup. Throttling counts reflect quota periods, not a percentage of CPU time lost. Use the first and last source timestamps to check the actual observation span. The one-minute pilot is too short to compare steady-state memory, storage efficiency or compaction.

### Retaining a paired pilot

Run from a clean local checkout after preflight. Confirm no earlier pair is still running. Use a unique ID for each engine. For example, run `SERIES=500000 bash deploy/kubernetes/run-pilot.sh a500v1 vm`. Once that pair has stopped, repeat with `SERIES=500000 bash deploy/kubernetes/run-pilot.sh a500p1 prom`. Supported pilot sizes are 100k, 500k, 1M, 3M, 5M, 10M and 20M. Every 100k series adds one second to the scrape interval. The exporter serves 100 shards through 10M and 200 at 20M, with a timeout of 900 ms up to 1M series and 5 seconds above 1M.

The runner records metadata from the live pods and scrape configuration. It validates the trace, checks earlier hashes, appends SHA-256 hashes, makes a local Git commit and writes a compressed snapshot of tracked files to the sibling outputs directory. It does not push. Each pod expires after 420 seconds up to 1M series. Larger runs allow the warm-up, measurement window and an additional 720 seconds (originally 360) for startup and verification. The database files are temporary. The retained evidence consists of sampled counters and gauges, verification queries and configuration, not a copy of every ingested sample. Failed runs leave local files for diagnosis.

Offline verification from the repository root:

```sh
sha256sum -c results/SHA256SUMS
python3 deploy/kubernetes/report.py results/*-warm.jsonl
```

The original 100k runs predate metadata capture. Their settings are in [the pilot notes](results/pilot.md). Keep JSONL and matching metadata side by side. Only the historical 100k traces use the legacy fallback.

See the [pilot comparison](article/draft.md) and observed 500k configurations for [Prometheus](results/prom-a500p1.meta.json) and [VictoriaMetrics](results/vm-a500v1.meta.json).

### Larger Experiment A pilots

Above 1M, warm-up lasts max(80, interval + 40) seconds through 10M. Both 20M runs use 420 seconds after the first VM collector timed out. Measurement lasts max(60, interval) seconds. The 20M pair uses 200 shards to keep each response at 100,000 samples. Longer intervals produce larger individual scrape responses. We allow 5 seconds per scrape at these sizes. Temporary database storage has a 40 GiB ceiling.

For intervals longer than ten seconds, counting samples over ten seconds would capture only part of a cycle. The validation queries use a complete interval ending 40 seconds before the final poll. They check one successful observation per target (100 through 10M, 200 at 20M), then count series and workload samples in ten disjoint groups by the last digit of the shard label. Each group must contain exactly one tenth of the planned series and sample total. A fixed evaluation timestamp keeps the groups aligned. Failed verification stops the queue.

Run `python3 deploy/kubernetes/summary.py` to verify hashes and generate CSV from the archived raw readings. Warm-up is measured from container start to the first completed poll. The earliest pilots lack container start timestamps. The first 1M Prometheus measurement began at 87 seconds after a timing script interruption. No database restart occurred. Keep these pilots separate from repeated steady-state comparisons.

With preflight complete and EXPECTED_CONTEXT, BENCH and LOAD exported, use `bash deploy/kubernetes/ladder.sh 3000000:vm:a3mv2 3000000:prom:a3mp2` for a new pair. The queue requires a dedicated lab namespace with no running or pending pods. It checks free space before each run and removes its own two temporary pods after archiving. Keep command logs private because Kubernetes errors can include internal addresses.

## Completed preliminary sweep

[Comparison and limitations](article/draft.md) · [Data](results/preliminary.csv) · [Chart](results/pilot.svg) · [Sustained study protocol](scenarios/sustained-cpu.md)

Rebuild the comparison from retained evidence with Python 3.11 or newer.

```sh
python3 deploy/kubernetes/summary.py > /tmp/pilot.csv
cmp /tmp/pilot.csv results/preliminary.csv
python3 deploy/kubernetes/plot.py < /tmp/pilot.csv > /tmp/pilot.svg
cmp /tmp/pilot.svg results/pilot.svg
```
