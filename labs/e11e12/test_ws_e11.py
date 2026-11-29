# -*- coding: utf-8 -*-
"""王硕 E11 自主任务测试：macro/mixed 风格固定报告的补丁位置与 STALE_REPORT。"""
import hashlib
import json
import tempfile
import unittest
from pathlib import Path

import pipeline
from lab import commit, fixture, patch, run, scan


class StudentE11B(unittest.TestCase):
    """E11 B 轨道：DRAFT 接入 MDFixer 的固定报告输入，自主扩展 macro/mixed 风格并核对补丁位置。"""

    def _c1(self, p):
        (p/'main.c').write_text('#include "extra.h"\n' + (p/'main.c').read_text(), encoding='utf-8')
        return commit(p, 'C1 add project include')

    def test_macro_fixed_report_updates_definition_line(self):
        # 独立预期：macro 风格下补丁修改 DEPS 定义行（style=macro），目标行保留 $(DEPS)，
        # 应用补丁后重检无 MISSING。
        with tempfile.TemporaryDirectory() as d:
            root = Path(d); p = root/'repo'
            fixture(p, 'macro')
            self._c1(p)
            report = scan(p)
            diff, edits = patch(p, report)
            self.assertTrue(all(e['style'] == 'macro' for e in edits))
            self.assertIn('DEPS = main.c unused.h config.h extra.h', diff)
            self.assertNotIn('main.o: $(DEPS)', diff)
            candidate = root/'candidate.patch'; candidate.write_text(diff)
            run(['git', 'apply', str(candidate.resolve())], p)
            text = (p/'Makefile').read_text()
            self.assertIn('DEPS = main.c unused.h config.h extra.h', text)
            self.assertIn('main.o: $(DEPS)', text)
            self.assertFalse(any(x['type'] == 'MISSING' for x in scan(p)['findings']))

    def test_mixed_fixed_report_appends_target_line(self):
        # 独立预期：mixed 风格下补丁在目标行追加依赖（style=mixed）并保留 $(HEADERS) 宏引用，
        # 变量定义行不变，应用补丁后重检无 MISSING。
        with tempfile.TemporaryDirectory() as d:
            root = Path(d); p = root/'repo'
            fixture(p, 'mixed')
            self._c1(p)
            report = scan(p)
            diff, edits = patch(p, report)
            self.assertTrue(all(e['style'] == 'mixed' for e in edits))
            self.assertIn('main.o: main.c $(HEADERS) config.h extra.h', diff)
            candidate = root/'candidate.patch'; candidate.write_text(diff)
            run(['git', 'apply', str(candidate.resolve())], p)
            text = (p/'Makefile').read_text()
            self.assertIn('main.o: main.c $(HEADERS) config.h extra.h', text)
            self.assertIn('HEADERS = unused.h', text)
            self.assertFalse(any(x['type'] == 'MISSING' for x in scan(p)['findings']))

    def test_fixed_report_commit_mismatch_stops_repair(self):
        # 独立预期：报告 envelope 或 data 的 commit 与目标提交不一致时，repair_input 抛
        # STALE_REPORT 并停止修复（e11-b 轨道固定报告输入）。
        target = 'a' * 40
        data = {'commit': target, 'findings': []}
        env = {'schema_version': 'e11e12-1', 'kind': 'fixed-md', 'status': 'SUCCEEDED',
               'commit': target, 'job_id': 'j', 'trace_id': 't', 'data': data}
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            for label, changed in [('envelope-commit', {'commit': 'b' * 40}),
                                   ('data-commit', {'data': {'commit': 'b' * 40, 'findings': []}})]:
                path = root/(label + '.json')
                path.write_text(json.dumps({**env, **changed}))
                digest = hashlib.sha256(path.read_bytes()).hexdigest()
                with self.assertRaises(pipeline.Failure) as ctx:
                    pipeline.repair_input(path, digest, 'e11-b', target, 'j', 't')
                self.assertEqual(ctx.exception.code, 'STALE_REPORT')


if __name__ == '__main__':
    unittest.main()
