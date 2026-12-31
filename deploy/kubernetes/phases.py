"""Print phase deltas without mixing startup and profiled CPU into sustained cost."""
import gzip
import json
import sys
from pathlib import Path

for folder in map(Path,sys.argv[1:]):
    with gzip.open(folder/'metrics.jsonl.gz','rt') as f:
        rows=list(map(json.loads,f))
    verification=json.loads((folder/'validation.json').read_text())
    edges=[0]+[i for i in range(1,len(rows)) if rows[i]['phase']!=rows[i-1]['phase']]+[len(rows)-1]
    for lo,hi in zip(edges,edges[1:]):
        data=rows[lo:hi+1]
        phase=data[0]['phase']
        a,b=data[0],data[-1]
        elapsed=b['time']-a['time']
        changes={key:val-a['engine'][key] for key,val in b['engine'].items()
                 if key in a['engine'] and key.endswith(('_total','_sum','_count','_total}'))}
        for key,val in b['engine'].items():
            if '_total{' in key and key in a['engine']:
                changes[key]=val-a['engine'][key]
        output=dict(run=folder.name,phase=phase,observations=len(data),seconds=elapsed,
                    max_gap=max(y['time']-x['time'] for x,y in zip(data,data[1:])),deltas=changes)
        if phase=='steady' and verification['verified']:
            output['cpu_seconds_per_million']=verification['cpu_seconds_per_million']
        print(json.dumps(output))
