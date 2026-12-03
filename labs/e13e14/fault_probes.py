"""Run an invalid patch against a clone, checking every tracked source byte."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
from profiles import pipeline, select


def inventory(project):
    top=Path(subprocess.check_output(['git','rev-parse','--show-toplevel'],cwd=project,text=True).strip())
    files=subprocess.check_output(['git','ls-files','-z'],cwd=top).decode().split('\0')
    return {f:hashlib.sha256((top/f).read_bytes()).hexdigest() for f in files if f and (top/f).is_file()}


def rollback(request,out):
    out.mkdir(parents=True,exist_ok=False)
    profile=request.get('profile','teaching')
    project=out/'project'
    pipeline.snapshot(Path(request['repo']),request['target'],project,out/'logs',profile)
    if profile=='lua-a11':
        from lua_profile import SUBDIR
        project=project/SUBDIR
    impl,_,makefile=select(profile,project)
    before=inventory(project)
    candidate=out/'invalid.patch'
    candidate.write_text('This is deliberately not a unified diff.\n')
    if profile=='lua-a11':
        try:
            legacy=impl._validate(project,candidate,out/'legacy-validation')
        except (ValueError,OSError,subprocess.SubprocessError) as exc:
            legacy={'returned_verdict':False,'error':type(exc).__name__,
                    'source_unchanged':inventory(project)==before}
        pipeline.save(out/'before-fix.json',legacy)
    verdict=impl.validate(project,candidate,out/'validation')
    after=inventory(project)
    head=subprocess.check_output(['git','rev-parse','HEAD'],cwd=project,text=True).strip()
    result={'case':'C5','accepted':verdict['accepted'],'source_unchanged':before==after,
            'before_commit':request['target'],'after_commit':head,'before':before,'after':after,
            'rollback':not verdict['accepted'] and before==after,'validation':verdict}
    pipeline.save(out/'receipt.json',result)
    assert not verdict['accepted'] and before==after and head==request['target']
    return result

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--request',type=Path,required=True);p.add_argument('--out',type=Path,required=True)
    a=p.parse_args();r=rollback(json.loads(a.request.read_text()),a.out)
    print(json.dumps({k:v for k,v in r.items() if k not in ('before','after')},ensure_ascii=False))
