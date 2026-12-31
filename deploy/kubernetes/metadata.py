"""Keep only reproducibility fields from live lab resources."""
import hashlib, json, subprocess, sys
from pathlib import Path
from scenario import shards

db=sys.argv[1]
gen='gen-'+db.split('-',1)[1]
def get(kind,name):
    return json.loads(subprocess.check_output(['kubectl','-n','tsdb-lab','get',kind,name,'-o','json']))
job=json.loads(get('cm',db)['data']['scrape.yml'])['scrape_configs'][0]
source=get('cm',gen)['data']['main.go'].encode()
slots=len(job['static_configs'])
meta=dict(shards=slots,interval=job['scrape_interval'],timeout=job['scrape_timeout'],
          generator_sha256=hashlib.sha256(source).hexdigest())
for role,name in [('database',db),('generator',gen)]:
    pod=get('pod',name)
    container=pod['spec']['containers'][0]
    status=pod['status']['containerStatuses'][0]
    meta[role]=dict(image=container['image'],imageID=status['imageID'],args=container['args'],
                    resources=container['resources'],started=status['state']['running']['startedAt'],
                    restarts=status['restartCount'])
meta['series']=int(meta['generator']['args'][0].split('-series ')[1].split()[0])
if meta['series']!=100000*int(meta['interval'][:-1]) or slots!=shards(meta["series"]):
    sys.exit('Unexpected scrape configuration')
with Path('results',db+'.meta.json').open('x') as f:
    print(json.dumps(meta,indent=2),file=f)
