"""Receive a separately produced A report without changing its task identity."""
import hashlib
import json
import re
from pathlib import Path

from pipeline import Failure, check_envelope, load_artifact, normalized


def check_report(report):
    target=report.get('commit','')
    if not re.fullmatch('[0-9a-f]{40}',target):
        raise Failure('INVALID_COMMIT','Full target SHA required')
    check_envelope(report,target,'incremental-check')
    if not report.get('job_id') or not report.get('trace_id'):
        raise Failure('TASK_MISSING','Producer job_id and trace_id required')
    data=report.get('data',{})
    if data.get('commit')!=target:
        raise Failure('STALE_REPORT','Payload commit differs from producer envelope')
    if not isinstance(data.get('findings'),list):
        raise Failure('INVALID_REPORT','findings must be a list')
    for item in data['findings']:
        if not isinstance(item,dict) or item.get('type') not in ('MISSING','REDUNDANT') or not all(
                isinstance(item.get(k),str) and item[k] for k in ('target','dependency')):
            raise Failure('INVALID_REPORT','Invalid dependency edge')
    return report


def consume(reference, target, current, targets):
    report=check_report(load_artifact(Path(reference['path']),reference['sha256']))
    if report['commit']!=target:
        raise Failure('STALE_REPORT','External report targets a different commit')
    if normalized(report['data']['findings'],targets)!=normalized(current['findings'],targets):
        raise Failure('EXTERNAL_FINDINGS_MISMATCH','Producer findings differ from current observation')
    # Never relabel the producer task as this consumer's task.
    return report['data'], {'path':reference['path'],'sha256':reference['sha256'],
        'producer_job_id':report['job_id'],'producer_trace_id':report['trace_id'],
        'producer_commit':report['commit']}


def receive(body, dest):
    raw=body['report_json'].encode('utf-8')
    digest=hashlib.sha256(raw).hexdigest()
    if digest!=body['sha256']:
        raise Failure('ARTIFACT_HASH_MISMATCH','Uploaded bytes do not match claimed hash')
    report=check_report(json.loads(raw))
    dest.mkdir(parents=True,exist_ok=True)
    path=dest/(digest+'.json')
    path.write_bytes(raw)
    return {'path':str(path),'sha256':digest,'commit':report['commit'],
            'producer_job_id':report['job_id'],'producer_trace_id':report['trace_id']}
