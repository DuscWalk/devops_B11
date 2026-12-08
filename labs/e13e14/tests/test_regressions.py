"""Acceptance boundaries: external bytes, role responses, incomplete scans."""
import contextlib
import hashlib
import io
import json
from pathlib import Path
import sys
import subprocess
import importlib.util
import threading
import urllib.request
import urllib.error
from http.server import HTTPServer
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

    def test_json_array_rejected_without_killing_http_service(self):
        from service import Handler
        server=HTTPServer(('127.0.0.1',0),Handler)
        thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
        try:
            url='http://127.0.0.1:'+str(server.server_port)
            opener=urllib.request.build_opener(urllib.request.ProxyHandler({}))
            request=urllib.request.Request(url+'/v1/run',data=b'[]',headers={'Content-Type':'application/json'})
            with self.assertRaises(urllib.error.HTTPError) as exc:
                opener.open(request,timeout=5)
            self.assertEqual(exc.exception.code,422)
            self.assertEqual(json.load(exc.exception)['error_code'],'INVALID_REQUEST')
            with opener.open(url+'/health',timeout=5) as response:
                self.assertEqual(response.status,200)
        finally:
            server.shutdown();server.server_close();thread.join()

    def test_reviewed_expression_does_not_exempt_new_keys(self):
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/'runtime.log'
            path.write_text('token = string.gsub(token, "a", "b")')
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(scan_runtime_logs.main([str(path)]),0)
            path.write_text('token = string.gsub(token, "a", "b")\n'+'sk-'+('C5'*16))
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(scan_runtime_logs.main([str(path)]),1)

    def test_jsmn_pointer_false_positive_keeps_new_secret_detection(self):
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/'jsmn.h'
            path.write_text('token = jsmn_alloc_token(parser, tokens, num_tokens);\n'
                            'token = &tokens[parser->toknext - 1];\n'
                            'token = &tokens[token->parent];\n')
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(scan_runtime_logs.main([str(path)]),0)
            with path.open('a') as stream:stream.write('\n'+'sk-'+('D6'*16))
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(scan_runtime_logs.main([str(path)]),1)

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
