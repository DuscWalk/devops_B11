"""Verify a live E12 job from the host or the other end of an SSH tunnel."""
import argparse
import hashlib
import json
import time
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import urlsplit
from urllib.request import ProxyHandler, Request, build_opener, urlopen


def exchange(url, body=None):
    req = Request(url, data=None if body is None else json.dumps(body).encode(),
                  headers={'Content-Type': 'application/json'})
    # An SSH loopback endpoint must not be sent to the user's internet proxy.
    open_url = build_opener(ProxyHandler({})).open if urlsplit(url).hostname in (
        '127.0.0.1', 'localhost', '::1') else urlopen
    try:
        response = open_url(req, timeout=20)
    except HTTPError as e:
        response = e
    with response:
        return response.status, response.headers, response.read()


def verify(base, request, key, out, producer_report=None):
    out.mkdir(parents=True, exist_ok=False)
    def call(path, status, body=None):
        code, _, raw = exchange(base + path, body)
        if code != status:
            raise ValueError((code, raw[:400]))
        return json.loads(raw)
    if producer_report is not None:
        raw=producer_report.read_bytes()
        uploaded=call('/v1/reports',201,{'report_json':raw.decode('utf-8'),'sha256':hashlib.sha256(raw).hexdigest()})
        assert uploaded['sha256']==hashlib.sha256(raw).hexdigest()
        request={**request,'external_report':{'path':uploaded['path'],'sha256':uploaded['sha256']}}
        (out/'producer-report.json').write_bytes(raw)
        (out/'upload-receipt.json').write_text(json.dumps(uploaded,indent=2)+'\n')
    body = {'idempotency_key':key, 'input':request}
    (out / 'request.json').write_text(json.dumps(body, indent=2)+'\n')
    first = call('/v1/jobs', 202, body)
    jid = first['job_id']
    assert call('/v1/jobs', 202, body)['job_id'] == jid
    conflict = call('/v1/jobs', 409, {**body, 'input':{**request, 'target':request['base']}})
    assert conflict['error'] == 'IDEMPOTENCY_CONFLICT'
    route = '/v1/jobs/' + jid
    last = None
    with (out / 'poll.jsonl').open('w') as stream:
        while True:
            state = call(route, 200)
            if state['status'] != last:
                print(json.dumps(state), file=stream, flush=True)
                last = state['status']
            if last not in ('QUEUED', 'RUNNING'):
                break
            time.sleep(2)
    if last != 'SUCCEEDED':
        raise ValueError(state)
    result = call(route + '/artifacts', 200)
    assert result['schema_version'] == 'e11e12-1'
    assert [r['name'] for r in result['stages']] == ['draft','full-check','incremental-check','repair','recheck']
    assert (jid, state['trace_id'], request['target']) == (result['job_id'], result['trace_id'], result['target_commit'])
    stages = {}
    for entry in result['stages']:
        name, reference = entry['name'], entry['artifact']
        assert reference['uri'] == f'artifact://{jid}/{name}.json'
        code, headers, raw = exchange(base + route + '/files/' + name + '.json')
        assert code == 200 and hashlib.sha256(raw).hexdigest() == reference['sha256'] == headers['X-Content-SHA256']
        assert len(raw) == reference['bytes']
        envelope = json.loads(raw)
        assert envelope['schema_version'] == 'e11e12-1'
        commit = request['base'] if name == 'full-check' else request['target']
        assert (envelope['job_id'], envelope['trace_id'], envelope['kind'], envelope['commit'], envelope['status']) == (
            jid, state['trace_id'], name, commit, 'SUCCEEDED')
        (out / (name + '.json')).write_bytes(raw)
        stages[name] = envelope
    image_id=stages['draft']['data']['attempts'][-1]['image_id']
    assert result['execution_image_id']==image_id
    for name in ('full-check','incremental-check','repair','recheck'):
        assert stages[name]['execution_image_id']==image_id
    for filename in ('image-runtime.json','runtime-tools.json'):
        ref, = (r for r in result['artifacts'] if r['uri']==f'artifact://{jid}/{filename}')
        code, headers, raw = exchange(base + route + '/files/' + filename)
        assert code==200 and hashlib.sha256(raw).hexdigest()==ref['sha256']==headers['X-Content-SHA256']
        runtime=json.loads(raw)
        assert runtime['image_id']==image_id
        if filename=='image-runtime.json':
            assert runtime['actual_image_id']==image_id and runtime['exit_code']==0
        (out/filename).write_bytes(raw)
    if producer_report is not None:
        origin=stages['incremental-check']['data']['external_origin']
        assert origin['sha256']==uploaded['sha256']
        assert origin['producer_job_id']==uploaded['producer_job_id']
        assert origin['producer_trace_id']==uploaded['producer_trace_id']
        code, _, raw=exchange(base+route+'/files/external-report.json')
        assert code==200 and hashlib.sha256(raw).hexdigest()==uploaded['sha256']
        (out/'consumed-producer-report.json').write_bytes(raw)
    incremental = next(entry['artifact'] for entry in result['stages'] if entry['name'] == 'incremental-check')
    assert stages['repair']['data']['input_report'] == incremental
    assert stages['recheck']['data']['validation']['accepted']
    assert not any(f['type'] == 'MISSING' for f in stages['recheck']['data']['findings'])
    ref, = (r for r in result['artifacts'] if r['uri'] == f'artifact://{jid}/candidate.patch')
    code, headers, patch = exchange(base + route + '/files/candidate.patch')
    digest = hashlib.sha256(patch).hexdigest()
    assert code == 200 and digest == ref['sha256'] == headers['X-Content-SHA256'] and len(patch) == ref['bytes']
    (out / 'candidate.patch').write_bytes(patch)
    for name, data in [('request',body),('result',result),('receipt',{'job_id':jid,'trace_id':state['trace_id'],
                          'target':request['target'],'duplicate_job':jid,'conflict':conflict,'download':ref,
                          'stage_hashes_verified': True, 'same_round_repair_input': incremental,
                          'final_missing_count': 0, 'execution_image_id':image_id})]:
        (out / (name+'.json')).write_text(json.dumps(data, indent=2)+'\n')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--base', required=True)
    parser.add_argument('--request', type=Path, required=True)
    parser.add_argument('--key', required=True)
    parser.add_argument('--producer-report',type=Path,help='Original incremental-check JSON from the other producer')
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    verify(args.base.rstrip('/'), json.loads(args.request.read_text()), args.key, args.out,args.producer_report)
