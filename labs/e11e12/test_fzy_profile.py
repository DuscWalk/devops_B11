"""Independent expectations for the real fzy subject and its adapter."""
import copy
from pathlib import Path
import tempfile
import unittest

import fzy_profile as fzy
from lab import run
from pipeline import normalized
from prepare_fzy import TARGET


class FzyProfileTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.project = self.root / 'repo'
        run(['git', 'clone', str(fzy.ROOT / 'e11e12/projects/fzy/upstream.bundle'), str(self.project)], self.root)

    def test_real_history_and_incremental_observation(self):
        self.assertEqual(run(['git', 'rev-parse', 'HEAD'], self.project).strip(), TARGET)
        report = fzy.scan(self.project)
        self.assertEqual(sum(f['type'] == 'MISSING' for f in report['findings']), 17)
        self.assertIn({'type': 'MISSING', 'target': 'src/match.o', 'dependency': 'src/bonus.h'}, report['findings'])
        self.assertEqual(set(fzy.scan(self.project, report)['reused']), set(fzy.TARGETS))
        with (self.project / 'src/match.h').open('a') as stream:
            stream.write('\n/* invalidates the conservative source cache */\n')
        self.assertEqual(set(fzy.scan(self.project, report)['refreshed']), set(fzy.TARGETS))

    def test_accept_repairs_all_edges_and_rebuilds_real_header_dependents(self):
        report = fzy.scan(self.project)
        dynamic = fzy.full(self.project, self.root / 'before-full')
        self.assertEqual(dynamic['status'], 'SUCCEEDED')
        self.assertEqual(normalized(dynamic['findings'], fzy.TARGETS), normalized(report['findings'], fzy.TARGETS))
        before = (self.project / 'Makefile').read_text()
        diff, edits = fzy.patch(self.project, report)
        self.assertEqual(len(edits), 17)
        candidate = self.root / 'candidate.patch'
        candidate.write_text(diff)
        result = fzy.validate(self.project, candidate, self.root / 'validation')
        self.assertTrue(result['accepted'], result)
        self.assertTrue((self.project / 'Makefile').read_text().startswith(before))
        self.assertEqual(run(['git', 'diff', '--name-only'], self.project).strip(), 'Makefile')
        final = fzy.full(self.project, self.root / 'after-full')
        self.assertEqual(final['status'], 'SUCCEEDED')
        self.assertFalse(any(f['type'] == 'MISSING' for f in final['findings']))

    def test_partial_repair_is_rejected_without_source_write(self):
        report = fzy.scan(self.project)
        report['findings'] = [f for f in report['findings'] if f['target'] == 'src/match.o']
        before = (self.project / 'Makefile').read_bytes()
        diff, _ = fzy.patch(self.project, report)
        candidate = self.root / 'partial.patch'
        candidate.write_text(diff)
        result = fzy.validate(self.project, candidate, self.root / 'partial')
        self.assertTrue(result['checks']['build'])
        self.assertTrue(result['checks']['test'])
        self.assertFalse(result['accepted'])
        self.assertTrue(result['rollback'])
        self.assertFalse(result['checks']['no_missing'])
        self.assertEqual((self.project / 'Makefile').read_bytes(), before)

    def test_stale_commit_and_unsafe_dependencies_are_rejected(self):
        report = fzy.scan(self.project)
        with self.assertRaisesRegex(ValueError, 'STALE_REPORT'):
            fzy.patch(self.project, {**report, 'commit': '0' * 40})
        for dependency in ('../outside.h', '/etc/passwd', 'src/match.h;false'):
            changed = copy.deepcopy(report)
            changed['findings'] = [{'type': 'MISSING', 'target': 'src/match.o', 'dependency': dependency}]
            with self.assertRaisesRegex(ValueError, 'UNSAFE_PATH'):
                fzy.patch(self.project, changed)


if __name__ == '__main__':
    unittest.main()
