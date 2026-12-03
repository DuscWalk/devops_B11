"""Four local HTTP services with commit, task and byte-hash checks."""
import hashlib
import json
import os
import re
import subprocess
import time
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from profiles import ROOT, select, pipeline
from draft.autobuild import auto_build

ROLE = os.environ.get('E14_ROLE', '')
save = pipeline.save
sha = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()


def local(value, area='work'):
    path = Path(value).resolve()
    if not path.is_relative_to((ROOT/area).resolve()):
        raise pipeline.Failure('INVALID_PATH', 'Path outside permitted area')
    return path


def checked(data, key):
    path = local(data[key])
    return pipeline.load_artifact(path, data[key+'_sha256'])


def run(data):
    if not all(re.fullmatch(r'[A-Za-z0-9_-]{1,100}', data[k]) for k in ('job_id', 'trace_id')):
        raise pipeline.Failure('INVALID_REQUEST', 'Invalid task identity')
    project, out = local(data['project']), local(data['out'])
    if out.exists():
        raise pipeline.Failure('OUTPUT_EXISTS', 'Use a fresh output directory')
    expected = data['target_commit']
    actual = subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=project, text=True).strip()
    if not re.fullmatch(r'[0-9a-f]{40}', expected) or actual != expected:
        raise pipeline.Failure('STALE_REPORT', 'Project commit mismatch')
    profile = data.get('profile', 'teaching')
    impl, targets, makefile = select(profile, project)
    if ROLE == 'draft':
        candidate = local(data['candidate'], 'data')
        # Overlay only the Docker build context; original project remains untouched.
        if profile != 'teaching':
            overlay = out.parent/(out.name+'-overlay')
            overlay.mkdir(exist_ok=False)
            project = impl.prepare_draft(project, overlay)
        result = auto_build(project, candidate, out, data.get('expected_output', '1'),
                            timeout=float(data.get('build_timeout', 600)),
                            verify_timeout=float(data.get('verify_timeout', 30)))
        if result['status'] != 'SUCCEEDED':
            raise pipeline.Failure('TIMEOUT' if result['status']=='TIMED_OUT' else 'DRAFT_FAILED', 'Inspect DRAFT evidence')
        response = {'result': result, 'artifact': str(out/'result.json')}
    elif ROLE == 'buildchecker':
        result = pipeline.full(project, out, profile)
        response = {'result': result, 'artifact': str(out/'findings.json'),
                    'graph_sha256': sha(out/'actual-graph.json')}
    elif ROLE == 'echecker':
        base = local(data['base'])
        actual_base = subprocess.check_output(['git','rev-parse','HEAD'],cwd=base,text=True).strip()
        if actual_base != data['base_commit']:
            raise pipeline.Failure('STALE_REPORT', 'Baseline commit mismatch')
        graph, reference = checked(data, 'baseline_graph'), checked(data, 'target_findings')
        old = impl.scan(base)
        projected = {t: sorted({e['dependency'] for e in graph if e['target']==t}) for t in targets}
        if old['actual'] != projected:
            raise pipeline.Failure('GRAPH_MISMATCH', 'Baseline graph mismatch')
        old['actual'] = projected
        current = impl.scan(project, old)
        if current['commit'] != expected:
            raise pipeline.Failure('STALE_REPORT', 'Report commit mismatch')
        if reference['status'] != 'SUCCEEDED' or pipeline.normalized(current['findings'],targets) != pipeline.normalized(reference['findings'],targets):
            raise pipeline.Failure('FINDINGS_MISMATCH', 'Incremental/full findings differ')
        out.mkdir(parents=True)
        save(out/'baseline-cache.json',old)
        envelope = {'schema_version':'e11e12-1','kind':'incremental-check','status':'SUCCEEDED',
                    'commit':expected,'job_id':data['job_id'],'trace_id':data['trace_id'],'data':current}
        save(out/'incremental-check.json',envelope)
        response = {'report':str(out/'incremental-check.json'),'sha256':sha(out/'incremental-check.json'), 'findings':current['findings']}
    elif ROLE == 'mdfixer':
        report = local(data['report'])
        current = pipeline.repair_input(report,data['report_sha256'],'e12',expected,data['job_id'],data['trace_id'])
        out.mkdir(parents=True)
        before = (project/makefile).read_bytes()
        try:
            diff, edits = impl.patch(project,current)
            if not diff:
                raise pipeline.Failure('NO_MISSING_DEPENDENCY','No MD to repair')
            candidate = out/'candidate.patch'
            candidate.write_text(diff,encoding='utf-8')
            save(out/'repair-plan.json',edits)
            verdict = impl.validate(project,candidate,out/'validation')
            if not verdict['accepted']:
                raise pipeline.Failure('REPAIR_REJECTED','Sandbox validation rejected patch')
        except Exception:
            (project/makefile).write_bytes(before)
            save(out/'rollback.json',{'restored':True,'sha256':sha(project/makefile)})
            raise
        response = {'patch':str(candidate),'sha256':sha(candidate),'validation':verdict,
                    'input_report':str(report),'input_report_sha256':data['report_sha256']}
    else:
        raise pipeline.Failure('INVALID_ROLE','Unknown role')
    if 'artifact' in response:
        response['sha256'] = sha(Path(response['artifact']))
    return {'status':'SUCCEEDED','role':ROLE,'job_id':data['job_id'],'trace_id':data['trace_id'],
            'commit':expected, **response}


class Handler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        pass

    def reply(self, code, data):
        body=(json.dumps(data,ensure_ascii=False)+'\n').encode()
        self.send_response(code)
        self.send_header('Content-Type','application/json')
        self.send_header('Content-Length',str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        self.reply(200,{'status':'ok','role':ROLE}) if self.path=='/health' else self.reply(404,{'error':'NOT_FOUND'})

    def do_POST(self):
        if self.path!='/v1/run':
            self.reply(404,{'error':'NOT_FOUND'}); return
        start=time.monotonic(); data={}; cached=None; request_hash=None
        try:
            length=int(self.headers.get('Content-Length','0'))
            if not 1 <= length <= 100000:
                raise pipeline.Failure('INVALID_REQUEST','Invalid request size')
            loaded=json.loads(self.rfile.read(length))
            if not isinstance(loaded,dict):
                raise pipeline.Failure('INVALID_REQUEST','Expected JSON object')
            data=loaded
            key=self.headers.get('Idempotency-Key')
            if key:
                request_hash=hashlib.sha256(json.dumps(data,sort_keys=True,separators=(',',':')).encode()).hexdigest()
                cached=ROOT/'work/e14-idempotency'/ROLE/(hashlib.sha256(key.encode()).hexdigest()+'.json')
                if cached.exists():
                    previous=json.loads(cached.read_text())
                    if previous['request_sha256']!=request_hash:
                        self.reply(409,{'error_code':'IDEMPOTENCY_CONFLICT'}); return
                    self.reply(previous['http'],previous['response']); return
            result=run(data); code=200
        except Exception as exc:
            error=getattr(exc,'code', 'TIMEOUT' if isinstance(exc,(TimeoutError,subprocess.TimeoutExpired)) else 'EXECUTION_FAILED')
            result={'status':'FAILED','role':ROLE,'job_id':data.get('job_id'),'trace_id':data.get('trace_id'),
                    'error_code':error}
            code=422
        # No raw exception/request text in logs: build logs remain separate scan inputs.
        print(json.dumps({'role':ROLE,'job_id':data.get('job_id'),'trace_id':data.get('trace_id'),
                          'status':result['status'],'error_code':result.get('error_code'),
                          'elapsed_ms':round((time.monotonic()-start)*1000)}),flush=True)
        if cached is not None:
            save(cached,{'request_sha256':request_hash,'http':code,'response':result})
        self.reply(code,result)


if __name__=='__main__':
    if ROLE not in {'draft','buildchecker','echecker','mdfixer'}:
        raise SystemExit('Invalid E14_ROLE')
    HTTPServer(('0.0.0.0',8080),Handler).serve_forever()
