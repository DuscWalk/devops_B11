"""Continue detection and repair in the exact immutable image built by DRAFT."""
import json
import os
from pathlib import Path
import re
import subprocess
import sys

from pipeline import ROOT, Failure, artifact, save


def docker(*args):
    p = subprocess.run(['docker', *args], capture_output=True, text=True, timeout=60)
    if p.returncode:
        raise Failure('IMAGE_RUNTIME_FAILED', p.stderr.strip())
    return p.stdout.strip()


def source_mount(root, mounts):
    candidates = [m for m in mounts if m['Type']=='bind' and
                  root.is_relative_to(Path(m['Destination']))]
    if not candidates:
        raise Failure('IMAGE_MOUNT_MISSING', 'Repository must be bind mounted in the orchestrator')
    m = max(candidates, key=lambda m: len(Path(m['Destination']).parts))
    return str(Path(m['Source']) / root.relative_to(m['Destination']))


def continue_in_image(request, out, result, image_id):
    if not re.fullmatch(r'sha256:[0-9a-f]{64}', image_id):
        raise Failure('IMAGE_ID_INVALID', 'DRAFT must return an immutable image ID')
    source = str(ROOT)
    if Path('/.dockerenv').exists():
        parent = json.loads(docker('inspect', os.environ['HOSTNAME']))[0]
        source = source_mount(ROOT, parent['Mounts'])
    cid = None
    try:
        cmd = ['create', '--network', 'none', '--cap-add', 'SYS_PTRACE',
               '--user', f'{os.getuid()}:{os.getgid()}', '-e', 'HOME=/tmp',
               '-e', 'PYTHONPATH=' + ':'.join(str(ROOT/p) for p in
                    ('labs/e11e12','labs/e8e10','labs/e11e12/vendor','labs/e11e12/environment/services/buildchecker')),
               '--mount', f'type=bind,source={source},target={ROOT}', '-w', str(ROOT),
               '--entrypoint', 'python3', image_id, str(ROOT/'labs/e11e12/image_runtime.py'), str(out)]
        cid = docker(*cmd)
        inspected = json.loads(docker('inspect', cid))[0]
        if inspected['Image'] != image_id:
            raise Failure('IMAGE_MISMATCH', 'Runtime container differs from DRAFT image')
        receipt = {'image_id':image_id, 'actual_image_id':inspected['Image'], 'container_id':cid,
                   'job_id':result['job_id'], 'trace_id':result['trace_id'],
                   'network':inspected['HostConfig']['NetworkMode'],
                   'command':cmd, 'stages':'full-check, incremental-check, repair, recheck as applicable'}
        save(out/'image-runtime.json', receipt)
        result['execution_image_id'] = image_id
        save(out/'resume-state.json', result)
        with (out/'image-runtime.stdout.log').open('w') as stdout, (out/'image-runtime.stderr.log').open('w') as stderr:
            process = subprocess.run(['docker','start','-a',cid], stdout=stdout, stderr=stderr, timeout=3600)
        state = json.loads(docker('inspect',cid))[0]['State']
        receipt.update(exit_code=state['ExitCode'], status=state['Status'])
        save(out/'image-runtime.json',receipt)
        if not (out/'result.json').is_file():
            raise Failure('IMAGE_WORKER_FAILED', 'Inspect image-runtime.stderr.log')
        result = json.loads((out/'result.json').read_text())
        if process.returncode or state['ExitCode']:
            if result['status']=='SUCCEEDED':
                raise Failure('IMAGE_WORKER_FAILED','Container exited unsuccessfully')
        # Logs and the runtime receipt are finalized only after the worker exits.
        result['artifacts']=[artifact(p,out,result['job_id']) for p in sorted(out.rglob('*'))
            if p.is_file() and '.git' not in p.parts and not p.is_symlink() and p != out/'result.json']
        save(out/'result.json',result)
        return result
    finally:
        if cid is not None:
            docker('rm','-f',cid)


def worker(out):
    from pipeline import execute
    request = json.loads((out/'request.json').read_text())
    resumed = json.loads((out/'resume-state.json').read_text())
    # Executed in the DRAFT image, so record the real tool versions there.
    versions={name:subprocess.check_output([name,'--version'],text=True).splitlines()[0]
              for name in ('gcc','make','git','strace','python3')}
    save(out/'runtime-tools.json',{'image_id':resumed['execution_image_id'],'versions':versions})
    r=execute(request,out,draft_resume=resumed)
    return 0 if r['status']=='SUCCEEDED' else 1


if __name__=='__main__':
    raise SystemExit(worker(Path(sys.argv[1]).resolve()))
