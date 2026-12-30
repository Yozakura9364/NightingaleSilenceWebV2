"""用现有工具对同一组数据再算一遍，互相核对。两个工具都只支持冻结批次。"""
from __future__ import annotations

import json
import subprocess
import sys
from argparse import Namespace
from pathlib import Path

from .util import WorkbenchError


def check(name, passed, detail):
    return dict(name=name, result='一致' if passed else '不一致', detail=detail)


def item_diff(comparison, diffs, folder):
    """diff_game_update.py：物品新增、占位填充和改名的编号要逐个相同。"""
    config, report = comparison.config, Path(folder) / 'diff_game_update.json'
    command = [sys.executable, '-X', 'utf8', '-B', config['itemDiff'],
               '--old', str(comparison.old.root / 'csv' / comparison.old.language),
               '--new', str(comparison.new.root / 'csv' / comparison.new.language), '--report', str(report)]
    done = subprocess.run(command, capture_output=True, encoding='utf-8', errors='replace', timeout=300)
    if done.returncode not in (0, 1, 2) or not report.is_file():
        raise WorkbenchError(f'diff_game_update 没有跑成：{(done.stderr or done.stdout)[-300:]}')
    theirs = json.loads(report.read_text(encoding='utf-8'))
    rows = [e for e in diffs['文本']['entities'] if e['sheet'] == 'item' and e['fields'][0]['name'] == 'Name']
    mine = {kind: {int(e['row']) for e in rows if e['kind'] == kind} for kind in ('新增', '删除', '变更')}
    return compare_items(theirs, mine)


def item_ids(rows):
    return {int(row['key']) for row in rows or [] if row['表'] == 'Item'}


def compare_items(theirs, mine):
    out = []
    for label, keys, ours in (('新增与启用', ('新增物品', '占位填充'), mine['新增']), ('删除', ('删除物品',), mine['删除']),
                              ('改名', ('名称变更',), mine['变更'])):
        other = set().union(*(item_ids(theirs.get(k)) for k in keys))
        extra, less = sorted(ours - other), sorted(other - ours)
        out.append(check(f'物品{label} · diff_game_update', not extra and not less,
                         f'本工具 {len(ours)}，对方 {len(other)}' + (f'，只有本工具有 {extra[:8]}' if extra else '')
                         + (f'，只有对方有 {less[:8]}' if less else '')))
    return out


def shoot_delta(comparison, diffs, records):
    """ShootDelta：同两版的启用物品和每个拍摄任务的判断要相同。"""
    config, delta = comparison.config, comparison.shoot
    try:
        plan = delta.plan(Namespace(pipeline=Path(config['flowshootPipeline']), old=comparison.old.build,
                                    new=comparison.new.build, patch=None))
    except (ValueError, StopIteration) as error:
        return [dict(name='ShootDelta', result='不适用', detail=f'它的批次库里没有这两版：{error}')]
    items = {e['item'] for name in ('装备', '家具') for e in diffs[name]['entities'] if e.get('item') and e['kind'] == '新增'}
    theirs = {int(i) for i in plan['items']['active']}
    out = [check('启用物品 · ShootDelta', items <= theirs, f'本工具的装备和家具 {len(items)} 件都在它的 {len(theirs)} 件启用物品里'
                 if items <= theirs else f'它没有 {sorted(items - theirs)[:8]}')]
    known = {r['key']: r['action'] for r in plan['checked'] if r['primary']}
    common = [k for k in known if k in records]
    differ = [f'{records[k]["name"]}：本工具“{records[k]["action"]}”，它“{known[k]}”' for k in common if known[k] != records[k]['action']]
    missing = [k for k in known if k not in records]
    out.append(check('拍摄任务判断 · ShootDelta', not differ, f'共同任务 {len(common)} 个' + (f'，不同 {len(differ)} 个：{"、".join(differ[:5])}' if differ else '，判断全部相同')
                     + (f'；它另有 {len(missing)} 个只因快照变化列入的任务' if missing else '')))
    return out


def run(comparison, diffs, records, folder):
    if comparison.new.family != 'csv':
        return [dict(name='现有工具互核', result='不适用', detail='ShootDelta 和 diff_game_update 只读冻结批次')]
    out = []
    if diffs.get('文本', {}).get('comparable'):
        out += item_diff(comparison, diffs, folder)
    if diffs.get('装备', {}).get('comparable') and diffs.get('家具', {}).get('comparable'):
        out += shoot_delta(comparison, diffs, records)
    return out
