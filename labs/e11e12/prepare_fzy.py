"""Prepare real upstream C0/C1 from the fzy history already used by B11 in E2."""
import argparse
import hashlib
from pathlib import Path
import shutil
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / 'labs/e8e10'), str(ROOT / 'labs/e11e12'), '/app']
from lab import run, save
from fzy_profile import scan

BASE = '04c342cd0bbff6f9a790ba1f3abc79517bbec096'
TARGET = '28195b3a709995354b6c33cec9bb7c9f81532eb6'


def prepare(out):
    out = out.resolve()
    out.mkdir(parents=True, exist_ok=False)
    source = ROOT / 'e11e12/projects/fzy'
    bundle = source / 'upstream.bundle'
    repo = out / 'repo'
    run(['git', 'clone', '--no-hardlinks', str(bundle), str(repo)], ROOT)
    run(['git', 'checkout', '--detach', TARGET], repo)
    run(['git', 'merge-base', '--is-ancestor', BASE, TARGET], repo)
    shutil.copy2(source / 'candidate.Dockerfile', out / 'candidate.Dockerfile')
    fixed = scan(repo)
    save(out / 'fixed-md.json', {'schema_version': 'e11e12-1', 'kind': 'fixed-md',
                               'status': 'SUCCEEDED', 'commit': TARGET, 'data': fixed})
    for mode in ('e11-a', 'e11-b', 'e12'):
        save(out / (mode + '.json'), {'mode': mode, 'profile': 'fzy', 'repo': str(repo),
             'base': BASE, 'target': TARGET, 'candidate': str(out / 'candidate.Dockerfile'),
             'fixed_report': str(out / 'fixed-md.json'), 'expected_output': 'alpha', 'build_timeout': 600})
    save(out / 'inventory.json', {'source_type': 'existing-upstream-project',
        'repository_url': 'https://github.com/jhawthorn/fzy',
        'prior_group_use': 'draft/PROJECT.md; draft/e3-fzy/README.md (E2/E3, 2026-09/10)',
        'base_commit': BASE, 'target_commit': TARGET,
        'upstream_change': run(['git', 'diff', '--stat', BASE, TARGET], repo),
        'base_metadata': run(['git', 'show', '-s', '--format=fuller', BASE], repo),
        'target_metadata': run(['git', 'show', '-s', '--format=fuller', TARGET], repo),
        'bundle_sha256': hashlib.sha256(bundle.read_bytes()).hexdigest(),
        'fixed_md_source': 'GCC -MM observation of unchanged upstream source, fixed input for E11-B only',
        'draft_adaptation': 'Dockerfile.broken overlay only in isolated draft-input; upstream history unchanged',
        'expected_missing_edges': 17, 'course_generated': False,
        'tracked_source_status': run(['git', 'status', '--porcelain', '--untracked-files=no'], repo)})
    print('FZY_PREPARED', out)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--out', type=Path, default=ROOT / 'data/fzy-real')
    prepare(parser.parse_args().out)
