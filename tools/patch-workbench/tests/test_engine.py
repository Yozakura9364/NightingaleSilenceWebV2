import multiprocessing
import sqlite3
import tempfile
import unittest
from pathlib import Path

from patchwb.engine import Journal, Ledger, Run
from patchwb.util import WorkbenchError, Writer, query, retry, run_lock

from . import fixtures as fx


def hold(path, ready, leave):
    with run_lock(path):
        ready.set()
        leave.wait(20)


class EngineTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)

    def run_(self, **more):
        return Run(self.root / 'r', 'id', log=lambda text: None, **more)

    def test_finished_steps_are_reused_until_key_or_output_changes(self):
        calls = []

        def step(run, key):
            return run.step('差分', key, lambda: calls.append(key) or dict(n=len(calls)), 'a.json')
        self.assertEqual(step(self.run_(), 'k1'), dict(n=1))
        self.assertEqual(step(self.run_(), 'k1'), dict(n=1))
        self.assertEqual(calls, ['k1'])
        step(self.run_(), 'k2')
        (self.root / 'r/a.json').write_text('{}', encoding='utf-8')
        step(self.run_(), 'k2')
        step(self.run_(fresh=True), 'k2')
        self.assertEqual(calls, ['k1', 'k2', 'k2', 'k2'])

    def test_interrupted_run_resumes_after_last_finished_step(self):
        def killed():
            raise KeyboardInterrupt
        run = self.run_()
        run.step('一', 'k', lambda: 1, '1.json')
        with self.assertRaises(KeyboardInterrupt):
            run.step('二', 'k', killed, '2.json')
        again, calls = self.run_(), []
        self.assertEqual(again.state['steps']['二']['status'], '中断')
        again.step('一', 'k', lambda: calls.append(1), '1.json')
        again.step('二', 'k', lambda: calls.append(2), '2.json')
        self.assertEqual(calls, [2])

    def test_transient_errors_retry_and_permanent_ones_do_not(self):
        waits, tries = [], []

        def busy():
            tries.append(1)
            if len(tries) < 3:
                raise sqlite3.OperationalError('database is locked')
            return 'ok'
        self.assertEqual(retry(busy, sleep=waits.append), 'ok')
        self.assertEqual(waits, [0.4, 0.8])
        tries.clear()

        def broken():
            tries.append(1)
            raise WorkbenchError('坏数据')
        with self.assertRaises(WorkbenchError):
            retry(broken, sleep=waits.append)
        self.assertEqual(len(tries), 1)

    def test_step_records_retries(self):
        tries = []

        def busy():
            tries.append(1)
            if len(tries) == 1:
                raise PermissionError('占用')
            return {}
        run = self.run_()
        run.step('一', 'k', busy, '1.json')
        step = run.state['steps']['一']
        self.assertEqual((step['attempts'], len(step['retries']), step['status']), (2, 1, '完成'))

    def test_preview_writes_nothing(self):
        self.run_().step('一', 'k', lambda: dict(n=1), '1.json')
        before = fx.snapshot(self.root)
        run = self.run_(write=False)
        self.assertEqual(run.step('一', 'k', lambda: dict(n=9), '1.json'), dict(n=1))
        self.assertEqual(run.step('二', 'k', lambda: dict(n=2), '2.json'), dict(n=2))
        Journal(self.root / 'r/e.jsonl', write=False).put('a', 'm', 1)
        self.assertEqual(fx.snapshot(self.root), before)

    def test_journal_survives_a_torn_last_line(self):
        path = self.root / 'e.jsonl'
        journal = Journal(path)
        journal.put('a', 'm', dict(x='甲'))
        journal.put('b', 'm', 2)
        path.write_bytes(path.read_bytes()[:-6])
        journal = Journal(path)
        self.assertEqual((journal.get('a', 'm'), journal.get('b', 'm')), (dict(x='甲'), None))
        journal.put('b', 'm', 3)
        journal = Journal(path)
        self.assertEqual((journal.get('a', 'm'), journal.get('b', 'm'), journal.get('a', '换了文件')), (dict(x='甲'), 3, None))

    def test_writer_stays_inside_its_folder(self):
        for name in ('../x', str(self.root.parent / 'x'), 'a/../../x'):
            with self.assertRaisesRegex(WorkbenchError, '拒绝'):
                Writer(self.root / 'r').text(name, '')

    def test_live_wal_database_is_read_without_touching_its_files(self):
        path = self.root / 'q.sqlite'
        writer = sqlite3.connect(path)
        self.addCleanup(writer.close)
        writer.execute('PRAGMA journal_mode=WAL')
        writer.execute('CREATE TABLE t (n)')
        writer.execute('INSERT INTO t VALUES (1)')
        writer.commit()

        def state():
            return {p.name: (p.stat().st_size, p.stat().st_mtime_ns) for p in self.root.iterdir()}
        before = state()
        self.assertEqual(query(path, 'SELECT n FROM t'), [(1,)])  # 已提交但还在 WAL 里的数据也要读到
        self.assertEqual(state(), before)
        writer.execute('INSERT INTO t VALUES (2)')
        writer.commit()
        self.assertEqual(query(path, 'SELECT count(*) FROM t'), [(2,)])

    def test_second_process_is_refused_and_lock_is_released(self):
        lock, context = self.root / '.lock', multiprocessing.get_context('spawn')
        ready, leave = context.Event(), context.Event()
        other = context.Process(target=hold, args=(lock, ready, leave))
        other.start()
        self.assertTrue(ready.wait(20))
        with self.assertRaisesRegex(WorkbenchError, '正在另一个窗口'):
            with run_lock(lock):
                pass
        other.terminate()  # 被强行结束也要能重新拿到锁
        other.join()
        with run_lock(lock):
            pass

    def test_ledger_closes_reopens_and_ignores(self):
        task = dict(id='a1', list='待拍', title='甲')
        ledger = Ledger(Writer(self.root))
        ledger.update('r1', [dict(task)], True)
        self.assertEqual(ledger.update('r1', [], False), [])  # 有领域没跑成，不能销账
        ledger.update('r2', [dict(task)], True)
        self.assertEqual(ledger.update('r1', [], True), [])  # 另一组版本还挂着同一条
        self.assertEqual([r['id'] for r in ledger.update('r2', [], True)], ['a1'])
        back = dict(task)
        Ledger(Writer(self.root)).update('r1', [back], True)
        self.assertFalse(back['fresh'])
        ledger = Ledger(Writer(self.root))
        self.assertEqual(ledger.data['tasks']['a1']['status'], '未完成')
        ledger.ignore('a1', '不拍')
        kept = dict(task)
        ledger.update('r1', [kept], True)
        self.assertEqual(kept['ignored'], '不拍')
        with self.assertRaises(WorkbenchError):
            ledger.ignore('zz', '')
