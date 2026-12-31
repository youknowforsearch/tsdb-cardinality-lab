# Native scrape smoke check

Both engines returned 100 healthy targets, 100,000 lab_value series and 1,000,000 workload samples over 10 seconds. See [Prometheus](prom-s1.json) and [VictoriaMetrics after warm-up](vm-s2-warm.json). Each ran alone on the same node with 12 CPUs and 48 GiB, seven-day retention and fresh temporary storage. Each generator used 5 CPUs and 6 GiB on the second node.

The [early VictoriaMetrics check](vm-s2.json) returned empty vectors while insertion counters increased. Its live search.latencyOffset flag was 30s. Queries returned data after that interval. The two engines were queried at different ages, so these results establish functionality only. Use identical warm-up and explicit historical windows for measured runs.
