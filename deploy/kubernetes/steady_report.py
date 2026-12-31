"""Emit startup, sustained window and five-minute diagnostic blocks as CSV."""
import csv
import gzip
import json
from pathlib import Path
from statistics import median
import sys
from cpu import cost

def summarize(folder):
    with gzip.open(folder/'metrics.jsonl.gz','rt') as f:
        rows=list(map(json.loads,f))
    meta=json.loads((folder.parent.parent/(folder.name+'.meta.json')).read_text())
    result=json.loads((folder/'validation.json').read_text())
    if not result['verified'] or rows[-1]['phase']!='steady':
        raise ValueError(f'Not a validated steady-state run: {folder}')
    start=next(i for i,r in enumerate(rows) if r['phase']=='steady')
    steady=rows[start:]
    t=steady[0]['time']
    if t!=result['first'] or steady[-1]['time']!=result['last']:
        raise ValueError('Counter and validation windows differ')
    samples=sum(v for q,v in result['queries'].items() if q.startswith('sum(count_over_time(lab_value'))
    if samples!=result['stored_samples'] or samples!=next(v for q,v in result['queries'].items() if 'scrape_samples_scraped' in q):
        raise ValueError('Stored-sample mismatch')
    cpu_cost=cost(steady[0],steady[-1],samples)['cpu_seconds_per_million']
    if cpu_cost!=result['cpu_seconds_per_million']:
        raise ValueError('Cost does not match raw counter deltas')
    blocks=[0]+[min(range(len(steady)),key=lambda i:abs(steady[i]['time']-t-offset)) for offset in (300,600)]+[len(steady)-1]
    parts=[('startup',rows[:start+1]),('steady',steady)]
    parts.extend((f'block{i+1}',steady[a:b+1]) for i,(a,b) in enumerate(zip(blocks,blocks[1:])))
    prom=folder.name.startswith('prom-')
    for phase,part in parts:
        a,b=part[0],part[-1]
        elapsed=b['time']-a['time']
        def delta(key):
            return b['engine'][key]-a['engine'][key]
        def counters(role):
            return {r[role]['timestamp']:r[role] for r in part if a['time']<=r[role].get('timestamp',0)<=b['time']}
        db=counters('BENCH')
        load=counters('LOAD')
        def change(source,key):
            return source[max(source)][key]-source[min(source)][key]
        def io_delta(key):
            vals=[r['BENCH'].get(key) for r in part]
            if vals[0] is None or vals[-1] is None:
                return ''
            present=[v for v in vals if v is not None]
            if any(y<x for x,y in zip(present,present[1:])):
                raise ValueError('Reset in '+key)
            return int(vals[-1]-vals[0])
        cpu=delta('process_cpu_seconds_total')
        new=delta('prometheus_tsdb_head_series_created_total' if prom else 'vm_new_timeseries_created_total')
        counter='prometheus_tsdb_head_samples_appended_total{type="float"}' if prom else 'vm_rows_added_to_storage_total'
        writes=int(delta(counter)) if counter in a['engine'] else ''
        yield dict(run=folder.name,series=meta['series'],phase=phase,seconds=round(elapsed,3),
                   max_gap_s=round(max(y['time']-x['time'] for x,y in zip(part,part[1:])),2),
                   process_cpu_s=round(cpu,4),mean_cores=round(cpu/elapsed,5),
                   stored_samples=samples if phase=='steady' else '',
                   cpu_s_per_million=round(cpu_cost,5) if phase=='steady' else '',
                   engine_rows_including_diagnostics=writes,new_series=int(new),
                   rss_mib=round(median(r['container_memory_rss'] for r in db.values())/2**20,1),
                   container_cores=round(change(db,'container_cpu_usage_seconds_total')/(max(db)-min(db)),4),
                   generator_cores=round(change(load,'container_cpu_usage_seconds_total')/(max(load)-min(load)),4),
                   throttled_periods=int(change(db,'container_cpu_cfs_throttled_periods_total')),
                   periods=int(change(db,'container_cpu_cfs_periods_total')),
                   gc_count=int(delta('go_gc_duration_seconds_count')),gc_pause_ms=round(1000*delta('go_gc_duration_seconds_sum'),3),
                   pod_read_bytes=io_delta('container_fs_reads_bytes_total'),
                   pod_write_bytes=io_delta('container_fs_writes_bytes_total'),
                   wal_bytes=int(delta('prometheus_tsdb_wal_record_parts_bytes_written_total')) if prom else '',
                   compactions=int(delta('prometheus_tsdb_compactions_total')) if prom else '',
                   slow_inserts='' if prom else int(delta('vm_slow_row_inserts_total')),
                   tsid_misses='' if prom else int(delta('vm_cache_misses_total{type="storage/tsid"}')),
                   storage_merges='' if prom else int(sum(delta(k) for k in a['engine'] if k.startswith('vm_merges_total{type="storage/'))),
                   zstd_calls='' if prom else int(delta('vm_zstd_block_compress_calls_total')))

if __name__=='__main__':
    data=[row for path in sys.argv[1:] for row in summarize(Path(path))]
    writer=csv.DictWriter(sys.stdout,fieldnames=data[0].keys(),lineterminator='\n')
    writer.writeheader()
    writer.writerows(data)
