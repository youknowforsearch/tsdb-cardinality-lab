"""Experiment A. Durations in seconds."""
def shards(series):
    return 200 if series==20000000 else 100

def timing(series):
    if series not in (100000,500000,1000000,3000000,5000000,10000000,20000000):
        raise ValueError('Unknown Experiment A cardinality')
    interval=series//100000
    # Fill all targets before measuring and allow a complete revisit in the window.
    return interval,420 if interval==200 else max(80,interval+40),max(60,interval)

def checks(series):
    interval,_,_=timing(series)
    if interval<=10:
        return {'count(lab_value)':series,'sum(count_over_time(lab_value[10s]))':1000000,
                'sum(min_over_time(up{job="lab"}[15s]))':shards(series)}
    # Disjoint suffixes limit each query to at most two million series.
    expected={f'sum(min_over_time(up{{job="lab"}}[{interval}s]))':shards(series),
              f'sum(count_over_time(up{{job="lab"}}[{interval}s]))':shards(series)}
    for digit in range(10):
        selector=f'lab_value{{shard=~".*{digit}"}}'
        expected[f'count({selector})']=series//10
        expected[f'sum(count_over_time({selector}[{interval}s]))']=series//10
    return expected

if __name__=='__main__':
    for n in (100000,500000,1000000,3000000,5000000,10000000,20000000):
        interval,warm,window=timing(n)
        assert warm+window-40>=2*interval and window%5==0
        if interval>10:
            assert sum(v for q,v in checks(n).items() if q.startswith('sum(count_over_time(lab_value'))==100000*interval
