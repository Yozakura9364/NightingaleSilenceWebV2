"""把差分和证据合成待办。每个实体都要有去向：进清单、已闭环，或写明为什么不在范围内。"""
from __future__ import annotations

import hashlib
from collections import Counter, defaultdict

from .evidence import PRODUCTS, Live, NpcPhotos, Product, Shoot, Voices, file_key, item_rows, tidy
from .util import WorkbenchError, retry

LISTS = ('待拍', '待修图', '待上传', '待更新页面', '待核对')


def task_id(kind, key):
    """编号只由清单和目标决定，换一次运行、换一版数据，同一件事还是同一个编号。"""
    return hashlib.sha256(f'{kind}|{key}'.encode()).hexdigest()[:10]


class Board:
    def __init__(self):
        self.tasks, self.closed, self.outside = {}, {}, {}
        self.placed = set()

    def add(self, kind, key, title, entities, reason, action, certain=True, **evidence):
        """同一目标只留一条任务，涉及的实体和理由并进去。"""
        assert kind in LISTS
        number = task_id(kind, key)
        task = self.tasks.setdefault(number, dict(id=number, list=kind, key=key, title=title, action=action, certain=certain,
                                                  domains=[], reasons=[], entities=[], evidence={}))
        task['certain'] = task['certain'] or certain
        if reason not in task['reasons']:
            task['reasons'].append(reason)
        seen = {e['key'] for e in task['entities']}
        for e in entities:
            self.placed.add((e['domain'], e['key']))
            if e['domain'] not in task['domains']:
                task['domains'].append(e['domain'])
            if e['key'] not in seen:
                seen.add(e['key'])
                task['entities'].append(dict(key=e['key'], name=e['name'], kind=e['kind'], aspects=e['aspects']))
        for name, value in evidence.items():
            if value:
                known = task['evidence'].setdefault(name, [])
                known += [v for v in (value if isinstance(value, list) else [value]) if v not in known]

    def close(self, e, reason):
        self.placed.add((e['domain'], e['key']))
        row = self.closed.setdefault(f'{e["domain"]}|{e["key"]}', dict(domain=e['domain'], key=e['key'], name=e['name'],
                                                                      kind=e['kind'], reasons=[]))
        if reason not in row['reasons']:
            row['reasons'].append(reason)

    def skip(self, e, reason):
        self.placed.add((e['domain'], e['key']))
        self.outside[f'{e["domain"]}|{e["key"]}'] = dict(domain=e['domain'], key=e['key'], name=e['name'],
                                                         kind=e['kind'], reason=reason)


def jobs_for(e, shoot):
    if e['domain'] == '发型':
        found = [shoot.by_id.get(('hairstyle', e['style']))]
    elif e['key'].startswith('Glasses:'):
        found = [shoot.by_id.get(('glasses', e.get('style')))]
    elif e['key'].startswith('Ornament:'):
        found = [shoot.by_id.get(('ornament', e['row']))]
    elif e['domain'] == '家具':
        found = [shoot.by_id.get(('furniture', e['item']))]
    else:
        found = [j for j in shoot.by_item.get(e['item'], []) if j['category'] not in ('furniture', 'hairstyle')]
    return [j for j in found if j]


def link(entities, shoot):
    """{任务键: 涉及的变化}。同模型的多件装备会落到同一个拍摄任务，天然去重。"""
    wanted, owners, orphans = {}, defaultdict(list), []
    for e in entities:
        jobs = jobs_for(e, shoot)
        if not jobs:
            orphans.append(e)
        for job in jobs:
            change = wanted.setdefault(job['key'], dict(items=[], appearance=False))
            if e.get('item') and e['item'] not in change['items']:
                change['items'].append(e['item'])
            change['appearance'] |= e['kind'] == '变更' and '外观' in e['aspects']
            owners[job['key']].append(e)
    for change in wanted.values():
        change['items'].sort()
    return wanted, owners, orphans


def good(files):
    return [f['file'] for f in files if f['status'] == 'ok']


def live_images(live, job, record, item_names):
    """线上配图：先看目录登记的图，再看本地成图同名文件，最后按名字找。"""
    found = [i for entry in live.entries.get((job['family'], job['id']), []) for i in [entry['image'], *entry['covers']]
             if live.has_image(i)]
    found += [f['file'] for f in record['refs'] if live.has_image(f['file'])]
    if not found:
        for name in item_names:
            found += live.words.get(name, [])[:3]
    return list(dict.fromkeys(file_key(f) for f in found))


def picture(board, live, job, record, group):
    title = f'{record["name"] or group[0]["name"]}（{record["family"]} {record["id"]}）'
    names = [n for n in dict.fromkeys([record['name'], *(e['name'] for e in group)]) if n]
    refs, raw, post = good(record['refs']), good(record['raw']), good(record['post'])
    if job['category'] == 'furniture':
        online = [f'Data:Furniture/实拍.json 含 {job["id"]}'] if job['id'] in live.photos else []
    else:
        online = live_images(live, job, record, names)
    broken = [f'{f["file"]}：{f["status"]}' for k in ('raw', 'post', 'refs') for f in record[k] if f['status'] != 'ok']
    local = dict(成图=refs, 原片=raw, 处理稿=post, 线上=online, 图片异常=broken)
    new = all(e['kind'] == '新增' for e in group)
    if all(e['kind'] == '删除' for e in group):
        for e in group:
            board.close(e, '已从游戏数据移除，不再安排拍摄；现有图片保留')
        return
    if record['unsafe']:
        board.add('待核对', job['key'], title, group, '；'.join(record['unsafe']), '先核对拍摄任务的身份，再决定要不要拍', **local)
    elif record['changed']:
        board.add('待核对', job['key'], title, group, '模型、染色槽或部位变了，手上的图可能是旧外观', '对照新版外观，旧图不符就补拍', **local)
    elif refs and online:
        for e in group:
            board.close(e, '本地有成图，线上也有图')
    elif refs:
        board.add('待上传', job['key'], title, group, f'本地成图可用，{live.as_of[:10]} 的线上盘点里没有', '上传成图', **local)
    elif raw or post:
        board.add('待修图', job['key'], title, group, '有处理稿，缺成图' if post else '有原片，缺成图', '处理原片并出成图', **local)
    elif online:
        for e in group:
            board.close(e, '线上已有图，本地没找到对应成图文件')
    else:
        reason = f'本地没有原片、处理稿和成图，{live.as_of[:10]} 的线上盘点里也没有'
        known = record['can_receive'] or not record['note']
        board.add('待拍', job['key'], title, group, reason + ('' if known else f'；拍摄流程备注：{record["note"]}'),
                  '安排拍摄' if new else '补拍', certain=known, **local)


def page(board, live, job, group):
    """线上页面是否已经是新版名字、有没有页、有没有挂图。"""
    family, number = job['family'], job['id']
    root = f'Data:{family.capitalize()}'
    detail = f'{root}/{number}.json'
    entries = live.entries.get((family, number), [])
    if detail not in live.pages:
        board.add('待更新页面', detail, detail, group, '线上没有这一页', '生成并发布页面')
    if family in {f for f, _ in live.entries} and not entries:
        board.add('待更新页面', f'{root}/目录.json', f'{root}/目录.json', group, '线上目录缺这一条', '重新生成目录并发布')
    for e in group:
        if e['kind'] == '删除':
            board.add('待更新页面', detail, detail, [e], '物品已从游戏数据移除', '确认页面是否要标注下架', certain=False)
            continue
        names = live.names.get(e.get('item'), {})
        stale = {t: n for t, n in names.items() if n != e['name']}
        aliases = {n for entry in entries for n in [entry['name'], *entry['aliases']]}
        stale.update({x['title']: x['name'] for x in entries if e.get('oldName') and x['name'] == e['oldName'] != e['name']})
        if stale:
            for title, name in stale.items():
                old = live.retired(title)
                board.add('待更新页面', title, title, [e], f'线上还是“{name}”，新版是“{e["name"]}”' + ('；目录已拆分，这页可能是遗留页' if old else ''),
                          '确认这页还有没有人用，再决定更新或删除' if old else '用新版数据重新生成并发布', certain=not old)
        elif names or e['name'] in aliases:
            board.close(e, '线上名称已是新版')
        elif e.get('oldName') and e['oldName'] in aliases and e['oldName'] != e['name']:
            board.add('待更新页面', entries[0]['title'], entries[0]['title'], [e],
                      f'线上还是“{e["oldName"]}”，新版是“{e["name"]}”', '用新版数据重新生成并发布')
        elif detail in live.pages:
            board.add('待更新页面', detail, detail, [e], '页面在，但盘点没收录正文，看不到名称是不是新版', '打开页面核对一次', certain=False)
        if '属性' in e['aspects']:
            board.add('待更新页面', f'{root}/悬浮', f'{root}/悬浮', [e], '物品属性变了，悬浮说明可能过期', '重新生成悬浮数据并比对', certain=False)
    for entry in entries:
        if not entry['image'] and not entry['covers'] and live.covers_used(family):
            names = {n for e in group for n in (e['name'], e.get('oldName')) if n}
            ready = sorted({i for n in names for i in live.words.get(n, [])})
            board.add('待更新页面', entry['title'], entry['title'], group,
                      '线上目录这一条没有挂图' + (f'，但线上有 {len(ready)} 张同名图' if ready else ''),
                      '把已有的图挂到条目上' if ready else '图片上传后补上配图', 线上图片=ready[:6])


def npc_tasks(board, live, photos, entities):
    for e in entities:
        key = e['key']
        if e['category'] == '战斗名称':
            old = [entry for entry in live.npc.values() if e['oldName'] and e['oldName'] in (entry['name'], *entry['aliases'])]
            if e['kind'] == '变更' and old:
                for title in {entry['title'] for entry in old}:
                    board.add('待更新页面', title, title, [e], f'战斗名称“{e["oldName"]}”改为“{e["name"]}”，线上有同名条目',
                              '核对是不是同一个 NPC 再改名', certain=False)
            else:
                board.skip(e, '战斗名称没有对应的 NPC 页面')
            continue
        entry = live.npc.get(key)
        if '外观' in e['aspects'] and e.get('appearance'):
            npc_picture(board, live, photos, e, key)
        elif '外观' in e['aspects']:
            board.close(e, '新版里外观被清空，不再安排拍摄')
        if e['category'] == '非人形' and not entry:
            continue
        if entry and e['name'] not in (entry['name'], '无名', *entry['aliases']):
            board.add('待更新页面', entry['title'], entry['title'], [e], f'线上还是“{entry["name"]}”，新版是“{e["name"]}”',
                      '用新版数据重新生成并发布')
        elif entry:
            board.close(e, '线上 NPC 目录已是新版名称')
        elif e['category'] == '人形':
            board.add('待更新页面', 'Data:Npc/目录', 'Data:Npc/目录', [e], '线上 NPC 目录缺这个编号', '生成 NPC 条目并发布')
        else:
            board.skip(e, '只有名称或称号变化，没有可比较的外观，线上也没有条目')


def npc_picture(board, live, photos, e, key):
    if e['category'] == '非人形':
        board.skip(e, '非人形模型，不在现有人形拍摄范围内')
        return
    owner, basis = photos.owner.get(key), '现行索引登记了这个编号'
    if owner and photos.build < photos.comparison.new.build and e['kind'] == '变更':
        owner = None
    if not owner:
        owner, basis = photos.looks.get(e['appearance']), '和已拍编号外观完全相同'
    row = photos.rows.get(owner) if owner else None
    title = f'{e["name"]}（{key}）'
    if not row:
        board.add('待拍', f'npc|{key}', title, [e], '人形索引里没有这个外观', '拍摄 NPC')
        return
    photo, raw, online = photos.photo(row), photos.raw(row), live.npc_images.get(owner)
    files = dict(成图=photo, 原片=raw, 线上=online)
    if photo and online:
        board.close(e, f'{basis}（{owner}），成片已上传')
    elif photo:
        board.add('待上传', f'npc|{owner}', f'{row["国服名称"]}（{owner}）', [e], f'成片可用，{live.as_of[:10]} 的线上盘点里没有', '上传成片', **files)
    elif raw:
        board.add('待修图', f'npc|{owner}', f'{row["国服名称"]}（{owner}）', [e], '有原片，缺成片', '处理原片并出成图', **files)
    else:
        reason = '索引写着已拍，但成片和原片文件都找不到' if row['状态'] == '已拍' else f'索引状态：{row["状态"]}。{row["说明"]}'
        board.add('待拍', f'npc|{owner}', f'{row["国服名称"]}（{owner}）', [e], reason, '补拍 NPC', **files)


def voice_tasks(board, voices, entities):
    for e in entities:
        refs = voices.refs(*e['key'].split('#', 1)) if e['category'] == '语音表' else [e['key']]
        lines = [(ref, voices.line(ref)) for ref in refs]
        if not refs:
            board.add('待核对', f'voice|{e["key"]}', e['name'], [e], '语音索引里没有引用这一行', '重建语音索引后再看')
        for ref, line in lines:
            if e['kind'] == '删除':
                board.close(e, '台词已从游戏数据移除，已上传的录音保留')
                continue
            if line is None:
                board.add('待上传', f'voice|{ref}', e['name'][:60], [e], '语音索引里没有这一句', '先用语音库工具提取入库，再上传',
                          客户端音频=e.get('audio'))
                continue
            missing = [lang for lang, status in line['audio'].items() if status == '未检出录音']
            if line['pending']:
                board.add('待上传', f'voice|{ref}', e['name'][:60], [e], f'{len(line["pending"])} 条录音还没有上传回执',
                          '上传录音', 录音=line['pending'][:12])
            elif not line['clips']:
                board.close(e, '索引里没有这一句的录音')
            if '台词' not in e['aspects']:
                board.close(e, '录音已全部上传并核验')
                continue
            fresh = tidy(line['text'].get('chs')) == tidy(e['name'])
            pages = voices.pages(ref)
            if not fresh:
                board.add('待更新页面', 'Data:Voice', 'Data:Voice 台词页', [e], '语音索引里的台词还是旧文本', '重建语音索引并发布台词页')
            elif pages:
                board.close(e, f'索引台词已是新版，人物页有发布回执（{max(pages.values())[:10]}）')
            else:
                board.add('待更新页面', 'Data:Voice', 'Data:Voice 台词页', [e],
                          '索引台词已是新版，但这句没有定到人物，查不到对应的页面回执', '核对这句台词显示在哪一页', certain=False)
            if missing:
                board.close(e, f'{"、".join(missing)} 没有录音')


def product_tasks(board, repository, entities):
    """V2 网站的数据产物：按新名字在不在产物里判断要不要重新生成。"""
    used = set()
    for spec in PRODUCTS:
        product = Product(repository, spec)
        rows = [e for e in entities if product.uses(e['sheet']) and
                e['fields'][0]['name'] in ('Name', 'Singular', 'Text') and e['aspects'] != ['仅控制符']]
        if spec.get('only'):
            rows = [e for e in rows if e['sheet'] != 'item' or e['scope'] == spec['only']]
        if not rows:
            continue
        used.update(e['key'] for e in rows)
        if not product.exists:
            board.add('待更新页面', f'V2|{spec["name"]}', f'V2 {spec["name"]}', rows, '产物不存在', spec['command'], 文件=spec['path'])
            continue
        for e in rows:
            name = (e['fields'][0]['new'] or '').strip()
            if not name:
                board.close(e, f'V2 {spec["name"]}：名称已清空')
            elif name in product.words:
                board.close(e, f'V2 {spec["name"]}已含新版名称')
            elif e['fields'][0]['name'] == 'Singular':
                continue
            else:
                old = (e['fields'][0]['old'] or '').strip()
                reason = '产物里还是旧名称' if old and old in product.words else '产物里没有新名称'
                board.add('待更新页面', f'V2|{spec["name"]}', f'V2 {spec["name"]}', [e], reason, spec['command'], 文件=spec['path'])
    return used


def modelless(e):
    """职业之证这类物品有装备槽位，但没有外观模型。"""
    return e['domain'] == '装备' and e.get('model') == '0,0,0,0' and e.get('sub') == '0,0,0,0'


def visual_tasks(board, live, comparison, entities, journal, report, records, failed):
    """装备、发型、家具：先找到拍摄任务，再按图片走到哪一步分清单。"""
    shoot, visual = Shoot(comparison.config, comparison.shoot, item_rows(comparison)), []
    for e in entities:
        if modelless(e):
            board.skip(e, '没有外观模型，不需要拍摄')
        else:
            visual.append(e)
    wanted, owners, orphans = link(visual, shoot)
    good_records, bad = shoot.records(wanted, journal, report)
    records.update(good_records)
    failed.update(bad)
    for key, group in owners.items():
        job = shoot.jobs[key]
        if key in records:
            picture(board, live, job, records[key], group)
        else:
            failed.setdefault(key, '拍摄流程没有返回')
            board.add('待核对', key, job.get('name') or key, group, f'取证失败：{failed[key]}', '重新运行会再试一次')
        page(board, live, job, group)
    for e in orphans:
        if e['kind'] == '删除':
            board.close(e, '已从游戏数据移除，站点也没有登记')
        else:
            board.add('待更新页面', f'站点数据库|{e["category"]}', f'站点数据库 {e["category"]}', [e],
                      '站点数据库还没有登记，拍摄任务也因此没有生成', '先用新版批次更新站点数据库，再重跑本工具')


def text_tasks(board, repository, entities, scope):
    for e in entities:
        e['scope'] = scope.get(str(e['row'])) if e['sheet'] == 'item' else None
    used = product_tasks(board, repository, entities)
    for e in entities:
        if ('文本', e['key']) not in board.placed:
            board.skip(e, '没有登记过使用这段文本的页面')
    return dict(Counter(e['sheet'] for e in entities if e['key'] not in used).most_common())


def gather(comparison, diffs, journal, report):
    """返回清单。diffs 是各领域差分结果；某个领域取证失败只影响它自己。"""
    config, board, live = comparison.config, Board(), Live(comparison.config)
    entities = {name: d['entities'] for name, d in diffs.items()}
    records, failed = {}, {}

    def part(name, group, action):
        if not group:
            return None
        try:
            return retry(action, on_retry=report)
        except Exception as error:
            failed[name] = str(error) if isinstance(error, WorkbenchError) else f'{type(error).__name__}: {error}'[:300]
            for e in group:
                if (e['domain'], e['key']) not in board.placed:
                    board.add('待核对', f'{e["domain"]}|{e["key"]}', e['name'], [e], f'取证失败：{failed[name]}', '重新运行会再试一次')

    visual = [e for name in ('装备', '发型', '家具') for e in entities.get(name, [])]
    part('图片取证', visual, lambda: visual_tasks(board, live, comparison, visual, journal, report, records, failed))
    npcs, lines, text = (entities.get(name, []) for name in ('NPC', '语音', '文本'))
    part('NPC 取证', npcs, lambda: npc_tasks(board, live, NpcPhotos(config, comparison), npcs))
    part('语音取证', lines, lambda: voice_tasks(board, Voices(config), lines))
    scope = {str(e['item']): name for name, domain in (('gear', '装备'), ('furniture', '家具'))
             for e in entities.get(domain, []) if e.get('item') and not modelless(e)}
    unlinked = part('网站数据取证', text, lambda: text_tasks(board, config['repository'], text, scope))
    for e in (e for group in entities.values() for e in group):
        if (e['domain'], e['key']) not in board.placed:
            board.add('待核对', f'{e["domain"]}|{e["key"]}', e['name'], [e], '现有规则没有给出去向', '人工判断')
    order = {name: i for i, name in enumerate(LISTS)}
    tasks = sorted(board.tasks.values(), key=lambda t: (order[t['list']], not t['certain'], t['domains'], t['title']))
    return dict(tasks=tasks, closed=list(board.closed.values()), outside=list(board.outside.values()), failed=failed,
                records=records, liveAsOf=live.as_of, liveSource=live.folder.name, unlinkedText=unlinked or {})
