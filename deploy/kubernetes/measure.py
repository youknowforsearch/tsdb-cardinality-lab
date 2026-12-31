from cadvisor import counters
"""Independent five-second pilot sampler using the existing kubectl context."""
import json, os, subprocess, sys, time
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import quote
from pathlib import Path
from scenario import timing, checks

db=sys.argv[1]
series=json.loads(Path("results",db+".meta.json").read_text())["series"]
interval,warm,window=timing(series)
gen='gen-'+db.split('-',1)[1]
prom=db.startswith('prom-')
port=9090 if prom else 8428
base=f'/api/v1/namespaces/tsdb-lab/pods/{db}:{port}/proxy/'
def get(path):
    for attempt in range(3):
        try:
            timeout='90s' if 'api/v1/query?' in path else '4s'
            return subprocess.check_output(['kubectl','get','--request-timeout='+timeout,'--raw',path],text=True)
        except subprocess.CalledProcessError:
            if attempt==2: raise
            time.sleep(0.25)
def read(role):
    out={}
    if role=='engine':
        for line in get(base+'metrics').splitlines():
            if line.startswith(('go_memstats_','go_gomaxprocs','go_sched_gomaxprocs','go_gc_duration_seconds_','process_resident_memory_bytes','prometheus_tsdb_head_samples_appended_total','prometheus_tsdb_head_series ','vm_rows_added_to_storage_total','vm_slow_row_inserts_total')):
                key,val=line.rsplit(' ',1)
                out[key]=float(val)
    else:
        name=db if role=='BENCH' else gen
        return counters(get('/api/v1/nodes/'+os.environ[role]+'/proxy/metrics/cadvisor'),name)
    return out

roles=['BENCH','LOAD','engine']
with ThreadPoolExecutor(3) as pool, open('results/'+db+'-warm.jsonl','x') as f:
    start=time.monotonic()
    for i in range(window//5+1):
        time.sleep(max(0,start+i*5-time.monotonic()))
        row=dict(zip(roles,pool.map(read,roles)))
        row['time']=time.time()
        print(json.dumps(row),file=f,flush=True)
        if i==0: print(list(row['BENCH']),list(row['engine'])[:5],flush=True)
    end=int(row['time'])-40
    results={}
    for q in checks(series):
        results[q]=json.loads(get(base+'api/v1/query?time='+str(end)+'&query='+quote(q,safe='')))['data']['result']
    print(json.dumps(results),file=f)
    print(results)
