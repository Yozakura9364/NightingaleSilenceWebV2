"""FF14 版本更新工作台。只读取现有数据，只往自己的 runs/ 和 baselines/ 写。"""
from __future__ import annotations

import argparse
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from patchwb import crosscheck, report  # noqa: E402
from patchwb.domains import DOMAINS, Comparison, overview  # noqa: E402
from patchwb.domains import run as compare  # noqa: E402
from patchwb.engine import Journal, Ledger, Run, code_mark, now, run_lock  # noqa: E402
from patchwb.evidence import Live, input_marks  # noqa: E402
from patchwb.sources import detect, open_dataset, write_baseline  # noqa: E402
from patchwb.tasks import LISTS, gather  # noqa: E402
from patchwb.util import WorkbenchError, Writer, digest, need, read_json, sha256_file, stat_mark  # noqa: E402

FILES = ('python', 'shootDelta', 'itemDiff', 'hairRules', 'sqpackReader', 'zstd', 'voiceIndex', 'voiceQueue', 'voiceReceipts')
FOLDERS = ('android', 'androidData', 'flowshootPipeline', 'batches', 'npcRoot', 'siteAudit')
OK, ERROR, PARTIAL, MISMATCH = 0, 1, 2, 3


def load_config(path):
    path = Path(path)
    need(path.is_file(), f'缺少 {path.name}：把 config.example.json 复制过来，改成本机路径')
    config = read_json(path)
    config.setdefault('repository', str(HERE.parents[1]))
    config['runs'] = str(HERE / config.get('runs', 'runs'))
    config['baselines'] = str(HERE / config.get('baselines', 'baselines'))
    for file in sorted(Path(config['baselines']).glob('*.zip')):
        config['datasets'].setdefault(f'留底{file.stem}', dict(path=str(file), kind='baseline'))
    return config


def pick_old(config, new):
    """没指定旧版时，用早于新版的最近一份留底。"""
    names = sorted((n for n in config['datasets'] if n.startswith('留底')), reverse=True)
    for name in names:
        if name[2:] < str(new.build):
            return name
    raise WorkbenchError(f'没有早于 {new.build} 的留底，请用 --old 指定旧版')


def open_pair(config, args):
    new = open_dataset(config, args.new)
    old = open_dataset(config, args.old or pick_old(config, new))
    for dataset in (old, new):
        need(dataset.build, f'“{dataset.label}”读不出构建号，请在配置里写明 build')
    if str(old.build)[:2] == str(new.build)[:2] == '20':
        need(old.build <= new.build, f'旧版 {old.build} 比新版 {new.build} 还新，--old 和 --new 可能写反了')
    return Comparison(config, old, new)


def about(dataset):
    return dict(label=dataset.label, build=dataset.build, basis=dataset.build_basis, family=dataset.family,
                fingerprint=dataset.fingerprint(), notes=dataset.notes)


def run_name(old, new):
    def short(build):
        return '.'.join(str(build).split('.')[:3])
    return f'{short(old["build"])}-{short(new["build"])}-{digest([old["fingerprint"], new["fingerprint"]])[:8]}'


def tool_marks(config):
    return {name: sha256_file(config[name]) for name in ('shootDelta', 'itemDiff', 'hairRules', 'sqpackReader')}


def execute(config, args, write=True, log=print):
    """一次完整运行，返回 (退出码, 摘要, 结果)。write=False 时什么都不写。"""
    comparison = open_pair(config, args)
    old, new = about(comparison.old), about(comparison.new)
    name = run_name(old, new)
    run = Run(Path(config['runs']) / name, digest([old['fingerprint'], new['fingerprint']]), args.retries, log, write, args.fresh)
    log(f'{old["label"]} {old["build"]} → {new["label"]} {new["build"]}')
    picked = [d for d in DOMAINS if not args.only or d in args.only]
    base = [code_mark(), tool_marks(config), old['fingerprint'], new['fingerprint'], config['headerSources']]
    problems, failures = [*old['notes'], *new['notes']], []

    def attempt(step, *rest, **more):
        """一步失败不拦后面的步骤，记下来，下次运行只补这一步。"""
        try:
            return run.step(step, *rest, **more)
        except Exception as error:
            text = str(error) if isinstance(error, WorkbenchError) else f'{type(error).__name__}: {error}'
            failures.append(step)
            problems.append(f'{step}失败：{text}')
            log(f'失败  {step}：{text}')
            return None

    diffs = {}
    for domain in picked:
        extra = stat_mark(Path(config['androidData']) / 'pages.sqlite') if domain == '发型' else None
        found = attempt(f'差分·{domain}', digest([*base, domain, extra]), lambda d=domain: compare(comparison, d), f'diff/{domain}.json')
        if found:
            diffs[domain] = found
            if not found['comparable']:
                problems.append(f'{domain}没有比较：{found["reason"]}')
    sheets = attempt('差分·全部表', digest([*base, '全部表']), lambda: overview(comparison), 'diff/全部表.json') \
        or dict(changed=[], onlyOld=[], onlyNew=[])

    journal = Journal(run.writer.root / 'evidence.jsonl', write, args.fresh)
    result = attempt('取证与清单', '', lambda: gather(comparison, diffs, journal, lambda n, e: log(f'重试  取证（第 {n} 次失败：{e}）')))
    result = result or dict(tasks=[], closed=[], outside=[], failed={}, records={}, liveAsOf='', liveSource='', unlinkedText={})
    problems += [f'{key}失败：{text}' for key, text in result['failed'].items()]
    failures += list(result['failed'])
    records = result.pop('records')

    checks = []
    if write and set(picked) == set(DOMAINS):
        key = digest([*base, comparison.old.build, comparison.new.build, {k: r['action'] for k, r in records.items()}])
        checks = attempt('现有工具互核', key, lambda: crosscheck.run(comparison, diffs, records, run.writer.root), '互核.json') or []
    problems += [f'互核不一致：{c["name"]}，{c["detail"]}' for c in checks if c['result'] == '不一致']
    attempt('数据源复查', '', lambda: (comparison.old.recheck(), comparison.new.recheck()) and None)

    summary = dict(run=name, at=now(), old=old, new=new, problems=problems, failures=failures, liveAsOf=result['liveAsOf'],
                   liveSource=result['liveSource'], inputs=input_marks(config), only=args.only or [],
                   evidence=dict(reused=journal.hits, checked=journal.added),
                   counts=dict(Counter(t['list'] for t in result['tasks'])))
    code = PARTIAL if failures else MISMATCH if any(c['result'] == '不一致' for c in checks) else OK
    if write:
        ledger = Ledger(Writer(config['runs']))
        summary['finished'] = ledger.update(name, result['tasks'], complete=not failures and not args.only)
        save(run, summary, result, diffs, sheets, checks)
        done = run.state['steps'].values()
        run.state['history'] = [*run.state['history'], dict(
            at=summary['at'], exit=code, reused=sum(s['reused'] for s in done), failed=failures, tasks=summary['counts'])][-30:]
        run.save()
    return code, summary, result


def save(run, summary, result, diffs, sheets, checks):
    writer = run.writer
    writer.json('tasks.json', result['tasks'])
    writer.json('result.json', dict(summary=summary, checks=checks, **{k: v for k, v in result.items() if k != 'tasks'}))
    writer.text('tasks.csv', report.tasks_csv(result['tasks']), 'utf-8-sig')
    writer.text('report.html', report.html(summary, result['tasks'], result, diffs, sheets, checks))


def show(summary, result, log=print):
    log('')
    for name in LISTS:
        rows = [t for t in result['tasks'] if t['list'] == name and not t.get('ignored')]
        log(f'{name}　{len(rows)}')
        for t in rows[:8]:
            log(f'  {t["id"]}  {"" if t["certain"] else "[待确认] "}{t["title"]}：{t["reasons"][0][:90]}')
        if len(rows) > 8:
            log(f'  其余 {len(rows) - 8} 条见报告')
    log(f'已闭环　{len(result["closed"])}　　范围外　{len(result["outside"])}')
    for text in summary['problems']:
        log(f'注意：{text}')


def command_run(config, args):
    if args.dry_run:
        code, summary, result = execute(config, args, write=False)
        show(summary, result)
        print('\n预演结束，没有写任何文件')
        return code
    with run_lock(Path(config['runs']) / '.lock'):
        code, summary, result = execute(config, args)
    show(summary, result)
    for row in summary['finished']:
        print(f'已销账：{row["id"]} {row["title"]}（{row["list"]}）')
    print(f'\n报告：{Path(config["runs"]) / summary["run"] / "report.html"}')
    if code == PARTIAL:
        print('有步骤没跑成，原样再运行一次只会补没完成的部分')
    return code


def command_doctor(config, args):
    bad = 0

    def line(good, name, text):
        nonlocal bad
        bad += not good
        print(f'{"正常" if good else "缺失"}  {name}　{text}')
    for name in FILES:
        line(Path(config.get(name) or '-').is_file(), name, config.get(name))
    for name in FOLDERS:
        line(Path(config.get(name) or '-').is_dir(), name, config.get(name))
    for folder in config['headerSources']:
        line(Path(folder).is_dir(), 'headerSources', folder)
    builds = {}
    for name, spec in config['datasets'].items():
        try:
            dataset = open_dataset(config, name)
            builds[name] = dataset.build
            line(bool(dataset.build), name, f'{detect(spec["path"])}　{dataset.build or "没有构建号，请在配置里写 build"}　可以和同为 {dataset.family} 的数据比较')
        except (WorkbenchError, OSError) as error:
            line(False, name, str(error))
    if Path(config.get('siteAudit') or '-').is_dir():
        live = Live(config)
        days = (datetime.now(timezone.utc) - datetime.fromisoformat(live.as_of.replace('Z', '+00:00'))).days
        line(True, '线上盘点', f'{live.as_of}　{days} 天前，上传和发布状态以它为准')
    client = next((n for n, s in config['datasets'].items() if (Path(s['path']) / 'ffxivgame.ver').is_file()), None)
    if client in builds and not (Path(config['baselines']) / f'{builds[client]}.zip').is_file():
        print(f'提醒  {client} 的当前版本还没有留底，游戏更新后旧数据就没了；运行 baseline --from {client}')
    return ERROR if bad else OK


def command_status(config, args):
    root = Path(config['runs'])
    for folder in sorted(p for p in root.glob('*') if (p / 'state.json').is_file()):
        state = read_json(folder / 'state.json')
        steps = state['steps']
        unfinished = [f'{n}（{s["status"]}）'.replace('进行中', '没跑完') for n, s in steps.items() if s['status'] != '完成']
        last = state['history'][-1] if state['history'] else None
        print(f'{folder.name}　{state["updatedAt"][:16]}　完成 {len(steps) - len(unfinished)}/{len(steps)} 步'
              + (f'　未完成：{"、".join(unfinished)}' if unfinished else '') + ('' if last else '　还没有跑完过'))
    rows = Ledger(Writer(root)).data['tasks'].values()
    opened = [r for r in rows if r['status'] == '未完成']
    counts = Counter(r['list'] for r in opened if not r['ignored'])
    print('　'.join(f'{name} {counts[name]}' for name in LISTS)
          + f'　已忽略 {sum(bool(r["ignored"]) for r in opened)}　已完成 {sum(r["status"] == "已完成" for r in rows)}')
    return OK


def command_baseline(config, args):
    dataset = open_dataset(config, args.source)
    need(dataset.build, '读不出构建号，不能留底')
    relative = f'{dataset.build}.zip'
    writer = Writer(config['baselines'])
    if writer.path(relative).is_file():
        kept = open_dataset(config, f'留底{dataset.build}')
        need(kept.fingerprint() == dataset.fingerprint(), f'{relative} 已存在但内容不同，没有覆盖')
        print(f'已有相同的留底：{relative}')
        return OK
    path = write_baseline(dataset, writer, relative)
    print(f'已留底：{path}（{path.stat().st_size / 1048576:.0f} MB）')
    return OK


def command_ignore(config, args):
    with run_lock(Path(config['runs']) / '.lock'):
        Ledger(Writer(config['runs'])).ignore(args.id, '' if args.undo else args.note)
    print(f'{args.id} {"已恢复" if args.undo else "已忽略"}，下次运行后报告会更新')
    return OK


def parser():
    top = argparse.ArgumentParser(prog='workbench', description='FF14 版本更新工作台')
    top.add_argument('--config', default=str(HERE / 'config.local.json'))
    sub = top.add_subparsers(dest='command', required=True)
    sub.add_parser('doctor', help='检查配置、数据集和线上盘点日期').set_defaults(action=command_doctor)
    p = sub.add_parser('run', help='比较两版并生成清单')
    p.add_argument('--old', help='旧版数据集名或路径；不写就用最近一份留底')
    p.add_argument('--new', default='国服客户端', help='新版数据集名或路径')
    p.add_argument('--only', type=lambda text: text.replace('，', ',').split(','), help='只跑这些领域，逗号分隔')
    p.add_argument('--retries', type=int, default=3, help='每步最多尝试几次')
    p.add_argument('--fresh', action='store_true', help='不沿用旧结果，全部重算')
    p.add_argument('--dry-run', action='store_true', help='只计算并显示结果，不写任何文件')
    p.set_defaults(action=command_run)
    sub.add_parser('status', help='看各次运行和未完成任务').set_defaults(action=command_status)
    p = sub.add_parser('baseline', help='把当前客户端数据留底，给下次更新当旧版')
    p.add_argument('--from', dest='source', default='国服客户端')
    p.set_defaults(action=command_baseline)
    p = sub.add_parser('ignore', help='忽略一条任务')
    p.add_argument('id')
    p.add_argument('--note', default='人工忽略')
    p.add_argument('--undo', action='store_true')
    p.set_defaults(action=command_ignore)
    return top


def main(argv=None):
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, 'reconfigure'):
            stream.reconfigure(encoding='utf-8', errors='replace', line_buffering=True)
    args = parser().parse_args(argv)
    try:
        need(sys.version_info >= (3, 11), '需要 Python 3.11 或更新版本')
        wrong = set(getattr(args, 'only', None) or ()) - set(DOMAINS)
        need(not wrong, f'没有这些领域：{"、".join(wrong)}；可用：{"、".join(DOMAINS)}')
        need(getattr(args, 'retries', 1) >= 1, '--retries 至少是 1')
        return args.action(load_config(args.config), args)
    except WorkbenchError as error:
        print(f'错误：{error}', file=sys.stderr)
        return ERROR
    except KeyboardInterrupt:
        print('已中断，再运行一次会从没完成的步骤继续', file=sys.stderr)
        return 130


if __name__ == '__main__':
    sys.exit(main())
