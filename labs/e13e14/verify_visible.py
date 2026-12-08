"""B11-owned E13 C1/C2/C3/C5/C7 on original fzy/Lua commits.

The A-role execution here is by B11; independent A11 evidence is separate.
Run on the Linux Docker host from the repository root, using a new --out.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
from handoff_a_to_b import make_handoff
from orchestrate import ROOT, host_path, container_path, save


def run(request,out):
    log=out.parent/(out.name+'-console.txt')
    with log.open('w') as stream:
        rc=subprocess.call([sys.executable,'run_e11e12.py','run','--request',str(request.relative_to(ROOT)),
                            '--out',str(out.relative_to(ROOT))],cwd=ROOT,stdout=stream,stderr=subprocess.STDOUT)
    result=json.loads((out/'result.json').read_text())
    assert (rc==0)==(result['status']=='SUCCEEDED')
    return result


def verify_artifacts(result,out):
    prefix='artifact://'+result['job_id']+'/'
    for item in result['artifacts']:
        assert item['uri'].startswith(prefix)
        path=out/item['uri'][len(prefix):]
        assert hashlib.sha256(path.read_bytes()).hexdigest()==item['sha256']
        assert path.stat().st_size==item['bytes']


def execute(request_path,out):
    out.mkdir(parents=True,exist_ok=False)
    r=json.loads(request_path.read_text())
    data=ROOT/'data'/out.name
    data.mkdir(exist_ok=False)
    a_req={**r,'mode':'e11-a'};save(data/'a.json',a_req)
    a=run(data/'a.json',out/'a-role-by-b11')
    assert a['status']=='SUCCEEDED'
    verify_artifacts(a,out/'a-role-by-b11')
    handoff=make_handoff(out/'a-role-by-b11/result.json',r['target'])
    fixed=data/'fixed-md.json';save(fixed,handoff)
    digest=hashlib.sha256(fixed.read_bytes()).hexdigest()
    b_req={**r,'mode':'e11-b','fixed_report':container_path(fixed),'fixed_report_sha256':digest}
    # Old payload with its own valid byte hash isolates the commit check.
    stale={**handoff,'commit':r['base'],'data':{**handoff['data'],'commit':r['base']}}
    old=data/'old.json';save(old,stale)
    save(data/'c2.json',{**b_req,'fixed_report':container_path(old),'fixed_report_sha256':hashlib.sha256(old.read_bytes()).hexdigest()})
    c2=run(data/'c2.json',out/'c2-stale')
    assert c2['error']['code']=='STALE_REPORT'
    modified=data/'tampered.json';modified.write_bytes(fixed.read_bytes()+b'\n')
    save(data/'c3.json',{**b_req,'fixed_report':container_path(modified)})
    c3=run(data/'c3.json',out/'c3-tampered')
    assert c3['error']['code']=='ARTIFACT_HASH_MISMATCH'
    save(data/'b.json',b_req)
    b=run(data/'b.json',out/'b-handoff')
    assert b['status']=='SUCCEEDED'
    verify_artifacts(b,out/'b-handoff')
    consumed=json.loads((out/'b-handoff/fixed-md-input.json').read_text())
    assert consumed['source_report']==handoff['source_report']
    assert b['job_id']!=c3['job_id'] and b['trace_id']!=c3['trace_id']
    image=os.environ.get('E14_IMAGE','course-e11e12:241276007')
    command=['docker','run','--rm','--network','none','--user',f'{os.getuid()}:{os.getgid()}',
             '-e','HOME=/tmp','-v',str(ROOT)+':/course','-w','/course',image,'python3',
             'labs/e13e14/fault_probes.py','--request',container_path(request_path),'--out',container_path(out/'c5-rollback')]
    with (out/'c5-console.txt').open('w') as stream:
        subprocess.run(command,stdout=stream,stderr=subprocess.STDOUT,check=True)
    executor=os.environ.get('E13_EXECUTOR','241276007 (B11)')
    receipt={'executor':executor,'profile':r.get('profile','teaching'),'base':r['base'],'target':r['target'],
             'C1':{'status':'PASS_B11_ROLE_REHEARSAL','a_role_job':a['job_id'],'b_job':b['job_id'],'source_report':handoff['source_report']},
             'C2':{'status':'PASS','job':c2['job_id'],'code':c2['error']['code']},
             'C3':{'status':'PASS','job':c3['job_id'],'code':c3['error']['code'],'original_sha256':digest,'modified_sha256':hashlib.sha256(modified.read_bytes()).hexdigest()},
             'C5':{'status':'PASS','evidence':'c5-rollback/receipt.json'},
             'C7':{'status':'PASS','failed_job':c3['job_id'],'success_job':b['job_id'],'artifacts_checked':len(b['artifacts'])},
             'independent_A11_result':'见A组提交；此脚本没有执行 A11 本人独立对测','teacher_hidden':'未提供'}
    save(out/'receipt.json',receipt)
    print(json.dumps(receipt,ensure_ascii=False))

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--request',type=Path,required=True);p.add_argument('--out',type=Path,required=True)
    a=p.parse_args();execute(a.request.resolve(),a.out.resolve())
