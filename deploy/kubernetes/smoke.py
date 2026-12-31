"""Run from repository root after preflight. Use a unique run ID."""
import json, os, subprocess, sys, time
from pathlib import Path

run, engine = sys.argv[1:]
series=int(os.getenv('SERIES','100000'))
from scenario import timing, shards
if engine not in ('prom','vm'): sys.exit('Expected prom or vm')
interval,warm,window=timing(series)
count=shards(series)
trial=os.getenv('CPU_TRIAL')
deadline=420 if interval<=10 else warm+window+720
if trial:
    deadline={'profile':2400,'steady':2400}[trial]
def k(*args, data=None):
    return subprocess.check_output(['kubectl','-n','tsdb-lab',*args],input=data,text=True)
def create(kind,name,**fields):
    obj=dict(apiVersion='v1',kind=kind,metadata=dict(name=name),**fields)
    k('create','-f','-',data=json.dumps(obj))
def pod(name,role,image,cpu,ram,args,config,port):
    resources=dict(cpu=cpu,memory=ram)
    container=dict(name=name,image=image,args=args,ports=[dict(containerPort=port)],
        resources=dict(requests=resources,limits=resources),
        volumeMounts=[dict(name='config',mountPath='/config'),dict(name='data',mountPath='/data')])
    if role=='load':
        container.update(command=['sh','-ec'],env=[dict(name='GOCACHE',value='/data/cache')])
    create('Pod',name,spec=dict(restartPolicy='Never',activeDeadlineSeconds=deadline,
        automountServiceAccountToken=False,securityContext=dict(fsGroup=65534),
        nodeSelector={'kubernetes.io/hostname':os.environ[role.upper()]},
        tolerations=[dict(key='dedicated',value='tsdb-'+role,effect='NoSchedule')],
        containers=[container],volumes=[dict(name='config',configMap=dict(name=config)),
        dict(name='data',emptyDir=dict(sizeLimit='40Gi' if role=='bench' and (interval>10 or trial) else '10Gi'))]))
def image(name):
    return k('get','pod','check-'+name,'-o','jsonpath={.spec.containers[0].image}')
def fetch(name,port,path):
    return k('get','--raw',f'/api/v1/namespaces/tsdb-lab/pods/{name}:{port}/proxy/{path}')

gen='gen-'+run
db=engine+'-'+run
create('ConfigMap',gen,data={'main.go':Path('generator/main.go').read_text()})
pod(gen,'load',image('go'),'5','6Gi',[f'go build -o /data/gen /config/main.go && exec /data/gen -series {series} -shards {count}'],gen,8080)
for _ in range(45):
    try:
        if len(fetch(gen,8080,'metrics/0').splitlines())==series//count:
            break
    except subprocess.CalledProcessError:
        pass
    time.sleep(2)
else:
    sys.exit('Generator unavailable')
ip=k('get','pod',gen,'-o','jsonpath={.status.podIP}')
targets=[dict(targets=[ip+':8080'],labels={'__metrics_path__':f'/metrics/{n}','shard':str(n)}) for n in range(count)]
cfg=dict(scrape_configs=[dict(job_name='lab',scrape_interval=f'{interval}s',scrape_timeout='900ms' if interval<=10 else '5s',static_configs=targets)])
create('ConfigMap',db,data={'scrape.yml':json.dumps(cfg)})
if engine=='prom':
    port=9090
    args=['--config.file=/config/scrape.yml','--storage.tsdb.path=/data','--storage.tsdb.retention.time=7d']
else:
    port=8428
    args=['-promscrape.config=/config/scrape.yml','-storageDataPath=/data','-retentionPeriod=7d']
pod(db,'bench',image(engine),'12','48Gi',args,db,port)
print(db,flush=True)
