"""运行台账：每一步按“代码 + 输入”的摘要判断能不能沿用，中断或失败后重跑只补没完成的部分。"""
from __future__ import annotations

import json
import os
import time
from datetime import datetime
from pathlib import Path

from .util import WorkbenchError, digest, need, read_json, retry, run_lock, sha256_file, Writer


def now():
    return datetime.now().astimezone().isoformat(timespec='seconds')


class Journal:
    """逐条追加的取证台账。进程中途被杀，最多丢最后一行。"""

    def __init__(self, path, write=True, fresh=False):
        self.path, self.write, self.rows, self.hits, self.added = Path(path), write, {}, 0, 0
        if self.path.is_file() and not fresh:
            with self.path.open('rb') as handle:
                for line in handle:
                    if not line.endswith(b'\n'):
                        break
                    try:
                        row = json.loads(line)
                        self.rows[row['key']] = row['mark'], row['value']
                    except (ValueError, KeyError):
                        continue

    def get(self, key, mark):
        known = self.rows.get(key)
        if known and known[0] == mark:
            self.hits += 1
            return known[1]
        return None

    def put(self, key, mark, value):
        self.rows[key] = mark, value
        self.added += 1
        if not self.write:
            return
        self.path.parent.mkdir(parents=True, exist_ok=True)
        line = json.dumps(dict(key=key, mark=mark, value=value), ensure_ascii=False).encode('utf-8') + b'\n'
        with self.path.open('ab+') as handle:
            if handle.tell():  # 上次写到一半被杀时，先换行，免得和残行连在一起
                handle.seek(-1, os.SEEK_END)
                if handle.read(1) != b'\n':
                    line = b'\n' + line
            handle.write(line)


class Run:
    """write=False 是预演：照样计算，能沿用的照样沿用，但一个字节都不写。"""

    def __init__(self, folder, identity, attempts=3, log=print, write=True, fresh=False):
        self.writer, self.attempts, self.log, self.write, self.fresh = Writer(folder), attempts, log, write, fresh
        self.path = self.writer.root / 'state.json'
        self.state = read_json(self.path) if self.path.is_file() else dict(schema=1, identity=identity, steps={}, history=[])
        need(self.state['identity'] == identity, '这个运行目录属于另一组数据')

    def save(self):
        if not self.write:
            return
        self.state['updatedAt'] = now()
        self.writer.json('state.json', self.state)

    def reusable(self, name, key):
        old = self.state['steps'].get(name)
        if self.fresh or not old or old['status'] != '完成' or old['key'] != key or not old['outputs']:
            return False
        return all((self.writer.root / file).is_file() and sha256_file(self.writer.root / file) == value
                   for file, value in old['outputs'].items())

    def step(self, name, key, action, output=None):
        """执行一步并返回它的结果。output 是 JSON 文件名；没有 output 的步骤每次都执行。"""
        if output and self.reusable(name, key):
            self.state['steps'][name]['reused'] = True
            self.save()
            self.log(f'沿用  {name}')
            return read_json(self.writer.root / output)
        record = dict(status='进行中', key=key, startedAt=now(), attempts=0, retries=[], outputs={}, reused=False)
        self.state['steps'][name] = record
        self.save()
        started = time.perf_counter()

        def attempt():
            record['attempts'] += 1
            return action()

        def note(number, error):
            record['retries'].append(f'{type(error).__name__}: {error}'[:200])
            self.log(f'重试  {name}（第 {number} 次失败：{error}）')
            self.save()
        try:
            result = retry(attempt, self.attempts, on_retry=note)
            if output and self.write:
                self.writer.json(output, result)
                record['outputs'][output] = sha256_file(self.writer.root / output)
            record['status'] = '完成'
        except KeyboardInterrupt:
            record['status'] = '中断'
            raise
        except Exception as error:
            record['status'] = '失败'
            record['error'] = str(error) if isinstance(error, WorkbenchError) else f'{type(error).__name__}: {error}'
            raise
        finally:
            record['seconds'] = round(time.perf_counter() - started, 1)
            self.save()
        self.log(f'完成  {name}（{record["seconds"]} 秒）')
        return result


class Ledger:
    """跨运行的任务台账。同一件事始终是同一个编号；证据显示做完了就自动销账。"""

    def __init__(self, writer):
        self.writer = writer
        path = writer.root / '台账.json'
        self.data = read_json(path) if path.is_file() else dict(schema=1, tasks={})

    def save(self):
        self.writer.json('台账.json', self.data)

    def update(self, run, tasks, complete):
        """complete=False 表示这次有领域没比成，不能把消失的任务当成已完成。"""
        rows, stamp = self.data['tasks'], now()
        current = {t['id'] for t in tasks}
        for task in tasks:
            row = rows.get(task['id'])
            fresh = row is None
            if fresh:
                row = rows[task['id']] = dict(firstSeen=stamp, runs=[], ignored=None)
            elif row['status'] == '已完成':
                row['reopened'] = stamp
            row.update(list=task['list'], title=task['title'], status='未完成', lastSeen=stamp)
            row.pop('closedAt', None)
            if run not in row['runs']:
                row['runs'].append(run)
            task['firstSeen'], task['fresh'], task['ignored'] = row['firstSeen'], fresh, row['ignored']
        finished = []
        if complete:
            for number, row in rows.items():
                if number in current or run not in row['runs']:
                    continue
                row['runs'].remove(run)
                if not row['runs'] and row['status'] == '未完成':
                    row.update(status='已完成', closedAt=stamp)
                    finished.append(dict(id=number, title=row['title'], list=row['list']))
        self.save()
        return finished

    def ignore(self, number, reason):
        need(number in self.data['tasks'], f'台账里没有任务 {number}')
        self.data['tasks'][number]['ignored'] = reason or None
        self.save()


def code_mark():
    folder = Path(__file__).parent
    return digest({p.name: sha256_file(p) for p in sorted(folder.glob('*.py'))})


__all__ = ['Journal', 'Run', 'Ledger', 'run_lock', 'code_mark', 'now']
