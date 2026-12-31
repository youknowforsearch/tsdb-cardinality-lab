# Prometheus vs. VictoriaMetrics at high cardinality

Imagine two monitoring systems that each ingest 100,000 samples per second. The first revisits 100,000 series every second. The second revisits 20 million series every 200 seconds. Over an hour, both receive 360 million samples. One has to keep track of 200 times as many distinct label sets.

That difference matters when you size a database from a dashboard showing only incoming samples per second. Each write has to find the series it belongs to. The engine also needs a way to find that series again when someone asks for all the time series matching a particular service and region. How much of that lookup work fits in memory? What happens when a deployment replaces thousands of label sets before the previous ones have aged out?

We designed three experiments around those questions. The first holds the incoming sample rate steady while increasing the number of series. There is a catch. Each series becomes sparser, so the experiment also changes how quickly chunks fill and how often the engine revisits a given series. The second keeps the scrape interval at 15 seconds and lets the write rate climb. The third holds the number of active series steady and changes how quickly new identities replace old ones.

## What counts as a successful write?

Before comparing memory, we checked that the two engines were serving the same workload. An ingestion counter can include the time series the scraper generates about itself. Counting every write would give credit for those extra metrics. Instead, we asked each database about the metric emitted by the generator, `lab_value`.

At 100,000 series, a ten-second window should contain ten samples per series. At 500,000 series, each series contributes only two. Both should yield the same answer to this query:

```promql
sum(count_over_time(lab_value[10s]))
```

We also counted the series and checked the minimum value of `up` for each of the 100 targets over 15 seconds in the first three pairs. Above 1M we evaluated a complete scrape interval, partitioning the workload queries by the last digit of the shard label and checking one successful observation per target. We evaluated all queries at the same timestamp within each run, 40 seconds behind the last poll. In the smoke test, VictoriaMetrics had already counted inserts while its latest queries still returned empty vectors. Its configured query latency offset was 30 seconds. Using a historical window gave both engines time to expose the samples.

These checks cover a slice of each run. They cannot rule out missed scrapes elsewhere. The same distinction matters when measuring CPU. Our collector asked for cAdvisor data every five seconds, but several consecutive requests returned identical source timestamps. For each container we divided the change in CPU seconds by the elapsed time between the first and last source readings. We counted each timestamp once when computing median RSS.

## Seven cardinalities at 100,000 samples per second

![Pilot RSS and CPU measurements](../results/pilot.svg)

Each pair ran sequentially on the same node with a 12-core quota and 48 GiB per database. We alternated which engine ran first. Each row links to the raw observations. The [CSV](../results/preliminary.csv) includes source timestamps as elapsed spans, reading counts and the observed warm-up when available.

| Series | Engine and raw trace | Mean cores | Median container RSS | Throttled periods |
|---:|---|---:|---:|---:|
| 100,000 | [Prometheus](../results/prom-pilot1-warm.jsonl) | 0.268 | 289.0 MiB | 0/547 |
| 100,000 | [VictoriaMetrics](../results/vm-pilot2-warm.jsonl) | 0.399 | 160.6 MiB | 0/630 |
| 500,000 | [Prometheus](../results/prom-a500p1-warm.jsonl) | 0.221 | 712.7 MiB | 0/564 |
| 500,000 | [VictoriaMetrics](../results/vm-a500v1-warm.jsonl) | 0.731 | 318.8 MiB | 0/734 |
| 1,000,000 | [Prometheus](../results/prom-a1mp1-warm.jsonl) | 0.252 | 1,441.4 MiB | 0/571 |
| 1,000,000 | [VictoriaMetrics](../results/vm-a1mv1-warm.jsonl) | 0.521 | 507.0 MiB | 0/485 |
| 3,000,000 | [Prometheus](../results/prom-a3mp1-warm.jsonl) | 0.226 | 4,000.6 MiB | 0/386 |
| 3,000,000 | [VictoriaMetrics](../results/vm-a3mv1-warm.jsonl) | 0.464 | 1,674.6 MiB | 0/493 |
| 5,000,000 | [Prometheus](../results/prom-a5mp1-warm.jsonl) | 0.225 | 6,862.2 MiB | 0/344 |
| 5,000,000 | [VictoriaMetrics](../results/vm-a5mv1-warm.jsonl) | 0.439 | 2,747.8 MiB | 0/305 |
| 10,000,000 | [Prometheus](../results/prom-a10mp1-warm.jsonl) | 0.555 | 13,824.7 MiB | 13/633 |
| 10,000,000 | [VictoriaMetrics](../results/vm-a10mv1-warm.jsonl) | 0.626 | 4,590.5 MiB | 0/664 |
| 20,000,000 | [Prometheus](../results/prom-a20mp2-warm.jsonl) | 0.447 | 23,008.3 MiB | 0/1382 |
| 20,000,000 | [VictoriaMetrics](../results/vm-a20mv2-warm.jsonl) | 0.458 | 5,402.5 MiB | 0/1117 |

At 20M series, both engines returned 20 million workload points in the checked 200-second interval. Prometheus recorded a median container RSS of 22.47 GiB and VictoriaMetrics 5.28 GiB. Both medians used 14 distinct cAdvisor readings. Container RSS excludes much of the file cache. It does not describe total memory cost or the minimum RAM required to run either engine.

The pilots used one observation window per engine at each cardinality. At 1M the collector on Prometheus began at 87 seconds after a script interruption, compared with about 81 seconds for VictoriaMetrics. Through 5M we collected for 60 seconds, at 10M for 100 seconds and at 20M for 200 seconds. The underlying cAdvisor spans differ. Prometheus recorded 13 throttled periods at 10M, about 12 milliseconds on the throttling counter. No other measured window recorded throttling.

The CPU readings mix index construction, early allocation and recurring ingestion. Neither the differences at low cardinality nor the close readings at 20M establish steady-state efficiency. The [separate sustained CPU study](../scenarios/sustained-cpu.md) includes a [completed 1M pair](../results/steady.csv).

## When a successful HTTP request failed the scrape

The first 20M run exposed a limit before we could measure the database. With 100 targets, each response contained 200,000 samples. VictoriaMetrics rejected responses above its default 16 MiB scrape limit. At the time we stopped the run, [34 HTTP 200 responses](../results/vm-a20mv1.failure.prom) had produced [34 size errors](../results/vm-a20mv1.failure.json). An HTTP success counter alone would have missed the failure.

For the retry, we split the workload across 200 targets for both engines. Each returned 100,000 samples, the same response size in samples as the 10M run. The 200-second interval kept nominal ingestion at 100,000 samples per second. Increasing the target count also changes scrape scheduling and the number of diagnostic series, so the 20M point needs that qualification. The failed attempt cannot tell us how much cardinality the storage engine can handle.

During the 200-shard retry, a Kubernetes API timeout interrupted the load-node metrics poll. We retained the [15 partial observations](../results/vm-a20mv2-interrupted.jsonl) separately. The database kept running. Both engines use a new 200-second observation window beginning seven minutes after startup for the 20M pair. This longer warm-up is another reason to avoid interpreting differences between 10M and 20M as a pure cardinality effect.
