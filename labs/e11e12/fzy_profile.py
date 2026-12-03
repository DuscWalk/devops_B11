"""Adapter for B11's original fzy subject, preserving its upstream history."""
import difflib
import hashlib
import json
from pathlib import Path
import re
import shlex
import shutil
import subprocess
import tempfile
import time

from lab import commit, run, save

ROOT = Path(__file__).resolve().parents[2]
TARGETS = tuple('src/' + name + '.o' for name in
                ('fzy', 'match', 'tty', 'choices', 'options', 'tty_interface'))


def check_project(project):
    text = (project / 'Makefile').read_text()
    match = re.search(r'^OBJECTS=(.+)$', text, re.M)
    if not match or set(match[1].split()) != set(TARGETS):
        raise ValueError('UNSUPPORTED_PROJECT: fzy object mapping changed')
    for target in TARGETS:
        if not (project / Path(target).with_suffix('.c')).is_file():
            raise ValueError('UNSUPPORTED_PROJECT: missing fzy source')


def scan(project, old=None):
    check_project(project)
    # config.h is an upstream-generated, ignored build input, not a rewritten source.
    run(['make', 'config.h'], project)
    sources = [p for folder in (project / 'src', project / 'deps') for p in folder.rglob('*')
               if p.is_file() and p.suffix in ('.c', '.h')] + [project / 'config.h']
    return scan_objects(project, old, 'fzy', 'Makefile', TARGETS, sources, 'FZY_GCC_MAKE_DATABASE')


def scan_objects(project, old, goal, makefile, targets, sources, profile):
    from buildchecker.fullcheck import declaration_graph
    started = time.perf_counter()
    database = run(['make', '-np', goal], project)
    with tempfile.TemporaryDirectory() as directory:
        db = Path(directory) / 'make-db.txt'
        db.write_text(database)
        graph = declaration_graph(db, str(project.resolve()))
    declared = {target: sorted(graph[target]['dependencies']) for target in targets}
    commands = {}
    for line in run(['make', '-Bn', goal], project).splitlines():
        argv = shlex.split(line)
        if argv and Path(argv[0]).name in ('cc', 'gcc') and '-c' in argv and '-o' in argv:
            index = argv.index('-o')
            target = argv[index + 1]
            if target in targets:
                commands[target] = [arg for arg in argv[:index] + argv[index + 2:] if arg != '-c']
    if set(commands) != set(targets):
        raise ValueError('UNSUPPORTED_PROJECT: missing compile commands')
    files = {p.relative_to(project).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
             for p in sorted(sources)}
    key = {'files': files, 'commands': commands, 'makefile': (project / makefile).read_text(),
           'compiler': run([next(iter(commands.values()))[0], '--version'], project).splitlines()[0]}
    actual, reused, refreshed = {}, [], []
    for target, argv in commands.items():
        if old and old['key'] == key and target in old['actual']:
            actual[target] = old['actual'][target]
            reused.append(target)
        else:
            output = run([*argv, '-MM', '-MT', target], project)
            paths = output.replace('\\\n', ' ').split(':', 1)[1].split()
            actual[target] = sorted({(project / path).resolve().relative_to(project.resolve()).as_posix()
                                     for path in paths})
            refreshed.append(target)
    findings = []
    for target in targets:
        for kind, paths in (('MISSING', set(actual[target]) - set(declared[target])),
                            ('REDUNDANT', set(declared[target]) - set(actual[target]))):
            findings.extend({'type': kind, 'target': target, 'dependency': path} for path in sorted(paths))
    return {'schema_version': 'e8e10-1', 'profile': profile,
            'commit': run(['git', 'rev-parse', 'HEAD'], project).strip(),
            'key': key, 'actual': actual, 'declared': declared, 'findings': findings,
            'reused': reused, 'refreshed': refreshed, 'elapsed_s': time.perf_counter() - started}


def patch(project, report):
    if report['commit'] != run(['git', 'rev-parse', 'HEAD'], project).strip():
        raise ValueError('STALE_REPORT')
    additions = {}
    for item in report['findings']:
        if item['type'] != 'MISSING':
            continue
        target, dependency = item['target'], item['dependency']
        if target not in TARGETS:
            raise ValueError('UNSUPPORTED_TARGET')
        if not re.fullmatch(r'[\w./-]+', dependency) or '..' in Path(dependency).parts or Path(dependency).is_absolute():
            raise ValueError('UNSAFE_PATH')
        path = (project / dependency).resolve()
        if not path.is_relative_to(project.resolve()) or not path.is_file():
            raise ValueError('MISSING_INPUT')
        additions.setdefault(target, set()).add(dependency)
    original = (project / 'Makefile').read_text()
    if not additions:
        return '', []
    # GNU Make combines these explicit prerequisites with the original pattern recipe.
    suffix = '\n# B11 dependency repair: preserve upstream pattern recipes.\n'
    edits = []
    for target, paths in sorted(additions.items()):
        suffix += target + ': ' + ' '.join(sorted(paths)) + '\n'
        edits.extend({'target': target, 'dependency': path, 'style': 'explicit-prerequisites'}
                     for path in sorted(paths))
    diff = ''.join(difflib.unified_diff(original.splitlines(True), (original + suffix).splitlines(True),
                                        fromfile='a/Makefile', tofile='b/Makefile'))
    return diff, edits


def full(project, folder):
    from buildchecker.fullcheck import full_check
    return full_check(project, folder, build_command='make fzy')


def prepare_draft(project, out):
    dest = out / 'draft-input'
    shutil.copytree(project, dest, ignore=shutil.ignore_patterns('.git', '*.o', 'fzy', 'config.h'))
    baseline = ROOT / 'e11e12/projects/fzy/Dockerfile.broken'
    shutil.copy2(baseline, dest / 'Dockerfile.broken')
    save(out / 'draft-overlay.json', {'source_commit': run(['git', 'rev-parse', 'HEAD'], project).strip(),
                                    'added_file': 'Dockerfile.broken',
                                    'source': 'e11e12/projects/fzy/Dockerfile.broken',
                                    'sha256': hashlib.sha256(baseline.read_bytes()).hexdigest(),
                                    'upstream_tracked_files_changed': False})
    return dest


def validate(project, patchfile, evidence):
    evidence.mkdir(parents=True, exist_ok=False)
    before = (project / 'Makefile').read_bytes()
    sandbox = evidence / 'sandbox'
    shutil.copytree(project, sandbox, ignore=shutil.ignore_patterns('.git', '*.o', 'fzy'))
    run(['git', 'init', '-b', 'main'], sandbox)
    run(['git', 'config', 'user.name', 'ValidationSandbox'], sandbox)
    run(['git', 'config', 'user.email', 'fixture@localhost'], sandbox)
    commit(sandbox, 'fzy validation input')
    checks, error = {}, None
    try:
        run(['git', 'apply', '--check', str(patchfile.resolve())], sandbox)
        checks['patch_applies'] = True
        run(['git', 'apply', str(patchfile.resolve())], sandbox)
        (evidence / 'build.log').write_text(run(['make', 'clean'], sandbox) + run(['make', 'fzy'], sandbox))
        checks['build'] = True
        (evidence / 'upstream-tests.log').write_text(run(['make', 'check'], sandbox))
        output = subprocess.run(['./fzy', '-e', 'alp'], cwd=sandbox, input='alpha\nbeta\n',
                                capture_output=True, text=True, check=True, timeout=30)
        (evidence / 'program-output.txt').write_text(output.stdout)
        checks['test'] = output.stdout == 'alpha\n'
        observed = scan(sandbox)
        header = 'src/match.h'
        dependents = sorted(t for t in TARGETS if header in observed['actual'][t])
        if not dependents:
            raise ValueError('NO_HEADER_DEPENDENTS')
        stamps = {t: (sandbox / t).stat().st_mtime_ns for t in dependents}
        time.sleep(1.05)
        with (sandbox / header).open('a') as stream:
            stream.write('\n/* B11 incremental header probe, sandbox only. */\n')
        (evidence / 'incremental.log').write_text(run(['make', 'fzy'], sandbox))
        rebuilt = {t: (sandbox / t).stat().st_mtime_ns > stamps[t] for t in dependents}
        checks['header_change'] = all(rebuilt.values())
        save(evidence / 'header-probe.json', {'header': header, 'rebuilt': rebuilt})
        recheck = scan(sandbox)
        save(evidence / 'recheck.json', recheck)
        checks['no_missing'] = not any(f['type'] == 'MISSING' for f in recheck['findings'])
    except (ValueError, OSError, subprocess.SubprocessError) as exc:
        error = str(exc)
    accepted = len(checks) == 5 and all(checks.values()) and error is None
    if accepted:
        (project / 'Makefile').write_bytes((sandbox / 'Makefile').read_bytes())
    unchanged = (project / 'Makefile').read_bytes() == before
    verdict = {'accepted': accepted, 'checks': checks, 'error': error, 'source_unchanged': unchanged,
               'rollback': not accepted and unchanged}
    save(evidence / 'validation.json', verdict)
    return verdict
