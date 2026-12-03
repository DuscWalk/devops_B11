"""Acceptance boundaries: external bytes, role responses, incomplete scans."""
import contextlib
import hashlib
import io
import json
from pathlib import Path
import sys
import subprocess
import importlib.util
import tempfile
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from profiles import pipeline
import scan_runtime_logs

class RegressionTests(unittest.TestCase):
    def test_fixed_report_changed_bytes_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/'fixed.json'
            item={'schema_version':'e11e12-1','kind':'fixed-md','status':'SUCCEEDED','commit':'a'*40,'data':{'commit':'a'*40}}
            path.write_text(json.dumps(item))
            digest=hashlib.sha256(path.read_bytes()).hexdigest()
            request={'fixed_report':str(path),'fixed_report_sha256':digest}
            self.assertEqual(pipeline.fixed_input(request,'a'*40),item)
            path.write_text(json.dumps(item)+'\n')
            with self.assertRaises(pipeline.Failure) as exc:
                pipeline.fixed_input(request,'a'*40)
            self.assertEqual(exc.exception.code,'ARTIFACT_HASH_MISMATCH')

    def test_empty_second_scan_root_is_incomplete(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);(root/'a.log').write_text('clean\n');(root/'empty').mkdir()
            with contextlib.redirect_stdout(io.StringIO()),contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(scan_runtime_logs.main([str(root/'a.log'),str(root/'empty')]),2)

    def test_tracked_unicode_filename_is_scanned(self):
        root=Path(__file__).resolve().parents[3]
        spec=importlib.util.spec_from_file_location('source_scanner',root/'scripts/secret_scan.py')
        scanner=importlib.util.module_from_spec(spec);spec.loader.exec_module(scanner)
        with tempfile.TemporaryDirectory() as d:
            folder=Path(d);subprocess.run(['git','init','-q',str(folder)],check=True)
            path=folder/'扫描探针.txt';path.write_text('sk-'+('B7'*16))
            subprocess.run(['git','add',path.name],cwd=folder,check=True)
            paths,is_git=scanner.files(folder)
            self.assertTrue(is_git);self.assertIn(path,paths)
            self.assertTrue(scanner.scan_text(path.read_text(),path.name))

    def test_fake_key_redacted(self):
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/'runtime.log';value='sk-'+('A9'*16);path.write_text(value)
            output=io.StringIO()
            with contextlib.redirect_stdout(output):
                self.assertEqual(scan_runtime_logs.main([str(path)]),1)
            self.assertNotIn(value,output.getvalue())
            path.write_text('clean')
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(scan_runtime_logs.main([str(path)]),0)

if __name__=='__main__':unittest.main()
