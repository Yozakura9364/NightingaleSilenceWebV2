#!/usr/bin/env python3
"""
全量任务剧本（0a0000 exd/quest/*）五语人文地理与区域风物扫描器。

设计目标（精选人文风物档，每张区域地图约 10~22 条）：
- 扫描国服客户端（chs）全部任务剧本 EXD，并同步提取国际服（ja / en / de / fr）同键台词与五语 NPC 译名；
- 支持解析 SeString 0x28 `<Sheet(EObj/EventItem/Item/BNpcName/ENpcResident/PlaceName, rowId)>` 动态名词宏，避免台词缺词；
- 按区域精选收录：
  1. 当地连续人文故事支线（区域多步故事链与风脉蓝 `+!` 风土支线）；
  2. 台词中确有生态、气候、建筑、生计、饮食、部族习俗、信仰与建制沿革描述的独立支线；
  3. 非日常循环的友好部族核心剧情任务与当地编年史风物任务；
  4. 1~3 条真正介绍当地风貌的代表性主线任务；
  5. 跨区域口语介绍未实装设定地域（如纳夏、终末焦土、科尔沃、维尔利特、美拉西迪亚、南洋群岛等）的风物台词；
- 严格剔除：季节活动、肝武循环步骤、事件屋搞笑支线、职业任务、部族日常跑腿、系统功能教学及纯打怪/摘果子单发跑腿支线。
"""

from __future__ import annotations

import math
import re
import struct
import typing
import zlib
from pathlib import Path

from source_links import QUEST_LINKS, SHARED_NAME_PENDING, shown

if typing.TYPE_CHECKING:
    from csv_inputs import CsvTables

GENERIC_SHORT_NAMES = {
    "外环", "中环", "内环", "上层", "下层", "新街", "旧街", "市场", "广场",
    "港口", "码头", "神殿", "王宫", "农庄", "牧场", "大桥", "栈桥", "灯塔",
    "矿山", "温泉", "遗迹", "聚落", "村落", "营地", "前哨", "高地", "低地",
    "青磷泉",
}

# 覆盖全文化圈（艾欧泽亚、奥萨德/草原、诺弗兰特、古代世界/厄尔庇斯、萨雷安/萨维奈/天外天垓、图拉尔/亚历山德里亚）的风物词库
LORE_INDICATORS: tuple[tuple[str, int], ...] = (
    # 建制沿革与地名渊源
    ("建于", 3), ("建立", 2), ("建造", 3), ("修建", 3), ("筑起", 3), ("建成", 3),
    ("增建", 3), ("改筑", 3), ("开垦", 3), ("开辟", 3), ("发源", 3), ("起源", 3),
    ("得名", 4), ("之所以叫", 4), ("被称为", 3), ("被誉为", 3), ("意为", 3),
    ("历史", 3), ("原本是", 3), ("原本只", 3), ("曾经是", 3), ("曾是", 3), ("以前是", 3),
    ("古时", 3), ("自古", 3), ("古老", 2), ("先民", 3), ("祖先", 2), ("先祖", 3), ("定居", 3), ("聚居", 3),
    ("迁徙", 3), ("移民", 3), ("流民", 3), ("难民", 2), ("殖民", 3), ("建国", 3), ("锁国", 3),
    ("废墟", 2), ("遗迹", 2), ("旧址", 3), ("传说", 2), ("故乡", 2),
    # 地理地形与气候生态
    ("气候", 4), ("温带", 3), ("寒带", 3), ("热带", 3), ("严寒", 3), ("酷暑", 3),
    ("潮湿", 3), ("干旱", 3), ("雨季", 3), ("降雪", 3), ("海风", 3), ("潮风", 3),
    ("风沙", 3), ("地形", 4), ("地势", 3), ("海拔", 3), ("盆地", 3), ("峡谷", 3),
    ("断崖", 2), ("土壤", 3), ("肥沃", 3), ("贫瘠", 3), ("水源", 3), ("河水", 2),
    ("浇灌", 3), ("灌溉", 3), ("地下水", 3), ("地下深处", 3), ("港湾", 3), ("良港", 4),
    ("生态", 3), ("物种", 3), ("栖息", 3), ("繁殖", 2), ("环境以太", 3), ("地脉", 2),
    ("浮岛", 3), ("树海", 2), ("湿地", 2), ("荒野", 2),
    # 古代世界、星海与灵魂记忆世界观（厄尔庇斯 / 天外天垓 / 活着的记忆）
    ("理念", 3), ("创造生物", 3), ("创造魔法", 3), ("创造管理局", 4), ("观察者", 2),
    ("天测园", 3), ("十二奇", 3), ("使魔", 2), ("回归星球", 4), ("星海", 2),
    ("灵魂", 2), ("记忆", 2), ("雷光", 2), ("护魂", 3), ("永久人", 3),
    # 游牧、第一世界与新大陆文化圈
    ("草原", 2), ("游牧", 4), ("神谕", 3), ("那达慕", 4), ("合战", 3), ("转世", 3),
    ("驼羊", 2), ("羊驼", 2), ("雪精", 3), ("辉石", 2), ("圣果", 3),
    ("食罪灵", 2), ("妖灵", 2), ("隆卡", 3), ("夜之民", 3), ("辉鳞", 2),
    # 生计、饮食、贸易与地方产业
    ("生计", 4), ("产业", 3), ("特产", 4), ("盛产", 4), ("名产", 4), ("主业", 3),
    ("栽培", 3), ("种植", 3), ("耕作", 3), ("农作物", 3), ("果树", 3), ("葡萄", 2),
    ("小麦", 2), ("风车", 3), ("研磨", 3), ("畜牧", 3), ("放牧", 3),
    ("料理", 3), ("饮食", 3), ("食材", 2), ("药草", 2), ("酿造", 3),
    ("渔业", 4), ("捕鱼", 2), ("海运", 4), ("航运", 4), ("商船", 2), ("贸易", 3),
    ("通商", 3), ("商队", 3), ("港口城市", 4), ("海盗", 2), ("造船", 3),
    ("锻铁", 3), ("锻冶", 3), ("采掘", 3), ("矿脉", 3), ("矿石", 2), ("青磷水", 2),
    ("工坊", 2), ("集市", 2), ("研究", 2), ("实验", 2),
    # 人文风俗、制度与族群生活
    ("风俗", 4), ("习俗", 4), ("传统", 3), ("惯例", 2), ("礼仪", 3), ("节庆", 3),
    ("祭典", 3), ("祭奠", 3), ("葬礼", 3), ("婚礼", 3), ("新娘", 2), ("仪式", 2),
    ("信仰", 3), ("供奉", 3), ("守护神", 3), ("祠堂", 3), ("圣地", 3), ("灵山", 3), ("巡礼", 3),
    ("部族", 3), ("氏族", 3), ("部落", 3), ("民族", 3), ("种族", 2),
    ("生活着", 3), ("居住着", 3), ("世代", 3), ("祖传", 3), ("格言", 3),
    ("哲学家议会", 2), ("最高学府", 3), ("城邦", 2), ("王都", 2), ("首都", 2),
    ("建筑", 2), ("石造", 3),
)

LOCAL_DEICTIC_PHRASES = (
    "这座城", "这座都", "这座岛", "这座村", "这座镇", "这座山", "这座塔", "这座农庄",
    "这片土地", "这片森林", "这片草原", "这片荒野", "这片沙漠", "这片海域", "这片湖",
    "这个国家", "这个村", "这个镇", "这个部族", "这里的气候", "这里的土地", "这里的居民",
    "我们村", "我们镇", "我们部族", "我们一族", "本地", "当地", "这一带",
)

ERRAND_PENALTIES: tuple[tuple[str, int], ...] = (
    ("去向", 5), ("快去", 5), ("赶快去", 5), ("立刻前往", 5), ("去把", 5),
    ("交给", 4), ("转交", 4), ("带去给", 5), ("打倒", 5), ("消灭", 5),
    ("讨伐", 4), ("收拾掉", 5), ("等着你", 5), ("在那边等", 5), ("收下报酬", 6),
    ("这点报酬", 6), ("我会给你奖励", 6), ("传来了不妙的消息", 8), ("不好了", 4),
    ("小心行事", 4), ("做好准备", 4), ("跟我来", 4), ("替我问候", 5), ("传个话", 5),
)

SYSTEM_UNLOCK_TITLE_SKIPS = (
    "理符开放", "染色的世界", "幻影化", "魔晶石", "武具投影", "美容师",
    "挑战笔记", "探险笔记", "木人讨伐战", "雇员", "自由部队", "寻宝",
)

# 室内独立副本地图 -> 所属大地图节点映射
INDOOR_MAP_CODE_TO_ZONE: dict[str, str] = {
    "w1e6/00": "zone-w1f1",      # 沙之家 -> 西萨纳兰
    "l1e1/00": "zone-l1f1-01",   # 石之家 -> 摩杜纳
    "l1e1/01": "zone-l1f1-01",   # 石之家 -> 摩杜纳
    "z5e1/00": "zone-l1f1-01",   # 翁法洛斯 -> 摩杜纳（银泪湖十二神域）
    "f1e4/00": "zone-f1t2",      # 神勇队司令室 -> 格里达尼亚旧街
    "w1t2/02": "zone-w1t2-01",   # 乌尔达哈政厅/药师行会 -> 乌尔达哈来生回廊
    "w1ed/00": "zone-w1eb",      # 陆行鸟广场 -> 金碟游乐场
    "r2e1/00": "zone-r2t2",      # 圣恩达利姆神学院 -> 伊修加德砥柱层
    "r2e4/00": "zone-r2t2",      # 福尔唐伯爵府 -> 伊修加德砥柱层
    "d2e3/00": "zone-d2f2",      # 玛托雅的洞穴 -> 龙堡内陆低地
    "a2e3/00": "zone-a2f1",      # 帕洛克系留基地 -> 阿巴拉提亚云海
    "n4ea/00": "bozja",          # 甘戈斯 -> 南方博兹雅战线
    "n4eb/01": "werlyt",         # 燕鸥崖 -> 维尔利特
    "k5e5/00": "zone-k5f1",      # 寻因星晶镜 -> 迷津
    "n5ra/00": "zone-n5f1",      # 万魔的产房 -> 厄尔庇斯
    "n5r8/00": "zone-n5f1",      # 生命奥秘研究层 -> 厄尔庇斯
    "n4e8/01": "kholusia",       # 机械遗迹坑道 -> 珂露西亚岛
    "n4e8/02": "kholusia",       # 阿诺古的房间 -> 珂露西亚岛
    "n4r1/01": "kholusia",       # 复制工厂废墟 -> 珂露西亚岛
    "n4r2/01": "kholusia",       # 人偶军事基地 -> 珂露西亚岛
    "n4gz/00": "amh-araeng",     # 空无大地 -> 安穆·艾兰
    "x6e5/00": "zone-x6t1",      # 休息室 -> 九号解决方案
    "x6e4/00": "zone-x6t1",      # 三尾训练馆 -> 九号解决方案
    "x6d6/02": "zone-x6f2",      # 玉韦亚瓦塔 -> 遗产之地
    "z6e1/00": "zone-y6f3",      # 朱诺下层 -> 亚克特尔树海
}

PLACE_NAME_TO_ZONE_FALLBACK: dict[str, str] = {
    "万魔殿正门": "zone-n5f1",
    "时空狭缝": "zone-g3f1",
    "伊甸内核": "amh-araeng",
}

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
    "loc-yanxia-2755": ("多玛", "多玛城"),
    "doman-enclave": ("多玛飞地",),
    "azim-steppe": ("太阳神草原", "大草原", "晨曦王座", "重逢集市"),
    "ruby-sea": ("红玉海", "碧玉水", "紫水宫"),
    "hingashi": ("远东之国",),
    "kugane": ("黄金港",),
    "dalmasca": ("达尔马斯卡", "拉巴纳斯塔"),
    "rabanastre": ("拉巴纳斯塔", "勒萨利亚"),
    "ridorana": ("黎铎拉纳", "大灯塔", "封闭圣塔"),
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
    "isle-of-haam": ("哈姆岛",),
    "isle-of-yorn": ("约恩岛", "约恩山"),
    "vylbrand": ("威尔布兰德岛",),
    "oghomoro": ("奥·哥摩罗",),
    "abalathias-spine": ("阿巴拉提亚山脉",),
    "yafaem-saltmoor": ("亚菲姆湿地", "玛哈"),
    "carteneau-flats": ("加尔提诺平原", "加尔提诺"),
    "isle-of-uznair": ("乌兹奈",),
    "onsal-hakair": ("昂萨哈凯尔", "无瑕之地"),
    "daitenzan": ("大天山",),
    "yyasulani": ("亚斯拉尼",),
    "sirensong-sea": ("妖歌海", "塞壬海"),
    "merlthor-strait": ("梅尔托尔海峡",),
    "rhotano-sea": ("罗塔诺海",),
    "bloodbrine-sea": ("绯汐海",),
    "rothlyt-sound": ("罗斯利特湾",),
    "indigo-deep": ("苍茫洋",),
    "the-bounty": ("丰饶海",),
    "glass-ocean": ("琉璃洋",),
    "starshower-sea": ("星尘海",),
    "silvertear-lake": ("银泪湖",),
    "one-river": ("无二江",),
    "velodyna-river": ("威罗迪纳河",),
    "coerthas-river": ("库尔札斯河",),
    "yugram-river": ("宇格拉姆河",),
    "soot-creek": ("污流",),
    "hathoeva-river": ("哈希瓦河",),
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
    "HERMES": {"zh-CN": "赫尔墨斯", "ja": "ヘルメス", "en": "Hermes", "de": "Hermes", "fr": "Hermès"},
    "METEION": {"zh-CN": "梅蒂恩", "ja": "メーティオン", "en": "Meteion", "de": "Meteion", "fr": "Météion"},
    "THEMIS": {"zh-CN": "特弥斯", "ja": "テミス", "en": "Themis", "de": "Themis", "fr": "Thémis"},
    "RYNE": {"zh-CN": "琳", "ja": "リーン", "en": "Ryne", "de": "Ryne", "fr": "Ryne"},
    "LYNA": {"zh-CN": "莱楠", "ja": "ライナ", "en": "Lyna", "de": "Lyna", "fr": "Lyna"},
    "MERLWYB": {"zh-CN": "梅尔维布", "ja": "メルウィブ", "en": "Merlwyb", "de": "Merlwyb", "fr": "Merlwyb"},
    "KANESENNA": {"zh-CN": "嘉恩·艾·神纳", "ja": "カヌ・エ・センナ", "en": "Kan-E-Senna", "de": "Kan-E-Senna", "fr": "Kan-E-Senna"},
    "RAUBAHN": {"zh-CN": "劳班", "ja": "ラウバーン", "en": "Raubahn", "de": "Raubahn", "fr": "Raubahn"},
    "NANAMO": {"zh-CN": "娜娜莫·乌尔·娜莫", "ja": "ナナモ・ウル・ナモ", "en": "Nanamo Ul Namo", "de": "Nanamo Ul Namo", "fr": "Nanamo Ul Namo"},
    "AYMERIC": {"zh-CN": "艾默里克", "ja": "アイメリク", "en": "Aymeric", "de": "Aymeric", "fr": "Aymeric"},
    "HIEN": {"zh-CN": "飞燕", "ja": "ヒエン", "en": "Hien", "de": "Hien", "fr": "Hien"},
    "YUGIRI": {"zh-CN": "夕雾", "ja": "ユウギリ", "en": "Yugiri", "de": "Yugiri", "fr": "Yugiri"},
    "GOSESTU": {"zh-CN": "豪雪", "ja": "ゴウセツ", "en": "Gosetsu", "de": "Gosetsu", "fr": "Gosetsu"},
    "GOSETSU": {"zh-CN": "豪雪", "ja": "ゴウセツ", "en": "Gosetsu", "de": "Gosetsu", "fr": "Gosetsu"},
    "HANCOCK": {"zh-CN": "汉考克", "ja": "ハンコック", "en": "Hancock", "de": "Hancock", "fr": "Hancock"},
    "CID": {"zh-CN": "西德", "ja": "シド", "en": "Cid", "de": "Cid", "fr": "Cid"},
    "GAIUS": {"zh-CN": "盖乌斯", "ja": "ガイウス", "en": "Gaius", "de": "Gaius", "fr": "Gaius"},
    "SHADOWHUNTER": {"zh-CN": "盖乌斯", "ja": "ガイウス", "en": "Gaius", "de": "Gaius", "fr": "Gaius"},
}

PLAYER_PLACEHOLDER = {
    "zh-CN": "冒险者",
    "ja": "冒険者",
    "en": "adventurer",
    "de": "Abenteurer",
    "fr": "aventurier",
}

SHEET_TAG_TABLE_MAP: dict[str, str] = {
    "EObj": "EObjName",
    "EObjName": "EObjName",
    "EventItem": "EventItem",
    "Item": "Item",
    "BNpcName": "BNpcName",
    "ENpcResident": "ENpcResident",
    "PlaceName": "PlaceName",
}


def parse_sestring_sheet_ref(payload: bytes) -> tuple[str, str] | None:
    """解析 SeString 0x28 `<Sheet(TableName, RowId, ...)>` 中的表名与行号。"""
    if len(payload) < 4 or payload[0] != 0xFF or not (1 < payload[1] < 0xF0):
        return None
    tlen = payload[1] - 1
    if 2 + tlen >= len(payload):
        return None
    raw_table = payload[2 : 2 + tlen].decode("ascii", errors="ignore")
    canon_table = SHEET_TAG_TABLE_MAP.get(raw_table)
    if not canon_table:
        return None
    pos = 2 + tlen
    code = payload[pos]
    if code == 0:
        row_id = 0
    elif code < 0xF0:
        row_id = code - 1
    elif 0xF0 <= code <= 0xFE:
        mask = (code + 1) & 0x0F
        pos += 1
        row_id = 0
        for shift in (24, 16, 8, 0):
            if mask & (1 << (shift // 8)):
                if pos >= len(payload):
                    return None
                row_id |= payload[pos] << shift
                pos += 1
    else:
        return None
    return canon_table, str(row_id)


def decode_sestring_bytes(
    raw_bytes: bytes,
    lang: str,
    sheet_lookup: dict[tuple[str, str], str] | None = None,
    sqpack_dir: Path | None = None,
) -> tuple[str, bool]:
    """委托 quest_sestring.decode_quest_sestring 完整还原五语客户端二进制 SeString。"""
    from quest_sestring import decode_quest_sestring, get_sestring_helper

    helper = get_sestring_helper(sqpack_dir) if lang in ("de", "fr") else None
    return decode_quest_sestring(raw_bytes, lang, sheet_lookup=sheet_lookup, helper=helper)


class FastExdSqPack:
    """轻量只读 0a0000 EXD 读取器（支持 ffxiv + ex1..ex5 全资料片索引）。"""

    def __init__(self, sqpack_dir: Path):
        self.sqpack_dir = sqpack_dir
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

    def read_quest_lines(
        self,
        qcode: str,
        lang_suffix: str,
        sheet_lookup: dict[tuple[str, str], str] | None = None,
    ) -> list[tuple[str, str, bool]]:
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
            v, has_macro = decode_sestring_bytes(
                exd[p1 : (e1 if e1 != -1 else limit)],
                lang_suffix,
                sheet_lookup=sheet_lookup,
                sqpack_dir=self.sqpack_dir,
            )
            if v:
                out.append((k, v, has_macro))
        return out


def _load_sheet_lookup_for_lang(
    csv_tables: CsvTables,
    lang_code: str,
    *,
    event_item_singular: bool = True,
) -> dict[tuple[str, str], str]:
    """从已校验的 CsvTables 按声明列号加载指定语种的动态名词表。"""
    lookup: dict[tuple[str, str], str] = {}
    for table in ("EObjName", "BNpcName", "ENpcResident", "Companion", "Mount"):
        cols, rows = csv_tables.read(table, lang_code)
        col = cols["Singular"]
        for key, row in rows.items():
            if key.isdigit() and len(row) > col and row[col]:
                val = re.sub(r"[\ue000-\uf8ff]", "", row[col]).strip()
                if val and "未使用" not in val:
                    lookup[(table, key)] = val
    for table in ("Item", "PlaceName"):
        cols, rows = csv_tables.read(table, lang_code)
        col = cols["Name"]
        for key, row in rows.items():
            if key.isdigit() and len(row) > col and row[col]:
                val = re.sub(r"[\ue000-\uf8ff]", "", row[col]).strip()
                if val and "未使用" not in val:
                    lookup[(table, key)] = val
    ei_cols, ei_rows = csv_tables.read("EventItem", lang_code)
    ei_sing, ei_name = ei_cols["Singular"], ei_cols["Name"]
    for key, row in ei_rows.items():
        if not key.isdigit():
            continue
        raw_val = (
            ((row[ei_sing] if len(row) > ei_sing else "") or (row[ei_name] if len(row) > ei_name else ""))
            if event_item_singular
            else (row[ei_name] if len(row) > ei_name else "")
        )
        if raw_val:
            val = re.sub(r"[\ue000-\uf8ff]", "", raw_val).strip()
            if val and "未使用" not in val:
                lookup[("EventItem", key)] = val
    return lookup


def normalize_ascii_token(name: str) -> str:
    return re.sub(r"[^A-Z0-9]", "", name.upper())


def extract_speaker_token(line_key: str) -> str:
    if not line_key.startswith("TEXT_"):
        return ""
    parts = line_key.split("_")
    if len(parts) < 5:
        return ""
    tok = parts[3]
    if tok in ("SEQ", "TODO", "SYSTEM", "QIB", "BALLOON", "POP", "ACCESS") or re.fullmatch(
        r"[QA]\d+", tok
    ):
        return ""
    return tok


def shared_settlement_names(targets: list[tuple[str, str, str | None, tuple[str, ...]]]) -> set[str]:
    """两个以上地区都有的聚落叫法，如以太之光广场、冒险者行会。单凭这种叫法分不清指哪一处。"""
    zones: dict[str, set[str | None]] = {}
    for _nid, tier, owner_zone, aliases in targets:
        if tier == "locality":
            for al in aliases:
                zones.setdefault(al, set()).add(owner_zone)
    return {al for al, owners in zones.items() if len(owners) > 1}


def match_place_descriptive_quests(
    *,
    cn_sqpack_dir: Path,
    global_sqpack_dir: Path | None,
    csv_tables: CsvTables,
    enpc_i18n: dict[str, dict[str, str]],
    map_row_to_zone_node: dict[str, str],
    nodes_meta: list[dict],
    locales: tuple[str, ...],
) -> tuple[dict[str, list[str]], dict[str, tuple]]:
    """
    扫描全量任务剧本，按「精选人文风物档（单图约 10~22 条）」返回：
      (node_quest_ids: dict[nodeId, list[questIdStr]], final_quest_meta: dict[questIdStr, (item_meta, dlg_blocks)])
    """
    from csv_inputs import BASE as CSV_BASE, QUEST_PREV_COLUMNS, QUEST_TAIL_COLUMNS

    q_cols, q_rows_map = csv_tables.read("Quest", CSV_BASE)
    lv_cols, level_by_id = csv_tables.read("Level", CSV_BASE)
    m_cols, map_by_row = csv_tables.read("Map", CSV_BASE)
    q_rows_raw = list(q_rows_map.values())

    # 1. 构建全局英文 NPC 名称 -> ENpcId 索引（按 ENpcResident 行号确定性排序），仅作阶段一扫描期候选估算
    global_token_to_enpc: dict[str, str] = {}
    suffix_token_to_enpc: dict[str, str] = {}
    for eid, names in sorted(
        enpc_i18n.items(),
        key=lambda kv: (0, int(kv[0])) if kv[0].isdigit() else (1, kv[0]),
    ):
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

    # 2. 从已校验的 CsvTables 按声明列号读取 JournalGenre / JournalCategory / JournalSection / PlaceName 与 Quest 尾部列
    jg_cols, jg_rows = csv_tables.read("JournalGenre", CSV_BASE)
    jc_cols, jc_rows = csv_tables.read("JournalCategory", CSV_BASE)
    js_cols, js_rows = csv_tables.read("JournalSection", CSV_BASE)
    pn_cols, pn_rows = csv_tables.read("PlaceName", CSV_BASE)

    js_name_col = js_cols["Name"]
    jc_name_col, jc_sec_col = jc_cols["Name"], jc_cols["JournalSection"]
    jg_name_col, jg_cat_col = jg_cols["Name"], jg_cols["JournalCategory"]
    pn_name_col = pn_cols["Name"]

    js_by_id = {k: r[js_name_col] for k, r in js_rows.items() if len(r) > js_name_col}
    jc_by_id = {
        k: (r[jc_name_col], js_by_id.get(r[jc_sec_col], ""), r[jc_sec_col])
        for k, r in jc_rows.items()
        if len(r) > max(jc_name_col, jc_sec_col)
    }
    jg_by_id = {
        k: (
            r[jg_name_col],
            jc_by_id.get(r[jg_cat_col], ("", "", "255"))[0],
            jc_by_id.get(r[jg_cat_col], ("", "", "255"))[2],
            r[jg_cat_col],
        )
        for k, r in jg_rows.items()
        if len(r) > max(jg_name_col, jg_cat_col)
    }
    pname_by_id = {k: r[pn_name_col] for k, r in pn_rows.items() if len(r) > pn_name_col and r[pn_name_col]}

    col_placename = QUEST_TAIL_COLUMNS["PlaceName"]
    col_jgenre = QUEST_TAIL_COLUMNS["JournalGenre"]
    col_eit = QUEST_TAIL_COLUMNS["EventIconType"]
    col_sort = QUEST_TAIL_COLUMNS["SortKey"]
    col_festival = q_cols["Festival"]
    q_name_col = q_cols["Name"]
    q_id_col = q_cols["Id"]
    q_lvl_col = q_cols["ClassJobLevel[0]"]
    prev_cols = list(QUEST_PREV_COLUMNS)

    # 3. 补齐室内子地图到主区域节点的归属，并记录哪些 map_row 是真实室外底图（仅室外底图可换算 0..100 坐标）
    node_by_id = {n["id"]: n for n in nodes_meta}
    outdoor_map_rows = set(map_row_to_zone_node.keys())
    zone_or_region_by_zh = {
        n["names"].get("zh-CN", ""): n["id"]
        for n in nodes_meta
        if n["tier"] in ("zone", "region") and n["names"].get("zh-CN")
    }
    locality_pin_by_zone_and_zh: dict[tuple[str, str], tuple[float, float]] = {}
    settlement_locs_by_zone: dict[str, list[tuple[str, float, float]]] = {}
    for n in nodes_meta:
        if n["tier"] == "locality" and n.get("parentId") and n.get("pin"):
            zh_n = n["names"].get("zh-CN", "")
            px, py = float(n["pin"]["xPct"]), float(n["pin"]["yPct"])
            if zh_n:
                locality_pin_by_zone_and_zh[(n["parentId"], zh_n)] = (px, py)
            if n.get("isSettlement") or n.get("markerKind") == "aetheryte":
                settlement_locs_by_zone.setdefault(n["parentId"], []).append((n["id"], px, py))

    full_map_row_to_zone = dict(map_row_to_zone_node)
    indoor_map_place_zh: dict[str, str] = {}
    m_id_col = m_cols["Id"]
    m_pn_col = m_cols["PlaceName"]
    m_sf_col = m_cols["SizeFactor"]
    m_ox_col = m_cols["Offset{X}"]
    m_oy_col = m_cols["Offset{Y}"]
    for mrow_id, mrow in map_by_row.items():
        if len(mrow) <= m_id_col or not mrow[m_id_col]:
            continue
        rc = mrow[m_id_col]
        mpn = pname_by_id.get(mrow[m_pn_col], "")
        if mpn:
            indoor_map_place_zh[mrow_id] = mpn
        if mrow_id in full_map_row_to_zone:
            continue
        if rc in INDOOR_MAP_CODE_TO_ZONE and INDOOR_MAP_CODE_TO_ZONE[rc] in node_by_id:
            full_map_row_to_zone[mrow_id] = INDOOR_MAP_CODE_TO_ZONE[rc]
        elif mpn in zone_or_region_by_zh:
            full_map_row_to_zone[mrow_id] = zone_or_region_by_zh[mpn]

    # 识别支线任务（JournalSection == '3'，排除事件屋 JC 55、肝武 JC 56 与循环任务）中的连续故事支线链
    valid_s3_ids: set[str] = set()
    s3_prev_map: dict[str, list[str]] = {}
    for r in q_rows_raw:
        if len(r) <= max(col_jgenre, col_festival) or not r[q_name_col].strip():
            continue
        if r[col_festival] not in ("", "0") or "\ue0bf" in r[q_name_col]:
            continue
        _jg_n, _jc_n, js_id, jc_id = jg_by_id.get(r[col_jgenre], ("", "", "255", "0"))
        if js_id == "3" and jc_id not in ("55", "56"):
            valid_s3_ids.add(r[0])
            s3_prev_map[r[0]] = [r[c] for c in prev_cols if c < len(r) and r[c] != "0"]

    s3_chain_ids: set[str] = set()
    for qid, pvs in s3_prev_map.items():
        for pv in pvs:
            if pv in valid_s3_ids:
                s3_chain_ids.add(qid)
                s3_chain_ids.add(pv)

    # 4. 为跨区域口语提名与子地标显式提及建立关键词倒排索引，并构建各节点的同域家族词表
    children_by_parent: dict[str, list[str]] = {}
    for n in nodes_meta:
        if n.get("parentId"):
            children_by_parent.setdefault(n["parentId"], []).append(n["id"])

    co_regional_groups: tuple[set[str], ...] = (
        {"zone-m5t1", "zone-m5f1", "near-east"},
        {"yanxia", "doman-enclave"},
        {"dalmasca", "rabanastre", "ridorana", "golmore", "golmore-jungle", "valnain", "nalbina"},
        {"bozja", "zadnor", "delubrum-reginae"},
    )

    def get_region_root_id(nid: str) -> str:
        cur = nid
        while cur and cur in node_by_id:
            nd = node_by_id[cur]
            if nd["tier"] == "region":
                return cur
            p = nd.get("parentId")
            if not p or node_by_id[p]["tier"] in ("world", "continent"):
                return cur
            cur = p
        return nid

    regional_family_ids: dict[str, set[str]] = {}
    for n in nodes_meta:
        nid = n["id"]
        rroot = get_region_root_id(nid)
        roots = {rroot}
        for grp in co_regional_groups:
            if nid in grp or rroot in grp:
                roots |= grp
        fam: set[str] = set()
        stack = list(roots)
        while stack:
            c = stack.pop()
            if c in fam or c not in node_by_id:
                continue
            fam.add(c)
            stack.extend(children_by_parent.get(c, []))
        regional_family_ids[nid] = fam

    def get_world_root_id(nid: str | None) -> str:
        cur = nid
        while cur and cur in node_by_id:
            nd = node_by_id[cur]
            p = nd.get("parentId")
            if not p or p not in node_by_id:
                return cur
            cur = p
        return ""

    def is_lineage_related(nid_a: str, nid_b: str) -> bool:
        for child, anc in ((nid_a, nid_b), (nid_b, nid_a)):
            cur = child
            while cur and cur in node_by_id:
                if cur == anc:
                    return True
                cur = node_by_id[cur].get("parentId")
        return False

    match_targets: list[tuple[str, str, str | None, tuple[str, ...]]] = []
    node_non_generic_aliases: dict[str, set[str]] = {}
    org_sub_aliases: set[tuple[str, str]] = set()
    facility_sub_aliases: set[tuple[str, str]] = set()
    for n in nodes_meta:
        nid = n["id"]
        tier = n["tier"]
        zh = n["names"].get("zh-CN", "").strip()
        if not zh:
            continue
        aliases = list(NODE_DIALOGUE_ALIASES.get(nid, ()))
        if zh not in aliases:
            aliases.insert(0, zh)
        clean_aliases: list[str] = []
        for al in aliases:
            if "（" in al and "）" in al:
                main_part, sub_part = al.split("（", 1)
                main_part = main_part.rstrip("前").strip()
                sub_part = sub_part.rstrip("）").strip()
                if len(main_part) >= 2 and main_part not in clean_aliases:
                    clean_aliases.append(main_part)
                for seg in sub_part.split("/"):
                    seg = seg.strip()
                    if len(seg) >= 2 and seg not in clean_aliases:
                        clean_aliases.append(seg)
                        if tier == "locality":
                            if seg.endswith(("团", "党", "队", "行会")):
                                org_sub_aliases.add((nid, seg))
                            else:
                                facility_sub_aliases.add((nid, seg))
            else:
                base_al = al.rstrip("前") if (tier == "locality" and len(al) >= 5 and al.endswith("前")) else al
                if len(base_al) >= 2 and base_al not in clean_aliases:
                    clean_aliases.append(base_al)
        if not clean_aliases:
            continue
        node_non_generic_aliases[nid] = {
            a
            for a in clean_aliases
            if len(a) > 2
            and a not in GENERIC_SHORT_NAMES
            and (nid, a) not in org_sub_aliases
            and (nid, a) not in facility_sub_aliases
        } | {
            a for a in clean_aliases if len(a) == 2 and a not in GENERIC_SHORT_NAMES and tier in ("region", "zone")
        }
        owner_zone = nid if tier == "zone" else (n["parentId"] if tier == "locality" else None)
        match_targets.append((nid, tier, owner_zone, tuple(clean_aliases)))

    regional_family_keywords: dict[str, set[str]] = {}
    for nid, fam_ids in regional_family_ids.items():
        kws: set[str] = set()
        for fid in fam_ids:
            kws |= node_non_generic_aliases.get(fid, set())
        if "dravania" in fam_ids:
            kws.add("萨雷安")
        regional_family_keywords[nid] = kws

    shared_names = shared_settlement_names(match_targets)
    kw_to_targets: dict[str, list[tuple[str, str, str | None, bool]]] = {}
    for nid, tier, owner_zone, aliases in match_targets:
        for al in aliases:
            req_same_zone = (
                (len(al) <= 2 and tier == "locality")
                or al in GENERIC_SHORT_NAMES
                or (tier == "locality" and al in shared_names)
                or (nid, al) in org_sub_aliases
            )
            kw_to_targets.setdefault(al, []).append((nid, tier, owner_zone, req_same_zone))
    all_keywords = tuple(kw_to_targets.keys())

    LINE_TRIM_ERRANDS = (
        "讨伐", "报酬", "奖励", "拜托", "去找", "来找我", "问问情报", "打听一下",
        "去向", "快去", "交给", "转交", "等着你", "劳驾", "帮个忙", "传个话",
    )

    script_actor_pairs = [
        (q_cols[f"Script{{Instruction}}[{k}]"], q_cols[f"Script{{Arg}}[{k}]"])
        for k in range(50)
    ]
    script_arg_cols = [a for _, a in script_actor_pairs]
    issuer_start_col = q_cols["Issuer{Start}"]
    target_end_col = q_cols["Target{End}"]
    issuer_loc_col = q_cols["Issuer{Location}"]
    lv_map_col = lv_cols["Map"]
    lv_x_col = lv_cols["X"]
    lv_z_col = lv_cols["Z"]

    # 阶段一扫描使用原版 EventItem 口径保持 1029 基线任务池零抖动，阶段九与窗口精修使用完整 Singular 还原
    chs_scan_lookup = _load_sheet_lookup_for_lang(csv_tables, CSV_BASE, event_item_singular=False)
    chs_sheet_lookup = _load_sheet_lookup_for_lang(csv_tables, CSV_BASE, event_item_singular=True)
    cn_sq = FastExdSqPack(cn_sqpack_dir)
    gl_sq = FastExdSqPack(global_sqpack_dir) if (global_sqpack_dir and global_sqpack_dir.is_dir()) else None

    # zone_pool[znode] 保存接取自该地图的候选任务，cross_node_candidates[nid] 保存跨区点名/聚落点名候选
    zone_pool: dict[str, list[dict]] = {}
    cross_node_candidates: dict[str, list[dict]] = {}
    all_scanned_entries: dict[str, dict] = {}

    try:
        for r in q_rows_raw:
            if len(r) <= max(issuer_loc_col, col_jgenre, col_eit, col_sort):
                continue
            qid = r[0]
            raw_qname = r[q_name_col].strip()
            qcode = r[q_id_col].strip()
            if not raw_qname or not qcode:
                continue
            if r[col_festival] not in ("", "0") or "\ue0bf" in raw_qname:
                continue
            clean_qname = re.sub(r"[\ue000-\uf8ff]\s*", "", raw_qname).strip()
            if not clean_qname or any(sk in clean_qname for sk in SYSTEM_UNLOCK_TITLE_SKIPS):
                continue

            eit_val = r[col_eit]
            if eit_val == "4":
                continue
            jg_name, _jc_name, js_id, jc_id = jg_by_id.get(r[col_jgenre], ("", "", "255", "0"))
            # 排除职业任务(6)、事件屋(JC 55)、肝武强化(JC 56)、友好部族日常循环任务及未分类测试任务
            if js_id in ("6", "255") or jc_id in ("55", "56") or jg_name == "日常任务":
                continue

            lines_chs = cn_sq.read_quest_lines(qcode, "chs", sheet_lookup=chs_scan_lookup)
            if not lines_chs:
                continue
            if any("未使用" in v or "削除予定" in v for _, v, _ in lines_chs):
                continue

            dlines: list[tuple[str, str, str, bool]] = []
            seq_fallback: tuple[str, str] | None = None
            offer_spk_tok = ""
            last_spk_tok = ""
            ordered_spk_toks: list[str] = []
            for lk, lv, has_macro in lines_chs:
                if "_SEQ_00" in lk and not seq_fallback:
                    cleaned_seq = re.sub(r"^特殊规则：\s*等级调整\s*", "", lv).strip()
                    if cleaned_seq:
                        seq_fallback = (lk, cleaned_seq)
                spk = extract_speaker_token(lk)
                if not spk:
                    continue
                if spk not in ordered_spk_toks:
                    ordered_spk_toks.append(spk)
                if not offer_spk_tok and "_000_" in lk:
                    offer_spk_tok = spk
                if not offer_spk_tok:
                    offer_spk_tok = spk
                last_spk_tok = spk
                if len(lv) < 10:
                    continue
                dlines.append((lk, spk, lv, has_macro))
            if not dlines and not seq_fallback:
                continue

            qkind = "msq" if eit_val == "3" else ("plus" if eit_val in ("8", "10", "33", "34") else "side")
            qlvl = int(r[q_lvl_col] or "1")
            sort_key = int(r[col_sort] or "0") if r[col_sort].isdigit() else 0

            loc_id = r[issuer_loc_col]
            lv_row = level_by_id.get(loc_id)
            quest_zone: str | None = None
            xp: float | None = None
            yp: float | None = None
            is_outdoor_coord = False
            if lv_row:
                mrow_id = lv_row[lv_map_col]
                quest_zone = full_map_row_to_zone.get(mrow_id)
                if quest_zone and mrow_id in outdoor_map_rows and mrow_id in map_by_row:
                    mrow = map_by_row[mrow_id]
                    sf = float(mrow[m_sf_col] or "100") / 100.0
                    ox = float(mrow[m_ox_col] or "0")
                    oy = float(mrow[m_oy_col] or "0")
                    wx = float(lv_row[lv_x_col])
                    wz = float(lv_row[lv_z_col])
                    xp = round(max(2.0, min(98.0, ((1024.0 + (wx + ox) * sf) / 2048.0) * 100.0)), 2)
                    yp = round(max(2.0, min(98.0, ((1024.0 + (wz + oy) * sf) / 2048.0) * 100.0)), 2)
                    is_outdoor_coord = True
                elif quest_zone and mrow_id in indoor_map_place_zh:
                    hub_xy = locality_pin_by_zone_and_zh.get((quest_zone, indoor_map_place_zh[mrow_id]))
                    if hub_xy:
                        xp, yp = hub_xy

            if not quest_zone:
                qpn = pname_by_id.get(r[col_placename], "")
                quest_zone = PLACE_NAME_TO_ZONE_FALLBACK.get(qpn) or zone_or_region_by_zh.get(qpn)

            issuer_enpc = (
                r[issuer_start_col]
                if (0 <= issuer_start_col < len(r) and r[issuer_start_col] in enpc_i18n)
                else ""
            )
            target_enpc = (
                r[target_end_col]
                if (0 <= target_end_col < len(r) and r[target_end_col] in enpc_i18n)
                else ""
            )
            quest_enpcs: list[str] = []
            for col_i in (issuer_start_col, target_end_col, *script_arg_cols):
                if 0 <= col_i < len(r):
                    val = r[col_i]
                    if val in enpc_i18n and val not in quest_enpcs:
                        quest_enpcs.append(val)

            ordered_actor_enpcs: list[str] = []
            for inst_col, arg_col in script_actor_pairs:
                if 0 <= inst_col < len(r) and 0 <= arg_col < len(r):
                    inst = r[inst_col]
                    val = r[arg_col]
                    if inst.startswith("ACTOR") and val in enpc_i18n and val not in ordered_actor_enpcs:
                        ordered_actor_enpcs.append(val)

            # 第一轮：先锁定在当前任务演员表或标志性角色表中按名字精确命中的说话人，绝不允许位置启发式覆盖具名角色（如 METEION 被误覆盖为 赫尔墨斯）
            quest_tok_to_enpc: dict[str, str] = {}
            claimed_enpcs: set[str] = set()
            named_toks: set[str] = set()
            for stok in ordered_spk_toks:
                clean_s = re.sub(r"\d+$", "", stok)
                matched_eid = ""
                for cand_s in (stok, clean_s):
                    if not cand_s:
                        continue
                    for eid in quest_enpcs:
                        en_n = normalize_ascii_token(enpc_i18n[eid].get("en", ""))
                        if en_n and (
                            en_n == cand_s
                            or (len(cand_s) >= 4 and (en_n.startswith(cand_s) or cand_s in en_n))
                        ):
                            matched_eid = eid
                            break
                    if matched_eid:
                        break
                if matched_eid:
                    quest_tok_to_enpc[stok] = matched_eid
                    claimed_enpcs.add(matched_eid)
                    named_toks.add(stok)
                elif stok in ICONIC_SPEAKER_FALLBACK or clean_s in ICONIC_SPEAKER_FALLBACK:
                    named_toks.add(stok)
                elif (
                    stok in global_token_to_enpc
                    or clean_s in global_token_to_enpc
                    or stok in suffix_token_to_enpc
                    or clean_s in suffix_token_to_enpc
                ):
                    named_toks.add(stok)

            # 第二轮：仅对未按名字命中的通用开发占位 Token（如 ELPISCREATOR / GRADUATESTUDENT / NPCA），从未被占用的任务演员中就近匹配
            if offer_spk_tok and offer_spk_tok not in named_toks and issuer_enpc and issuer_enpc not in claimed_enpcs:
                quest_tok_to_enpc[offer_spk_tok] = issuer_enpc
                claimed_enpcs.add(issuer_enpc)
            if (
                last_spk_tok
                and last_spk_tok not in named_toks
                and last_spk_tok not in quest_tok_to_enpc
                and target_enpc
                and target_enpc not in claimed_enpcs
            ):
                quest_tok_to_enpc[last_spk_tok] = target_enpc
                claimed_enpcs.add(target_enpc)

            unclaimed_actors = [eid for eid in ordered_actor_enpcs if eid not in claimed_enpcs]
            unclaimed_idx = 0
            for stok in ordered_spk_toks:
                if stok in named_toks or stok in quest_tok_to_enpc:
                    continue
                if unclaimed_idx < len(unclaimed_actors):
                    quest_tok_to_enpc[stok] = unclaimed_actors[unclaimed_idx]
                    unclaimed_idx += 1

            # 扫描整篇剧本，挑出：(a) 该任务最具风物/叙事代表性的 1~3 句台词；(b) 显式提及特定地名的跨区/聚落风物段落
            best_general_sc = -999
            best_general_distinct = 0
            best_general_spk = ""
            best_general_keys: list[str] = []
            best_cross_for_node: dict[str, tuple[int, str, list[str]]] = {}

            full_blob = f"{clean_qname}\n" + "\n".join(x[2] for x in dlines)
            present_kws = [kw for kw in all_keywords if kw in full_blob]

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

                trimmed_texts = list(win_texts)
                trimmed_keys = list(win_keys)
                while len(trimmed_texts) > 1 and (
                    any(ew in trimmed_texts[0] for ew in LINE_TRIM_ERRANDS)
                    or not any(lw in trimmed_texts[0] for lw, _ in LORE_INDICATORS)
                ):
                    trimmed_texts.pop(0)
                    trimmed_keys.pop(0)
                while len(trimmed_texts) > 1 and any(ew in trimmed_texts[-1] for ew in LINE_TRIM_ERRANDS):
                    trimmed_texts.pop()
                    trimmed_keys.pop()

                passage = "\n".join(trimmed_texts)
                plen = len(passage)
                if plen < 18:
                    continue

                lore_pts = 0
                lore_distinct = 0
                for w, pts in LORE_INDICATORS:
                    if w in passage:
                        lore_pts += pts
                        lore_distinct += 1
                err_pts = sum(pts for w, pts in ERRAND_PENALTIES if w in passage)
                deictic_bonus = 2 if any(dp in passage for dp in LOCAL_DEICTIC_PHRASES) else 0
                len_bonus = 2 if 42 <= plen <= 195 else (1 if plen >= 28 else 0)
                # 若出现残缺的「名为的」「称为的」空名词，施加强惩罚避免入选
                broken_penalty = 8 if ("名为的" in passage or "称为的" in passage) else 0
                gen_sc = lore_pts - err_pts - macro_cnt * 2 + deictic_bonus + len_bonus - broken_penalty

                if (gen_sc, lore_distinct, plen) > (
                    best_general_sc,
                    best_general_distinct,
                    sum(len(t) for t in best_general_keys),
                ):
                    best_general_sc = gen_sc
                    best_general_distinct = lore_distinct
                    best_general_spk = spk0
                    best_general_keys = list(trimmed_keys)

                # 跨区域设定地名 & 子聚落显式风物提名（要求双风物词命中、非跑腿指令；任务标题直点目标地名时一并纳入匹配）
                if present_kws and plen >= 28 and lore_distinct >= 2 and lore_pts >= 5 and err_pts < 5 and broken_penalty == 0:
                    base_score = lore_pts - err_pts - macro_cnt * 2 + (2 if 45 <= plen <= 190 else 0)
                    if base_score >= 4:
                        passage_with_title = f"{clean_qname}\n{passage}"
                        mentioned_majors = [mp for mp in MAJOR_PLACE_KEYWORDS if mp in passage_with_title]
                        for kw in present_kws:
                            if kw not in passage_with_title:
                                continue
                            for nid, tier, owner_zone, req_same_zone in kw_to_targets[kw]:
                                if req_same_zone and owner_zone != quest_zone and (qid, nid) not in SHARED_NAME_PENDING:
                                    continue
                                if (
                                    (nid, kw) in facility_sub_aliases
                                    and owner_zone
                                    and quest_zone not in regional_family_ids.get(owner_zone, set())
                                    and (qid, nid) not in SHARED_NAME_PENDING
                                ):
                                    continue
                                if nid == "zone-k5t1" and kw == "萨雷安" and qlvl < 80 and quest_zone != "zone-k5t1":
                                    continue
                                quest_world = get_world_root_id(quest_zone)
                                if nid == "loc-zone-l1f1-01-420" and (
                                    quest_world == "first-world"
                                    or ("第一世界" in full_blob and "摩杜纳" not in full_blob and "银泪湖" not in full_blob)
                                ):
                                    continue
                                # 若短地名仅作为异域非上下级更长地名的一部分出现（如“谢申内青磷泉”中的“青磷泉”），禁止误挂
                                longer_unrelated = [
                                    lkw
                                    for lkw in present_kws
                                    if len(lkw) > len(kw)
                                    and kw in lkw
                                    and lkw in passage_with_title
                                    and not any(is_lineage_related(nid, lnid) for lnid, _, _, _ in kw_to_targets[lkw])
                                ]
                                eff_text = passage_with_title
                                for lkw in sorted(longer_unrelated, key=len, reverse=True):
                                    eff_text = eff_text.replace(lkw, "")
                                if kw not in eff_text:
                                    continue
                                # 若关键词仅出现在任务标题而不在当前台词窗口内，仅允许非通用的专属区域/城邦名（如“紫州六根山”“封闭圣塔”）命中
                                in_body = kw in passage and kw in eff_text.split("\n", 1)[-1]
                                if not in_body and (tier == "locality" or len(kw) < 2):
                                    continue
                                other_major_hits = sum(
                                    passage_with_title.count(mp)
                                    for mp in mentioned_majors
                                    if mp != kw and mp not in passage_with_title[:12]
                                )
                                kw_hits = eff_text.count(kw)
                                if other_major_hits >= kw_hits + 2:
                                    continue
                                same_zone_bonus = 4 if (owner_zone and owner_zone == quest_zone) else 0
                                total_sc = base_score + min(4, kw_hits * 2) + same_zone_bonus
                                prev = best_cross_for_node.get(nid)
                                if prev is None or total_sc > prev[0]:
                                    best_cross_for_node[nid] = (total_sc, spk0, list(trimmed_keys))

            if not best_general_keys and seq_fallback:
                best_general_sc = 0
                best_general_spk = "JOURNAL"
                best_general_keys = [seq_fallback[0]]

            if not best_general_keys:
                continue

            base_entry = {
                "qid": qid,
                "qcode": qcode,
                "qkind": qkind,
                "qlvl": qlvl,
                "sortKey": sort_key,
                "jsId": js_id,
                "isChain": qid in s3_chain_ids,
                "zoneId": quest_zone,
                "xp": xp,
                "yp": yp,
                "isOutdoorCoord": is_outdoor_coord,
                "score": best_general_sc,
                "loreDistinct": best_general_distinct,
                "spkTok": best_general_spk,
                "lineKeys": best_general_keys,
                "enpcs": quest_enpcs,
                "tokToEnpc": quest_tok_to_enpc,
            }

            all_scanned_entries[qid] = base_entry
            dline_by_key = {lk: lv for lk, _s, lv, _m in dlines}
            gen_text_blob = f"{clean_qname}\n" + "\n".join(
                dline_by_key.get(k, "") for k in best_general_keys
            )

            if quest_zone:
                # 若任务仅因飞空艇坪/联络据点设在 quest_zone 接取，但标题与入选台词完全在讲述另一处异域地区（无任何本区域家族地名，且命中异域重镇地名与跨区目标），
                # 则只将其归入所讲述的目标地域（如达尔马斯卡/紫州/南洋群岛/科尔沃等），不再误挂到接取港（如黄金港/远东之国/旧萨雷安）。
                fam_ids = regional_family_ids.get(quest_zone, {quest_zone})
                fam_kws = regional_family_keywords.get(quest_zone, set())
                has_local_mention = any(fk in gen_text_blob for fk in fam_kws)
                has_foreign_major = any(
                    mp in gen_text_blob and mp not in fam_kws for mp in MAJOR_PLACE_KEYWORDS
                )
                has_outside_cross_target = any(
                    cid not in fam_ids
                    and cid in node_by_id
                    and node_by_id[cid]["tier"] not in ("world", "continent")
                    for cid in best_cross_for_node
                )
                is_foreign_hub_series = quest_zone == "kugane" and jg_name == "重返伊瓦利斯"
                if not is_foreign_hub_series and not (
                    not has_local_mention and has_foreign_major and has_outside_cross_target
                ):
                    zone_pool.setdefault(quest_zone, []).append(base_entry)

            for nid, (csc, cspk, ckeys) in best_cross_for_node.items():
                cross_entry = dict(base_entry)
                cross_entry["score"] = csc
                cross_entry["spkTok"] = cspk
                cross_entry["lineKeys"] = ckeys
                cross_node_candidates.setdefault(nid, []).append(cross_entry)

        # 5. 按「精选人文风物档（单区域上限 22 条）」为每张地图遴选代表性任务组合
        picked_per_node: dict[str, list[dict]] = {}
        needed_quests: dict[str, dict] = {}

        def register_choice(nid: str, entry: dict) -> None:
            picked_per_node.setdefault(nid, []).append(entry)
            qid = entry["qid"]
            if qid not in needed_quests or entry["score"] > needed_quests[qid]["score"]:
                needed_quests[qid] = entry

        for znode, pool in zone_pool.items():
            # Bucket 1: 1~3 条风物主线（高风物分 >= 7 且双词命中，绝不混入纯推剧情流水账主线）
            msqs = sorted(
                [e for e in pool if e["jsId"] in ("0", "1") and e["score"] >= 7 and e["loreDistinct"] >= 2],
                key=lambda e: (-e["score"], e["qlvl"], int(e["qid"])),
            )[:3]

            # Bucket 2: 友好部族核心剧情（上限 3）+ 编年史风物（上限 2），合并上限 4
            tribal_story = sorted(
                [e for e in pool if e["jsId"] in ("4", "5") and e["score"] >= 2],
                key=lambda e: (-e["score"], int(e["qid"])),
            )[:3]
            chron_story = sorted(
                [e for e in pool if e["jsId"] == "2" and e["score"] >= 3],
                key=lambda e: (-e["score"], int(e["qid"])),
            )[:2]
            special_lore = (tribal_story + chron_story)[:4]

            # Bucket 3: 当地连续人文故事支线 & 风脉风土支线（上限 11）
            s3_chains = sorted(
                [
                    e
                    for e in pool
                    if e["jsId"] == "3"
                    and (e["isChain"] or e["qkind"] == "plus")
                    and e["score"] >= -1
                ],
                key=lambda e: (-e["score"], e["sortKey"], int(e["qid"])),
            )[:11]

            # Bucket 4: 台词有明确生态/民俗/历史描述的独立支线，补齐至单图最多 22 条
            s3_standalone = sorted(
                [
                    e
                    for e in pool
                    if e["jsId"] == "3"
                    and not (e["isChain"] or e["qkind"] == "plus")
                    and e["loreDistinct"] >= 2
                    and e["score"] >= 4
                ],
                key=lambda e: (-e["score"], e["sortKey"], int(e["qid"])),
            )

            seen_z: set[str] = set()
            chosen_z: list[dict] = []
            for group in (msqs, special_lore, s3_chains, s3_standalone):
                for e in group:
                    if e["qid"] not in seen_z and len(chosen_z) < 22:
                        seen_z.add(e["qid"])
                        chosen_z.append(e)

            # 若个别小型地图（如主城半区或特殊探索区）无本地接取支线，用跨区显式点名高分任务适度补充（最多 6 条）
            if len(chosen_z) < 6 and znode in cross_node_candidates:
                for ce in sorted(cross_node_candidates[znode], key=lambda x: -x["score"]):
                    if ce["qid"] not in seen_z and ce["score"] >= 8 and len(chosen_z) < 10:
                        seen_z.add(ce["qid"])
                        chosen_z.append(ce)

            for e in chosen_z:
                register_choice(znode, e)

            # 将已入选的本区域任务同步关联至其真实所在的聚落/大水晶设施（绝不触碰无文案的纯静态野外小地标）
            s_locs = settlement_locs_by_zone.get(znode, [])
            if s_locs:
                loc_buckets: dict[str, list[tuple[float, dict]]] = {}
                for e in chosen_z:
                    if not e["isOutdoorCoord"] or e["xp"] is None or e["yp"] is None:
                        continue
                    nearest_id = ""
                    nearest_d = 4.2
                    for lid, lx, ly in s_locs:
                        d = math.hypot(e["xp"] - lx, e["yp"] - ly)
                        if d <= nearest_d:
                            nearest_d = d
                            nearest_id = lid
                    if nearest_id:
                        loc_buckets.setdefault(nearest_id, []).append((nearest_d, e))
                for lid, pairs in loc_buckets.items():
                    pairs.sort(key=lambda item: (-item[1]["score"], item[0]))
                    existing_l = {x["qid"] for x in picked_per_node.get(lid, [])}
                    for _, e in pairs[:6]:
                        if e["qid"] not in existing_l:
                            existing_l.add(e["qid"])
                            register_choice(lid, e)

        # 6. 为未实装设定地区、大陆及对白显式描写的聚落补充高分跨区提名任务
        for nid, cands in cross_node_candidates.items():
            node_obj = node_by_id.get(nid)
            if not node_obj:
                continue
            tier = node_obj["tier"]
            if tier == "zone" and nid in picked_per_node:
                continue
            cap = 5 if tier == "locality" else 8
            min_sc = 6 if tier == "locality" else 4
            existing_ids = {x["qid"] for x in picked_per_node.get(nid, [])}
            if len(existing_ids) >= cap:
                continue
            for ce in sorted(cands, key=lambda x: (-x["score"], int(x["qid"]))):
                if ce["qid"] in existing_ids or ce["score"] < min_sc:
                    continue
                existing_ids.add(ce["qid"])
                register_choice(nid, ce)
                if len(existing_ids) >= cap:
                    break

        # 7. 为尚无直属足够任务的 Region 汇总下属 Zone 最具代表性的高分风物任务（最多 6 条）
        for n in nodes_meta:
            if n["tier"] != "region":
                continue
            rid = n["id"]
            existing_r = list(picked_per_node.get(rid, []))
            seen_r = {x["qid"] for x in existing_r}
            if len(existing_r) >= 6:
                continue
            sub_pool: list[dict] = []
            for zn in nodes_meta:
                if zn["parentId"] == rid and zn["id"] in picked_per_node:
                    sub_sorted = sorted(
                        [e for e in picked_per_node[zn["id"]] if e["score"] >= 3],
                        key=lambda x: -x["score"],
                    )
                    sub_pool.extend(sub_sorted[:2])
            sub_pool.sort(key=lambda x: (-x["score"], int(x["qid"])))
            for e in sub_pool:
                if e["qid"] not in seen_r:
                    seen_r.add(e["qid"])
                    register_choice(rid, e)
                    if len(seen_r) >= 6:
                        break

        # 8. 核对过的任务按核对表挂接，不由同名或打分决定
        for qid, (quest_name, links) in QUEST_LINKS.items():
            shown_nodes = [nid for nid, (relation, _) in links.items() if shown(relation)]
            entries = [
                e
                for pool in (*(cross_node_candidates.get(nid, []) for nid in shown_nodes), *zone_pool.values())
                for e in pool
                if e["qid"] == qid
            ]
            if not entries and qid in all_scanned_entries:
                entries = [all_scanned_entries[qid]]
            if not entries:
                raise SystemExit(f"[quest] 核对表里的任务 {qid} {quest_name} 没有可用对白，请重新核对")
            for picked in picked_per_node.values():
                picked[:] = [e for e in picked if e["qid"] != qid]
            for nid in shown_nodes:
                register_choice(nid, max(entries, key=lambda e: e["score"]))

        # 对每个节点的任务列表按「主线 -> 蓝+ -> 支线，同级按等级、SortKey、ID」自然顺序排列
        kind_rank = {"msq": 0, "plus": 1, "side": 2}
        for nid, arr in picked_per_node.items():
            arr.sort(
                key=lambda e: (
                    kind_rank.get(e["qkind"], 2),
                    e["qlvl"],
                    e["sortKey"],
                    int(e["qid"]),
                )
            )

        from quest_sestring import refine_selected_quest_windows

        refine_selected_quest_windows(
            needed_quests=needed_quests,
            picked_per_node=picked_per_node,
            cn_sq=cn_sq,
            chs_sheet_lookup=chs_sheet_lookup,
            match_targets=match_targets,
            trim_errands=LINE_TRIM_ERRANDS,
            lore_indicators=LORE_INDICATORS,
            errand_penalties=ERRAND_PENALTIES,
        )

        # 9. 为最终入选的 ~1,100 条任务加载多语种动态名词表并提取五语官方台词与说话人译名
        other_sheet_lookups: dict[str, dict[tuple[str, str], str]] = {}
        if gl_sq is not None:
            for lsuf in ("ja", "en", "de", "fr"):
                other_sheet_lookups[lsuf] = _load_sheet_lookup_for_lang(csv_tables, lsuf)

        journal_speaker_i18n = {
            "zh-CN": "冒险录",
            "ja": "ジャーナル",
            "en": "Journal",
            "de": "Tagebuch",
            "fr": "Journal",
            "ko": "모험록",
        }

        from quest_speaker_resolver import (
            UNKNOWN_SPEAKER_I18N,
            QuestSpeakerResolver,
            parse_inline_speaker,
        )

        _eo_cols, eobj_rows = csv_tables.read("EObjName", CSV_BASE)
        _bn_cols, bnpc_rows = csv_tables.read("BNpcName", CSV_BASE)
        speaker_resolver = QuestSpeakerResolver(
            cn_sqpack_dir=cn_sqpack_dir,
            global_sqpack_dir=global_sqpack_dir,
            enpc_i18n=enpc_i18n,
            eobj_ids=set(eobj_rows.keys()),
            bnpc_ids=set(bnpc_rows.keys()),
            level_by_id=level_by_id,
            lv_cols=lv_cols,
            q_cols=q_cols,
            iconic_fallback=ICONIC_SPEAKER_FALLBACK,
            locales=locales,
        )

        built_dialogues_by_qid: dict[str, list[dict]] = {}
        try:
            for qid, entry in sorted(needed_quests.items(), key=lambda kv: int(kv[0])):
                qcode = entry["qcode"]
                q_analysis = speaker_resolver.analyze_quest(qid, qcode, q_rows_map.get(qid, []))

                lang_line_maps: dict[str, dict[str, str]] = {
                    "zh-CN": {
                        k: re.sub(r"^特殊规则：\s*等级调整\s*", "", v).strip()
                        for (k, v, _) in cn_sq.read_quest_lines(qcode, "chs", sheet_lookup=chs_sheet_lookup)
                    }
                }
                if gl_sq is not None:
                    for loc, lsuf in (("ja", "ja"), ("en", "en"), ("de", "de"), ("fr", "fr")):
                        lmap = {
                            k: v
                            for (k, v, _) in gl_sq.read_quest_lines(
                                qcode,
                                lsuf,
                                sheet_lookup=other_sheet_lookups.get(lsuf),
                            )
                        }
                        if lmap:
                            lang_line_maps[loc] = lmap

                dlg_blocks: list[dict] = []
                for lk in entry["lineKeys"]:
                    zh_line = lang_line_maps["zh-CN"].get(lk, "")
                    if not zh_line:
                        continue
                    base_line_spk = speaker_resolver.resolve_line_speaker(
                        q_analysis, lk, journal_speaker_i18n
                    )
                    speaker_override: dict[str, str] = {}
                    lines_obj: dict[str, str] = {}
                    for loc in locales:
                        raw_l = (
                            lang_line_maps.get(loc, {}).get(lk)
                            or lang_line_maps.get("en", {}).get(lk)
                            or zh_line
                        )
                        tag, cleaned = parse_inline_speaker(raw_l)
                        if tag is not None:
                            raw_l = cleaned
                            speaker_override[loc] = (
                                UNKNOWN_SPEAKER_I18N.get(loc, "????") if tag == "" else tag
                            )
                        lines_obj[loc] = raw_l
                    if not lines_obj.get("zh-CN"):
                        continue
                    eff_speaker = dict(base_line_spk)
                    eff_speaker.update(speaker_override)
                    for loc in locales:
                        if not eff_speaker.get(loc):
                            eff_speaker[loc] = UNKNOWN_SPEAKER_I18N.get(loc, "????")
                    dlg_blocks.append(
                        {
                            "speaker": eff_speaker,
                            "lines": lines_obj,
                        }
                    )
                if dlg_blocks:
                    built_dialogues_by_qid[qid] = dlg_blocks
        finally:
            speaker_resolver.close()

    finally:
        cn_sq.close()
        if gl_sq is not None:
            gl_sq.close()

    node_quest_ids_out: dict[str, list[str]] = {}
    final_quest_meta: dict[str, tuple] = {}
    for nid, chosen in picked_per_node.items():
        valid_qids = [e["qid"] for e in chosen if e["qid"] in built_dialogues_by_qid]
        if valid_qids:
            node_quest_ids_out[nid] = valid_qids
            for e in chosen:
                qid = e["qid"]
                if qid in built_dialogues_by_qid and qid not in final_quest_meta:
                    item_tuple = (
                        e["score"],
                        qid,
                        e["qcode"],
                        e["qkind"],
                        e["qlvl"],
                        e["zoneId"],
                        e["xp"],
                        e["yp"],
                        e["spkTok"],
                        e["lineKeys"],
                        e["enpcs"],
                    )
                    final_quest_meta[qid] = (item_tuple, built_dialogues_by_qid[qid])

    # 补充被 node_quest_ids_out 引用但尚未写入 final_quest_meta 的共享任务
    for qid, entry in needed_quests.items():
        if qid in built_dialogues_by_qid and qid not in final_quest_meta:
            item_tuple = (
                entry["score"],
                qid,
                entry["qcode"],
                entry["qkind"],
                entry["qlvl"],
                entry["zoneId"],
                entry["xp"],
                entry["yp"],
                entry["spkTok"],
                entry["lineKeys"],
                entry["enpcs"],
            )
            final_quest_meta[qid] = (item_tuple, built_dialogues_by_qid[qid])

    return node_quest_ids_out, final_quest_meta
