"""Extract one lab container and its pod disk counters without storing host labels."""
def counters(text,name):
    out={}
    for line in text.splitlines():
        if line.startswith("container_fs_"):
            if f'pod="{name}"' not in line or 'container=""' not in line: continue
        elif f'container="{name}"' not in line: continue
        key,_,tail=line.partition('{')
        if key.startswith(('container_cpu_cfs','container_cpu_usage','container_memory_rss','container_memory_cache','container_memory_working_set','container_fs_reads_','container_fs_writes_')):
            values=tail.split('}')[1].split()
            out[key]=out.get(key,0)+float(values[0])
            if len(values)>1 and key=='container_fs_writes_total':
                out['io_timestamp']=int(values[1])/1000
            if len(values)>1 and key=='container_cpu_usage_seconds_total':
                out['timestamp']=int(values[1])/1000
    return out
