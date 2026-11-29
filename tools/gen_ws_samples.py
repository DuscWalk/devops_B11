# -*- coding: utf-8 -*-
"""王硕 E11 自主任务样例：macro/mixed 风格固定报告样例 + STALE 变体（在 course-e11e12 容器内运行）。"""
from pathlib import Path
import sys
sys.path[:0] = ['/course/labs/e8e10', '/course/labs/e11e12/vendor', '/app']
from lab import fixture, scan, commit
from pipeline import save

ROOT = Path('/course')
candidate = ROOT/'data/integration-sample/candidate.Dockerfile'
broken = ('FROM python:3.13-slim\nWORKDIR /work\n'
          'COPY main.c helper.c config.h extra.h unused.h Makefile ./\n'
          'RUN make app\nCMD ["./app"]\n')

for style in ('macro', 'mixed'):
    base = ROOT/'data/ws-styles'/style
    p = base/'repo'
    if p.exists():
        print('skip existing', style)
        continue
    fixture(p, style)
    (p/'Dockerfile.broken').write_text(broken)
    c0 = commit(p, 'integration C0 broken dockerfile')
    (p/'main.c').write_text('#include "extra.h"\n' + (p/'main.c').read_text(), encoding='utf-8')
    c1 = commit(p, 'integration C1 add project include')
    fixed = scan(p)
    save(base/'fixed-md.json', {'schema_version': 'e11e12-1', 'kind': 'fixed-md',
                                'status': 'SUCCEEDED', 'commit': c1, 'data': fixed})
    save(base/'e11-b.json', {'mode': 'e11-b', 'repo': str(p), 'base': c0, 'target': c1,
                             'candidate': str(candidate), 'fixed_report': str(base/'fixed-md.json'),
                             'expected_output': '1', 'build_timeout': 600})
    # STALE 变体：固定报告 envelope commit 改为基线提交 -> 预期 STALE_REPORT
    save(base/'stale-fixed-md.json', {'schema_version': 'e11e12-1', 'kind': 'fixed-md',
                                      'status': 'SUCCEEDED', 'commit': c0, 'data': fixed})
    save(base/'e11-b-stale.json', {'mode': 'e11-b', 'repo': str(p), 'base': c0, 'target': c1,
                                   'candidate': str(candidate), 'fixed_report': str(base/'stale-fixed-md.json'),
                                   'expected_output': '1', 'build_timeout': 600})
    save(base/'inventory.json', {'source': 'course fixture with Makefile declaration style',
                                 'style': style, 'base_commit': c0, 'target_commit': c1,
                                 'change': 'main.c includes extra.h; Makefile rule misses extra.h',
                                 'owner': '241250110 self-task E11'})
    print('created', style, c0, c1)
print('WS_SAMPLES_DONE')
