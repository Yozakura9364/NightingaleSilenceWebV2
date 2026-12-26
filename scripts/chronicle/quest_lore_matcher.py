#!/usr/bin/env python3
"""
全量任务剧本（0a0000 exd/quest/*）五语风物对白扫描器。

设计目标：
- 彻底摒弃「仅按任务接取坐标硬挂任务 + 仅读配音过场子集」的旧做法；
- 直接扫描国服客户端（chs）全部 5,300+ 张任务剧本 EXD，筛选真正对目标地区/城邦/聚落
  有「地理气候、建城历史、物种生态、生计产业、风俗信仰、族群生活」描述的 NPC 台词；
- 按命中的完全相同行键（TEXT_<QUEST>_<SPEAKER>_...）同步从国际服客户端提取 ja / en / de / fr 原文，
  并通过 Quest.csv + ENpcResident.csv 解析五语官方 NPC 说话人译名；
- 宁缺毋滥：无真实风物描述台词的跑腿任务一律不收录。
"""

from __future__ import annotations

import re
import struct
import zlib
from pathlib import Path

GENERIC_SHORT_NAMES = {
    "外环", "中环", "内环", "上层", "下层", "新街", "旧街", "市场", "广场",
    "港口", "码头", "神殿", "王宫", "农庄", "牧场", "大桥", "栈桥", "灯塔",
    "矿山", "温泉", "遗迹", "聚落", "村落", "营地", "前哨", "高地", "低地",
}

# 地理、气候、历史、建筑、生计、物产、民俗、族群特征词库（带分值权重）
LORE_INDICATORS: tuple[tuple[str, int], ...] = (
    # 建制沿革与地名渊源
    ("建于", 3), ("建立", 2), ("建造", 3), ("修建", 3), ("筑起", 3), ("建成", 3),
    ("增建", 3), ("改筑", 3), ("开垦", 3), ("开辟", 3), ("发源", 3), ("起源", 3),
    ("得名", 4), ("之所以叫", 4), ("被称为", 3), ("被誉为", 3), ("意为", 3),
    ("历史", 3), ("原本是", 3), ("原本只", 3), ("曾经是", 3), ("曾是", 3), ("以前是", 3),
    ("古时", 3), ("古老", 2), ("先民", 3), ("祖先", 2), ("定居", 3), ("聚居", 3),
    ("迁徙", 3), ("移民", 3), ("流民", 3), ("难民", 2), ("殖民", 3), ("建国", 3),
    ("废墟", 2), ("遗迹", 2), ("旧址", 3), ("传说", 2),
    # 地理地形与气候生态
    ("气候", 4), ("温带", 3), ("寒带", 3), ("热带", 3), ("严寒", 3), ("酷暑", 3),
    ("潮湿", 3), ("干旱", 3), ("雨季", 3), ("降雪", 3), ("海风", 3), ("潮风", 3),
    ("风沙", 3), ("地形", 4), ("地势", 3), ("海拔", 3), ("盆地", 3), ("峡谷", 3),
    ("断崖", 2), ("土壤", 3), ("肥沃", 3), ("贫瘠", 3), ("水源", 3), ("河水", 2),
    ("浇灌", 3), ("灌溉", 3), ("地下水", 3), ("地下深处", 3), ("港湾", 3), ("良港", 4),
    ("生态", 3), ("物种", 3), ("栖息", 3), ("繁殖", 2), ("环境以太", 3), ("地脉", 2),
    # 生计、贸易与地方产业
    ("生计", 4), ("产业", 3), ("特产", 4), ("盛产", 4), ("名产", 4), ("主业", 3),
    ("栽培", 3), ("种植", 3), ("耕作", 3), ("农作物", 3), ("果树", 3), ("葡萄", 2),
    ("小麦", 2), ("风车", 3), ("研磨", 3), ("畜牧", 3), ("放牧", 3), ("游牧", 4),
    ("渔业", 4), ("捕鱼", 2), ("海运", 4), ("航运", 4), ("商船", 2), ("贸易", 3),
    ("通商", 3), ("港口城市", 4), ("海盗", 2), ("造船", 3), ("锻铁", 3), ("锻冶", 3),
    ("采掘", 3), ("矿脉", 3), ("青磷水", 2), ("酿造", 3), ("工坊", 2), ("集市", 2),
    # 人文风俗、制度与族群生活
    ("风俗", 4), ("习俗", 4), ("传统", 3), ("惯例", 2), ("礼仪", 3), ("节庆", 3),
    ("祭典", 3), ("仪式", 2), ("信仰", 3), ("供奉", 3), ("守护神", 3), ("部族", 3),
    ("氏族", 3), ("部落", 3), ("民族", 3), ("种族", 2), ("生活着", 3), ("居住着", 3),
    ("世代", 3), ("祖传", 3), ("格言", 3), ("哲学家议会", 2), ("最高学府", 3),
    ("城邦", 2), ("王都", 2), ("首都", 2), ("建筑", 2), ("石造", 3),
)

LOCAL_DEICTIC_PHRASES = (
    "这座城", "这座都", "这座岛", "这座村", "这座镇", "这座山", "这座塔", "这座农庄",
    "这片土地", "这片森林", "这片草原", "这片荒野", "这片沙漠", "这片海域", "这片湖",
    "这个国家", "这个村", "这个镇", "这个部族", "这里的气候", "这里的土地", "这里的居民",
    "我们村", "我们镇", "我们部族", "我们一族", "本地", "当地",
)

ERRAND_PENALTIES: tuple[tuple[str, int], ...] = (
    ("去向", 5), ("快去", 5), ("赶快去", 5), ("立刻前往", 5), ("去把", 5),
    ("交给", 4), ("转交", 4), ("带去给", 5), ("打倒", 5), ("消灭", 5),
    ("讨伐", 4), ("收拾掉", 5), ("等着你", 5), ("在那边等", 5), ("收下报酬", 6),
    ("这点报酬", 6), ("传来了不妙的消息", 8), ("不好了", 4), ("小心行事", 4),
    ("做好准备", 4), ("跟我来", 4), ("替我问候", 5),
)

# 口语简称与文化圈别名表：让 NPC 自然对白里的常用称呼准确命中地图节点
NODE_DIALOGUE_ALIASES: dict[str, tuple[str, ...]] = {
    "hydaelyn": ("原初世界", "亚伊太利斯"),
    "aldenard": ("艾欧泽亚", "阿尔迪纳德"),
    "la-noscea": ("拉诺西亚", "威尔布兰德岛"),
    "limsa-lower": ("利姆萨·罗敏萨", "海之都"),
    "limsa-upper": ("利姆萨·罗敏萨", "上层甲板"),
    "black-shroud": ("黑衣森林",),
    "zone-f1t1": ("格里达尼亚", "森之都"),
    "zone-f1t2": ("格里达尼亚", "旧街"),
    "thanalan": ("萨纳兰",),
    "zone-w1t1-01": ("乌尔达哈", "沙之都"),
    "zone-w1t2-01": ("乌尔达哈", "来生回廊"),
    "coerthas": ("库尔札斯",),
    "zone-r2t1": ("伊修加德", "基础层"),
    "zone-r2t2": ("伊修加德", "砥柱层", "皇都"),
    "zone-r1h1-01": ("穹顶皓天", "天穹街"),
    "mor-dhona": ("摩杜纳", "丧灵钟"),
    "zone-l1f1-01": ("摩杜纳", "丧灵钟", "银泪湖"),
    "abalathia": ("阿巴拉提亚",),
    "zone-a2f1": ("阿巴拉提亚云海", "云海"),
    "zone-a2f2": ("阿济兹拉", "魔大陆"),
    "dravania": ("龙堡",),
    "zone-d2t1": ("田园郡", "萨雷安殖民都市"),
    "zone-d2f2": ("龙堡内陆低地", "萨雷安殖民"),
    "gyr-abania": ("基拉巴尼亚", "阿拉米格"),
    "zone-g3t1": ("神拳痕",),
    "othard": ("奥萨德",),
    "yanxia": ("延夏", "多玛", "无二江"),
    "doman-enclave": ("多玛飞地", "多玛城"),
    "azim-steppe": ("太阳神草原", "大草原", "晨曦王座", "重逢集市"),
    "ruby-sea": ("红玉海", "碧玉水", "紫水宫"),
    "hingashi": ("远东之国",),
    "kugane": ("黄金港",),
    "dalmasca": ("达尔马斯卡", "拉巴纳斯塔"),
    "rabanastre": ("拉巴纳斯塔", "勒萨利亚"),
    "ridorana": ("黎铎拉纳", "大灯塔"),
    "golmore": ("瓯博讷", "葛尔摩大密林", "戈尔摩"),
    "ilsabard": ("伊尔萨巴德", "加雷马帝国"),
    "zone-m5f2": ("加雷马", "帝都"),
    "zone-m5t1": ("拉札罕",),
    "zone-m5f1": ("萨维奈岛", "萨维奈"),
    "bozja": ("博兹雅",),
    "zadnor": ("扎杜诺尔",),
    "northern-empty": ("北洋", "北洋群岛"),
    "sharlayan": ("萨雷安",),
    "zone-k5t1": ("旧萨雷安", "萨雷安魔法大学", "哲学家议会", "知识神海港"),
    "zone-k5f1": ("迷津",),
    "aerslaent": ("埃尔斯兰特",),
    "isle-of-val": ("瓦尔岛", "禁地优雷卡"),
    "nagxia": ("纳夏",),
    "the-burn": ("终末焦土",),
    "nhaama-desert": ("月神沙漠",),
    "skatay-range": ("斯卡提山脉",),
    "tail-mountains": ("尾山山脉",),
    "blindfrost": ("盲霜",),
    "valnain": ("瓦尔奈",),
    "nalbina": ("那尔比纳",),
    "corvos": ("科尔沃", "安乐之所"),
    "near-east": ("近东",),
    "werlyt": ("维尔利特", "盖姆隆"),
    "landis": ("兰蒂斯",),
    "koshu": ("红州", "大天山"),
    "bukyo": ("武京",),
    "shishu": ("紫州",),
    "xelphatol": ("塞尔法特尔",),
    "paglthan": ("帕戈尔赞", "佐尔玛刻"),
    "cieldalaes": ("谢尔达莱",),
    "mazlaya": ("马兹拉雅",),
    "meracydia": ("美拉西迪亚", "梅拉西迪亚", "南方大陆"),
    "south-sea-isles": ("南洋群岛", "南洋诸岛"),
    "sea-of-stars": ("星外天域",),
    "zone-u5f1": ("叹息海", "月球"),
    "zone-u5f2": ("天外天垓",),
    "first-world": ("第一世界", "诺弗兰特"),
    "norvrandt": ("诺弗兰特",),
    "crystarium": ("水晶都",),
    "eulmore": ("游末邦",),
    "lakeland": ("雷克兰德", "乔布要塞"),
    "kholusia": ("珂露西亚",),
    "amh-araeng": ("安穆·艾兰", "旅滩", "图姆拉村"),
    "il-mheg": ("伊尔美格", "妖灵乡", "梦羽城"),
    "raktika": ("拉凯提卡", "隆卡", "范诺村", "蛇枝"),
    "tempest": ("黑风海", "亚马乌罗提", "昂朵"),
    "ancient-world": ("古代世界", "厄尔庇斯", "亚马乌罗提"),
    "zone-n5f1": ("厄尔庇斯",),
    "tural": ("图拉尔", "图莱尤拉"),
    "yok-tural": ("尤卡图拉尔",),
    "xak-tural": ("萨卡图拉尔",),
    "zone-y6t1": ("图莱尤拉",),
    "zone-y6f1": ("奥阔帕恰山", "瓦利卡"),
    "zone-y6f2": ("克扎玛乌卡湿地",),
    "zone-y6f3": ("亚克特尔树海", "玛穆克"),
    "zone-x6t1": ("九号解决方案", "亚历山德里亚"),
    "zone-x6f1": ("夏劳尼荒野",),
    "zone-x6f2": ("遗产之地",),
    "zone-x6f3": ("活着的记忆",),
    "unlost-world": ("活着的记忆", "无失世界"),
}

MAJOR_PLACE_KEYWORDS = (
    "利姆萨·罗敏萨", "格里达尼亚", "乌尔达哈", "伊修加德", "阿拉米格",
    "多玛", "黄金港", "萨雷安", "加雷马", "水晶都", "游末邦",
    "拉札罕", "萨维奈", "图莱尤拉", "拉巴纳斯塔", "达尔马斯卡", "博兹雅", "瓦尔岛",
    "纳夏", "科尔沃", "维尔利特", "美拉西迪亚", "梅拉西迪亚", "南洋群岛",
    "塞尔法特尔", "帕戈尔赞", "谢尔达莱", "红州", "武京", "紫州", "终末焦土",
)

ICONIC_SPEAKER_FALLBACK: dict[str, dict[str, str]] = {
    "YSHTOLA": {"zh-CN": "雅·修特拉", "ja": "ヤ・シュトラ", "en": "Y'shtola", "de": "Y'shtola", "fr": "Y'shtola"},
    "ALPHINAUD": {"zh-CN": "阿尔菲诺", "ja": "アルフィノ", "en": "Alphinaud", "de": "Alphinaud", "fr": "Alphinaud"},
    "ALISAIE": {"zh-CN": "阿莉塞", "ja": "アリゼー", "en": "Alisaie", "de": "Alisaie", "fr": "Alisaie"},
    "URIANGER": {"zh-CN": "于里昂热", "ja": "ウリエンジェ", "en": "Urianger", "de": "Urianger", "fr": "Urianger"},
    "THANCRED": {"zh-CN": "桑克瑞德", "ja": "サンクレッド", "en": "Thancred", "de": "Thancred", "fr": "Thancred"},
    "GRAHATIA": {"zh-CN": "古·拉哈·提亚", "ja": "グ・ラハ・ティア", "en": "G'raha Tia", "de": "G'raha Tia", "fr": "G'raha Tia"},
    "CRYSTALEXARCH": {"zh-CN": "水晶公", "ja": "水晶公", "en": "Crystal Exarch", "de": "Kristallexarch", "fr": "Exarque du Cristal"},
    "ESTINIEN": {"zh-CN": "埃斯蒂尼安", "ja": "エスティニアン", "en": "Estinien", "de": "Estinien", "fr": "Estinien"},
    "KRILE": {"zh-CN": "可露儿", "ja": "クルル", "en": "Krile", "de": "Krile", "fr": "Krile"},
    "TATARU": {"zh-CN": "塔塔露", "ja": "タタル", "en": "Tataru", "de": "Tataru", "fr": "Tataru"},
    "ERENVILLE": {"zh-CN": "埃伦维尔", "ja": "エレンヴィル", "en": "Erenville", "de": "Erenville", "fr": "Erenville"},
    "WUKLAMAT": {"zh-CN": "乌克·拉玛特", "ja": "ウクラマト", "en": "Wuk Lamat", "de": "Wuk Lamat", "fr": "Wuk Lamat"},
    "KOANA": {"zh-CN": "柯纳", "ja": "コーナ", "en": "Koana", "de": "Koana", "fr": "Koana"},
    "SPHEENE": {"zh-CN": "斯菲因", "ja": "スフェーン", "en": "Spheene", "de": "Spheene", "fr": "Spheene"},
    "EMETSELCH": {"zh-CN": "爱梅特赛尔克", "ja": "エメトセルク", "en": "Emet-Selch", "de": "Emet-Selch", "fr": "Emet-Selch"},
    "HYTHLODAEUS": {"zh-CN": "希斯拉德", "ja": "ヒュトロダエウス", "en": "Hythlodaeus", "de": "Hythlodaeus", "fr": "Hythlodaeus"},
    "VENAT": {"zh-CN": "维涅斯", "ja": "ヴェーネス", "en": "Venat", "de": "Venat", "fr": "Venat"},
    "RYNE": {"zh-CN": "琳", "ja": "リーン", "en": "Ryne", "de": "Ryne", "fr": "Ryne"},
    "LYNA": {"zh-CN": "莱楠", "ja": "ライナ", "en": "Lyna", "de": "Lyna", "fr": "Lyna"},
    "MERLWYB": {"zh-CN": "梅尔维布", "ja": "メルウィブ", "en": "Merlwyb", "de": "Merlwyb", "fr": "Merlwyb"},
    "KANESENNA": {"zh-CN": "嘉恩·艾·神纳", "ja": "カヌ・エ・センナ", "en": "Kan-E-Senna", "de": "Kan-E-Senna", "fr": "Kan-E-Senna"},
    "RAUBAHN": {"zh-CN": "劳班", "ja": "ラウバーン", "en": "Raubahn", "de": "Raubahn", "fr": "Raubahn"},
    "NANAMO": {"zh-CN": "娜娜莫·乌尔·娜莫", "ja": "ナナモ・ウル・ナモ", "en": "Nanamo Ul Namo", "de": "Nanamo Ul Namo", "fr": "Nanamo Ul Namo"},
    "AYMERIC": {"zh-CN": "艾默里克", "ja": "アイメリク", "en": "Aymeric", "de": "Aymeric", "fr": "Aymeric"},
    "HIEN": {"zh-CN": "飞燕", "ja": "ヒエン", "en": "Hien", "de": "Hien", "fr": "Hien"},
    "HANCOCK": {"zh-CN": "汉考克", "ja": "ハンコック", "en": "Hancock", "de": "Hancock", "fr": "Hancock"},
    "CID": {"zh-CN": "西德", "ja": "シド", "en": "Cid", "de": "Cid", "fr": "Cid"},
}

PLAYER_PLACEHOLDER = {
    "zh-CN": "冒险者",
    "ja": "冒険者",
    "en": "adventurer",
    "de": "Abenteurer",
    "fr": "aventurier",
}


def decode_sestring_bytes(raw_bytes: bytes, lang: str) -> tuple[str, bool]:
    """
    解析 EXD 二进制 SeString，还原自然文本：
    - CJK 语言（chs/ja）软换行直接无缝拼接，西文（en/de/fr）以空格拼接；
    - 标记是否含有玩家角色名动态宏（用于排序时优先纯风物叙述句，并将残余角色名宏平滑替换为“冒险者”）。
    """
    segments: list[str] = []
    cur = bytearray()
    has_player_macro = False
    i = 0
    n = len(raw_bytes)
    while i < n:
        b = raw_bytes[i]
        if b != 0x02:
            cur.append(b)
            i += 1
            continue
        if i + 2 >= n:
            break
        tag = raw_bytes[i + 1]
        lb = raw_bytes[i + 2]
        if lb < 0xF0:
            plen = lb - 1
            pstart = i + 3
        elif lb == 0xF0 and i + 3 < n:
            plen = raw_bytes[i + 3]
            pstart = i + 4
        elif lb == 0xF1 and i + 4 < n:
            plen = (raw_bytes[i + 3] << 8) | raw_bytes[i + 4]
            pstart = i + 5
        elif lb == 0xF2 and i + 5 < n:
            plen = (raw_bytes[i + 3] << 16) | (raw_bytes[i + 4] << 8) | raw_bytes[i + 5]
            pstart = i + 6
        else:
            end3 = raw_bytes.find(b"\x03", i + 2)
            i = (end3 + 1) if end3 != -1 else n
            continue
        pend = min(n, pstart + plen)

        if tag == 0x10:  # NewLine
            if cur:
                segments.append(cur.decode("utf-8", errors="replace").strip(" \t\u3000"))
                cur.clear()
        elif tag in (0x22, 0x29):  # Player/Object name macro
            has_player_macro = True
            loc_key = "zh-CN" if lang == "chs" else lang
            cur.extend(PLAYER_PLACEHOLDER.get(loc_key, "adventurer").encode("utf-8"))
        elif tag == 0x08:  # Conditional <If> macro: extract first printable UTF-8 span inside payload if any
            has_player_macro = True
            payload = raw_bytes[pstart:pend]
            m = re.search(rb"[\x20-\x7e\xc2-\xf4][\x20-\x7e\x80-\xf4]{0,24}", payload)
            if m:
                cand = m.group(0).decode("utf-8", errors="ignore").strip()
                if cand and cand.isprintable():
                    cur.extend(cand.encode("utf-8"))

        i = pend + (1 if pend < n and raw_bytes[pend] == 0x03 else 0)

    if cur:
        segments.append(cur.decode("utf-8", errors="replace").strip(" \t\u3000"))

    segments = [s for s in segments if s]
    if not segments:
        return "", has_player_macro

    if lang in ("chs", "ja"):
        joined = "".join(segments)
    else:
        joined = " ".join(segments)
    joined = re.sub(r"[\ue000-\uf8ff]", "", joined)
    joined = re.sub(r"\s{2,}", " ", joined).strip()
    return joined, has_player_macro


class FastExdSqPack:
    """轻量只读 0a0000 EXD 读取器（支持 ffxiv + ex1..ex5 全资料片索引）。"""

    def __init__(self, sqpack_dir: Path):
        self.entries: dict[int, tuple[Path, int]] = {}
        self.fps: dict[Path, object] = {}
        for sub in ("ffxiv", "ex1", "ex2", "ex3", "ex4", "ex5"):
            cat_prefix = f"0a0{sub[-1] if sub != 'ffxiv' else '0'}00"
            idx_p = sqpack_dir / sub / f"{cat_prefix}.win32.index"
            if not idx_p.is_file():
                continue
            buf = idx_p.read_bytes()
            seg_off, seg_sz = struct.unpack_from("<II", buf, 0x408)
            for pos in range(seg_off, seg_off + seg_sz, 16):
                h64, data = struct.unpack_from("<QI", buf, pos)
                dat_num = (data & 0x0E) >> 1
                foff = (data & 0xFFFFFFF0) << 3
                dat_p = sqpack_dir / sub / f"{cat_prefix}.win32.dat{dat_num}"
                self.entries[h64] = (dat_p, foff)

    def close(self) -> None:
        for fp in self.fps.values():
            try:
                fp.close()  # type: ignore[attr-defined]
            except Exception:
                pass
        self.fps.clear()

    @staticmethod
    def hash_vpath(vpath: str) -> int:
        low = vpath.lower()
        d, f = low.rsplit("/", 1)
        return ((zlib.crc32(d.encode("ascii")) ^ 0xFFFFFFFF) << 32) | (
            zlib.crc32(f.encode("ascii")) ^ 0xFFFFFFFF
        )

    def read_quest_lines(self, qcode: str, lang_suffix: str) -> list[tuple[str, str, bool]]:
        sub = qcode.split("_")[-1][:3]
        vpath = f"exd/quest/{sub}/{qcode}_0_{lang_suffix}.exd"
        hit = self.entries.get(self.hash_vpath(vpath))
        if not hit:
            return []
        dat_p, off = hit
        fp = self.fps.get(dat_p)
        if fp is None:
            fp = dat_p.open("rb")
            self.fps[dat_p] = fp
        fp.seek(off)  # type: ignore[attr-defined]
        hdr_sz, _ftype, raw_sz, _, _, num_blocks = struct.unpack("<IIIIIH", fp.read(22))  # type: ignore[attr-defined]
        fp.seek(off + 24)  # type: ignore[attr-defined]
        b_infos = [struct.unpack("<IHH", fp.read(8)) for _ in range(num_blocks)]  # type: ignore[attr-defined]
        buf = bytearray()
        for boff, _, _ in b_infos:
            fp.seek(off + hdr_sz + boff)  # type: ignore[attr-defined]
            _bsz, _, csz, usz = struct.unpack("<IIII", fp.read(16))  # type: ignore[attr-defined]
            if csz < 32000:
                buf.extend(zlib.decompress(fp.read(csz), -15))  # type: ignore[attr-defined]
            else:
                buf.extend(fp.read(usz))  # type: ignore[attr-defined]
        exd = bytes(buf[:raw_sz])
        if exd[:4] != b"EXDF":
            return []
        dsz = struct.unpack_from(">I", exd, 8)[0]
        out: list[tuple[str, str, bool]] = []
        for ei in range(dsz // 8):
            _rid, row_off = struct.unpack_from(">II", exd, 0x20 + ei * 8)
            row_len, _ = struct.unpack_from(">IH", exd, row_off)
            fdata = row_off + 6
            sbase = fdata + 8
            rel0, rel1 = struct.unpack_from(">II", exd, fdata)
            limit = row_off + 6 + row_len
            p0, p1 = sbase + rel0, sbase + rel1
            e0 = exd.find(b"\x00", p0, limit)
            e1 = exd.find(b"\x00", p1, limit)
            k = exd[p0 : (e0 if e0 != -1 else limit)].decode("utf-8", errors="replace")
            v, has_macro = decode_sestring_bytes(exd[p1 : (e1 if e1 != -1 else limit)], lang_suffix)
            if v:
                out.append((k, v, has_macro))
        return out


def normalize_ascii_token(name: str) -> str:
    return re.sub(r"[^A-Z0-9]", "", name.upper())


def extract_speaker_token(line_key: str) -> str:
    if not line_key.startswith("TEXT_"):
        return ""
    parts = line_key.split("_")
    if len(parts) < 5:
        return ""
    tok = parts[3]
    if tok in ("SEQ", "TODO", "SYSTEM", "QIB", "BALLOON", "POP", "ACCESS"):
        return ""
    return tok


def match_place_descriptive_quests(
    *,
    cn_sqpack_dir: Path,
    global_sqpack_dir: Path | None,
    q_rows_raw: list[list[str]],
    q_idx: dict[str, int],
    enpc_i18n: dict[str, dict[str, str]],
    level_by_id: dict[str, list[str]],
    lv_idx: dict[str, int],
    map_by_row: dict[str, list[str]],
    m_idx: dict[str, int],
    map_row_to_zone_node: dict[str, str],
    nodes_meta: list[dict],
    locales: tuple[str, ...],
) -> tuple[dict[str, list[str]], dict[str, dict]]:
    """
    扫描全量任务剧本，返回：
      (node_quest_ids: dict[nodeId, list[questIdStr]], quests_dict: dict[questIdStr, questEntryDict])
    """
    # 1. 构建全局英文 NPC 名称 -> ENpcId 索引，用于说话人 Token 还原
    global_token_to_enpc: dict[str, str] = {}
    suffix_token_to_enpc: dict[str, str] = {}
    for eid, names in enpc_i18n.items():
        en_name = names.get("en", "")
        if not en_name:
            continue
        full_tok = normalize_ascii_token(en_name)
        if full_tok and full_tok not in global_token_to_enpc:
            global_token_to_enpc[full_tok] = eid
        words = [normalize_ascii_token(w) for w in en_name.split() if normalize_ascii_token(w)]
        if len(words) >= 2:
            fl_tok = words[0] + words[-1]
            if fl_tok not in global_token_to_enpc:
                global_token_to_enpc[fl_tok] = eid
            if len(words[-1]) >= 5 and words[-1] not in suffix_token_to_enpc:
                suffix_token_to_enpc[words[-1]] = eid
        if words and len(words[0]) >= 4 and words[0] not in global_token_to_enpc:
            global_token_to_enpc[words[0]] = eid

    # 2. 为每个地图节点建立匹配关键词组与所属父级区域约束
    node_by_id = {n["id"]: n for n in nodes_meta}
    children_names_by_zone: dict[str, list[str]] = {}
    for n in nodes_meta:
        if n["tier"] == "locality" and n["parentId"]:
            zh = n["names"].get("zh-CN", "")
            if len(zh) >= 3 and zh not in GENERIC_SHORT_NAMES:
                children_names_by_zone.setdefault(n["parentId"], []).append(zh)

    # 组织需要扫描匹配的节点目标：(nodeId, tier, parentZoneOrSelf, exactAliases, requireSameZone)
    match_targets: list[tuple[str, str, str | None, tuple[str, ...], bool]] = []
    for n in nodes_meta:
        nid = n["id"]
        tier = n["tier"]
        zh = n["names"].get("zh-CN", "").strip()
        if not zh:
            continue
        aliases = list(NODE_DIALOGUE_ALIASES.get(nid, ()))
        if zh not in aliases:
            aliases.insert(0, zh)
        # 清洗带括号附注的小水晶名称，如「斧术师行会前（珊瑚塔）」-> 提取「斧术师行会」「珊瑚塔」
        clean_aliases: list[str] = []
        for al in aliases:
            if "（" in al and "）" in al:
                main_part, sub_part = al.split("（", 1)
                main_part = main_part.rstrip("前").strip()
                sub_part = sub_part.rstrip("）").strip()
                for seg in [main_part] + sub_part.split("/"):
                    seg = seg.strip()
                    if len(seg) >= 2 and seg not in clean_aliases:
                        clean_aliases.append(seg)
            else:
                base_al = al.rstrip("前") if (tier == "locality" and len(al) >= 5 and al.endswith("前")) else al
                if len(base_al) >= 2 and base_al not in clean_aliases:
                    clean_aliases.append(base_al)

        if not clean_aliases:
            continue
        is_generic_short = all(len(a) <= 2 or a in GENERIC_SHORT_NAMES for a in clean_aliases)
        owner_zone = nid if tier == "zone" else (n["parentId"] if tier == "locality" else None)
        match_targets.append((nid, tier, owner_zone, tuple(clean_aliases), is_generic_short))

    # 建立关键词 -> 候选节点倒排索引，并收集全部区域/地域专名用于在地模式排他校验
    kw_to_targets: dict[str, list[tuple[str, str, str | None, bool]]] = {}
    zone_allowed_place_words: dict[str, set[str]] = {}
    all_non_locality_names: set[str] = set(MAJOR_PLACE_KEYWORDS)
    for nid, tier, owner_zone, aliases, req_same_zone in match_targets:
        if tier != "locality":
            for al in aliases:
                if len(al) >= 2:
                    all_non_locality_names.add(al)
        if owner_zone:
            zone_allowed_place_words.setdefault(owner_zone, set()).update(aliases)
            p_id = node_by_id[owner_zone].get("parentId")
            if p_id and p_id in node_by_id:
                p_zh = node_by_id[p_id]["names"].get("zh-CN", "")
                if p_zh:
                    zone_allowed_place_words[owner_zone].add(p_zh)
                zone_allowed_place_words[owner_zone].update(NODE_DIALOGUE_ALIASES.get(p_id, ()))
        for al in aliases:
            kw_to_targets.setdefault(al, []).append((nid, tier, owner_zone, req_same_zone))

    all_keywords = tuple(kw_to_targets.keys())
    LINE_TRIM_ERRANDS = (
        "讨伐", "报酬", "拜托", "去找", "来找我", "问问情报", "打听一下",
        "去向", "快去", "交给", "转交", "等着你", "劳驾", "帮个忙",
    )

    # 预提取每条任务的元数据与关联 ENpc 集合
    script_arg_cols = [
        q_idx[f"Script{{Arg}}[{k}]"]
        for k in range(50)
        if f"Script{{Arg}}[{k}]" in q_idx
    ]
    issuer_start_col = q_idx.get("Issuer{Start}", -1)
    target_end_col = q_idx.get("Target{End}", -1)
    issuer_loc_col = q_idx["Issuer{Location}"]

    cn_sq = FastExdSqPack(cn_sqpack_dir)
    gl_sq = FastExdSqPack(global_sqpack_dir) if (global_sqpack_dir and global_sqpack_dir.is_dir()) else None

    # node_candidates[nid] = list of (score, qid, qcode, qkind, qlvl, znode, xp, yp, spk_token, line_keys, quest_enpc_ids)
    node_candidates: dict[str, list[tuple]] = {}

    try:
        for r in q_rows_raw:
            if len(r) <= issuer_loc_col:
                continue
            qid = r[0]
            qname = r[q_idx["Name"]]
            qcode = r[q_idx["Id"]]
            if not qname or not qcode:
                continue

            lines_chs = cn_sq.read_quest_lines(qcode, "chs")
            if not lines_chs:
                continue

            # 过滤非台词系统行，组装带说话人标记的台词序列
            dlines: list[tuple[str, str, str, bool]] = []
            for lk, lv, has_macro in lines_chs:
                spk = extract_speaker_token(lk)
                if not spk or len(lv) < 12:
                    continue
                dlines.append((lk, spk, lv, has_macro))
            if not dlines:
                continue

            eit_val = r[-5] if len(r) >= 6 else "1"
            qkind = "msq" if eit_val == "3" else ("plus" if eit_val in ("8", "10") else "side")
            qlvl = int(r[q_idx["ClassJobLevel[0]"]] or "1")

            loc_id = r[issuer_loc_col]
            lv_row = level_by_id.get(loc_id)
            quest_zone: str | None = None
            xp: float | None = None
            yp: float | None = None
            if lv_row:
                mrow_id = lv_row[lv_idx["Map"]]
                quest_zone = map_row_to_zone_node.get(mrow_id)
                if quest_zone and mrow_id in map_by_row:
                    mrow = map_by_row[mrow_id]
                    sf = float(mrow[m_idx["SizeFactor"]] or "100") / 100.0
                    ox = float(mrow[m_idx["Offset{X}"]] or "0")
                    oy = float(mrow[m_idx["Offset{Y}"]] or "0")
                    wx = float(lv_row[lv_idx["X"]])
                    wz = float(lv_row[lv_idx["Z"]])
                    xp = round(max(2.0, min(98.0, ((1024.0 + (wx + ox) * sf) / 2048.0) * 100.0)), 2)
                    yp = round(max(2.0, min(98.0, ((1024.0 + (wz + oy) * sf) / 2048.0) * 100.0)), 2)

            # 先快速找出本任务整篇文本实际出现过的地名关键词，无任何命中且无所属区域则秒跳过
            full_blob = "\n".join(x[2] for x in dlines)
            present_kws = [kw for kw in all_keywords if kw in full_blob]
            if not present_kws and not quest_zone:
                continue

            # 收集本任务关联的 ENpc ID（用于准确还原说话人）
            quest_enpcs: list[str] = []
            for col_i in (issuer_start_col, target_end_col, *script_arg_cols):
                if 0 <= col_i < len(r):
                    val = r[col_i]
                    if val in enpc_i18n and val not in quest_enpcs:
                        quest_enpcs.append(val)

            # 逐窗口扫描同一说话人连续 1~3 句的风物描述强度
            best_for_node: dict[str, tuple[int, str, list[str]]] = {}
            n_dl = len(dlines)
            for idx in range(n_dl):
                lk0, spk0, lv0, mac0 = dlines[idx]
                win_keys = [lk0]
                win_texts = [lv0]
                macro_cnt = 1 if mac0 else 0
                for step in (1, 2):
                    if idx + step < n_dl and dlines[idx + step][1] == spk0:
                        next_txt = dlines[idx + step][2]
                        if sum(len(t) for t in win_texts) + len(next_txt) <= 230:
                            win_keys.append(dlines[idx + step][0])
                            win_texts.append(next_txt)
                            if dlines[idx + step][3]:
                                macro_cnt += 1
                    else:
                        break

                # 修剪窗口首尾纯跑腿/寒暄句，只保留真正承载风物描述的核心句
                while len(win_texts) > 1 and (
                    any(ew in win_texts[0] for ew in LINE_TRIM_ERRANDS)
                    or not any(lw in win_texts[0] for lw, _ in LORE_INDICATORS)
                ):
                    win_texts.pop(0)
                    win_keys.pop(0)
                while len(win_texts) > 1 and any(ew in win_texts[-1] for ew in LINE_TRIM_ERRANDS):
                    win_texts.pop()
                    win_keys.pop()

                passage = "\n".join(win_texts)
                plen = len(passage)
                if plen < 28:
                    continue

                lore_pts = 0
                lore_distinct = 0
                for w, pts in LORE_INDICATORS:
                    if w in passage:
                        lore_pts += pts
                        lore_distinct += 1
                if lore_distinct < 2 or lore_pts < 5:
                    continue

                err_pts = sum(pts for w, pts in ERRAND_PENALTIES if w in passage)
                if err_pts >= 5:
                    continue

                base_score = lore_pts - err_pts - macro_cnt * 2 + (2 if 45 <= plen <= 190 else 0)
                if base_score < 4:
                    continue

                # 统计段落中提及的其他大城邦/地域，防止借地谈他乡（如海都接任务却全篇讲萨雷安/瓦尔岛）
                mentioned_majors = [mp for mp in MAJOR_PLACE_KEYWORDS if mp in passage]

                # 路径 1：显式点名目标地名
                for kw in present_kws:
                    if kw not in passage:
                        continue
                    # 「萨雷安」消歧：低等级任务谈殖民废墟/北洋母邦，80+ 任务或旧萨雷安区内归旧萨雷安
                    for nid, tier, owner_zone, req_same_zone in kw_to_targets[kw]:
                        if req_same_zone and owner_zone != quest_zone:
                            continue
                        if nid == "zone-k5t1" and kw == "萨雷安" and qlvl < 80 and quest_zone != "zone-k5t1":
                            continue
                        # 主体聚焦检验：若段落点到了其他无从属关系的大城邦 2 次以上而目标仅顺带一提，剔除
                        other_major_hits = sum(
                            passage.count(mp)
                            for mp in mentioned_majors
                            if mp != kw and mp not in passage[:12]
                        )
                        kw_hits = passage.count(kw)
                        if other_major_hits >= kw_hits + 2:
                            continue
                        same_zone_bonus = 4 if (owner_zone and owner_zone == quest_zone) else 0
                        total_sc = base_score + min(4, kw_hits * 2) + same_zone_bonus
                        prev = best_for_node.get(nid)
                        if prev is None or total_sc > prev[0]:
                            best_for_node[nid] = (total_sc, spk0, list(win_keys))

                # 路径 2：在地 NPC 以「这座城 / 这片土地 / 本地聚落名」介绍当前所在区域风土（且未谈论任何外地城邦或他区专名）
                if quest_zone and not mentioned_majors:
                    allowed_local = zone_allowed_place_words.get(quest_zone, set())
                    mentions_other_zone = any(
                        ozn not in allowed_local and ozn in passage
                        for ozn in all_non_locality_names
                    )
                    if not mentions_other_zone:
                        has_deictic = any(dp in passage for dp in LOCAL_DEICTIC_PHRASES)
                        child_hits = [
                            cn for cn in children_names_by_zone.get(quest_zone, ())
                            if cn in passage
                        ]
                        min_base = 5 if child_hits else 6
                        if (has_deictic or child_hits) and base_score >= min_base:
                            total_sc = base_score + 3 + (2 if child_hits else 0)
                            prev = best_for_node.get(quest_zone)
                            if prev is None or total_sc > prev[0]:
                                best_for_node[quest_zone] = (total_sc, spk0, list(win_keys))

            for nid, (sc, spk_tok, lkeys) in best_for_node.items():
                node_candidates.setdefault(nid, []).append(
                    (sc, qid, qcode, qkind, qlvl, quest_zone, xp, yp, spk_tok, lkeys, quest_enpcs)
                )

        # 3. 为每个节点精选得分最高、内容不重复的代表性风物任务
        picked_per_node: dict[str, list[tuple]] = {}
        needed_quests: dict[str, tuple] = {}
        for nid, cands in node_candidates.items():
            tier = node_by_id[nid]["tier"]
            cap = 4 if tier == "locality" else 6
            cands.sort(key=lambda item: (-item[0], -int(item[4]), int(item[1])))
            chosen: list[tuple] = []
            seen_qids: set[str] = set()
            for item in cands:
                qid = item[1]
                if qid in seen_qids:
                    continue
                seen_qids.add(qid)
                chosen.append(item)
                # 同一任务若服务多个节点，保留首个高分片段作为该任务展示摘录
                if qid not in needed_quests or item[0] > needed_quests[qid][0]:
                    needed_quests[qid] = item
                if len(chosen) >= cap:
                    break
            if chosen:
                picked_per_node[nid] = chosen

        # 为尚无直属任务但下辖 Zone 已有风物描述任务的 Region 汇总最具代表性的 4 条下属风物任务
        for n in nodes_meta:
            if n["tier"] != "region":
                continue
            rid = n["id"]
            existing = list(picked_per_node.get(rid, []))
            seen_q = {it[1] for it in existing}
            if len(existing) >= 4:
                continue
            sub_pool: list[tuple] = []
            for zn in nodes_meta:
                if zn["parentId"] == rid and zn["id"] in picked_per_node:
                    sub_pool.extend(picked_per_node[zn["id"]][:2])
            sub_pool.sort(key=lambda item: (-item[0], int(item[1])))
            for it in sub_pool:
                if it[1] not in seen_q:
                    seen_q.add(it[1])
                    existing.append(it)
                    if len(existing) >= 4:
                        break
            if existing:
                picked_per_node[rid] = existing

        # 4. 仅为最终入选的精选任务提取五语台词原文与五语官方 NPC 说话人译名
        def resolve_speaker_names(spk_tok: str, quest_enpcs: list[str]) -> dict[str, str]:
            clean_tok = re.sub(r"\d+$", "", spk_tok)
            for cand_tok in (spk_tok, clean_tok):
                if not cand_tok:
                    continue
                # 优先在该任务绑定的 ENpc 演员表中精确或前缀匹配
                for eid in quest_enpcs:
                    en_n = normalize_ascii_token(enpc_i18n[eid].get("en", ""))
                    if en_n and (en_n == cand_tok or en_n.startswith(cand_tok) or cand_tok in en_n):
                        return dict(enpc_i18n[eid])
                if cand_tok in ICONIC_SPEAKER_FALLBACK:
                    base = ICONIC_SPEAKER_FALLBACK[cand_tok]
                    return {loc: base.get(loc) or base["en"] for loc in locales}
                if cand_tok in global_token_to_enpc:
                    return dict(enpc_i18n[global_token_to_enpc[cand_tok]])
                if cand_tok in suffix_token_to_enpc:
                    return dict(enpc_i18n[suffix_token_to_enpc[cand_tok]])
                if len(cand_tok) >= 7:
                    for gtok, geid in global_token_to_enpc.items():
                        if gtok.endswith(cand_tok) or cand_tok in gtok:
                            return dict(enpc_i18n[geid])
            fallback_label = clean_tok.title() if clean_tok else spk_tok
            return {loc: fallback_label for loc in locales}

        built_dialogues_by_qid: dict[str, list[dict]] = {}
        for qid, item in needed_quests.items():
            _sc, _qid, qcode, _qk, _ql, _zn, _xp, _yp, spk_tok, line_keys, q_enpcs = item
            speaker_i18n = resolve_speaker_names(spk_tok, q_enpcs)

            lang_line_maps: dict[str, dict[str, str]] = {}
            chs_map = {k: v for (k, v, _) in cn_sq.read_quest_lines(qcode, "chs")}
            lang_line_maps["zh-CN"] = chs_map
            if gl_sq is not None:
                for loc, lsuf in (("ja", "ja"), ("en", "en"), ("de", "de"), ("fr", "fr")):
                    lmap = {k: v for (k, v, _) in gl_sq.read_quest_lines(qcode, lsuf)}
                    if lmap:
                        lang_line_maps[loc] = lmap

            dlg_blocks: list[dict] = []
            for lk in line_keys:
                zh_line = lang_line_maps["zh-CN"].get(lk, "")
                if not zh_line:
                    continue
                lines_obj: dict[str, str] = {}
                for loc in locales:
                    lines_obj[loc] = (
                        lang_line_maps.get(loc, {}).get(lk)
                        or lang_line_maps.get("en", {}).get(lk)
                        or zh_line
                    )
                dlg_blocks.append(
                    {
                        "speaker": speaker_i18n,
                        "lines": lines_obj,
                    }
                )
            if dlg_blocks:
                built_dialogues_by_qid[qid] = dlg_blocks

    finally:
        cn_sq.close()
        if gl_sq is not None:
            gl_sq.close()

    node_quest_ids_out: dict[str, list[str]] = {}
    final_quest_meta: dict[str, tuple] = {}
    for nid, chosen in picked_per_node.items():
        valid_qids = [it[1] for it in chosen if it[1] in built_dialogues_by_qid]
        if valid_qids:
            node_quest_ids_out[nid] = valid_qids
            for it in chosen:
                if it[1] in built_dialogues_by_qid:
                    final_quest_meta[it[1]] = (it, built_dialogues_by_qid[it[1]])

    return node_quest_ids_out, final_quest_meta
