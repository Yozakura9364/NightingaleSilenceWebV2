import argparse
import contextlib
import io
import json
import re
import tempfile
import unittest
from pathlib import Path

import workbench
from patchwb import report
from patchwb.tasks import Board

from . import fixtures as fx


class WorkbenchTest(unittest.TestCase):
    """整条流程：真实的批次读取和差分引擎，领域规则和取证用替身。"""

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        tool = self.root / 'tool.py'
        tool.write_text('', encoding='utf-8')
        sheets = [dict(Item=(['Name'], ['str'], rows)) for rows in ({1: ['甲']}, {1: ['甲'], 2: ['=乙']})]
        paths = [fx.csv_batch(self.root / f'data{i}', s, f'2026.0{i + 1}.01') for i, s in enumerate(sheets)]
        config = dict(datasets=dict(旧=dict(path=str(paths[0])), 新=dict(path=str(paths[1]))), headerSources=[],
                      androidData=str(self.root), npcRoot=str(self.root), runs=str(self.root / 'runs'),
                      baselines=str(self.root / 'baselines'), **{n: str(tool) for n in ('shootDelta', 'itemDiff', 'hairRules', 'sqpackReader')})
        (self.root / 'config.json').write_text(json.dumps(config), encoding='utf-8')
        self.broken, self.calls, self.tasks = set(), [], ['Item:2']
        saved = {n: getattr(workbench, n) for n in ('compare', 'gather', 'input_marks')}
        self.addCleanup(lambda: [setattr(workbench, n, v) for n, v in saved.items()])
        workbench.compare, workbench.gather, workbench.input_marks = self.compare, self.gather, lambda config: {}
        check = workbench.crosscheck.run
        self.addCleanup(lambda: setattr(workbench.crosscheck, 'run', check))
        workbench.crosscheck.run = lambda *a: []

    def compare(self, comparison, domain):
        self.calls.append(domain)
        if domain in self.broken:
            raise ValueError('读不出来')
        added = comparison.delta('Item').added if domain == '装备' else []
        return dict(domain=domain, comparable=True, reason='', counts=dict(新增=len(added), 删除=0, 变更=0), sheets=[], notes=[],
                    entities=[dict(fx.entity(key=f'Item:{k}', name='</script><b>'), category='武器') for k in added])

    def gather(self, comparison, diffs, journal, retried):
        board = Board()
        for e in diffs.get('装备', {}).get('entities', []) if self.tasks else []:
            board.add('待拍', e['key'], '=1+1', [e], '没有图', '拍')
        return dict(tasks=list(board.tasks.values()), closed=[], outside=[], failed={}, records={}, liveAsOf='2026-12-27', liveSource='x',
                    unlinkedText={})

    def main(self, *args):
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
            code = workbench.main(['--config', str(self.root / 'config.json'), *args])
        return code, out.getvalue()

    def go(self, *args):
        self.calls.clear()
        return self.main('run', '--old', '旧', '--new', '新', *args)

    def test_run_resume_and_partial_failure(self):
        self.broken = {'NPC'}
        code, out = self.go()
        self.assertEqual(code, workbench.PARTIAL)
        self.assertIn('差分·NPC失败', out)
        self.assertEqual(len(self.calls), 6)  # 一个领域失败，其余照常
        self.tasks = []
        self.assertNotIn('已销账', self.go()[1])  # 没跑全时不销账
        self.assertEqual(self.calls, ['NPC'])  # 只补失败的那一步
        self.broken = set()
        code, out = self.go()
        self.assertEqual((code, self.calls), (workbench.OK, ['NPC']))
        self.assertIn('已销账', out)
        self.go()
        self.assertEqual(self.calls, [])
        self.go('--fresh')
        self.assertEqual(len(self.calls), 6)

    def test_dry_run_writes_nothing(self):
        before = fx.snapshot(self.root)
        code, out = self.go('--dry-run')
        self.assertEqual((code, fx.snapshot(self.root)), (workbench.OK, before))
        self.assertFalse((self.root / 'runs').exists())
        self.assertIn('待拍　1', out)

    def test_only_and_bad_arguments(self):
        self.go('--only', '装备，家具')
        self.assertEqual(self.calls, ['装备', '家具'])
        self.assertEqual(self.go('--only', '坐骑')[0], workbench.ERROR)
        self.assertEqual(self.main('run', '--old', '新', '--new', '旧')[0], workbench.ERROR)
        self.assertEqual(self.main('run', '--old', '没有', '--new', '新')[0], workbench.ERROR)

    def test_ignore_status_and_outputs(self):
        self.go()
        folder, = (p for p in (self.root / 'runs').iterdir() if p.is_dir())
        number = json.loads((folder / 'tasks.json').read_text(encoding='utf-8'))[0]['id']
        self.assertEqual(self.main('ignore', number, '--note', '不拍')[0], workbench.OK)
        self.assertIn('待拍　0', self.go()[1])
        self.assertIn('已忽略 1', self.main('status')[1])
        self.main('ignore', number, '--undo')
        self.assertIn('待拍　1', self.go()[1])
        sheet = (folder / 'tasks.csv').read_bytes()
        self.assertTrue(sheet.startswith(b'\xef\xbb\xbf'))
        self.assertIn("'=1+1", sheet.decode('utf-8-sig'))
        page = (folder / 'report.html').read_text(encoding='utf-8')
        data = re.search(r'<script type="application/json" id="data">(.*?)</script>', page, re.S)[1]
        self.assertEqual(json.loads(data)['diffs'][0]['entities'][0][3], '</script><b>')

    def test_latest_older_baseline_is_the_default(self):
        config = dict(datasets={'留底2026.01.01': {}, '留底2026.03.01': {}, '留底2026.02.01': {}})
        self.assertEqual(workbench.pick_old(config, argparse.Namespace(build='2026.03.01')), '留底2026.02.01')
        with self.assertRaises(workbench.WorkbenchError):
            workbench.pick_old(config, argparse.Namespace(build='2025.01.01'))

    def test_spreadsheet_formula_guard(self):
        self.assertEqual([report.guard(v) for v in ('=1', '+1', '甲', 3)], ["'=1", "'+1", '甲', '3'])
