#!/usr/bin/env python3
"""狩猎传闻：按客户端对话脚本的真实分支取正文，按怪物编号定身份，按地图表定地点。

三项依据互相独立，任何一项对不上就停止生成，不猜测、不补配：
1. 正文：game_script/custom/*.luab 是客户端自己执行的对话脚本。这里用一个只读的小解释器运行它，
   每次选一个菜单选项，记录脚本依次播放哪几行。行号连续或相邻都不作为依据。
   国服脚本决定中文，国际服脚本决定日英德法，两边的分支必须相同。
2. 怪物：五种语言各自从选项标题取出完整名字，与 BNpcName 逐字相同才算，五次结果必须是同一个编号。
3. 地点：TerritoryType → NotoriousMonsterTerritory → NotoriousMonster。同一个菜单介绍的怪物
   必须恰好共用一张地图。跨多张地图出现的怪物也只挂在讲述它的那张地图。

客户端的每只精英怪物都必须恰好有一条传闻，缺少或重复都会报错。
"""

from __future__ import annotations

from collections import Counter, defaultdict
from dataclasses import dataclass, field
from pathlib import Path
import re
import struct
from typing import Callable, Iterator
import zlib

LANGS = {"zh-CN": "chs", "ja": "ja", "en": "en", "de": "de", "fr": "fr"}
RANKS = {"1": "B", "2": "A", "3": "S"}
# TerritoryType 里指向 NotoriousMonsterTerritory 的列，客户端表头没有命名。列位变动时完整性检查会报错。
TERRITORY_MONSTERS_COLUMN = 44

# 选项标题的完整格式。只认这几种写法，取出等级和怪物全名。
TITLES = {
    "zh-CN": re.compile(r"关于([BAS])级怪物[：:](?:.+——)?(.+)"),
    "ja": re.compile(r"ランク([BAS])：.*「([^「」]+)」について"),
    "en": re.compile(r"Tell me about the rank ([BAS]) elite mark\. \((.+)\)"),
    "de": re.compile(r"Erzähl mir mehr über das Hochwild vom Rang ([BAS])\. \((.+)\)"),
    "fr": re.compile(r"(?:En savoir plus sur la|La) cible de rang ([BAS]) (?:“(.+)”|\((.+)\))"),
}
# 客户端自己在标题和名称表里写法不同的 5 处，逐条核对。其余四种语言必须仍然精确指向同一只怪物。
TITLE_NAMES = {
    ("zh-CN", "8898"): "基乌嘶·渊斯",  # 名称表：徒手抓鱼 基乌嘶·渊斯
    ("ja", "5986"): "オルガナ・チョロー",  # 名称表：オルガナ
    ("en", "2969"): "Agrippa",  # 名称表：Agrippa the Mighty
    ("de", "2944"): "Dalvags Letzte Flamme",  # 名称表：Letzt[a] Flamme[p] Dalvags
    ("fr", "2948"): "Nuhn",  # 名称表：Nahn
}


class HuntSourceError(ValueError):
    """客户端资料与预期不符。需要人工查看原因，不能带着缺漏继续生成。"""


# ---------------------------------------------------------------------------
# 客户端文件
# ---------------------------------------------------------------------------

class ScriptPack:
    """只读 0b0000（game_script）分类。"""

    def __init__(self, sqpack: Path) -> None:
        self.entries: dict[int, tuple[Path, int]] = {}
        for repo in ("ffxiv", "ex1", "ex2", "ex3", "ex4", "ex5"):
            stem = f"0b0{repo[-1] if repo != 'ffxiv' else 0}00.win32"
            index = sqpack / repo / f"{stem}.index"
            if not index.is_file():
                continue
            raw = index.read_bytes()
            start, size = struct.unpack_from("<II", raw, 0x408)
            for pos in range(start, start + size, 16):
                key, data = struct.unpack_from("<QI", raw, pos)
                self.entries[key] = (sqpack / repo / f"{stem}.dat{(data & 0x0E) >> 1}", (data & 0xFFFFFFF0) << 3)

    def read(self, script: str) -> bytes:
        folder = f"game_script/custom/{script.rsplit('_', 1)[1][:3]}"
        crc = lambda text: zlib.crc32(text.lower().encode("ascii")) ^ 0xFFFFFFFF  # noqa: E731
        entry = self.entries.get(crc(folder) << 32 | crc(f"{script}.luab"))
        if not entry:
            raise HuntSourceError(f"{script}：客户端里没有对话脚本")
        path, offset = entry
        with path.open("rb") as fp:
            fp.seek(offset)
            header, _type, size, _, _, blocks = struct.unpack("<IIIIIH", fp.read(22))
            fp.seek(offset + 24)
            table = [struct.unpack("<IHH", fp.read(8)) for _ in range(blocks)]
            out = bytearray()
            for start, _, _ in table:
                fp.seek(offset + header + start)
                _, _, packed, plain = struct.unpack("<IIII", fp.read(16))
                out += zlib.decompress(fp.read(packed), -15) if packed < 32000 else fp.read(plain)
        return bytes(out[:size])


# ---------------------------------------------------------------------------
# Lua 5.1 字节码：只实现狩猎脚本用到的指令，遇到别的指令直接报错
# ---------------------------------------------------------------------------

LUA_HEADER = b"\x1bLua\x51\x00\x01\x04\x04\x04\x08\x00"
OPCODES = (
    "MOVE LOADK LOADBOOL LOADNIL GETUPVAL GETGLOBAL GETTABLE SETGLOBAL SETUPVAL SETTABLE NEWTABLE SELF "
    "ADD SUB MUL DIV MOD POW UNM NOT LEN CONCAT JMP EQ LT LE TEST TESTSET CALL TAILCALL RETURN "
    "FORLOOP FORPREP TFORLOOP SETLIST CLOSE CLOSURE VARARG"
).split()
STEP_LIMIT = 50_000


@dataclass
class Proto:
    code: list[int]
    consts: list
    protos: list["Proto"]


def load_chunk(raw: bytes) -> Proto:
    if raw[:12] != LUA_HEADER:
        raise HuntSourceError(f"不认识的脚本格式：{raw[:12]!r}")
    pos = 12

    def take(fmt: str):
        nonlocal pos
        value, = struct.unpack_from(fmt, raw, pos)
        pos += struct.calcsize(fmt)
        return value

    def text() -> str | None:
        nonlocal pos
        size = take("<I")
        if not size:
            return None
        pos += size
        return raw[pos - size:pos - 1].decode("utf-8")

    def constant():
        kind = take("<B")
        if kind == 0:
            return None
        if kind == 1:
            return bool(take("<B"))
        if kind == 3:
            return take("<d")
        if kind == 4:
            return text()
        raise HuntSourceError(f"不认识的常量类型 {kind}")

    def function() -> Proto:
        text(), take("<I"), take("<I")
        upvalues = take("<B")
        take("<B"), take("<B"), take("<B")
        if upvalues:
            raise HuntSourceError("脚本使用了闭包变量，解释器不支持")
        code = [take("<I") for _ in range(take("<I"))]
        consts = [constant() for _ in range(take("<I"))]
        protos = [function() for _ in range(take("<I"))]
        for _ in range(take("<I")):
            take("<I")
        for _ in range(take("<I")):
            text(), take("<I"), take("<I")
        for _ in range(take("<I")):
            text()
        return Proto(code, consts, protos)

    return function()


def same(a, b) -> bool:
    return type(a) is type(b) and a == b


class Interpreter:
    def __init__(self, global_value: Callable[[str], object], field_value: Callable[[object, object], object]) -> None:
        self.global_value = global_value
        self.field_value = field_value
        self.steps = 0

    def call(self, fn, args: list) -> list:
        if callable(fn):
            result = fn(*args)
            return result if isinstance(result, list) else [result]
        if not isinstance(fn, Proto):
            raise HuntSourceError(f"脚本调用了不存在的函数：{fn!r}")
        reg: dict[int, object] = dict(enumerate(args))
        top = len(args)
        consts = fn.consts
        rk = lambda x: consts[x - 256] if x >= 256 else reg.get(x)  # noqa: E731
        pc = 0
        while True:
            self.steps += 1
            if self.steps > STEP_LIMIT:
                raise HuntSourceError("脚本没有结束")
            word = fn.code[pc]
            pc += 1
            op = OPCODES[word & 63]
            a, c, b, bx = word >> 6 & 255, word >> 14 & 511, word >> 23 & 511, word >> 14 & 0x3FFFF
            if op == "MOVE":
                reg[a] = reg.get(b)
            elif op == "LOADK":
                reg[a] = consts[bx]
            elif op == "LOADBOOL":
                reg[a] = bool(b)
                pc += bool(c)
            elif op == "LOADNIL":
                reg.update(dict.fromkeys(range(a, b + 1)))
            elif op == "GETGLOBAL":
                reg[a] = self.global_value(consts[bx])
            elif op == "GETTABLE":
                reg[a] = self.field_value(reg.get(b), rk(c))
            elif op == "SELF":
                owner = reg.get(b)
                reg[a + 1], reg[a] = owner, self.field_value(owner, rk(c))
            elif op == "SETTABLE":
                reg[a][rk(b)] = rk(c)
            elif op == "NEWTABLE":
                reg[a] = {}
            elif op == "SETLIST":
                count = b or top - a - 1
                reg[a].update({float((c - 1) * 50 + i): reg.get(a + i) for i in range(1, count + 1)})
            elif op == "LEN":
                reg[a] = float(len(reg[b]))
            elif op == "JMP":
                pc += bx - 131071
            elif op == "EQ":
                pc += same(rk(b), rk(c)) != bool(a)
            elif op == "LT":
                pc += (rk(b) < rk(c)) != bool(a)
            elif op == "LE":
                pc += (rk(b) <= rk(c)) != bool(a)
            elif op == "CLOSURE":
                reg[a] = fn.protos[bx]
            elif op == "CALL":
                stop = a + b if b else top
                values = self.call(reg.get(a), [reg.get(i) for i in range(a + 1, stop)])
                if c:
                    values = (values + [None] * c)[:c - 1]
                top = a + len(values)
                reg.update(enumerate(values, a))
            elif op == "RETURN":
                return [reg.get(i) for i in range(a, a + b - 1 if b else top)]
            else:
                raise HuntSourceError(f"脚本用到了还没支持的指令 {op}")


# ---------------------------------------------------------------------------
# 逐个选项运行对话
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class Branch:
    """选中一个选项后，客户端依次播放的正文行。"""
    menu: str
    option: str
    lines: tuple[str, ...]


class BackToMenu(Exception):
    pass


# 只影响演出、不影响播放哪几行的函数
STAGE_CALLS = {"PlayActionTimeline", "Wait", "TurnTo", "WaitForTurn", "LookAt", "AutoShake", "AddNestEventHandler"}


def run_dialogue(chunk: Proto, scene_name: str) -> list[Branch]:
    """把每个入口、每种任务进度、每个选项都走一遍。"""
    def once(entry: str | None, choices: list[int]) -> tuple[list[tuple[int, int]], list[str], Branch | None]:
        taken: list[tuple[int, int]] = []
        state: dict[tuple[str, object], object] = {}
        asked: list[tuple[str, str]] = []
        lines: list[str] = []

        def choose(count: int) -> int:
            at = len(taken)
            taken.append((choices[at] if at < len(choices) else 0, count))
            return taken[-1][0]

        def recall(name: str, quest: object, values: tuple):
            if (name, quest) not in state:
                state[name, quest] = values[choose(len(values))]
            return state[name, quest]

        def talk(*args) -> None:
            lines.extend(x for x in args if isinstance(x, str) and x.startswith("TEXT_"))

        def menu(_self, question, *options) -> float:
            if any(question == seen for seen, _ in asked):
                raise BackToMenu
            picked = choose(len(options))
            asked.append((question, options[picked]))
            lines.clear()
            return float(picked + 1)

        methods = {
            "Talk": talk,
            "Menu": menu,
            "IsQuestCompleted": lambda _self, quest: recall("done", quest, (False, True)),
            "GetQuestSequence": lambda _self, quest: recall("step", quest, (0.0, 1.0, 255.0)),
            **dict.fromkeys(STAGE_CALLS, lambda *_: None),
        }

        def field_value(owner, key):
            if owner is scene or not isinstance(owner, dict):
                # 脚本对象上没有定义的大写名字是客户端常量：正文行键、任务、动作、版本开关
                found = scene.get(key) if owner is scene else None
                found = found or methods.get(key)
                if found is None and not re.fullmatch(r"[A-Z][A-Z0-9_]*", str(key)):
                    raise HuntSourceError(f"{scene_name}：脚本用到了还没支持的函数 {key}")
                return found or key
            return owner.get(key)

        scene: dict = {}
        library = {"insert": lambda table, value: table.update({float(len(table) + 1): value})}
        unpack = lambda table: [table[float(i)] for i in range(1, len(table) + 1)]  # noqa: E731
        known = {"print": lambda *_: None, "table": library, "unpack": unpack, scene_name: scene}

        def global_value(name: str):
            if name not in known:
                raise HuntSourceError(f"{scene_name}：脚本用到了还没支持的全局变量 {name}")
            return known[name]

        vm = Interpreter(global_value, field_value)
        vm.call(chunk, [])
        if entry is None:
            entries.extend(sorted(name for name in scene if name.startswith("OnScene")))
            return [], [], None
        try:
            vm.call(scene[entry], [scene, "pc", "npc"])
        except BackToMenu:
            pass
        return taken, lines, Branch(*asked[-1], tuple(lines)) if asked else None

    entries: list[str] = []
    once(None, [])
    found: dict[Branch, None] = {}
    for entry in entries:
        choices: list[int] = []
        while True:
            taken, _, branch = once(entry, choices)
            if branch and branch.lines:
                found.setdefault(branch)
            # 换下一种走法：最后一个还有剩余选择的分叉加一
            while taken and taken[-1][0] + 1 == taken[-1][1]:
                taken.pop()
            if not taken:
                break
            choices = [pick for pick, _ in taken[:-1]] + [taken[-1][0] + 1]
    return sorted(found, key=lambda b: b.option)


def script_branches(pack: ScriptPack, script: str) -> list[Branch]:
    return run_dialogue(load_chunk(pack.read(script)), script.rsplit("_", 1)[0])


# ---------------------------------------------------------------------------
# 怪物和地点
# ---------------------------------------------------------------------------

def plain(name: str, loc: str) -> str:
    """去掉标题与名称表之间固定的写法差别：大小写、引号字形、中文名里的空格、英法文开头的冠词。"""
    text = re.sub(r"\s+", "" if loc == "zh-CN" else " ", name.replace("’", "'")).strip().lower()
    return re.sub(r"^(?:the|le|la|les) |^l'", "", text) if loc in ("en", "fr") else text


def german_forms(name: str) -> re.Pattern[str]:
    """德语名称表用 [a]、[t]、[p] 标出形容词词尾、冠词和复数的位置，标题里是变好的形式。"""
    body = re.escape(plain(name, "de"))
    for mark, forms in (("[a]", "(?:e|er|es|en|em)?"), ("[t]", "(?:der|die|das)"), ("[p]", "")):
        body = body.replace(re.escape(mark), forms)
    return re.compile(rf"(?:(?:der|die|das) )?{body}")


@dataclass
class Monster:
    id: str
    rank: str
    territories: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class Rumour:
    script: str
    branch: Branch
    monster: Monster
    territory: str
    map: str
    number: int

    @property
    def id(self) -> str:
        return f"hunt-{self.script.lower()}-{self.number}"

    def record(self) -> dict:
        """内部来源记录用，页面不读取。"""
        short = lambda key: re.search(r"(?:A\d+_)?\d+_\d+$", key)[0]  # noqa: E731
        return {
            "sources": [f"custom/{self.script}:{short(self.branch.option)}", f"BNpcName:{self.monster.id}",
                        f"TerritoryType:{self.territory}"],
            "script": f"game_script/custom/{self.script.rsplit('_', 1)[1][:3]}/{self.script}.luab",
            "option": self.branch.option,
            "lines": list(self.branch.lines),
            "monster": self.monster.id,
            "rank": self.monster.rank,
            "territory": self.territory,
            "map": self.map,
        }


class HuntTables:
    def __init__(self, sheet: Callable[[str, str], dict[str, list[str]]]) -> None:
        """sheet(表名, 语言) 返回 {行号: 整行}，整行第 0 列是行号。"""
        marks, groups = sheet("NotoriousMonster", "zh-CN"), sheet("NotoriousMonsterTerritory", "zh-CN")
        self.territory_map: dict[str, str] = {}
        self.monsters: dict[str, Monster] = {}
        for tid, row in sheet("TerritoryType", "zh-CN").items():
            group = groups.get(row[TERRITORY_MONSTERS_COLUMN])
            if not group or group[0] == "0":
                continue
            self.territory_map[tid] = row[7]
            listed = Counter(marks[x][3] for x in group[1:] if x and x != "0" and marks[x][2] in RANKS)
            ranks = {marks[x][3]: marks[x][2] for x in group[1:] if x and x != "0"}
            for monster, count in listed.items():
                # 同一张地图里列出多只的是精英怪物的随从，客户端没有给它们写传闻
                if count == 1:
                    entry = self.monsters.setdefault(monster, Monster(monster, RANKS[ranks[monster]]))
                    entry.territories.append(tid)
        npc_names = {loc: sheet("BNpcName", loc) for loc in LANGS}
        self.names = {loc: {m: rows[m][1] for m in self.monsters} for loc, rows in npc_names.items()}
        self.matchers = {loc: {m: self.matcher(loc, m) for m in self.monsters} for loc in LANGS}
        self.hunt_targets = {row[1]: row[4] for row in sheet("MobHuntTarget", "zh-CN").values() if row[1] in self.monsters}

    def matcher(self, loc: str, monster: str) -> Callable[[str], object]:
        special = TITLE_NAMES.get((loc, monster))
        if loc == "de" and not special:
            return german_forms(self.names[loc][monster]).fullmatch
        return plain(special or self.names[loc][monster], loc).__eq__

    def identify(self, titles: dict[str, str]) -> Monster | None:
        """返回标题介绍的怪物。五种语言都不是怪物标题时返回 None，其余不一致一律报错。"""
        parsed = {loc: TITLES[loc].fullmatch(titles.get(loc, "")) for loc in LANGS}
        if not any(parsed.values()):
            return None
        found: dict[str, list[str]] = {}
        for loc, hit in parsed.items():
            if not hit:
                raise HuntSourceError(f"{loc} 标题的写法不认识：{titles.get(loc)!r}")
            name = plain(next(part for part in hit.groups()[1:] if part), loc)
            found[loc] = [m for m, matches in self.matchers[loc].items() if matches(name)]
        answers = {tuple(ids) for ids in found.values()}
        if len(answers) != 1 or len(found["zh-CN"]) != 1:
            raise HuntSourceError(f"五种语言没有指向同一只怪物：{found}，标题 {titles}")
        monster = self.monsters[found["zh-CN"][0]]
        ranks = {hit[1] for hit in parsed.values()}
        if ranks != {monster.rank}:
            raise HuntSourceError(f"等级不符：标题 {ranks}，怪物表 {monster.rank}，标题 {titles}")
        return monster


def number_branches(branches: list[Branch]) -> Iterator[tuple[Branch, int]]:
    """条目编号沿用首行行号的十位段。两条传闻落在同一段时，后一条改用菜单选项的序号。"""
    tail = lambda key: int(key.rsplit("_", 1)[1])  # noqa: E731
    used: set[int] = set()
    for branch in branches:
        number = tail(branch.lines[0]) // 10
        if number in used:
            number = tail(branch.option)
        if number in used:
            raise HuntSourceError(f"条目编号重复：{branch.option}")
        used.add(number)
        yield branch, number


def read_rumours(
    scripts: list[str],
    cn_pack: ScriptPack,
    gl_pack: ScriptPack,
    tables: HuntTables,
    titles_of: Callable[[str, str], dict[str, str]],
) -> dict[str, list[Rumour]]:
    """titles_of(剧本, 行键) 返回该行五种语言的文字。结果按剧本分组，组内保持菜单顺序。"""
    out: dict[str, list[Rumour]] = {}
    seen: dict[str, str] = {}
    for script in scripts:
        branches = script_branches(cn_pack, script)
        if branches != script_branches(gl_pack, script):
            raise HuntSourceError(f"{script}：国服和国际服的对话分支不同，请分别核对")
        named = []
        for branch in branches:
            try:
                monster = tables.identify(titles_of(script, branch.option))
            except HuntSourceError as exc:
                raise HuntSourceError(f"{script} {branch.option}：{exc}") from None
            if monster:
                named.append((branch, monster))
        options = Counter(b.option for b, _ in named)
        if options and max(options.values()) > 1:
            raise HuntSourceError(f"{script}：同一选项会播放不同正文 {[k for k, v in options.items() if v > 1]}")
        lines = Counter(line for b, _ in named for line in b.lines)
        if lines and max(lines.values()) > 1:
            raise HuntSourceError(f"{script}：两条传闻共用正文行 {[k for k, v in lines.items() if v > 1]}")

        menus: dict[str, list[Monster]] = defaultdict(list)
        for branch, monster in named:
            menus[branch.menu].append(monster)
        place = {}
        for menu, monsters in menus.items():
            shared = set.intersection(*(set(m.territories) for m in monsters))
            if len(shared) != 1:
                raise HuntSourceError(f"{script} {menu}：这些怪物没有唯一的共同地图 {sorted(shared)}")
            place[menu] = shared.pop()

        out[script] = []
        monster_of = dict((b, m) for b, m in named)
        for branch, number in number_branches([b for b, _ in named]):
            monster, territory = monster_of[branch], place[branch.menu]
            rumour = Rumour(script, branch, monster, territory, tables.territory_map[territory], number)
            if monster.id in seen:
                raise HuntSourceError(f"怪物 {monster.id} 有两条传闻：{seen[monster.id]}、{rumour.id}")
            if tables.hunt_targets.get(monster.id, rumour.map) != rumour.map:
                raise HuntSourceError(f"{rumour.id}：地图 {rumour.map} 与狩猎目标表 {tables.hunt_targets[monster.id]} 不同")
            seen[monster.id] = rumour.id
            out[script].append(rumour)
    missing = sorted(tables.monsters.keys() - seen.keys(), key=int)
    if missing:
        raise HuntSourceError(f"{len(missing)} 只精英怪物没有传闻：{[tables.names['zh-CN'][m] for m in missing]}")
    return out
