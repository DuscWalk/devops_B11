"""Independently replay a teammate's archived E10 inputs without modifying them."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'labs/e8e10'))
from lab import buildchecker, patch, run, save, scan, validate


def hashes(root):
    return {p.relative_to(root).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted(root.rglob('*')) if p.is_file()}


def review(inputs, out):
    before_inputs = hashes(inputs)
    out.mkdir(parents=True, exist_ok=False)
    manual = inputs / 'e10-B-manual.HvrsJq'
    extra = inputs / 'e10-B-self.tM9m8u'
    project = out / 'project'
    run(['git', 'clone', '--no-hardlinks', str(manual / 'project'), str(project)], ROOT)
    initial = (project / 'Makefile').read_bytes()
    assert initial == (manual / 'source-before.Makefile').read_bytes()
    assert run(['git', 'rev-parse', 'HEAD'], project).strip() == json.loads(
        (manual / 'fixed-md-report.json').read_text())['commit']
    checks = dict.fromkeys(('patch_applies', 'build', 'test', 'header_change', 'no_missing'), True)
    rejected = validate(project, manual / 'candidate.patch', out / 'reject-test', fail_test=True)
    assert rejected['checks'] == {**checks, 'test': False}
    assert not rejected['accepted'] and rejected['rollback']
    assert (project / 'Makefile').read_bytes() == initial
    accepted = validate(project, manual / 'candidate.patch', out / 'accept')
    assert accepted['accepted'] and accepted['checks'] == checks
    after = (project / 'Makefile').read_bytes()
    assert after == (manual / 'source-after-accept.Makefile').read_bytes()
    bad = validate(project, manual / 'broken.patch', out / 'reject-patch')
    assert not bad['accepted'] and bad['rollback']
    assert (project / 'Makefile').read_bytes() == after
    dynamic = buildchecker(project, out / 'dynamic-recheck')
    assert not any(f['type'] == 'MISSING' for f in dynamic['findings'])
    for case in ('cf', 'md'):
        copied = out / (case + '-project')
        shutil.copytree(extra / (case + '-project'), copied)
        before = hashes(copied)
        verdict = validate(copied, extra / (case + '-candidate.patch'), out / (case + '-validation'))
        assert not verdict['accepted'] and verdict['rollback'] and verdict['source_unchanged']
        assert hashes(copied) == before
        if case == 'cf':
            assert verdict['checks'] == {'patch_applies': True}
            assert 'unrecognized command-line option' in verdict['error']
            (out / 'compile-failure.log').write_text(verdict['error'])
            # Correct the candidate in a fresh validation sandbox and verify recovery.
            diff, _ = patch(copied, scan(copied))
            fixed = out / 'corrected.patch'
            fixed.write_text(diff)
            corrected = validate(copied, fixed, out / 'compile-recovery')
            assert corrected['accepted'] and corrected['checks'] == checks
        else:
            assert verdict['checks'] == {**checks, 'header_change': False, 'no_missing': False}
    assert hashes(inputs) == before_inputs
    receipt = {'reviewer': '241276007', 'input_owner': '241250110',
               'reviewed_pr_head': '97a2f68bc455ae93677b917d8bf84fc48720fe8b',
               'original_runtime_source': (manual / 'student-source-commit.txt').read_text().strip(),
               'sample_commit': run(['git', 'rev-parse', 'HEAD'], project).strip(),
               'cases': ['test-rejection', 'accepted', 'patch-rejection', 'compile-failure',
                         'compile-recovery', 'remaining-md-rejection', 'dynamic-zero-md'],
               'passed': True, 'original_inputs_unchanged': True,
               'input_sha256': before_inputs}
    save(out / 'review.json', receipt)
    print('CROSS_REVIEW_PASS', out / 'review.json')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--inputs', type=Path, required=True)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    review(args.inputs.resolve(), args.out.resolve())
