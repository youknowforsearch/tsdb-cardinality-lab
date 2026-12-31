"""Supplement the already running collector with pod I/O counters."""
from cadvisor import counters
import json,os,subprocess,sys,time
from pathlib import Path
name=sys.argv[1]
url='/api/v1/nodes/'+os.environ['BENCH']+'/proxy/metrics/cadvisor'
with Path('results/cpu',name,'io.jsonl').open('x') as f:
    for _ in range(260):
        try:
            raw=subprocess.check_output(['kubectl','get','--request-timeout=4s','--raw',url],text=True)
            row=counters(raw,name)
            if 'io_timestamp' in row:
                print(json.dumps({k:v for k,v in row.items() if k.startswith(('container_fs_','io_timestamp'))}),file=f,flush=True)
        except subprocess.CalledProcessError:
            pass
        time.sleep(5)
