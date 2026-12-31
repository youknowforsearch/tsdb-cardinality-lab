import unittest
from cpu import metrics, cost, phase

class CostTest(unittest.TestCase):
    def test_cost(self):
        first=dict(time=10,engine=metrics('process_cpu_seconds_total 100'))
        last=dict(time=910,engine=metrics('process_cpu_seconds_total 550'))
        result=cost(first,last,90000000)
        self.assertEqual(result['cpu_seconds_per_million'],5)
        self.assertEqual(result['mean_cores'],0.5)
        for end,count in ((last,0),(dict(last,time=909),90000000),(dict(last,engine=first['engine']),90000000)):
            with self.assertRaises(ValueError):
                cost(first,end,count)

    def test_filter(self):
        sample=metrics('process_cpu_seconds_total 1\nvm_cache_misses_total{type="storage/tsid"} 20\nflag{name="private"} 1\nprometheus_tsdb_wal_fsync_duration_seconds_count 2')
        self.assertEqual(len(sample),3)
        self.assertEqual(sample['vm_cache_misses_total{type="storage/tsid"}'],20)

    def test_phase_boundaries(self):
        self.assertEqual([phase('profile',t) for t in (599,600,1499,1500)],
                         ['startup','preprofile','preprofile','profile'])
        self.assertEqual([phase('steady',t) for t in (599,600,1500)],
                         ['startup','steady','steady'])
