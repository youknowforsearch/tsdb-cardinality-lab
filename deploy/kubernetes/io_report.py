"""Compute read/write throughput and measured pod operations per second."""
import csv
import gzip
import json
from pathlib import Path
import sys

def summarize(path):
    if path.is_dir():
        scenario='steady'
        name=path.name
        with gzip.open(path/'metrics.jsonl.gz','rt') as f:
            rows=[r for r in map(json.loads,f) if r['phase']=='steady']
        if not json.loads((path/'validation.json').read_text())['verified']:
            raise ValueError('Unverified measurement: '+name)
    else:
        scenario='sweep'
        name=path.name.removesuffix('-warm.jsonl')
        rows=[r for r in map(json.loads,path.read_text().splitlines()) if 'BENCH' in r]
    meta=Path('results',name+'.meta.json')
    n=json.loads(meta.read_text())['series'] if meta.exists() else 100000
    start,end=rows[0]['time'],rows[-1]['time']
    def change(samples,key):
        values=[r['container_fs_'+key+'_total'] for r in samples]
        if any(y<x for x,y in zip(values,values[1:])):
            raise ValueError('I/O counter reset in '+name)
        return values[-1]-values[0]
    pods=[r['BENCH'] for r in rows if 'container_fs_writes_bytes_total' in r['BENCH']]
    if pods[0]!=rows[0]['BENCH'] or pods[-1]!=rows[-1]['BENCH']:
        raise ValueError('Missing I/O endpoint for '+name)
    span=end-start
    out=dict(scenario=scenario,run=name,series=n,window_s=round(span,3))
    for op in ('reads','writes'):
        amount=change(pods,op+'_bytes')
        out[op+'_bytes']=int(amount)
        out[op+'_MiB_s']=round(amount/span/2**20,6)
    io=path/'io.jsonl'
    source=map(json.loads,io.read_text().splitlines()) if io.exists() else pods
    points={r['io_timestamp']:r for r in source if start<=r.get('io_timestamp',0)<=end}
    if len(points)>=2:
        seconds=max(points)-min(points)
        out['iops_source_span_s']=round(seconds,3)
        for op in ('reads','writes'):
            count=change([points[t] for t in sorted(points)],op)
            out[op+'_ops']=int(count)
            out[op+'_iops']=round(count/seconds,5)
        out['total_iops']=round((out['reads_ops']+out['writes_ops'])/seconds,5)
    return out

if __name__=='__main__':
    rows=[summarize(Path(path)) for path in sys.argv[1:]]
    keys=list(rows[0])[:8]+['iops_source_span_s','reads_ops','reads_iops','writes_ops','writes_iops','total_iops']
    writer=csv.DictWriter(sys.stdout,fieldnames=keys,lineterminator='\n')
    writer.writeheader()
    writer.writerows(sorted(rows,key=lambda x:(x['scenario'],x['series'],x['run'])))
