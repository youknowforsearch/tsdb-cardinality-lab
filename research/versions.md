# Candidate versions

Docker Hub manifest index digests

- `prom/prometheus:v3.17.0@sha256:a6f2ddb4d32d78318cb4b13444db5bc15121785be19b74599ae1067a9a20761c`
- `victoriametrics/victoria-metrics:v1.159.0@sha256:96d3d5b7f49e031b9fab57f4972ac792486fa0efa562bcc3b3113dffb6e1ea14`

Smoke checks on linux/amd64 confirmed Prometheus revision 09044a3c117f4690a75518ae0ef591a9c7181939 with Go 1.27.4 and VictoriaMetrics revision 23dfa56644 with Go 1.27.5. The exporter used Go 1.24.2.

Prometheus keeps [per-series state](https://github.com/prometheus/prometheus/blob/09044a3c117f4690a75518ae0ef591a9c7181939/tsdb/head.go#L3201) and [maps by reference and label hash](https://github.com/prometheus/prometheus/blob/09044a3c117f4690a75518ae0ef591a9c7181939/tsdb/head.go#L2651). At equal sample rates, more distinct label sets can increase live heap even when [WAL](https://github.com/prometheus/prometheus/blob/09044a3c117f4690a75518ae0ef591a9c7181939/tsdb/head_append.go#L1284) throughput remains similar. Measure heap and WAL bytes independently.

VictoriaMetrics caches [metric names to TSIDs](https://github.com/VictoriaMetrics/VictoriaMetrics/blob/23dfa5664490cbd3ae2d62af917f91a74a06c75f/lib/storage/storage.go#L92). [Global index repopulation](https://github.com/VictoriaMetrics/VictoriaMetrics/blob/23dfa5664490cbd3ae2d62af917f91a74a06c75f/lib/storage/storage.go#L1998-L2005) can increment slow inserts even on a cache hit. Track cache misses separately and record UTC day boundaries because [per-day indexing](https://github.com/VictoriaMetrics/VictoriaMetrics/blob/23dfa5664490cbd3ae2d62af917f91a74a06c75f/lib/storage/storage.go#L2251) may add work.
