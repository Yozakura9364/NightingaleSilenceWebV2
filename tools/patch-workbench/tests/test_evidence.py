import tempfile
import unittest
from pathlib import Path

from patchwb import crosscheck
from patchwb.engine import Journal
from patchwb.evidence import Shoot, file_key, tidy


class ShootTest(unittest.TestCase):
    """替掉 FlowShoot 路由和 ShootDelta，只看取证结果怎么复用和重试。"""

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.image = self.root / 'a.png'
        self.image.write_bytes(b'x')
        self.checked, self.status = [], 'ok'
        test = self

        class Delta:
            @staticmethod
            def evidence(file):
                test.checked.append(file)
                return dict(file=file, status=test.status)

            @staticmethod
            def classify(row):
                return '已有成图'

        class Routes:
            @staticmethod
            def _jobs(pipeline, jobs):
                for job in jobs:
                    yield job, dict(refs=[str(test.image)]), dict(route='r', intake=True), job['members']
        self.shoot = Shoot.__new__(Shoot)
        self.shoot.delta, self.shoot.routes, self.shoot.p, self.shoot.items = Delta, Routes, None, {}
        self.shoot.jobs = {'furniture|5': dict(key='furniture|5', family='furniture', category='furniture', id=5, members=[5, 6])}

    def records(self):
        journal = Journal(self.root / 'e.jsonl')
        return self.shoot.records({'furniture|5': dict(items=[5], appearance=False)}, journal, None)

    def test_group_shares_result_and_unchanged_files_are_not_reread(self):
        found, failed = self.records()
        self.assertEqual((set(found), failed), ({'furniture|5', 'furniture|6'}, {}))
        self.records()
        self.assertEqual(len(self.checked), 1)
        self.image.write_bytes(b'xy')
        self.records()
        self.assertEqual(len(self.checked), 2)

    def test_bad_image_verdicts_are_not_remembered(self):
        self.status = 'invalid'
        self.assertEqual(self.records()[0]['furniture|5']['refs'][0]['status'], 'invalid')
        self.status = 'ok'
        self.assertEqual(self.records()[0]['furniture|5']['refs'][0]['status'], 'ok')


class HelperTest(unittest.TestCase):
    def test_names_and_lines(self):
        self.assertEqual(file_key('D:/x/abc_d.webp'), 'Abc d.webp')
        self.assertEqual(tidy('(-敏菲利亚-)你好， {48}世界'), '你好，世界')

    def test_disagreement_with_item_diff_is_reported(self):
        row = {'表': 'Item', 'key': '5'}
        theirs = {'新增物品': [], '占位填充': [row, {'表': 'Glasses', 'key': '9'}], '删除物品': [], '名称变更': []}
        self.assertEqual({c['result'] for c in crosscheck.compare_items(theirs, dict(新增={5}, 删除=set(), 变更=set()))}, {'一致'})
        bad = crosscheck.compare_items(theirs, dict(新增={5, 6}, 删除=set(), 变更=set()))
        self.assertEqual((bad[0]['result'], '[6]' in bad[0]['detail']), ('不一致', True))
