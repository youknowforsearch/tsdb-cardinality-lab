import json, sys
from statistics import median
from pathlib import Path
from scenario import timing, checks

for path in sys.argv[1:]:
    with open(path) as f:
        *rows,queries=map(json.loads,f)
    meta=Path(path.removesuffix('-warm.jsonl')+'.meta.json')
    if not meta.exists() and Path(path).name not in ('prom-pilot1-warm.jsonl','vm-pilot2-warm.jsonl'): sys.exit('Missing metadata')
    series=json.loads(meta.read_text())['series'] if meta.exists() else 100000
    if len(rows)!=timing(series)[2]//5+1: sys.exit('Incomplete trace')
    print(path)
    for role in ('BENCH','LOAD'):
        samples={r[role]['timestamp']:r[role] for r in rows}
        first,last=samples[min(samples)],samples[max(samples)]
        def delta(key):
            return last[key]-first[key]
        periods=delta('container_cpu_cfs_periods_total')
        if periods<=0 or len(samples)<2: sys.exit('Insufficient cAdvisor samples')
        print(role,len(samples),'distinct samples',round(delta('timestamp'),2),'seconds',
              round(delta('container_cpu_usage_seconds_total')/delta('timestamp'),3),'cores',
              round(median(s['container_memory_rss'] for s in samples.values())/2**20,1),'median MiB RSS',
              int(delta('container_cpu_cfs_throttled_periods_total')),'/',int(periods),'throttled periods')
    for query,expected in checks(series).items():
        actual=float(queries[query][0]['value'][1])
        print(query,actual)
        if actual!=expected:
            sys.exit(f'Expected {expected} for {query}')
