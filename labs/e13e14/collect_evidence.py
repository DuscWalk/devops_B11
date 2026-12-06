"""Verify artifacts and export small review receipts; raw work stays available."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
from orchestrate import ROOT, save


def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()


def verify_run(folder):
    r=json.loads((folder/'result.json').read_text())
    if r['status']!='SUCCEEDED':raise ValueError(f'Run failed: {folder}')
    names=['draft','full-check','incremental-check','repair','recheck']
    assert [s['name'] for s in r['stages']]==names
    for item in r['artifacts']:
        path=folder/item['uri']
        assert path.resolve().is_relative_to(folder.resolve())
        assert sha(path)==item['sha256'] and path.stat().st_size==item['bytes'],str(path)
    for stage in names:
        value=json.loads((folder/(stage+'.json')).read_text())
        assert (value['job_id'],value['trace_id'])==(r['job_id'],r['trace_id'])
        assert value['commit']==(r['base_commit'] if stage=='full-check' else r['target_commit'])
    report=folder/'incremental/incremental-check.json'
    envelope=json.loads(report.read_text())
    repair=json.loads((folder/'repair-response.json').read_text())
    assert repair['input_report_sha256']==sha(report)
    assert (envelope['job_id'],envelope['trace_id'],envelope['commit'])==(r['job_id'],r['trace_id'],r['target_commit'])
    assert repair['validation']['accepted']
    assert json.loads((folder/'recheck.json').read_text())['data']['remaining_missing']==0
    draft=json.loads((folder/'draft-response.json').read_text())['result']
    return {'path':str(folder.relative_to(ROOT)),'status':r['status'],'job_id':r['job_id'],'trace_id':r['trace_id'],
            'base_commit':r['base_commit'],'target_commit':r['target_commit'],'artifacts_checked':len(r['artifacts']),
            'input_report_sha256':sha(report),'draft_image_id':draft['attempts'][-1]['image_id'],
            'missing_before':sum(x['type']=='MISSING' for x in envelope['data']['findings']),
            'missing_after':0,'draft_baseline_failure':draft['attempts'][0]['failure_class']}


def collect(out,runs,project):
    out.mkdir(parents=True,exist_ok=False)
    summary={'executor':os.environ.get('E13_EXECUTOR','241276007'),'host':'Huawei Cloud 2GB','runs':[verify_run(p) for p in runs]}
    ids=subprocess.check_output(['docker','ps','-q','--filter','label=com.docker.compose.project='+project],text=True).split()
    assert len(ids)==4
    details=json.loads(subprocess.check_output(['docker','inspect',*ids],text=True))
    services=[]
    for d in details:
        role=d['Config']['Labels']['com.docker.compose.service']
        mounts=[{'source':m['Source'],'target':m['Destination'],'rw':m['RW']} for m in d['Mounts']]
        assert (any(m['target']=='/var/run/docker.sock' for m in mounts))==(role=='draft')
        assert d['State']['Health']['Status']=='healthy' and not d['State']['OOMKilled']
        ports=d['NetworkSettings']['Ports']
        assert all(p['HostIp']=='127.0.0.1' for entries in ports.values() if entries for p in entries)
        log=subprocess.check_output(['docker','logs',d['Id']],text=True,stderr=subprocess.STDOUT)
        (out/(role+'-service.txt')).write_text(log)
        jobs={}
        for line in log.splitlines():
            try:
                item=json.loads(line)
                if item.get('status')=='SUCCEEDED':jobs[item['job_id']]=item
            except (ValueError,KeyError):pass
        for r in summary['runs']:
            assert r['job_id'] in jobs and jobs[r['job_id']]['trace_id']==r['trace_id'],(role,r['job_id'])
        services.append({'role':role,'id':d['Id'],'image_id':d['Image'],'user':d['Config']['User'],
            'health':d['State']['Health']['Status'],'oom_killed':d['State']['OOMKilled'],'mounts':mounts,'ports':ports,
            'memory_limit':d['HostConfig']['Memory'],'nano_cpus':d['HostConfig']['NanoCpus'],'pids_limit':d['HostConfig']['PidsLimit'],
            'cap_add':d['HostConfig']['CapAdd'],'security_opt':d['HostConfig']['SecurityOpt']})
    summary['services']=services
    (out/'memory.txt').write_text(subprocess.check_output(['free','-m'],text=True))
    (out/'docker-stats.txt').write_text(subprocess.check_output(['docker','stats','--no-stream','--format','{{.Name}} {{.MemUsage}}',*ids],text=True))
    files=[*ROOT.glob('labs/e13e14/*.py'),ROOT/'labs/e13e14/compose.yaml',ROOT/'labs/e11e12/pipeline.py',ROOT/'labs/e11e12/lua_profile.py',ROOT/'scripts/secret_scan.py',ROOT/'scripts/secret_scan_allowlist.json']
    summary['current_disk_source_sha256']={str(p.relative_to(ROOT)):sha(p) for p in files}
    save(out/'receipt.json',summary)
    print(json.dumps({'verified_runs':len(runs),'services':len(services),'out':str(out)}))

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--out',required=True,type=Path);p.add_argument('--project',default='b11-e14-241276007');p.add_argument('runs',nargs='+',type=Path)
    a=p.parse_args();collect(a.out.resolve(),[p.resolve() for p in a.runs],a.project)
