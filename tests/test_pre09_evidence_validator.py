import unittest
from research.pre09_evidence_validator import validate

def sample():
    return dict(schema_version=1,run_id="r1",arm="ospf-bgp-fixed",scenario="withdrawal",seed=1,status="completed",git_sha="abc",topology_sha256="top",config_sha256="cfg",environment=dict(kernel="Linux",routing_software="FRR",routing_version="test",clock_source="monotonic"),events=dict(injection_ns=100,detection_ns=110,selection_ns=120,fib_installed_ns=130),observations=dict(usable_exit_ns=140,probes_sent=100,probes_received=99,loop_samples=0,blackhole_samples=1,cpu_peak_percent=3,rss_peak_bytes=1024,control_bytes=100,clock_uncertainty_ns=1),forbidden_exports=0)

class EvidenceTests(unittest.TestCase):
    def test_valid(self): self.assertEqual(validate(sample()), [])
    def test_missing(self):
        r=sample(); del r["events"]; self.assertTrue(validate(r))
    def test_probe_count(self):
        r=sample(); r["observations"]["probes_received"]=101; self.assertTrue(validate(r))
    def test_order(self):
        r=sample(); r["events"]["detection_ns"]=90; self.assertTrue(validate(r))
    def test_censored(self):
        r=sample(); r["status"]="censored"; r["observations"]["usable_exit_ns"]=None; self.assertEqual(validate(r), [])
    def test_not_run(self):
        r=sample(); r["status"]="not-run"; r["events"]={}; r["observations"]={}; self.assertEqual(validate(r), [])
    def test_not_run_fake_data(self):
        r=sample(); r["status"]="not-run"; self.assertTrue(validate(r))
    def test_policy(self):
        r=sample(); r["forbidden_exports"]=-1; self.assertTrue(validate(r))
