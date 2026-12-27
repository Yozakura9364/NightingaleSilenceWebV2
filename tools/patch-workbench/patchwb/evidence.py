"""现有成图、线上内容和发布回执的只读索引。"""
from __future__ import annotations

import csv
import json
import re
import sys
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from functools import cached_property
from pathlib import Path

from .domains import Appearance, shown
from .util import digest, need, query, read_json, retry, sha256_file, stat_mark

GEAR_JOBS = {'weapon', 'armor', 'tool', 'ring', 'earrings', 'necklace', 'bracelets'}


def file_key(name):
    """维基会把首字母大写、下划线当空格，比较文件名时统一。"""
    name = Path(str(name)).name.replace('_', ' ')
    return name[:1].upper() + name[1:]


def tidy(text):
    """台词比较用：去掉说话人前缀、控制符标记和空白。"""
    text = re.sub(r'^\s*\(-.*?-\)', '', str(text or ''))
    return re.sub(r'\{[0-9A-F?]{1,2}\}|<[^<>]*>|\s', '', text)


class Live:
    """最近一次全站盘点：线上有哪些图、哪些数据页，以及目录正文。只读本地存档，不联网。"""

    def __init__(self, config):
        folders = [p for p in sorted(Path(config['siteAudit']).glob('*')) if (p / 'catalogs.json').is_file()
                   and (p / 'pages.json').is_file()]
        need(folders, '没有全站盘点存档，无法判断线上状态')
        self.folder = folders[-1]
        catalogs = read_json(self.folder / 'catalogs.json')
        self.as_of = catalogs['collected_at']
        self.pages = set(read_json(self.folder / 'pages.json')['data']['data'])
        self.images = {}
        for file in sorted(self.folder.glob('images-*.json')):
            for name in read_json(file)['data']:
                self.images.setdefault(file_key(name), name)
        self.names, self.entries, self.npc, self.photos = {}, {}, {}, set()
        for title, page in catalogs['data'].items():
            self._load(title, json.loads(page['text']))
        self.npc_images = {}
        for name in self.images:
            match = re.search(r'-([EBM]\d+)-[0-9a-f]{16}\.png$', name)
            if match:
                self.npc_images[match[1]] = name

    def _load(self, title, data):
        if not isinstance(data, dict):
            return
        for item, row in (data.get('条目') or {}).items() if '/悬浮' in title else ():
            self.names.setdefault(int(item), {})[title] = row['名'].get('zh-CN', '')
        for row in data.get('photos') or () if title == 'Data:Furniture/实拍.json' else ():
            self.photos.update(row['items'])
        for row in data.get('entries') or () if '/目录' in title else ():
            family = row.get('data_type') or title.split(':')[1].split('/')[0].lower()
            number = row.get(family + 'Id')
            if number is None:
                continue
            name = row.get('中文名') or (row.get('names') or {}).get('zh-CN', '')
            entry = dict(title=title, name=name, aliases=row.get('别名') or [], image=row.get('gridImage') or '',
                         covers=[x['cover'] for x in row.get('可用') or [] if x.get('cover')])
            if family == 'npc':
                for alias in {f'E{number}', *entry['aliases']}:
                    if re.fullmatch(r'[EBM]\d+', alias):
                        self.npc[alias] = entry
            else:
                self.entries.setdefault((family, number), []).append(entry)
                if row.get('物品ID') or family == 'furniture':
                    self.names.setdefault(int(row.get('物品ID') or number), {})[title] = name

    def has_image(self, name):
        return bool(name) and file_key(name) in self.images

    @cached_property
    def words(self):
        table = defaultdict(list)
        for name in self.images:
            for part in re.split(r'[-.]', name):
                table[part].append(name)
        return table

    def covers_used(self, family):
        """这个部位的线上目录会不会挂图。一条图都没有的目录（例如家具）本来就不靠它挂图。"""
        rows = [e for (f, _), group in self.entries.items() if f == family for e in group]
        return bool(rows) and sum(bool(e['image'] or e['covers']) for e in rows) * 5 > len(rows)

    def retired(self, title):
        """目录拆成“目录-1、目录-2……”之后，原来的“目录.json”是遗留页。"""
        return title.endswith('/目录.json') and title[:-5] + '-1.json' in self.pages


class Shoot:
    """FlowShoot 的任务身份和图片路由，加上 ShootDelta 的图片核验与分类。"""

    def __init__(self, config, delta, items):
        self.delta, self.items = delta, items
        root = Path(config['flowshootPipeline']).resolve()
        if str(root) not in sys.path:
            sys.path.insert(0, str(root))
        import gear
        import pipeline
        import routes
        import sources
        need(all(Path(m.__file__).parent.resolve() == root for m in (gear, pipeline, routes, sources)),
             'FlowShoot 模块不是从配置的目录加载的')
        self.p, self.gear, self.routes, self.sources = pipeline, gear, routes, sources
        jobs, _ = retry(lambda: pipeline.request_jobs(
            dict(categories=['all'], ids=[], site=False, version=None, since=None)))
        self.jobs = {j['key']: j for j in jobs}
        self.by_item, self.by_id = defaultdict(list), {}
        for job in jobs:
            if job['category'] == 'npc':
                continue
            self.by_id[job['family'], job['id']] = job
            for item in job['members']:
                self.by_item[item].append(job)

    def records(self, wanted, journal, report):
        """wanted: {任务键: 涉及的变化}。逐个取证，已取过且文件没动的直接用台账里的结果。"""
        jobs = [self.jobs[key] for key in wanted]
        result, failed = {}, {}
        for job, row, contract, group in self.routes._jobs(self.p, jobs):
            key, change = job['key'], wanted[job['key']]
            try:
                record = self._describe(job, row, contract, change)
                mark = digest([record, change, [stat_mark(f) for k in ('raw', 'post', 'refs') for f in record[k]]])
                cached = journal.get(key, mark)
                if cached is None:
                    cached = retry(lambda r=record, j=job: self._verify(r, j), on_retry=report)
                    # 坏图、缺图的结论不入账，下次重新看，免得临时读不到被当成一直坏着。
                    if all(f['status'] == 'ok' for k in ('raw', 'post', 'refs') for f in cached[k]):
                        journal.put(key, mark, cached)
                # 同一组家具共用一套图，路由只返回其中一件，结果要分给整组。
                for number in group:
                    result[f'furniture|{number}' if job['category'] == 'furniture' else key] = cached
            except Exception as error:  # 单个任务取证失败不拖垮整步，下次运行会重试
                failed[key] = f'{type(error).__name__}: {error}'[:300]
        return result, failed

    def _describe(self, job, row, contract, change):
        family, category = job['family'], job['category']
        unsafe, alias = [], False
        raw, post, refs = ([str(f) for f in row.get(k) or []] for k in ('raw', 'post', 'refs'))
        if category == 'weapon' and job.get('name'):
            try:
                grid, extra = self.delta.weapon_paths(self.sources, self.gear, job, self.items)
                raw = raw or [str(f) for f in grid]
                if not refs and extra:
                    refs, alias = [str(f) for f in extra], True
            except (ValueError, OSError, KeyError) as error:
                unsafe.append(str(error))
        if category in GEAR_JOBS:
            wrong = [i for i in change['items'] if i in self.items and
                     self.items[i][2:4] != (self.delta.model(job['model']), self.delta.model(job['sub']))]
            unsafe += [f'物品 {i} 的模型和拍摄任务不一致' for i in wrong]
        if row.get('error'):
            unsafe.append(str(row['error']))
        return dict(key=job['key'], family=family, category=category, id=job['id'], name=job.get('name'),
                    members=job['members'], raw=raw, post=post, refs=refs, route=contract['route'],
                    can_receive=contract['intake'], receipt=bool(row.get('receipt')), note=row.get('note'),
                    alias=alias, changed=change['appearance'], unsafe=unsafe)

    def _verify(self, record, job):
        out = dict(record)
        with ThreadPoolExecutor(4) as pool:
            for name in ('raw', 'post', 'refs'):
                out[name] = list(pool.map(self.delta.evidence, record[name]))
        for file in (f for k in ('raw', 'post', 'refs') for f in out[k] if f['status'] == 'invalid'):
            with open(file['file'], 'rb') as handle:  # 只是被别的程序占用时，这里会抛错并进入重试
                handle.read(1)
        out['action'] = self.delta.classify(out)
        return out


class NpcPhotos:
    def __init__(self, config, comparison):
        self.root = Path(config['npcRoot'])
        self.build = read_json(self.root / '参数/资料口径.json')['版本']
        with (self.root / '参数/国服人形现行索引.csv').open(encoding='utf-8-sig', newline='') as handle:
            self.rows = {row['外观键']: row for row in csv.DictReader(handle)}
        self.owner = {}
        for key, row in self.rows.items():
            self.owner[key] = key
        for key, row in self.rows.items():
            for number in row['来源编号'].split():
                self.owner.setdefault(number, key)
        self.comparison = comparison

    @cached_property
    def looks(self):
        """{外观签名: 已有成片的外观键}，用新版数据计算，用来认出换了编号、长相没变的 NPC。"""
        after, result = Appearance(self.comparison, 'new'), {}
        for key, row in self.rows.items():
            look = after.of(key) if key[0] in 'EB' and row['状态'] == '已拍' else None
            if look and look['sign']:
                result.setdefault(look['sign'], key)
        return result

    def photo(self, row):
        path = self.root / row['成片相对路径'] if row['成片相对路径'] else None
        return str(path) if path and path.is_file() else None

    def raw(self, row):
        path = self.root / row['4K原片相对路径'] if row['4K原片相对路径'] else None
        return str(path) if path and path.is_file() else None


class Voices:
    def __init__(self, config):
        self.config = config
        self.meta = dict(query(config['voiceIndex'], 'SELECT k, v FROM metadata'))
        self.receipts = {}
        with Path(config['voiceReceipts']).open(encoding='utf-8') as handle:
            for line in handle:
                if line.endswith('\n') and line.strip():
                    row = json.loads(line)
                    self.receipts[row['title']] = row['timestamp']

    def line(self, ref):
        """返回一句台词在索引里的原文、音频和上传状态；索引里没有就返回 None。"""
        rows = query(self.config['voiceIndex'], 'SELECT lang, raw, audio_status FROM loc WHERE ref = ?', (ref,))
        if not rows:
            return None
        clips = [r[0] for r in query(self.config['voiceIndex'], 'SELECT DISTINCT rid FROM link WHERE ref = ?', (ref,))]
        marks = ','.join('?' * len(clips))
        states = dict(query(self.config['voiceQueue'], f'SELECT rid, state FROM delivery WHERE rid IN ({marks})', clips)) \
            if clips else {}
        return dict(text={lang: raw for lang, raw, _ in rows}, audio={lang: status for lang, _, status in rows},
                    clips=clips, pending=[rid for rid in clips if states.get(rid) != 'uploaded_verified'])

    def refs(self, sheet, key):
        return [r[0] for r in query(self.config['voiceIndex'], 'SELECT ref FROM line WHERE ref LIKE ?', (f'{sheet}#{key}/%',))]

    def pages(self, ref):
        """这句台词所在人物页的发布回执：{页名: 时间}。"""
        people = [r[0] for r in query(self.config['voiceIndex'], 'SELECT DISTINCT page FROM page WHERE ref = ?', (ref,))]
        heads = [f'Data:Voice/人物/{name}' for name in people if name]
        return {t: at for t, at in self.receipts.items() if any(t == h + '.json' or t.startswith(h + '/') for h in heads)}


# V2 网站里由游戏表生成的数据。sheets 用来判断是否受影响，内容再按名字逐条核对。
# only 表示这份产物只收 Item 表里的一部分物品（gear 是有外观模型的装备），其余物品不在里面是正常的。
PRODUCTS = (
    dict(name='幻化物品目录', path='server/glamour/data/item_catalog.sqlite3', sheets=('Item', 'Mount'),
         command='npm run build:glamour-item-catalog'),
    dict(name='幻化模型映射', path='server/glamour/data/item_model_mapping.json', command='npm run build:glamour-mapping',
         sheets=('Item', 'Glasses', 'Ornament', 'Stain'), only='gear'),
    dict(name='家具目录', path='public/data/ffxiv/furniture/catalog.json', command='npm run build:furniture-catalog',
         sheets=('Item',), only='furniture'),
    dict(name='染剂目录', path='public/data/ffxiv/dye-catalog.json', sheets=('Stain',),
         command='node scripts/build-ffxiv-dye-catalog.mjs'),
    dict(name='物品卡片表情', path='public/data/ffxiv/item-card-emotes.json', sheets=('Emote', 'EmoteCategory'),
         command='npm run build:item-card-emotes'),
    dict(name='装备箱目录', path='public/data/ffxiv/gear-coffer', sheets=('ClassJobCategory', 'BaseParam'),
         command='npm run build:gear-coffer-catalog'),
    dict(name='无人岛目录', path='public/data/ffxiv/island', prefix='mji', sheets=(),
         command='npm run build:island-catalog'),
    dict(name='铭牌素材清单', path='public/data/plate', command='npm run build:plate-manifest',
         sheets=('BannerBg', 'BannerFrame', 'BannerDecoration', 'BannerPreset', 'CharaCardBase', 'CharaCardDecoration',
                 'CharaCardHeader', 'CharaCardDesignPreset', 'CharaCardPlayStyle')),
)


class Product:
    """一份 V2 数据产物里出现过的全部名字。"""

    def __init__(self, repository, spec):
        self.spec, self.path = spec, Path(repository) / spec['path']
        self.exists = self.path.exists()

    @cached_property
    def words(self):
        if self.path.suffix == '.sqlite3':
            words = {r[0] for r in query(self.path, "SELECT name FROM item_names WHERE locale = 'zh'")}
            return words | {r[0] for r in query(self.path, "SELECT name FROM mount_names WHERE locale = 'zh'")}
        found, stack = set(), []
        for file in [self.path] if self.path.is_file() else sorted(self.path.glob('*.json')):
            stack.append(read_json(file))
        while stack:
            value = stack.pop()
            if isinstance(value, dict):
                stack.extend(value.values())
            elif isinstance(value, list):
                stack.extend(value)
            elif isinstance(value, str):
                found.add(value.strip())
        return found

    def uses(self, sheet):
        prefix = self.spec.get('prefix')
        return sheet in {s.lower() for s in self.spec['sheets']} or bool(prefix) and sheet.startswith(prefix)


def item_rows(comparison):
    """ShootDelta 口径的物品表：{编号: (名称, 图标, 主模型, 副模型, 染色槽, 限制, 槽位)}。"""
    table, delta = comparison.full('new', 'Item'), comparison.shoot
    at = [table.column(name) for name in delta.FIELDS]
    return {key: tuple(delta.model(str(row[i])) if n in (2, 3) else str(shown(row[i])) for n, i in enumerate(at))
            for key, row in table.rows.items()}


def input_marks(config):
    """取证依据的身份，写进报告，方便以后核对当时看的是哪一份。"""
    marks = {}
    for name in ('voiceIndex', 'voiceQueue', 'voiceReceipts'):
        if config.get(name):
            marks[name] = stat_mark(config[name])
    root = Path(config['npcRoot']) / '参数/国服人形现行索引.csv'
    marks['npcIndex'] = sha256_file(root)
    marks['pagesDatabase'] = stat_mark(Path(config['androidData']) / 'pages.sqlite')
    return marks
