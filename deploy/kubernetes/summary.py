"""Print a CSV of verified, retained pilot traces only."""
import csv
import datetime as dt
import json
from pathlib import Path
from statistics import median
import subprocess
import sys

from scenario import checks, timing

subprocess.run(['sha256sum','--quiet','-c','results/SHA256SUMS'],check=True)
files=[line.split()[1] for line in Path('results/SHA256SUMS').read_text().splitlines()]
records=[]
for file in files:
    if not file.endswith('-warm.jsonl'):
        continue
    name=file.removesuffix('-warm.jsonl')
    *rows,queries=map(json.loads,Path(file).read_text().splitlines())
    meta=json.loads(Path(name+'.meta.json').read_text()) if name+'.meta.json' in files else None
    n=meta['series'] if meta else 100000
    interval,_,window=timing(n)
    if len(rows)!=window//5+1 or any(float(queries[q][0]['value'][1])!=v for q,v in checks(n).items()):
        sys.exit('Invalid trace '+file)
    warm=round(rows[0]['time']-dt.datetime.fromisoformat(meta['database']['started'].replace('Z','+00:00')).timestamp(),1) if meta else ''
    samples={r['BENCH']['timestamp']:r['BENCH'] for r in rows}
    a,b=samples[min(samples)],samples[max(samples)]
    def change(metric):
        return b[metric]-a[metric]
    span=change('timestamp')
    records.append([n,'Prometheus' if Path(file).name.startswith('prom-') else 'VictoriaMetrics',
        interval,warm,window,len(samples),round(span,2),round(change('container_cpu_usage_seconds_total')/span,3),
        round(median(r['container_memory_rss'] for r in samples.values())/2**20,1),
        int(change('container_cpu_cfs_throttled_periods_total')),int(change('container_cpu_cfs_periods_total')),file])
out=csv.writer(sys.stdout,lineterminator='\n')
out.writerow('series engine interval_s observed_warmup_s window_s readings source_span_s mean_cores median_rss_mib throttled_periods periods trace'.split())
out.writerows(sorted(records))
