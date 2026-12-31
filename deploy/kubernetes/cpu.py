"""One fresh-pod long ingestion trial or a separate CPU profile."""
import json
import os
from cadvisor import counters
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import quote

from scenario import timing

def wanted(key):
    return key.startswith((
        'process_cpu_seconds_total','process_resident_memory_bytes','go_gc_','go_memstats_heap_alloc_bytes',
        'go_memstats_alloc_bytes_total','go_gomaxprocs','go_sched_gomaxprocs','go_cpu_classes_gc_',
        'prometheus_tsdb_head_series','prometheus_tsdb_head_samples_appended_total','prometheus_tsdb_wal_',
        'prometheus_tsdb_compact','prometheus_tsdb_head_chunks','prometheus_tsdb_blocks_loaded',
        'vm_rows_added_to_storage_total','vm_rows_ignored_total','vm_new_timeseries_created_total',
        'vm_slow_row_inserts_total','vm_slow_per_day_index_inserts_total','vm_cache_misses_total{type="storage/',
        'vm_cache_requests_total{type="storage/','vm_merges_total','vm_active_merges','vm_assisted_merges_total',
        'vm_rows_merged_total','vm_zstd_block_','vm_data_size_bytes','vm_promscrape_scrapes_failed_total'))

def metrics(text):
    out={}
    for line in text.splitlines():
        if wanted(line) and '_bucket{' not in line:
            key,val=line.rsplit(' ',1)
            if val not in ('NaN','+Inf','-Inf'):
                out[key]=float(val)
    if 'process_cpu_seconds_total' not in out:
        raise ValueError('Missing process CPU counter')
    return out

def cost(first,last,accepted):
    seconds=last['time']-first['time']
    cpu=last['engine']['process_cpu_seconds_total']-first['engine']['process_cpu_seconds_total']
    if seconds<900 or cpu<=0 or accepted<=0:
        raise ValueError('Short window, counter reset or missing samples')
    return dict(seconds=seconds,cpu_seconds=cpu,mean_cores=cpu/seconds,stored_samples=accepted,
                cpu_seconds_per_million=cpu*1e6/accepted)

def get(path,timeout=45):
    for attempt in range(3):
        try:
            return subprocess.check_output(['kubectl','get',f'--request-timeout={timeout}s','--raw',path])
        except subprocess.CalledProcessError:
            if attempt==2 or 'pprof' in path: raise
            time.sleep(0.4)

def query(q,end):
    answer=json.loads(get(base+'api/v1/query?time='+str(end)+'&query='+quote(q,safe=''),90))
    if answer.get('warnings') or answer.get('status')!='success':
        raise ValueError('Incomplete query')
    rows=answer['data']['result']
    if len(rows)!=1:
        raise ValueError('Expected one aggregate for '+q)
    return int(rows[0]['value'][1])

def container(role):
    try:
        text=get('/api/v1/nodes/'+os.environ[role]+'/proxy/metrics/cadvisor',4).decode()
    except subprocess.CalledProcessError:
        return {}
    return counters(text,db if role=='BENCH' else 'gen-'+db.split('-',1)[1])

def snapshot():
    before=time.time()
    data=metrics(get(base+'metrics',4).decode())
    return dict(time=round((before+time.time())/2,3),engine=data)

def wait_until(deadline):
    time.sleep(max(0,deadline-time.monotonic()))

def phase(mode,elapsed):
    if elapsed<600:
        return 'startup'
    if mode=='profile' and elapsed<1500:
        return 'preprofile'
    return mode

def record():
    with (folder/'metrics.jsonl').open('x') as f, ThreadPoolExecutor(3) as pool:
        start=last_ok=time.monotonic()
        steady=None
        i=0
        while True:
            wait_until(start+i*5+(0.5 if mode=='steady' and i==300 else 0))
            i+=1
            jobs={role:pool.submit(container,role) for role in ('BENCH','LOAD')}
            try:
                row=snapshot()
            except subprocess.CalledProcessError:
                if i>6 and time.monotonic()-last_ok>30: raise
                continue
            last_ok=time.monotonic()
            row['phase']=phase(mode,last_ok-start)
            if steady is None and row['phase']==mode:
                steady=row
                if mode=='profile':
                    profile=pool.submit(get,base+'debug/pprof/profile?seconds=60',105)
            row.update({role:job.result() for role,job in jobs.items()})
            print(json.dumps(row,allow_nan=False),file=f,flush=True)
            if steady and row['time']-steady['time']>=duration and (mode!='profile' or profile.done()):
                break
        if mode=='profile':
            path=folder/'cpu.pb.gz'
            path.write_bytes(profile.result())
            with (folder/'top.txt').open('x') as top:
                subprocess.run(['go','tool','pprof','-top','-nodecount=80',str(path)],stdout=top,check=True)
        return steady,row

def verify(first,last):
    # Queries run after collection. Count stored workload points in (start,end].
    time.sleep(40)
    end=last['time']
    span=round((end-first['time'])*1000)
    window=f'[{span}ms]'
    queries={}
    for name in ['sum(sum_over_time(scrape_samples_scraped{job="lab"}'+window+'))',
                 'sum(count_over_time(up{job="lab"}'+window+'))',
                 'sum(sum_over_time(up{job="lab"}'+window+'))']:
        queries[name]=query(name,end)
    scraped,attempts,success=queries.values()
    samples=0
    for digit in range(10):
        q='sum(count_over_time(lab_value{shard=~".*'+str(digit)+'"}'+window+'))'
        queries[q]=query(q,end)
        samples+=queries[q]
    active=query('count(up{job="lab"})',end)
    summary=dict(active_targets=active,first=first['time'],last=end,queries=queries,stored_samples=samples,
                 all_scrapes_ok=attempts==success,matching_counts=samples==scraped,
                 expected_scrapes=100*span/1000/interval)
    healthy=active==100 and attempts==success and samples==scraped and abs(attempts-summary['expected_scrapes'])<=2
    summary['verified']=healthy
    if mode=='steady' and healthy:
        summary.update(cost(first,last,samples))
    (folder/'validation.json').write_text(json.dumps(summary,indent=2)+'\n')
    print(json.dumps(summary),flush=True)

if __name__=='__main__':
    db,mode=sys.argv[1:]
    if mode not in ('steady','profile'): sys.exit('Unknown mode')
    folder=Path('results','cpu',db)
    folder.mkdir(parents=True,exist_ok=False)
    meta=json.loads(Path('results',db+'.meta.json').read_text())
    interval=timing(meta['series'])[0]
    duration=60 if mode=='profile' else 900
    port=9090 if db.startswith('prom-') else 8428
    base=f'/api/v1/namespaces/tsdb-lab/pods/{db}:{port}/proxy/'
    verify(*record())
