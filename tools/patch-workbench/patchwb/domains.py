"""六个领域的差分：装备、发型、NPC、家具、语音、文本。只比较数据，不看成图。"""
from __future__ import annotations

import hashlib
import re
from collections import Counter
from functools import cached_property

from .excel import plain
from .sources import Table, load_module
from .util import Incomparable, need, query

DOMAINS = ('装备', '发型', 'NPC', '家具', '语音', '文本')
SLOTS = {1: '主手武器', 2: '副手', 3: '头部防具', 4: '身体防具', 5: '手部防具', 6: '腰带', 7: '腿部防具', 8: '脚部防具',
         9: '耳饰', 10: '项链', 11: '手镯', 12: '戒指', 13: '双手武器', 14: '主副手武器', 17: '灵魂水晶'}
CUSTOMIZE = ('Race', 'Gender', 'BodyType', 'Height', 'Tribe', 'Face', 'HairStyle', 'HairHighlight', 'SkinColor',
             'EyeHeterochromia', 'HairColor', 'HairHighlightColor', 'FacialFeature', 'FacialFeatureColor', 'Eyebrows',
             'EyeColor', 'EyeShape', 'Nose', 'Jaw', 'Mouth', 'LipColor', 'BustOrTone1', 'ExtraFeature1',
             'ExtraFeature2OrBust', 'FacePaint', 'FacePaintColor')
EQUIP_SLOTS = ('MainHand', 'OffHand', 'Head', 'Body', 'Hands', 'Legs', 'Feet', 'Ears', 'Neck', 'Wrists', 'LeftRing', 'RightRing')
VOICE_TABLES = ('ContentDirectorBattleTalk', 'EmjVoiceNpc', 'DawnMemberUIParam', 'QuestBattle')
# 房屋外装和内装没有自己的家具行，只能按物品界面分类认。区间与 build_furniture_foundation.py 一致。
EXTERIOR, INTERIOR = range(65, 73), range(73, 76)
TEXT_GROUPS = {'quest': '任务', 'custom': '特殊对话', 'cut_scene': '过场台词', 'content': '副本', 'dungeon': '迷宫',
               'leve': '理符', 'opening': '开场', 'raid': '大型任务', 'shop': '商店', 'story': '剧情', 'system': '系统',
               'transport': '交通', 'warp': '传送', 'guild_order': '行会令'}


def number(value):
    """两种来源的数值写法不同，统一后再判断。"""
    if isinstance(value, (int, float)):
        return value
    if value in ('True', 'False'):
        return int(value == 'True')
    try:
        return int(value)
    except ValueError:
        return value


def shown(value):
    return plain(value) if isinstance(value, bytes) else value


class Delta:
    """一张表的变化。只装载摘要不同的分片，所以 old/new 不一定是整张表。"""

    def __init__(self, sheet, old, new):
        self.sheet, self.old, self.new = sheet, old, new
        a, b = old.rows, new.rows
        self.added = sorted((k for k in b if k not in a), key=str)
        self.removed = sorted((k for k in a if k not in b), key=str)
        self.changed = sorted((k for k in a if k in b and a[k] != b[k]), key=str)

    @property
    def keys(self):
        return self.added + self.removed + self.changed

    def fields(self, key):
        a, b = self.old.rows.get(key), self.new.rows.get(key)
        if a is None or b is None:
            return []
        return [i for i, (x, y) in enumerate(zip(a, b)) if x != y]

    def explain(self, key):
        a, b = self.old.rows.get(key), self.new.rows.get(key)
        return [dict(name=self.new.label(i), old=shown(a[i]), new=shown(b[i])) for i in self.fields(key)]

    @cached_property
    def mass(self):
        """整列一起变的列。这通常是游戏或导出改了含义，不算某一行自己的变化。"""
        rows = len(self.new.rows)
        if rows < 1000 or len(self.changed) * 2 < rows:
            return set()
        count = Counter(i for key in self.changed for i in self.fields(key))
        return {i for i, times in count.items() if times * 2 > rows}


class Comparison:
    def __init__(self, config, old, new):
        need(old.family == new.family, f'“{old.label}”和“{new.label}”的来源格式不同，不能逐字比较；请换成同一类来源')
        need(old.language == new.language, '两版语言不同')
        if old.family == 'csv':
            common = [s for s in old.files if new.has(s)]
            differ = [s for s in common if not old.aligned(new, s)]
            need(len(differ) * 4 <= len(common), f'两份导出有 {len(differ)}/{len(common)} 张表的表头写法不同，'
                 '不是同一套导出规则，逐字比较会全是假差异；请换成同一导出器生成的两份')
        self.config, self.old, self.new = config, old, new
        self._delta, self._full = {}, {}

    @cached_property
    def shoot(self):
        return load_module(self.config['shootDelta'], 'patchwb_shootdelta')

    @cached_property
    def changed_sheets(self):
        a, b = self.old.parts(), self.new.parts()
        return sorted(name for name in a.keys() & b.keys() if a[name] != b[name])

    @cached_property
    def one_sided(self):
        a, b = self.old.parts().keys(), self.new.parts().keys()
        return dict(old=sorted(a - b), new=sorted(b - a))

    def require(self, *sheets):
        missing = {d.label: [s for s in sheets if not d.has(s)] for d in (self.old, self.new)}
        text = '；'.join(f'{label} 缺 {"、".join(names)}' for label, names in missing.items() if names)
        if text:
            raise Incomparable(text)

    def delta(self, sheet):
        key = sheet.lower()
        if key not in self._delta:
            self.require(sheet)
            a, b = self.old.parts()[key], self.new.parts()[key]
            if a != b and not self.old.aligned(self.new, key):
                raise Incomparable(f'{sheet} 的列结构变了，不能逐列比较')
            parts = {p for p in a.keys() | b.keys() if a.get(p) != b.get(p)}
            empty = Table(sheet, [], [], {}, [])
            before, after = (self.old.table(key, parts), self.new.table(key, parts)) if parts else (empty, empty)
            before.names = after.names
            self._delta[key] = Delta(sheet, before, after)
        return self._delta[key]

    def full(self, side, sheet):
        key = side, sheet.lower()
        if key not in self._full:
            table = self._full[key] = getattr(self, side).table(sheet)
            if side == 'old' and self.new.has(sheet) and self.old.aligned(self.new, sheet):
                table.names = self.full('new', sheet).names
        return self._full[key]


def entity(domain, key, kind, name, aspects=(), fields=(), **more):
    return dict(domain=domain, key=key, kind=kind, name=name, aspects=list(aspects), fields=list(fields), **more)


# ---------- 装备 ----------

def gear(c):
    """Item 里有装备槽位的行，加上面部配饰和时尚配饰。新增与变更的判定直接用 ShootDelta 的 item_delta。"""
    c.require('Item')
    delta, fields = c.delta('Item'), c.shoot.FIELDS
    result, notes = [], []
    if delta.keys:
        def normal(table):
            at = [table.column(name) for name in fields]
            return {k: tuple(c.shoot.model(str(row[i])) if n in (2, 3) else str(shown(row[i])) for n, i in enumerate(at))
                    for k, row in table.rows.items()}
        before, after = normal(delta.old), normal(delta.new)
        active, changed, meta, removed = c.shoot.item_delta(before, after)
        touched = set(delta.changed) - set(active) - set(changed) - set(meta) - set(removed)
        touched = {k for k in touched if set(delta.fields(k)) - delta.mass}
        if delta.mass:
            notes.append(f'Item 有整列一起变的列，没有逐件列出：{"、".join(map(delta.new.label, sorted(delta.mass)))}')
        for group, kind, aspect in ((active, '新增', '启用'), (changed, '变更', '外观'), (meta, '变更', None),
                                    (removed, '删除', None), (sorted(touched), '变更', '属性')):
            for key in group:
                a, b = before.get(key), after.get(key)
                row = b if b and b[0] else a
                slot = int(row[6] or 0)
                if not slot or not row[0]:
                    continue
                aspects = [aspect] if aspect else []
                if kind == '新增' and key in delta.added:
                    aspects = ['新编号']
                if kind == '变更':
                    aspects += [label for i, label in ((0, '名称'), (1, '图标')) if a[i] != b[i]]
                result.append(entity('装备', f'Item:{key}', kind, row[0], aspects or ['下架'],
                                     delta.explain(key) if kind == '变更' else [], item=key,
                                     oldName=a[0] if a else '', category=SLOTS.get(slot, f'套装槽位 {slot}'), slot=slot,
                                     model=','.join(map(str, row[2])), sub=','.join(map(str, row[3]))))
    for sheet, category, column in (('Glasses', '面部配饰', 'Name'), ('Ornament', '时尚配饰', 'Singular')):
        if c.old.has(sheet) and c.new.has(sheet):
            result += simple(c, '装备', sheet, category, column)
    return result, ['Item', 'Glasses', 'Ornament'], notes


def simple(c, domain, sheet, category, column):
    delta, result = c.delta(sheet), []
    if not delta.keys:
        return result
    at = delta.new.column(column)
    for key in delta.keys:
        a, b = delta.old.rows.get(key), delta.new.rows.get(key)
        before, after = (shown(r[at]) if r else '' for r in (a, b))
        if not before and not after:
            continue
        kind = '新增' if not before else '删除' if not after else '变更'
        aspects = ['启用' if a else '新编号'] if kind == '新增' else ['下架'] if kind == '删除' else \
            sorted({'名称' if i == at else '属性' for i in delta.fields(key)})
        more = dict(style=number(b[delta.new.column('GlassesStyle')])) if sheet == 'Glasses' and b else {}
        result.append(entity(domain, f'{sheet}:{key}', kind, after or before, aspects,
                             delta.explain(key) if kind == '变更' else [], oldName=before, category=category, row=key, **more))
    return result


# ---------- 发型 ----------

def menu_refs(c, side):
    """{体型: [CharaMakeCustomize 行号]}，来自美容师菜单。菜单布局解析复用 ff14android。"""
    menu = c.full(side, 'HairMakeType')
    rules = load_module(c.config['hairRules'], 'patchwb_hair')
    race, tribe, gender = (menu.column(name) for name in ('Race', 'Tribe', 'Gender'))
    result = {}
    for key, row in menu.rows.items():
        ids, _, params = rules._decode_menus(['int32', *menu.types], [str(key), *map(str, row)], f'HairMakeType:{key}')
        need(ids.count(rules.HAIRSTYLE_MENU_LOBBY_ID) == 1, f'HairMakeType:{key} 找不到唯一的发型菜单')
        body = f'{number(row[race])}-{number(row[tribe])}-{number(row[gender])}-{key}'
        result[body] = list(params(ids.index(rules.HAIRSTYLE_MENU_LOBBY_ID)))
    return result


def hollow(table):
    """有些冻结批次把结构体列导成了类型名，看着有字，其实没有内容。"""
    row = next(iter(table.rows.values()), ())
    return any(isinstance(v, str) and v.startswith('Lumina.Excel.') for v in row)


def hair_groups(c, side, members):
    """发型 = 菜单引用到的 CharaMakeCustomize 行，按 FeatureID 归组。"""
    detail = c.full(side, 'CharaMakeCustomize')
    at = [detail.column(n) for n in ('FeatureID', 'Icon', 'Data', 'IsPurchasable', 'Hint', 'HintItem')]
    refs = members or menu_refs(c, side)
    groups = {}
    for body, rows in refs.items():
        for ref in rows:
            if ref in detail.rows:
                values = [number(detail.rows[ref][i]) for i in at]
                group = groups.setdefault(values[0], dict(bodies={}, item=values[5]))
                group['bodies'][f'{body}/{ref}' if members else body] = [ref, *values[1:]]
    return groups


def hair(c):
    sheets = ['HairMakeType', 'CharaMakeCustomize']
    c.require(*sheets, 'Item')
    notes, members = [], None
    if c.new.family == 'csv' and (hollow(c.full('old', 'HairMakeType')) or hollow(c.full('new', 'HairMakeType'))):
        rows = query(c.config['androidData'] + '/pages.sqlite', 'SELECT "CMC行ID" FROM "发型样式_成员"')
        members = {'站点成员': sorted(row[0] for row in rows)}
        known = set(members['站点成员'])
        extra = [k for k in c.delta('CharaMakeCustomize').keys if k not in known]
        notes.append(f'这批导出的 HairMakeType 只有类型名、没有内容，发型归组改用站点数据库的 {len(known)} 行成员'
                     + (f'；另有 {len(extra)} 行变化不在成员表里，可能是面妆或新发型：{extra[:8]}' if extra else ''))
    if not any(c.delta(s).keys for s in (*sheets, 'Item')):
        return [], sheets, notes
    old, new = hair_groups(c, 'old', members), hair_groups(c, 'new', members)
    names = {}
    for side in ('old', 'new'):
        table = c.full(side, 'Item')
        at = table.column('Name')
        names[side] = lambda item, t=table, i=at: shown(t.rows[item][i]) if item in t.rows else ''
    result = []
    for key in sorted(old.keys() | new.keys()):
        a, b = old.get(key), new.get(key)
        before = names['old'](a['item']) if a and a['item'] else ''
        after = names['new'](b['item']) if b and b['item'] else ''
        aspects, fields = [], []
        if not a or not b:
            kind, aspects = ('新增', ['新编号']) if b else ('删除', ['下架'])
        elif b['item'] and after and not before:
            kind, aspects = '新增', ['启用']
        else:
            kind = '变更'
            gained, lost = b['bodies'].keys() - a['bodies'].keys(), a['bodies'].keys() - b['bodies'].keys()
            edited = [k for k in a['bodies'].keys() & b['bodies'].keys() if a['bodies'][k] != b['bodies'][k]]
            if gained or lost or edited:
                aspects.append('适用体型' if gained or lost else '图标或解锁')
                fields.append(dict(name='适用体型数', old=len(a['bodies']), new=len(b['bodies'])))
            if before != after:
                aspects.append('名称')
                fields.append(dict(name='解锁道具', old=before, new=after))
        if aspects:
            result.append(entity('发型', f'Hair:{key}', kind, after or before or f'发型 {key}', aspects, fields,
                                 style=key, item=(b or a)['item'], oldName=before, category='发型'))
    return result, sheets, notes


# ---------- NPC ----------

class Appearance:
    """把一个 NPC 编号换算成实际外观。装备表有值的部位用装备表，其余用 ENpcBase 自带的。"""

    def __init__(self, c, side):
        self.base, self.equip = c.full(side, 'ENpcBase'), c.full(side, 'NpcEquip')
        self.model = c.full(side, 'ModelChara')
        self.monster = self.custom = None
        if getattr(c, side).has('BNpcBase') and getattr(c, side).has('BNpcCustomize'):
            self.monster, self.custom = c.full(side, 'BNpcBase'), c.full(side, 'BNpcCustomize')
            self.monster_at = {n: self.monster.column(n) for n in ('Scale', 'ModelChara', 'BNpcCustomize', 'NpcEquip')}
            self.custom_at = [self.custom.column(n) for n in CUSTOMIZE]
        self.base_at = [self.base.column(n) for n in CUSTOMIZE]
        self.links = {n: self.base.column(n) for n in ('Scale', 'ModelChara', 'NpcEquip')}
        self.base_gear, self.equip_gear = self._gear(self.base), self._gear(self.equip)
        self.base_visor, self.equip_visor = self._visor(self.base), self._visor(self.equip)

    @staticmethod
    def _gear(table):
        """现有表头在面罩开关之后错了一列（少写一个开关位），所以身体往后的部位按真实列类型定位。"""
        head = table.column('Model{Head}')
        starts = [table.column('Model{MainHand}'), table.column('Model{OffHand}'), head]
        starts += [head + 5 + 3 * i for i in range(9)]
        kinds = [table.types[i:i + 3] for i in starts]
        flags = table.types[head + 3:head + 5]
        if kinds != [['int64', 'byte', 'byte']] * 2 + [['uint32', 'byte', 'byte']] * 10 or \
                not all(kind.startswith('bit&') for kind in flags):
            raise Incomparable(f'{table.sheet} 的装备列布局变了，需要更新部位定位')
        return [[i, i + 1, i + 2] for i in starts]

    @staticmethod
    def _visor(table):
        at = table.column('Model{Head}') + 3
        return [at, at + 1]

    def _worn(self, base, equip):
        worn = []
        for index, spots in enumerate(self.equip_gear):
            mine = [base[i] for i in self.base_gear[index]] if base else [0, 0, 0]
            theirs = [equip[i] for i in spots] if equip else [0, 0, 0]
            worn.append(theirs if theirs[0] else mine)
        flags = [equip[i] for i in self.equip_visor] if equip else [base[i] for i in self.base_visor] if base else [0, 0]
        return worn, flags

    def _pack(self, scale, model, custom, worn):
        body = self.model.rows.get(model) if model else None
        human = bool(custom[0]) and not (body and number(body[0]) not in (0, 1))
        blank = not model and not any(custom) and not any(slot[0] for slot in worn[0])
        value = None if blank else hashlib.sha256(repr((scale, model, body, custom, worn)).encode()).hexdigest()
        return dict(sign=value, human=human, model=model)

    def of(self, key):
        """key 形如 E1000236 或 B1503；编号不存在时返回 None。"""
        number_ = int(key[1:])
        if key[0] == 'E':
            row = self.base.rows.get(number_)
            if row is None:
                return None
            equip = self.equip.rows.get(row[self.links['NpcEquip']]) if row[self.links['NpcEquip']] else None
            custom = [row[i] for i in self.base_at]
            return self._pack(row[self.links['Scale']], row[self.links['ModelChara']], custom, self._worn(row, equip))
        row = self.monster.rows.get(number_) if self.monster else None
        if row is None:
            return None
        link = {n: row[i] for n, i in self.monster_at.items()}
        source = self.custom.rows.get(link['BNpcCustomize']) if link['BNpcCustomize'] else None
        custom = [source[i] for i in self.custom_at] if source else [0] * len(CUSTOMIZE)
        equip = self.equip.rows.get(link['NpcEquip']) if link['NpcEquip'] else None
        return self._pack(link['Scale'], link['ModelChara'], custom, self._worn(None, equip))

    def keys(self):
        yield from (f'E{k}' for k in self.base.rows)
        if self.monster:
            yield from (f'B{k}' for k in self.monster.rows)


NPC_SHEETS = ('ENpcBase', 'NpcEquip', 'ModelChara', 'BNpcBase', 'BNpcCustomize')


def npc(c):
    c.require('ENpcResident')
    result, notes = [], []
    names, resident = {}, c.delta('ENpcResident')
    if resident.keys:
        single, title = resident.new.column('Singular'), resident.new.column('Title')
        for key in resident.keys:
            a, b = resident.old.rows.get(key), resident.new.rows.get(key)
            names[f'E{key}'] = [[shown(r[i]) if r else '' for i in (single, title)] for r in (a, b)]
    looks, before, after = {}, None, None
    missing = [s for s in NPC_SHEETS if not (c.old.has(s) and c.new.has(s))]
    if c.new.family != 'exd':
        missing = missing or ['EXD 来源']
    if missing:
        notes.append(f'只比较了 NPC 名称和称号，外观无法比较：缺 {"、".join(missing)}')
    elif any(c.delta(s).keys for s in NPC_SHEETS):
        before, after = Appearance(c, 'old'), Appearance(c, 'new')
        for key in dict.fromkeys([*before.keys(), *after.keys()]):
            a, b = before.of(key), after.of(key)
            if (a and a['sign']) != (b and b['sign']):
                looks[key] = a, b
        base, monster = c.delta('ENpcBase'), c.delta('BNpcBase')
        behaviour = [f'E{k}' for k in base.changed] + [f'B{k}' for k in monster.changed]
        quiet = [k for k in behaviour if k not in looks]
        if quiet:
            notes.append(f'{len(quiet)} 个编号只改了行为参数，外观没变，例如 {"、".join(quiet[:5])}')
    table = c.full('new', 'ENpcResident') if looks else None
    for key in sorted(looks.keys() | names.keys(), key=lambda k: (k[0], int(k[1:]))):
        a, b = looks.get(key, (None, None))
        pair = names.get(key)
        if pair is None and table and key[0] == 'E' and int(key[1:]) in table.rows:
            row = table.rows[int(key[1:])]
            pair = [[shown(row[table.column(n)]) for n in ('Singular', 'Title')]] * 2
        pair = pair or [['', ''], ['', '']]
        had, has = bool(pair[0][0] or a and a['sign']), bool(pair[1][0] or b and b['sign'])
        if not had and not has:
            continue
        if key not in looks and pair[0] == pair[1]:
            continue
        aspects = [] if key not in looks else ['外观']
        aspects += [label for i, label in enumerate(('名称', '称号')) if pair[0][i] != pair[1][i]]
        kind = '新增' if not had else '删除' if not has else '变更'
        fields = [dict(name=label, old=pair[0][i], new=pair[1][i])
                  for i, label in enumerate(('名称', '称号')) if pair[0][i] != pair[1][i]]
        look = b or a or {}
        result.append(entity('NPC', key, kind, pair[1][0] or pair[0][0] or '无名', aspects, fields, oldName=pair[0][0],
                             category='人形' if look.get('human') else '非人形' if look.get('sign') else '仅文本',
                             appearance=look.get('sign') if key in looks else None, modelChara=look.get('model')))
    if c.old.has('BNpcName') and c.new.has('BNpcName'):
        for item in simple(c, 'NPC', 'BNpcName', '战斗名称', 'Singular'):
            result.append(item)
    return result, ['ENpcResident', 'BNpcName', *NPC_SHEETS], notes


# ---------- 家具 ----------

def furniture_rows(c, side):
    table = c.full(side, 'Item')
    at = {name: table.column(name) for name in ('Name', 'Icon', 'ItemUICategory', 'DyeCount', 'Description')}
    result = {}

    def add(item, section, extra):
        row = table.rows.get(item)
        if row:
            result[item] = dict(section=section, extra=extra, **{n: shown(row[i]) for n, i in at.items()})
    for sheet, section in (('HousingFurniture', '室内家具'), ('HousingYardObject', '庭具')):
        source = c.full(side, sheet)
        link, model = source.column('Item'), source.column('ModelKey')
        for row in source.rows.values():
            if number(row[link]):
                add(number(row[link]), section, dict(model=number(row[model])))
    ui = at['ItemUICategory']
    for item, row in table.rows.items():
        category = number(row[ui])
        if category in EXTERIOR or category in INTERIOR:
            add(item, '外装' if category in EXTERIOR else '内装', {})
    return result


def furniture(c):
    sheets = ('HousingFurniture', 'HousingYardObject', 'Item')
    c.require(*sheets)
    result = []
    if any(c.delta(s).keys for s in sheets):
        old, new = furniture_rows(c, 'old'), furniture_rows(c, 'new')
        labels = dict(Name='名称', Icon='图标', DyeCount='染色', Description='说明', ItemUICategory='分类')
        for key in sorted(old.keys() | new.keys()):
            a, b = old.get(key), new.get(key)
            before, after = (a or {}).get('Name', ''), (b or {}).get('Name', '')
            if a == b or not before and not after:
                continue
            fields = []
            if not before:
                kind, aspects = '新增', ['启用' if a else '新编号']
            elif not after:
                kind, aspects = '删除', ['下架']
            else:
                kind, aspects = '变更', []
                for name, label in labels.items():
                    if a[name] != b[name]:
                        aspects.append(label)
                        fields.append(dict(name=label, old=a[name], new=b[name]))
                if a['extra'] != b['extra']:
                    aspects.append('外观')
                    fields.append(dict(name='模型', old=a['extra'].get('model'), new=b['extra'].get('model')))
            result.append(entity('家具', f'Furniture:{key}', kind, after or before, aspects, fields, item=key,
                                 oldName=before, category=(b or a)['section']))
    return result, ['HousingFurniture', 'HousingYardObject']


# ---------- 语音与文本 ----------

def scripted(table):
    """剧情表只有“文本键、正文”两列。插入一行会让后面行号全部错位，所以按文本键比较。"""
    return '/' in table.sheet and len(table.types) == 2 and table.strings == [0, 1]


def script_rows(table):
    out = {}
    for key, (name, text) in table.rows.items():
        name = shown(name)
        if name:
            out[name if name not in out else f'{name}@{key}'] = text
    return out


def text_changes(c, sheet):
    """返回 (键, 旧, 新, 列名) 列表。None 表示那一侧没有这一行。"""
    delta = c.delta(sheet)
    if not delta.keys:
        return []
    if scripted(delta.new) and scripted(delta.old):
        a, b = script_rows(c.full('old', sheet)), script_rows(c.full('new', sheet))
        return [(k, a.get(k), b.get(k), '正文') for k in dict.fromkeys([*a, *b]) if a.get(k) != b.get(k)]
    result = []
    for key in delta.keys:
        a, b = delta.old.rows.get(key), delta.new.rows.get(key)
        for i in delta.new.strings:
            before, after = a[i] if a else None, b[i] if b else None
            if before != after and (before or after):
                result.append((key, before, after, delta.new.label(i)))
    return result


def text_kind(before, after):
    return '新增' if not before else '删除' if not after else '变更'


def predicted_audio(key, language):
    """过场配音的文件位置：voiceman 按编号建目录，任务过场按任务代号建目录。"""
    match = re.match(r'TEXT_(VOICEMAN_\d+|[A-Z]+\d+)(?:_\d{5})?_(\d{6})_', key + '_')
    if not match:
        return []
    stem, line = match[1].lower(), match[2]
    return [f'cut/{ex}/sound/{stem[:6]}/{stem}/vo_{stem}_{line}_{sex}_{language}.scd'
            for ex in ('ffxiv', 'ex1', 'ex2', 'ex3', 'ex4', 'ex5') for sex in 'mf']


def voice(c):
    need(c.config.get('voiceIndex'), '没有配置语音索引')
    scripts = [s for s in c.changed_sheets if '/' in s]
    if not any('/' in s for s in c.old.parts()) or not any(s.startswith('cut_scene/') for s in c.old.parts()):
        raise Incomparable(f'{c.old.label} 没有过场台词表，语音不能比较')
    known = {ref: (kind, speaker) for ref, kind, speaker in
             query(c.config['voiceIndex'], 'SELECT ref, kind, plate FROM line')}
    result, notes = [], []
    gone = [s for s in c.one_sided['old'] if s.startswith('cut_scene/')]
    fresh = [s for s in c.one_sided['new'] if s.startswith('cut_scene/')]
    rows = [(s, *change) for s in scripts for change in text_changes(c, s)]
    for side, sheets in (('old', gone), ('new', fresh)):
        for sheet in sheets:
            for key, text in script_rows(c.full(side, sheet)).items():
                rows.append((sheet, key, text if side == 'old' else None, text if side == 'new' else None, '正文'))
    unsure = 0
    for sheet, key, before, after, _ in rows:
        spoken = key in known or sheet.startswith('cut_scene/')
        audio = None
        if not spoken and not before:
            audio = next((p for p in predicted_audio(key, c.new.language) if c.new.exists(p)), None)
            unsure += c.new.exists('exd/root.exl') is None
        if not (spoken or audio):
            continue
        kind, speaker = known.get(key, ('过场动画', key.rsplit('_', 1)[-1]))
        result.append(entity('语音', key, text_kind(before, after), shown(after or before), ['台词'],
                             [dict(name='台词', old=shown(before), new=shown(after))], category=kind, speaker=speaker,
                             sheet=sheet, audio=audio))
    for sheet in VOICE_TABLES:
        if c.old.has(sheet) and c.new.has(sheet):
            delta = c.delta(sheet)
            for key in delta.keys:
                kind = '新增' if key in delta.added else '删除' if key in delta.removed else '变更'
                result.append(entity('语音', f'{sheet}#{key}', kind, f'{sheet} {key}', ['语音引用'], delta.explain(key),
                                     category='语音表', speaker='', sheet=sheet, audio=None))
    if unsure:
        notes.append(f'{unsure} 句新台词来自任务表，新版不是客户端来源，无法确认有没有配音文件')
    notes.append('只改录音、没改台词的情况比不出来：旧版没有音频文件')
    return result, [*VOICE_TABLES], notes


def text(c):
    result, blocked = [], []
    for sheet in c.changed_sheets:
        try:
            changes = text_changes(c, sheet)
        except Incomparable as error:
            blocked.append(str(error))
            continue
        group = TEXT_GROUPS.get(sheet.split('/')[0], '其他') if '/' in sheet else '数据表'
        for key, before, after, column in changes:
            a, b = shown(before), shown(after)
            result.append(entity('文本', f'{sheet}#{key}#{column}', text_kind(before, after), (b or a or '')[:80],
                                 ['仅控制符'] if a == b else ['内容'], [dict(name=column, old=a, new=b)],
                                 category=group, sheet=sheet, row=key))
    for side, label in (('new', '新增'), ('old', '删除')):
        for sheet in c.one_sided[side]:
            if '/' in sheet:
                for key, value in script_rows(c.full(side, sheet)).items():
                    if value:
                        pair = (None, shown(value)) if side == 'new' else (shown(value), None)
                        result.append(entity('文本', f'{sheet}#{key}#正文', label, shown(value)[:80], ['内容'],
                                             [dict(name='正文', old=pair[0], new=pair[1])],
                                             category=TEXT_GROUPS.get(sheet.split('/')[0], '其他'), sheet=sheet, row=key))
    return result, [], blocked


BUILDERS = dict(zip(DOMAINS, (gear, hair, npc, furniture, voice, text)))


def run(c, domain):
    """返回一个领域的差分结果。缺数据时写明“不可比”，不当成没有变化。"""
    try:
        entities, sheets, *notes = BUILDERS[domain](c)
    except Incomparable as error:
        return dict(domain=domain, comparable=False, reason=str(error), counts={}, entities=[], sheets=[], notes=[])
    counts = Counter(e['kind'] for e in entities)
    return dict(domain=domain, comparable=True, reason='', counts={k: counts[k] for k in ('新增', '删除', '变更')},
                entities=entities, sheets=sheets, notes=notes[0] if notes else [])


def overview(c):
    """所有变化的表，包括六个领域没有覆盖的，免得漏看。"""
    rows = []
    for sheet in c.changed_sheets:
        try:
            d = c.delta(sheet)
            rows.append(dict(sheet=sheet, added=len(d.added), removed=len(d.removed), changed=len(d.changed)))
        except Incomparable as error:
            rows.append(dict(sheet=sheet, added=None, removed=None, changed=None, reason=str(error)))
    return dict(changed=rows, **{f'only{side.title()}': c.one_sided[side] for side in ('old', 'new')})
