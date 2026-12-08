import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from handoff_a_to_b import make_handoff

class ComposeHandoffTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name);self.target='a'*40
        self.inner={'schema_version':'e11e12-1','kind':'incremental-check','status':'SUCCEEDED',
                    'job_id':'job-a','trace_id':'trace-a','commit':self.target,'data':{'commit':self.target,'findings':[]}}
        self.write_fixture()

    def write_fixture(self):
        p=self.root/'incremental/incremental-check.json';p.parent.mkdir(exist_ok=True);p.write_text(json.dumps(self.inner))
        self.wrapper={'name':'incremental-check','commit':self.target,'job_id':'job-a','trace_id':'trace-a','status':'SUCCEEDED',
                      'data':{'status':'SUCCEEDED','report':'/course/work/a/incremental/incremental-check.json','sha256':self.sha(p)}}
        (self.root/'incremental-check.json').write_text(json.dumps(self.wrapper));self.seal()

    def sha(self,p):return hashlib.sha256(p.read_bytes()).hexdigest()

    def seal(self):
        files=[self.root/'incremental-check.json',self.root/'incremental/incremental-check.json']
        self.result={'schema_version':'e14-compose-1','status':'SUCCEEDED','target_commit':self.target,'job_id':'job-a','trace_id':'trace-a',
            'stages':[{'name':'incremental-check','artifact':{'uri':'incremental-check.json','sha256':self.sha(files[0])}}],
            'artifacts':[{'uri':p.relative_to(self.root).as_posix(),'sha256':self.sha(p),'bytes':p.stat().st_size} for p in files]}
        self.save_result()

    def save_result(self):
        (self.root/'result.json').write_text(json.dumps(self.result))

    def run_handoff(self):return make_handoff(self.root/'result.json',self.target)

    def test_real_compose_shape_retains_a_identity_and_original_hash(self):
        r=self.run_handoff();self.assertEqual(r['source_report']['job_id'],'job-a')
        self.assertEqual(r['source_report']['sha256'],self.sha(self.root/'incremental/incremental-check.json'))
        self.assertEqual(r['data'],self.inner['data'])

    def test_tampered_transferred_report_rejected(self):
        p=self.root/'incremental/incremental-check.json';p.write_bytes(p.read_bytes()+b'\n')
        with self.assertRaisesRegex(ValueError,'hash or size'):self.run_handoff()

    def test_rehashed_report_from_another_job_rejected(self):
        self.inner['job_id']='job-other';self.write_fixture()
        with self.assertRaisesRegex(ValueError,'identity'):self.run_handoff()

    def test_stale_target_rejected_even_with_new_hashes(self):
        self.inner['data']['commit']='b'*40;self.write_fixture()
        with self.assertRaisesRegex(ValueError,'target'):self.run_handoff()

    def test_manifest_path_escape_rejected(self):
        self.result['artifacts'][0]['uri']='../outside.json';self.save_result()
        with self.assertRaisesRegex(ValueError,'outside'):self.run_handoff()

    def test_missing_report_manifest_entry_rejected(self):
        self.result['artifacts'].pop();self.save_result()
        with self.assertRaisesRegex(ValueError,'absent'):self.run_handoff()

    def test_wrapper_hash_must_match_actual_incremental_report(self):
        self.wrapper['data']['sha256']='0'*64
        (self.root/'incremental-check.json').write_text(json.dumps(self.wrapper));self.seal()
        with self.assertRaisesRegex(ValueError,'response/report hash'):self.run_handoff()

if __name__=='__main__':unittest.main()
