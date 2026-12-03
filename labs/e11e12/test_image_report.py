import hashlib
import json
from pathlib import Path
import tempfile
import unittest

from external_report import consume, receive
from image_runtime import source_mount
from pipeline import Failure


class ReportTransferTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name)
        self.report={'schema_version':'e11e12-1','kind':'incremental-check','status':'SUCCEEDED',
                     'commit':'a'*40,'job_id':'job-producer','trace_id':'trace-producer',
                     'data':{'commit':'a'*40,'findings':[{'type':'MISSING','target':'x.o','dependency':'x.h'}]}}

    def upload(self, report=None):
        text=json.dumps(report or self.report,indent=2)+'\n'
        return receive({'report_json':text,'sha256':hashlib.sha256(text.encode()).hexdigest()},self.root)

    def test_transfer_preserves_exact_bytes_and_producer_task(self):
        ref=self.upload()
        data,origin=consume(ref,'a'*40,self.report['data'],['x.o'])
        self.assertEqual(data,self.report['data'])
        self.assertEqual(origin['producer_job_id'],'job-producer')
        self.assertEqual(origin['producer_trace_id'],'trace-producer')
        self.assertEqual(Path(ref['path']).read_text(),json.dumps(self.report,indent=2)+'\n')

    def test_rejects_corruption_stale_target_and_disagreeing_findings(self):
        ref=self.upload()
        for changed,target,current,code in [
            ({**ref,'sha256':'0'*64},'a'*40,self.report['data'],'ARTIFACT_HASH_MISMATCH'),
            (ref,'b'*40,self.report['data'],'STALE_REPORT'),
            (ref,'a'*40,{'findings':[]},'EXTERNAL_FINDINGS_MISMATCH')]:
            with self.assertRaises(Failure) as ctx:consume(changed,target,current,['x.o'])
            self.assertEqual(ctx.exception.code,code)
        with self.assertRaises(Failure):
            receive({'report_json':'{}','sha256':'0'*64},self.root)

    def test_rejects_fixed_reports_and_failed_producer(self):
        for changes in ({'kind':'fixed-md'},{'status':'FAILED'},{'data':{'commit':'b'*40,'findings':[]}}):
            with self.assertRaises(Failure):self.upload({**self.report,**changes})

    def test_resolves_daemon_host_mount_not_container_path(self):
        mounts=[{'Type':'bind','Source':'/host/repo','Destination':'/course'},
                {'Type':'bind','Source':'/host/child','Destination':'/course/child'}]
        self.assertEqual(source_mount(Path('/course'),mounts),'/host/repo')
        self.assertEqual(source_mount(Path('/course/child/subdir'),mounts),'/host/child/subdir')
        with self.assertRaises(Failure):source_mount(Path('/outside'),mounts)
