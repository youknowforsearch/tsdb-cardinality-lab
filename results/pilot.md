# Experiment A instrumentation pilot

One run per engine, Prometheus first. Both used 12 CPUs, GOMAXPROCS 12, 48 GiB, temporary local storage, 100 targets and one-second scrapes. Both returned 100,000 series, 1,000,000 workload samples in the checked ten seconds and 100 healthy targets over the checked 15 seconds.

| Engine | Mean cores | Median container RSS (MiB) | Throttled periods | Distinct cAdvisor readings | Source span |
|---|---:|---:|---:|---:|---:|
| [Prometheus](prom-pilot1-warm.jsonl) | 0.268 | 289.0 | 0/547 | 5 | 54.73 s |
| [VictoriaMetrics](vm-pilot2-warm.jsonl) | 0.399 | 160.6 | 0/630 | 6 | 63.02 s |

No evidence of CPU quota throttling here. The readings are sparse and cover startup-adjacent behavior. Prometheus also received validation queries before the measured window during collector setup. Exclude the separate prom-pilot1.jsonl startup trace from comparisons. Repeat with identical query schedules and longer runs before drawing conclusions.
