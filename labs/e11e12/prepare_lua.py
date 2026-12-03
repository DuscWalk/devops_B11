"""Verify A11's ZIP against their original Git commits; prepare the API input."""
import argparse
import hashlib
from pathlib import Path
import shutil
import subprocess
import zipfile

from lab import run, save
from lua_profile import ASSETS, SUBDIR, scan

BASE = 'f01c405b6d46400925b35c5ace7759d27ece44f3'
TARGET = '51e7ef3ad8bf37a1a40f741e4e09f226b67aec0b'
ZIP_SHA = '4da6338155554a4a1cc3973e91dda3ca4f63ddc396bec1ec1fdc8f68d04d1809'


def prepare(repo, archive, out):
    repo, out = repo.resolve(), out.resolve()
    if hashlib.sha256(archive.read_bytes()).hexdigest() != ZIP_SHA:
        raise ValueError('Unexpected A11 archive digest')
    if run(['git','rev-parse',TARGET+'^'],repo).strip() != BASE:
        raise ValueError('Unexpected C1 parent')
    counts = {}
    with zipfile.ZipFile(archive) as z:
        for label, rev in [('c0', BASE), ('c1', TARGET)]:
            blobs = {}
            for line in run(['git','ls-tree','-r',rev+':'+SUBDIR],repo).splitlines():
                meta, name = line.split('\t',1)
                blobs[name] = meta.split()[2]
            entries = {n[len(label)+1:]:z.read(n) for n in z.namelist() if n.startswith(label+'/') and not n.endswith('/')}
            def oid(b): return hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()
            if blobs != {n:oid(b) for n,b in entries.items()}:
                raise ValueError('ZIP/Git mismatch: '+label)
            counts[label] = len(entries)
        injection = z.read('c0-to-c1.patch')
    out.mkdir(parents=True, exist_ok=False)
    clone=out/'repo'
    run(['git','clone','--no-local','--no-checkout',str(repo),str(clone)],out)
    run(['git','sparse-checkout','set','--no-cone','/'+SUBDIR+'/'],clone)
    run(['git','checkout','--detach',BASE],clone)
    subprocess.run(['git','apply','--index','-'],input=injection,cwd=clone,check=True)
    run(['git','diff','--cached','--exit-code',TARGET],clone)
    run(['git','checkout','--detach',TARGET],clone)
    run(['git','diff','--exit-code',TARGET],clone)
    shutil.copy2(ASSETS/'candidate.Dockerfile',out/'candidate.Dockerfile')
    report=scan(clone/SUBDIR)
    missing = [(f['target'],f['dependency']) for f in report['findings'] if f['type']=='MISSING']
    if missing != [('lauxlib.o','lbuild.h')]:
        raise ValueError('Unexpected C1 missing dependencies: '+str(missing))
    save(out/'fixed-md.json',{'schema_version':'e11e12-1','kind':'fixed-md','status':'SUCCEEDED','commit':TARGET,'data':report})
    for mode in ('e11-a','e11-b','e12'):
        save(out/(mode+'.json'),{'mode':mode,'profile':'lua-a11','repo':str(clone),'base':BASE,'target':TARGET,
            'candidate':str(out/'candidate.Dockerfile'),'fixed_report':str(out/'fixed-md.json'),
            'expected_output':'STAMP-1','build_timeout':600})
    save(out/'inventory.json',{'source_group':'A11','branch':'fixtures/lua5.4-md','subdir':SUBDIR,'base':BASE,'target':TARGET,
        'archive_sha256':ZIP_SHA,'verified_files':counts,'injection_patch_matches_git':True,
        'upstream':'lua/lua v5.4.6','defect_origin':'A11 injected C1; not an upstream defect',
        'members':sorted(report['actual'])})


if __name__=='__main__':
    p=argparse.ArgumentParser()
    for key in ('repo','archive','out'): p.add_argument('--'+key,required=True,type=Path)
    a=p.parse_args(); prepare(a.repo,a.archive,a.out)
