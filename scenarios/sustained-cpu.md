# Sustained ingestion at 1M and 10M series

Only the 1M pair is included in this release. The 10M row documents the intended protocol.

These runs are separate from the [cardinality pilots](../results/pilot.md). We use the same database node and load node for all four runs, one database at a time. Each pod starts with fresh local storage. Each engine gets 12 CPUs, 48 GiB memory and seven-day retention. The generator has a 5-core quota and 6 GiB memory. It serves 100 shards with seed 42 and zero churn.

| Series | Interval | Timeout | Passes in 10 min | Passes in 15 min | First engine |
|---:|---:|---:|---:|---:|---|
| 1M | 10 s | 900 ms | 60 | 90 | Prometheus |
| 10M | 100 s | 5 s | 6 | 9 | VictoriaMetrics |

## Measurement

The local collector starts after the database pod is running and records engine and cAdvisor metrics every five seconds. Startup observations cover the period from the first successful poll to the start of measurement. Some series may already exist at that first poll. Startup deltas therefore exclude activity before monitoring began. The first steady poll is scheduled after 600 seconds on the collector clock. The measured duration is at least 900 seconds between process CPU observations. The report splits this window into three approximately five-minute blocks to inspect changes in CPU consumption, series creation and background work.

The collector waits 40 seconds after the final CPU poll before querying data. It sums stored lab_value points in the measured timestamp range across ten disjoint shard groups. It compares the total with the sum of scrape_samples_scraped, checks that all observed up values equal one, expects 100 active targets, and allows two observations of difference from the nominal scrape count. The per-process CPU numerator includes all work performed by the database, including scraping and diagnostics. The denominator excludes diagnostic series. Workload points use scrape timestamps, which can precede the actual completion of the write by a small amount.

**CPU seconds per million samples** = change in process_cpu_seconds_total × 1,000,000 / stored workload points.

RSS is the median of distinct container readings whose cAdvisor timestamps fall within the window. It excludes much of the filesystem cache. Container CPU is a cross-check on process CPU. GC pause duration is wall time spent paused and does not measure all concurrent GC CPU. Storage merge counts and Prometheus compaction counts describe different operations. Compression activity counters alone do not establish CPU attribution.

One run per engine and workload cannot establish run-to-run variability or long-term compaction cost. Profiling is separate from these measurements. No additional nodes or concurrent workloads are required.

## Reproduction

Follow the repository preflight steps. Export EXPECTED_CONTEXT to the intended kubectl context, BENCH and LOAD to the two dedicated node hostnames. Use fresh IDs for new runs. From the root of a clean local repository run:

```sh
bash deploy/kubernetes/run-cpu.sh 1000000:prom:steady:ss1mp2 1000000:vm:steady:ss1mv2 10000000:vm:steady:ss10mv2 10000000:prom:steady:ss10mp2
```

The runner serializes access, commits the retained traces and configuration locally, writes archives to the sibling outputs directory and removes the temporary pods. Check validation.json before interpreting a run. An interrupted run may need manual inspection before resuming.

For the original retained data, verify the checksums and regenerate the CSV and phase counters offline:

```sh
sha256sum -c results/SHA256SUMS
python3 deploy/kubernetes/steady_report.py results/cpu/prom-ss1mp1 results/cpu/vm-ss1mv1 > /tmp/steady.csv
python3 deploy/kubernetes/phases.py results/cpu/prom-ss1mp1 results/cpu/vm-ss1mv1 > /tmp/phases.jsonl
```
