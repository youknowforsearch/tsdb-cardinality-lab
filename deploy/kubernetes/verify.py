import json, subprocess, sys, time
from urllib.parse import quote

db=sys.argv[1]
prom=db.startswith('prom-')
port=9090 if prom else 8428
url=f'/api/v1/namespaces/tsdb-lab/pods/{db}:{port}/proxy/'
def get(path):
    return subprocess.check_output(['kubectl','get','--raw',url+path],text=True)
counter='prometheus_tsdb_head_samples_appended_total' if prom else 'vm_rows_inserted_total'
def sample():
    metrics=get('metrics')
    rows=[x for x in metrics.splitlines() if x.startswith(counter)]
    return time.time(),rows
time.sleep(40)  # Allow for query visibility lag on both engines.
start=sample()
time.sleep(15)
end=sample()
queries=['count(up{job="lab"})','sum(up{job="lab"})','sum(scrape_samples_scraped{job="lab"})','count(lab_value)','sum(count_over_time(lab_value[10s]))','sum(min_over_time(up{job="lab"}[15s]))']
results={}
for q in queries:
    result=json.loads(get('api/v1/query?query='+quote(q,safe='')))['data']['result']
    results[q]=result[0]['value'] if result else None
print(json.dumps(dict(start=start,end=end,queries=results),indent=2))
