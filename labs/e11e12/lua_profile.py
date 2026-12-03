"""The A11 Lua static-library fixture, at its original Git subdirectory."""
import difflib
import hashlib
from pathlib import Path
import re
import shutil
import subprocess

from fzy_profile import ROOT, scan_objects
from lab import run, save

SUBDIR = 'fixtures/lua5.4-md'
ASSETS = ROOT / 'e11e12/projects/lua-a11'


def targets(project):
    # Read the members from the actual archiver command, excluding the Lua CLI.
    lines = [line.split()[3:] for line in run(['make', '-Bn', 'a'], project).splitlines()
             if line.split()[:3] == ['ar', 'rc', 'liblua.a']]
    if len(lines) != 1 or 'lauxlib.o' not in lines[0] or not all(
            re.fullmatch(r'\w+\.o', t) and (project / (t[:-2]+'.c')).is_file() for t in lines[0]):
        raise ValueError('UNSUPPORTED_PROJECT: Lua archive command or members changed')
    return tuple(sorted(lines[0]))


def scan(project, old=None):
    return scan_objects(project, old, 'a', 'makefile', targets(project),
                        [*project.glob('*.h'), *project.glob('*.c')], 'LUA_GCC_MAKE_DATABASE')


def patch(project, report):
    if run(['git', 'rev-parse', 'HEAD'], project).strip() != report['commit']:
        raise ValueError('STALE_REPORT')
    original = changed = (project / 'makefile').read_text()
    edits = []
    members = targets(project)
    for f in report['findings']:
        if f['type'] != 'MISSING':
            continue
        t, h = f['target'], f['dependency']
        if t not in members or not re.fullmatch(r'\w+\.h', h) or not (project/h).is_file():
            raise ValueError('UNSUPPORTED_LUA_EDGE')
        # Put the header before the first prerequisite, including on multiline rules.
        changed, count = re.subn(r'^'+re.escape(t)+r':(?=\s)', t+': '+h, changed, flags=re.M)
        if count != 1:
            raise ValueError('UNSUPPORTED_LUA_RULE')
        edits.append({'target':t, 'dependency':h, 'style':'direct'})
    return ''.join(difflib.unified_diff(original.splitlines(True), changed.splitlines(True),
                                         fromfile='a/makefile', tofile='b/makefile')), edits


def prepare_draft(project, out):
    dest = out/'draft-input'
    shutil.copytree(project, dest)
    for name in ('Dockerfile.broken', 'stamp-probe.c'):
        shutil.copy2(ASSETS/name, dest/name)
    save(out/'draft-overlay.json', {name:hashlib.sha256((dest/name).read_bytes()).hexdigest()
                                   for name in ('Dockerfile.broken','stamp-probe.c')})
    return dest


def _validate(project, patchfile, evidence):
    evidence.mkdir(parents=True, exist_ok=False)
    box = evidence/'sandbox'
    shutil.copytree(project, box)
    # git apply must treat this directory as its root even when evidence is in a checkout.
    run(['git','init','-q'], box)
    def build(label):
        p = subprocess.run(['make','a'], cwd=box, text=True, stdout=subprocess.PIPE,
                           stderr=subprocess.STDOUT, timeout=600)
        (evidence/(label+'.log')).write_text(p.stdout)
        p.check_returncode()
        run(['cc', str(ASSETS/'stamp-probe.c'), 'liblua.a', '-lm', '-ldl', '-o', 'stamp-probe'], box)
        return run(['./stamp-probe'], box).strip()
    header = box/'lbuild.h'
    original = header.read_bytes()
    if original.count(b'STAMP-1') != 1:
        raise ValueError('Unexpected A11 stamp fixture')
    modified = original.replace(b'STAMP-1', b'STAMP-2')
    observations = {}
    for phase in ('before', 'after'):
        if phase == 'after':
            run(['git','apply','--check',str(patchfile.resolve())], box)
            run(['git','apply',str(patchfile.resolve())], box)
        header.write_bytes(original)
        run(['make','clean'], box)
        first = build(phase+'-clean')
        obj = box/'lauxlib.o'
        digest = lambda: hashlib.sha256(obj.read_bytes()).hexdigest()
        initial = digest()
        header.write_bytes(modified)
        second = build(phase+'-incremental')
        observations[phase] = {'clean':first,'incremental':second,'object_before':initial,'object_after':digest()}
    save(evidence/'stamp-probe.json', observations)
    checks = {k: v['clean']=='STAMP-1' and v['incremental']==stamp and
              ((v['object_before'] != v['object_after']) == (k=='after'))
              for k, v, stamp in [('before',observations['before'],'STAMP-1'),('after',observations['after'],'STAMP-2')]}
    accepted = all(checks.values())
    if accepted:
        shutil.copyfile(box/'makefile', project/'makefile')
    result = {'accepted':accepted,'checks':checks,'stamp_probe':observations,'source_unchanged':not accepted}
    save(evidence/'validation.json', result)
    return result


def validate(project, patchfile, evidence):
    before = (project/'makefile').read_bytes()
    try:
        return _validate(project, patchfile, evidence)
    except (ValueError, OSError, subprocess.SubprocessError) as exc:
        (project/'makefile').write_bytes(before)
        evidence.mkdir(parents=True, exist_ok=True)
        result = {'accepted': False, 'source_unchanged': True,
                  'error': type(exc).__name__, 'reason': 'Sandbox patch/build validation failed',
                  'makefile_sha256': hashlib.sha256(before).hexdigest()}
        save(evidence/'validation.json', result)
        return result
