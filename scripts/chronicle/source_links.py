# -*- coding: utf-8 -*-
"""幻想图鉴的资料挂接核对表。

只写“哪条客户端原文讲的是哪个地点，凭什么”。生成脚本按表挂接，check_chronicle_data.py 按表校验，
provenance.py 把关系写进内部来源报告。这里的关系、依据和核验状态都不进入页面。

表内条目由 AI 于 2026-12-28 对照客户端中文原文逐条核对，尚未经人工核验。
人工核验结论写进 source_review.json，不要改这里的状态。
"""

from __future__ import annotations

# 关系代码 -> (含义, 是否在页面上挂到该地点)
RELATIONS: dict[str, tuple[str, bool]] = {
    "about": ("正文讲述该地点或其代表事物", True),
    "origin": ("原产地或主要栖息地", True),
    "residence": ("居住、饲养、发现或保管地", True),
    "made": ("制作、培育或驯养地", True),
    "activity": ("历史活动或事件发生地", True),
    "legend": ("传说、信仰或习俗流传地", True),
    "introduced": ("引入地或后来到达地", False),
    "mention": ("正文只是提到该地名", False),
    "located": ("客户端坐标或地图编号所在地", True),
    "near": ("距客户端坐标最近的聚落", True),
    "obtained": ("乐谱或物品的获得地", True),
    "patron": ("客户端写明的城邦守护神", True),
    "sacred": ("客户端内有神秘石、神殿或圣地", True),
    "current": ("当前管辖或活动", True),
    "partial": ("只管辖该地域的一部分", True),
    "historical": ("历史管辖，现已结束", True),
    "uncertain": ("管辖时期或范围不确定", True),
    "pickup": ("任务接取地点", False),
    "scene": ("剧情发生地点", False),
    "summary": ("下属地区任务的汇总", True),
}


def shown(relation: str) -> bool:
    return RELATIONS[relation][1]


# --- 坐骑与宠物 ---------------------------------------------------------------
# 每行：客户端编号（mount=MountTransient，comp=CompanionTransient） 中文名 | 地点:关系 …
# 没有列出的客户端条目不会显示，只写进开发者报告。正文提到地名不等于原产于该地。
_FAUNA_TABLE = """
mount-1 专属陆行鸟 | zone-r2t1:origin zone-r2t2:origin
mount-6 魔导装甲 | zone-m5f2:made
mount-8 长须豹 | near-east:origin
mount-15 独角兽 | coerthas:origin black-shroud:introduced
mount-18 贝希摩斯 | coerthas:residence
mount-21 魔导装甲丙型 | zone-m5f2:made
mount-32 战狮 | near-east:origin thanalan:introduced
mount-33 战熊 | abalathias-spine:made
mount-34 大陆行鸟 | loc-zone-d2f1-2003:origin
mount-35 恐狼 | xelphatol:residence
mount-41 典礼陆行鸟 | zone-r2t1:origin zone-r2t2:origin
mount-43 冰妖马玻瑞阿斯 | coerthas:origin
mount-45 黑陆行鸟 | zone-r2t1:origin zone-r2t2:origin
mount-46 精金龟 | zone-m5f1:origin zone-w1t1-01:introduced zone-w1t2-01:introduced
mount-49 芬里尔 | abalathias-spine:residence
mount-52 红大陆行鸟 | zone-d2f1:origin
mount-54 狮鹫 | abalathias-spine:origin
mount-67 天马 | diadem:residence
mount-68 莉维亚专用魔导装甲 | zone-m5f2:made
mount-69 尼禄专用魔导装甲 | zone-m5f2:made
mount-77 圆桌猎鹰 | zone-r2t1:legend zone-r2t2:legend
mount-86 孢云棉花糖 | loc-zone-d2f3-2042:residence
mount-87 维斯帕号 | zone-w1eb:mention
mount-91 浮空系统 | coerthas:residence
mount-93 逐月幻狼玛纳加尔姆 | abalathias-spine:legend
mount-110 贤者座椅 | zone-d2f1:residence loc-zone-d2f2-2038:mention
mount-121 魔导猎手 | loc-zone-g3f3-2691:residence
mount-122 斗狮 | zone-w1t1-01:made zone-w1t2-01:made
mount-123 斗熊 | abalathias-spine:origin
mount-125 胡鹰 | loc-azim-steppe-2833:residence
mount-130 伊克西翁 | gyr-abania:legend
mount-133 梦幻神威 | loc-zone-g3f3-2691:residence
mount-142 叶大妖 | zone-w1eb:residence
mount-148 真狮鹫 | abalathias-spine:origin
mount-150 暴龙 | isle-of-val:residence
mount-154 提丰老师 | zone-w1eb:residence
mount-159 渡渡鸟 | loc-ruby-sea-2775:residence
mount-160 须鲸 | glass-ocean:origin
mount-166 绝地 | loc-ruby-sea-2775:residence
mount-175 魔法飞毯 | corvos:legend
mount-176 魔导机车大魔 | gyr-abania:residence
mount-179 改良型魔导机车大魔 | gyr-abania:residence
mount-180 帝王仙人刺 | zone-w1eb:made
mount-187 阿马罗 | norvrandt:origin
mount-188 气垫船 | crystarium:residence loc-zone-l1f1-01-420:mention
mount-197 斗虎 | bozja:made zadnor:made
mount-207 得到宽恕的沉默 | eulmore:residence
mount-211 巫菲提 | diadem:origin
mount-212 恐爪龙 | ilsabard:origin black-shroud:mention
mount-216 无齿翼龙 | diadem:residence
mount-222 陆行鸟篷车 | black-shroud:mention
mount-225 硕山羊 | abalathias-spine:origin coerthas:residence
mount-232 雪人 | zone-f1t1:made zone-f1t2:made
mount-239 原型魔导机车大魔 | gyr-abania:residence
mount-242 雌羚羊 | coerthas:activity
mount-243 雄羚羊 | abalathia:residence
mount-246 王冠号 | bozja:activity zadnor:activity
mount-248 建筑06S号 | limsa-lower:mention limsa-upper:mention
mount-249 钻石玲龙 | werlyt:activity
mount-259 海岛番茄国王 | vylbrand:origin la-noscea:origin
mount-263 阿尔戈斯 | zone-n5f1:origin
mount-281 阿尔科诺斯特 | ilsabard:origin bozja:residence zadnor:residence
mount-282 海岛水牛 | loc-unnamed-island-4237:residence
mount-287 河马车 | loc-zone-m5f1-4015:made
mount-288 巨魔 | northern-empty:origin zone-d2f2:activity sharlayan:mention zone-k5t1:mention
mount-297 旅行协助机 | carteneau-flats:residence
mount-300 魔法雨伞 | loc-zone-d2f2-2038:activity
mount-302 幻象闪电 | sharlayan:origin zone-k5t1:origin
mount-303 希拉狄哈王座 | loc-zone-w1f2-291:residence
mount-304 羽衣精 | sildihn-subterrane:residence
mount-313 法厄同 | corvos:legend
mount-314 粉红 | sharlayan:mention zone-k5t1:mention
mount-321 荡悠悠 | mount-rokkon:origin
mount-329 弦月 | zone-k5t1:residence
mount-338 库阿库阿 | aloalo-island:residence
mount-343 飞梭A9 | zone-x6t1:made loc-zone-x6f3-3799:mention
mount-347 外勤机 | zone-x6t1:made loc-zone-x6f3-3799:mention
mount-348 美花帕拉 | zone-x6f1:residence
mount-350 犎牛 | xak-tural:origin
mount-353 半机器龟 | loc-zone-x6f2-5007:made
mount-354 浪祖 | zone-m5t1:made
mount-356 酒桶刺 | xak-tural:origin
mount-358 海牛 | yok-tural:origin
mount-359 斧喙魔鸟 | tural:origin thanalan:introduced
mount-364 强力机兵 | sinus-ardorum:activity sharlayan:mention zone-k5t1:mention
mount-371 宇宙面像 | loc-zone-u5f1-3770:made
mount-379 朝圣护卫兽 | norvrandt:origin
mount-382 飞梭C9 | zone-x6t1:made
mount-393 伍伽岩兵 | zone-y6f1:made zone-y6t1:mention
mount-407 死暗之翼 | loc-zone-x6f3-5266:residence
mount-409 太空小叶灵 | auxesia:residence
mount-412 神灯灵 | corvos:legend
mount-414 呜噜怪 | yok-tural:origin
mount-419 星芒雪橇 | zone-f1t1:made zone-f1t2:made
mount-427 贵族魔法飞毯 | corvos:legend
mount-434 库西 | black-shroud:residence
comp-2 自走人偶001号 | zone-w1t1-01:made zone-w1t2-01:made
comp-5 贝希摩斯宝宝 | zone-w1t1-01:residence zone-w1t2-01:residence
comp-6 碧海人偶003号 | limsa-lower:made limsa-upper:made
comp-7 密林人偶003号 | zone-f1t1:made zone-f1t2:made
comp-8 黄沙人偶003号 | zone-w1t1-01:made zone-w1t2-01:made
comp-12 魔界花骨朵 | loc-zone-r1f1-394:residence
comp-15 沙蚤虫虫 | black-shroud:legend
comp-30 巨蝌蚪 | thanalan:residence
comp-31 胖墩跳蜥 | coerthas:origin
comp-34 小壳蟹 | loc-eastern-la-noscea-167:residence
comp-37 渡渡鸟雏 | mazlaya:origin
comp-53 卢恩人玩偶 | limsa-lower:activity limsa-upper:activity
comp-57 不说话的蜂鸟 | loc-western-la-noscea-222:residence
comp-75 巧儿陆行鸟王子 | zone-r2t1:residence zone-r2t2:residence
comp-77 光之战士 | loc-zone-l1f1-01-420:mention
comp-80 奥猴宝宝 | loc-eastern-la-noscea-212:residence
comp-83 雏鸟祖 | near-east:origin
comp-92 洋葱小剑士 | loc-zone-l1f1-01-420:residence
comp-97 食果花鼠 | vylbrand:residence la-noscea:residence
comp-112 小木乃伊 | loc-zone-w1f4-01-312:residence
comp-119 尘世幻龙 | silvertear-lake:residence
comp-134 独角幼兽 | loc-zone-r2t2-2327:residence
comp-138 丑小鸭 | loc-zone-a2f1-2130:origin
comp-142 63页 | loc-zone-d2f2-2038:residence
comp-150 迷你夕雾 | loc-zone-l1f1-01-411:made
comp-162 猎鹰 | diadem:residence
comp-164 企鹅王子 | zone-w1eb:residence
comp-166 叶小妖妖 | loc-zone-d2f2-2034:residence
comp-169 迦楼罗之形 | zone-f1t1:mention zone-f1t2:mention
comp-178 卡尔克 | zone-d2f2:origin sharlayan:mention
comp-189 触手 | loc-lower-la-noscea-1377:residence
comp-190 腕龙玩偶 | diadem:activity
comp-216 疣猪小子 | loc-zone-r1f1-1792:origin
comp-217 新型迷你桑克瑞德 | zone-d2f1:activity
comp-226 斗牛小犬 | loc-zone-f1f2-111:residence
comp-247 旅雀儿 | yanxia:origin loc-azim-steppe-2833:residence
comp-248 迷你莉瑟 | loc-zone-g3f3-2691:legend
comp-249 新型迷你夕雾 | loc-yanxia-2805:made kugane:residence
comp-253 迷你鲶鱼精 | hingashi:made
comp-258 吉多 | sirensong-sea:residence
comp-266 甲人玩偶 | ruby-sea:made kugane:introduced
comp-274 伊克西翁玩偶 | gyr-abania:made
comp-276 新型迷你劳班 | loc-zone-g3f3-2691:activity
comp-278 迷你莫艾石像 | drowning-sea:residence
comp-279 白鼬 | loc-ruby-sea-2762:residence
comp-283 舞海月 | drowning-sea:residence
comp-284 白小虎 | hingashi:legend
comp-289 金鲶 | hingashi:made near-east:introduced
comp-293 迷你其日娜 | azim-steppe:legend
comp-313 花篮莫古力 | loc-zone-f1f2-112:activity
comp-316 水豚幼崽 | hingashi:mention
comp-320 新型迷你塔塔露 | kugane:made
comp-325 迷你芙兰 | dalmasca:activity
comp-328 绵绵坐垫 | hingashi:legend
comp-333 黑豆柴 | loc-lakeland-3050:residence
comp-343 朱雀机关人偶 | ruby-sea:made
comp-349 鲸头鹳 | kholusia:origin
comp-352 得到宽恕的仇恨 | loc-kholusia-2997:residence
comp-366 黄金塔罗斯 | norvrandt:made
comp-368 草小人 | il-mheg:residence
comp-372 烹调猴面雀儿 | loc-zone-a2f1-2116:residence
comp-374 小小古代人 | loc-kholusia-3467:residence
comp-377 阿马罗宝宝 | norvrandt:origin
comp-394 自走人偶2B | loc-kholusia-3492:residence
comp-395 自走人偶2P | loc-kholusia-3492:residence
comp-396 莫莫拉·莫拉！！！ | merlthor-strait:origin
comp-404 天佑公主 | delubrum-reginae:residence
comp-405 水小滴 | loc-zone-d2f2-3590:residence
comp-408 海小鸥 | la-noscea:origin
comp-411 魔导猎手追踪型 | zone-m5f2:made paglthan:residence
comp-417 迷你鲁纳尔 | crystarium:made
comp-424 梅加斯三姐妹之形 | zone-m5f1:legend
comp-425 集成奥密克戎 | loc-zone-u5f2-3783:made
comp-430 迷你弗栗多 | near-east:legend
comp-431 河马幼崽 | meracydia:origin zone-m5f1:residence
comp-432 蟹蟹 | zone-m5f1:origin
comp-433 月面仙人刺王子 | loc-zone-u5f1-3770:residence
comp-434 小巨魔 | zone-k5f1:origin loc-zone-k5f1-4028:activity
comp-435 神杖小蛇 | zone-n5f1:origin
comp-439 格雷布洛弗玩偶 | one-river:made
comp-444 悌阳象族人偶 | zone-m5f1:made
comp-448 吉娃汪 | tural:origin limsa-lower:introduced limsa-upper:introduced
comp-457 迷你遗光 | loc-zone-u5f2-3783:made
comp-463 擦擦羽衣精 | loc-zone-w1f2-291:residence
comp-464 水道蜥蜴 | sildihn-subterrane:residence
comp-468 天蓝背魔鸟 | cieldalaes:origin
comp-480 送行提灯 | mount-rokkon:residence
comp-486 忍犬白丸 | hingashi:residence
comp-491 乌洛萨帕 | south-sea-isles:origin
comp-506 雷普鲁 | aloalo-island:origin
comp-507 小小海牛 | loc-zone-y6t1-4602:origin
comp-508 飞梭M9 | zone-x6t1:residence
comp-509 小羊驼 | loc-zone-y6f1-4550:origin
comp-510 吸蜜怪 | yok-tural:origin
comp-512 伊克提 | zone-y6f3:origin
comp-515 洛洛洛特雪精 | zone-y6f1:origin
comp-519 说话的石头 | loc-zone-y6f3-5027:residence
comp-521 恶作剧小丑 | loc-zone-x6f3-5105:residence
comp-522 铁皮哨兵T1 | loc-zone-x6f2-4676:activity loc-zone-x6f3-3799:mention
comp-526 迷你零 | zone-m5t1:mention
comp-532 跃阳兔 | yyasulani:origin
comp-534 佩鲁佩鲁族玩偶 | zone-y6f2:made
comp-535 铁皮士兵S3 | limsa-lower:introduced limsa-upper:introduced
comp-539 金曦绿茵号 | xak-tural:made
comp-545 加提卡小叶灵 | zone-y6f3:origin
comp-549 王家猎犬 | loc-zone-x6f2-4676:made loc-zone-x6f3-3799:mention
comp-550 斯卡拉乌洛萨帕 | south-sea-isles:origin
comp-554 尤卡巨人玩偶 | zone-y6f1:made
comp-561 乌小鸦 | loc-zone-x6f3-5266:residence
comp-567 人鱼公主 | corvos:legend
comp-571 拉诺西亚短毛猫 | la-noscea:origin
comp-587 迷你乌克·拉玛特 | zone-y6t1:made
comp-593 尼姆乌洛萨帕 | south-sea-isles:origin
"""


def _parse_fauna(table: str) -> dict[str, tuple[str, dict[str, str]]]:
    out: dict[str, tuple[str, dict[str, str]]] = {}
    for line in table.strip().splitlines():
        head, links = line.split(" | ")
        item_id, name = head.split(" ", 1)
        if item_id in out:
            raise ValueError(f"坐骑宠物核对表重复: {item_id}")
        places: dict[str, str] = {}
        for link in links.split():
            node_id, relation = link.rsplit(":", 1)
            if relation not in RELATIONS or node_id in places:
                raise ValueError(f"坐骑宠物核对表写错: {line}")
            places[node_id] = relation
        out[item_id] = (name, places)
    return out


# {条目ID: (中文名, {地点: 关系})}
FAUNA_LINKS = _parse_fauna(_FAUNA_TABLE)

# 不能单凭正文看出的几条，补充依据
FAUNA_EVIDENCE: dict[str, str] = {
    "mount-32": "正文写明萨纳兰没有野生狮子，是过去从近东进口的",
    "mount-188": "正文的水晶塔指第一世界水晶都内的那一座（中庸工艺馆在水晶都）",
    "mount-364": "WKSPlanetSelect:0 憧憬湾是宇宙探索计划的首个开拓地",
    "mount-393": "CompanionTransient:554 写明尤卡巨人族居住在奥阔帕恰山",
    "comp-178": "ContentFinderConditionTransient:141 写明颠倒塔在萨雷安大撤退后闲置，位于原殖民地",
    "comp-522": "Adventure:2163021 旧亚历山德里亚是探知亚历山德里亚过往的遗迹；活着的记忆里的同名副本是幻境",
    "comp-549": "同 comp-522",
}

# 只把某地物产当食材提到的料理，不算该地料理（Item 行号）
MENTION_ONLY_DISHES: dict[str, str] = {
    "46253": "椒麻鳗鱼：正文只说用到萨维奈彩椒",
}

# --- 族群简介 -----------------------------------------------------------------
# 主线与支线里明确介绍该族群的对白。scope 为 all 时五语都用原文，foreign 时中文沿用百科概述。
# 地点说明、事件说明不能充当族群简介。
PEOPLE_QUEST_LINES: dict[str, tuple[str, tuple[str, ...], str]] = {
    "first-hume": ("LucKza203_03377", ("TEXT_LUCKZA203_03377_JAMIAL_000_076",), "foreign"),
    "first-elf": ("LucKze001_03435", ("TEXT_LUCKZE001_03435_SCHOLAR03435_000_034",), "foreign"),
    "first-mystel": ("LucKmd108_03613", ("TEXT_LUCKMD108_03613_JERYK_000_108",), "foreign"),
    "first-galdjent": ("LucKzc016_03399", ("TEXT_LUCKZC016_03399_BOOKA03399_000_011",), "foreign"),
    "first-drahn": (
        "LucKzc016_03399",
        ("TEXT_LUCKZC016_03399_BOOKA03399_000_011", "TEXT_LUCKZC016_03399_BOOKA03399_000_012"),
        "foreign",
    ),
    "first-ronso": ("LucKzg016_03501", ("TEXT_LUCKZG016_03501_RONSO03501_000_031",), "foreign"),
    "bt-12": ("LucKmb109_03310", ("TEXT_LUCKMB109_03310_RYNE_000_006",), "foreign"),
    "kin-ondos": ("LucKzj016_03579", ("TEXT_LUCKZJ016_03579_SORASHSKOAL_000_013",), "foreign"),
    "kin-zun": ("LucKma102_03280", ("TEXT_LUCKMA102_03280_BRAGI_000_113",), "foreign"),
    "tural-tonawawta": ("KinGma103_04862", ("TEXT_KINGMA103_04862_WUKLAMAT_000_060",), "all"),
    "tural-shetona": ("KinGma103_04862", ("TEXT_KINGMA103_04862_WUKLAMAT_000_060",), "all"),
    "tural-hhetsarro": ("KinGma101_04860", ("TEXT_KINGMA101_04860_GIGIMOLU_000_143",), "all"),
    "tural-xbraal": ("KinGma101_04860", ("TEXT_KINGMA101_04860_GIGIMOLU_000_143",), "all"),
    "kin-hanuhanu": ("KinGma105_04864", ("TEXT_KINGMA105_04864_WUKLAMAT_000_087",), "all"),
    "bt-19": ("KinGmc103_04899", ("TEXT_KINGMC103_04899_WUKEVU_000_093",), "all"),
    "bt-20": ("KinGma118_04877", ("TEXT_KINGMA118_04877_MABLU_000_069",), "all"),
    "alex-hyune": ("KinGme103_04934", ("TEXT_KINGME103_04934_SPHENE_000_122",), "all"),
    "alex-eldite": ("KinGme103_04934", ("TEXT_KINGME103_04934_SPHENE_000_122",), "all"),
    "alex-milalla": ("KinGme103_04934", ("TEXT_KINGME103_04934_SPHENE_000_122",), "all"),
}

# 正文主语就是该族群的探索笔记
PEOPLE_ADVENTURES: dict[str, str] = {
    "kin-mord": "2162915",
    "first-viis": "2162930",
}

# 找不到可靠介绍、页面不显示简介的族群
PEOPLE_WITHOUT_SOURCE: dict[str, str] = {}

# --- 任务 ---------------------------------------------------------------------
# 任务编号 -> (中文名, {地点: (关系, 依据)})。接取、剧情发生、对白介绍、顺带提及分开记，
# 只有对白介绍的地点（about）和原有的上级汇总（summary）显示。
# 列在这里的任务完全按表挂接，不再由地名匹配和打分决定。Map 是客户端地图编号。
QUEST_LINKS: dict[str, tuple[str, dict[str, tuple[str, str]]]] = {
    "65781": ("挑战沙斯塔夏之人", {
        "western-la-noscea": ("about", "雷纳与黄衫队警备兵介绍西拉诺西亚小麦酒港北侧的沙斯塔夏溶洞及鱼人族、海盗团海蛇之舌动向（Map 18）"),
        "loc-western-la-noscea-222": ("about", "核心目标与叙述均围绕沙斯塔夏溶洞的可疑人员出入与海盗据点调查"),
        "loc-western-la-noscea-218": ("about", "巴德龙提及此前雨燕塔殖民地遭袭事件令当地居民仍处紧绷戒备状态"),
        "limsa-upper": ("pickup", "在利姆萨·罗敏萨上层甲板沉溺海豚亭接取（Map 11），未展开城市风物介绍"),
        "loc-western-la-noscea-173": ("mention", "仅交代小麦酒港近海幻影群岛周边目击到可疑船只，任务实际调查沙斯塔夏溶洞"),
    }),
    "65965": ("牺牲与誓言", {
        "zone-l1f1-01": ("about", "自摩杜纳石之家前往摩杜纳早霜顶（Map 25），敏菲利亚介绍早霜顶矗立着沙利亚克的秘石并在此悼念穆恩布瑞达"),
        "sharlayan": ("about", "敏菲利亚介绍穆恩布瑞达的故乡知识之都萨雷安及其城邦守护神沙利亚克"),
    }),
    "66032": ("别了，海雄旅团", {
        "loc-eastern-la-noscea-167": ("about", "朗德内尔与维斯凯特讲述海雄旅团解散后团员各自践行旅团精神、维斯凯特在鲜血滨筹建新村落提供生计（Map 17）"),
        "loc-eastern-la-noscea-206": ("about", "主体剧情在太阳海岸及南侧悬崖回忆与团长初遇之地并解开假葬礼信件真意"),
        "limsa-lower": ("pickup", "在利姆萨·罗敏萨下层甲板由邮差莫古力前辈委托送信（Map 12）"),
        "loc-zone-f1f3-123": ("scene", "首站前往恬静路营地向朗德内尔送信，未介绍营地风物"),
        "loc-eastern-la-noscea-216": ("scene", "中途前往葡萄酒港找夏马尼·洛马尼问策，对白未介绍葡萄酒港"),
    }),
    "66047": ("英雄之卵", {
        "carteneau-flats": ("about", "亲赴三城加尔提诺烈士追悼大会，三位领袖追述卫月坠落加尔提诺平原、第七灵灾及战后复兴意志"),
        "zone-f1t2": ("about", "前往格里达尼亚旧街（Map 3），嘉恩·艾·神纳发表纪念演说并与阿尔菲诺兄妹初遇"),
        "loc-zone-f1t2-787": ("about", "格里达尼亚追悼会在米·凯特露天剧场举行，展现森都战后追思与双蛇党仪仗"),
        "zone-w1t1-01": ("about", "前往乌尔达哈现世回廊御道（Map 13），劳班与娜娜莫女王主持沙都追悼会并阐述乌尔王朝商贸传统与现状"),
        "limsa-upper": ("about", "前往利姆萨·罗敏萨上层甲板海将舰桥作战指挥室（Map 11），梅尔维布提督发表海都追悼演说"),
        "zone-w1f1": ("pickup", "在西萨纳兰黄昏湾沙之家由敏菲利亚委派巡访三城（Map 94/32）"),
    }),
    "66170": ("散发光辉的年轻人", {
        "loc-zone-w1f3-304": ("about", "接取和剧情都在黄金集市（Map 19），本尼格尔讲述这座原贸易中转村落萧条后寄望勘探白辉石秘银矿脉重振生计"),
        "zone-w1f3": ("about", "前往东萨纳兰消逝王都遗迹周边采集白辉石样品，展现东萨纳兰矿脉与聚落生计"),
        "thanalan": ("summary", "东萨纳兰黄金集市商路与矿业生计支线，保留原有地区汇总"),
        "gyr-abania": ("mention", "仅用“战争截断了通往阿拉米格的陆路”交代黄金集市萧条原因"),
        "loc-zone-g3f3-2691": ("mention", "仅顺带提及通往阿拉米格的陆路中断，并非介绍阿拉米格"),
    }),
    "66298": ("故乡之土重于金", {
        "zone-w1f4-01": ("about", "在南萨纳兰接取（Map 20），吉西尔贝尔特讲述当地阿拉米格流民视故土重于黄金、排斥外族的心态"),
        "loc-zone-w1f4-01-313": ("about", "接取于小阿拉米格聚落，交代流民聚落须通过阿拉米格解放军出身的同胞充当中间人沟通"),
        "gyr-abania": ("about", "敏菲利亚讲述阿拉米格二十年前遭加雷马帝国侵略沦为行省、流民冒死逃亡的历史背景"),
        "zone-w1f1": ("scene", "后半段返回黄昏湾沙之家商谈，未介绍西萨纳兰"),
        "loc-zone-g3f3-2691": ("mention", "谈的是被帝国占领的阿拉米格城邦与流民整体，并非基拉巴尼亚湖区王城地标"),
    }),
    "66350": ("艾欧泽亚的珍味", {
        "eastern-la-noscea": ("about", "在东拉诺西亚接取（Map 17），讲述格格鲁玖筹备晚宴搜集艾欧泽亚三大美味与极品葡萄酒的排场"),
        "loc-eastern-la-noscea-206": ("about", "维斯凯特交代重要人物即将造访太阳海岸并为此筹备特别晚宴"),
        "aldenard": ("summary", "围绕艾欧泽亚各地流传的“艾欧泽亚三大美味”展开，保留原有次大陆汇总"),
        "loc-zone-f1f3-123": ("scene", "仅为前往恬静路营地向朗德内尔询问巨龟食材获取方法的跑腿目的地，未介绍恬静路营地"),
    }),
    "66420": ("越过那座高山", {
        "coerthas": ("about", "沃尔多佛介绍库尔札斯是宗教城邦伊修加德治下长期闭关锁国的山岳地区"),
        "zone-r1f1": ("about", "前往库尔札斯中央高地（Map 53），卫兵吕多瓦称库尔札斯中央高地为都城伊修加德的前庭并展现排外态度"),
        "loc-zone-r1f1-385": ("about", "介绍阿德内尔占星台卫兵时刻监视库尔札斯天空的职责并实地造访该占星台"),
        "zone-f1f4": ("pickup", "在黑衣森林北部林区弗洛朗泰尔哨塔接取后即赴库尔札斯"),
        "carteneau-flats": ("mention", "仅用“加尔提诺战役打响之前”交代时间及伊修加德的不干涉态度，未介绍加尔提诺平原"),
    }),
    "66553": ("海盗的作风", {
        "outer-la-noscea": ("about", "接取和剧情都在拉诺西亚外地（Map 30），布鲁艾丁协漩校讲述前海盗部队受招安后仍重财宝与传说的习气及对抗地灵族防务"),
        "loc-outer-la-noscea-237": ("about", "在瞭望阵营地向海盗出身的驻军士兵动员作战"),
        "loc-limsa-upper-764": ("mention", "“黑涡团的一员”指大国防联军组织，并非利姆萨·罗敏萨上层甲板行会广场"),
    }),
    "66895": ("超越之力与不灭之人", {
        "western-la-noscea": ("about", "接取和剧情都在西拉诺西亚骷髅谷营地与萨普沙产卵地（Map 18），描写鱼人族在蛮风以太之光召唤水神利维亚桑及海蛇巢穴动向"),
        "loc-limsa-upper-764": ("mention", "“黑涡团负责佯攻”指军队组织，并非利姆萨·罗敏萨上层甲板行会广场"),
    }),
    "68058": ("武士今不在", {
        "yanxia": ("about", "接取和剧情都在延夏（Map 354），飞燕沿门前卫街废墟追忆战前武士街市与多玛百姓生计"),
        "loc-yanxia-2755": ("about", "阿尔菲诺与飞燕讲述多玛百姓修建大龙壁与月门管理多玛城航运及城下町兴衰"),
        "loc-yanxia-2810": ("about", "飞燕在门前卫街远眺多玛王城天守阁，讲述多玛沦为行省后王城被帝国军与代理总督夜露盘踞的经过"),
        "doman-enclave": ("mention", "对白说的是延夏北部的多玛城，并非战后重建的多玛飞地"),
    }),
    "68065": ("击溃残敌", {
        "zone-g3f1": ("about", "接取和剧情都在基拉巴尼亚边区威罗迪纳基地（Map 351），阿尔菲诺感叹帝国将阿拉米格人建造的石桥改造成军事据点"),
        "gyr-abania": ("summary", "讲述基拉巴尼亚边区要冲石桥建筑与解放军进军进程，保留原有地区汇总"),
        "loc-zone-g3f3-2691": ("mention", "“阿拉米格人建造的石桥”为族称修饰，“夺回阿拉米格”为远期目标，并非介绍湖区王城地标"),
    }),
    "68166": ("风驰太阳神草原", {
        "azim-steppe": ("about", "穿洞进入太阳神草原（Map 355），豪雪与夕雾介绍奥萨德内陆大草原与延夏截然不同的辽阔地貌及游牧民族领地"),
        "loc-azim-steppe-2814": ("about", "夕雾介绍草原入口处的贸易市场重逢集市并带队前往汇合"),
        "yanxia": ("about", "豪雪对比同处奥萨德次大陆的延夏与太阳神草原风貌规模迥异"),
        "loc-yanxia-2793": ("pickup", "在茨菰村接取启程任务，对白未介绍茨菰村"),
        "loc-yanxia-2755": ("mention", "“鲜有多玛人踏入”仅作族称对比，并非介绍延夏多玛城遗迹"),
    }),
    "68383": ("生于山中，死于山中", {
        "zone-g3f2": ("about", "在基拉巴尼亚山区白鬼岩山北断崖接取（Map 368），哨兵古恩特马尔讲述深山贫瘠土地上世代靠药茶御寒求生的传统"),
        "loc-zone-g3f2-2657": ("mention", "仅以“利刃大旅舍遗迹的西边”指明讨伐魔物方位，未介绍利刃大旅舍遗迹"),
    }),
    "68722": ("贫民窟的希望", {
        "zone-w1f2": ("about", "前往中萨纳兰弃石贫民窟（Map 16），艾克特讲述塞德湖制盐业带动贫民窟摊贩与生计复苏的连锁变化"),
        "zone-w1t2-01": ("about", "前往乌尔达哈来生回廊（Map 14），展现铜刃团抽调前线后的治安与天秤银行雇佣贫民的新动向"),
        "loc-zone-w1t2-01-647": ("about", "实地走访白玉小巷贫民与名士兰德伯特、罗罗力特，描写白玉小巷底层居民重获生计希望的面貌"),
        "zone-l1f1-01": ("pickup", "仅在摩杜纳第七天堂由布鲁兹恩古转达艾克特的谢意与邀请"),
        "gyr-abania": ("mention", "仅首句交代制盐业“原本是援助阿拉米格难民的项目”，全文讲述乌尔达哈弃石贫民窟与白玉小巷"),
    }),
    "68815": ("预感", {
        "zone-l1f1-01": ("about", "在摩杜纳石之家（Quest:1642=481，Issuer{Location}=7746829，Map 136，Territory 351）由塔塔露接取，赴摩杜纳希尔科斯峡谷调查"),
        "loc-zone-l1f1-01-420": ("about", "圣寇伊纳克财团调查员在希尔科斯峡谷讲解水晶塔地基发掘，指出塔体外壁与地下古代人迷宫早于亚拉戈帝国"),
        "first-world": ("about", "自水晶塔内部秘道跨越次元狭缝，真实跨世界进入失去黑夜的第一世界"),
        "norvrandt": ("about", "踏足第一世界仅存之地诺弗兰特并穿行雷克兰德紫叶森林（Map 491）"),
        "crystarium": ("about", "抵达环绕水晶塔建立的城市水晶都（Map 497，Territory 819），由交付人水晶公（Target{End}=1028924）迎接"),
        "loc-zone-l1f1-01-410": ("scene", "中途经银泪湖北岸渡船口乘船前往水晶塔，未展开渡口介绍"),
    }),
    "68816": ("第一世界的城市", {
        "crystarium": ("about", "在水晶都（Quest:1642=2951，Issuer{Location}=7919035，Map 497，Territory 819）由水晶公接取与交付，讲述水晶都起源与城市结构"),
        "loc-crystarium-3333": ("about", "走访中庸工艺馆，馆长卡特莉丝介绍其筹集物资、支撑水晶都居民日常制造的核心职能"),
        "loc-crystarium-3334": ("about", "走访博物陈列馆，司书莫伦介绍其收集保管书籍、防止光之泛滥后知识进一步流失的使命"),
        "loc-crystarium-3328": ("about", "走访市场宇宙和音，管理人布拉基介绍市场流通并逐一讲解水晶都内各族难民的当地称谓"),
        "first-world": ("about", "围绕第一世界的城市、各族人类称谓与百年光之泛滥后的世界现状展开实地走访"),
        "norvrandt": ("about", "莫伦结合历史绘本讲述光之泛滥吞噬世界九成后仅诺弗兰特幸存并持续遭受食罪灵威胁的现状"),
        "hydaelyn": ("mention", "仅提及与原初世界地脉建立传送关联及水晶塔召唤自原初世界，未介绍原初世界"),
        "eulmore": ("mention", "仅以“不像游末邦一样可以肆意奢侈”作一句对比，未介绍游末邦"),
    }),
    "69131": ("异界遗构希尔科斯孪晶塔", {
        "crystarium": ("about", "接取和剧情都在水晶都（Map 497），卫兵团贝楠介绍水晶都因水晶塔得名及市民夺回夜空的历程"),
        "loc-crystarium-2982": ("about", "贝楠传达水晶塔地下区域调查计划“前往冥界”，探索异界遗构希尔科斯孪晶塔并回收比格斯三世录音装置"),
        "loc-zone-l1f1-01-420": ("mention", "调查的是第一世界水晶都的希尔科斯孪晶塔，并非摩杜纳的水晶塔"),
    }),
    "69332": ("祈祷诸神加护", {
        "raktika": ("about", "在拉凯提卡大森林霍啪栌古盘接取（Map 495），奇塔利族卢利采掘队解读石碑讲述古代隆卡帝国多民族共治与地下神奥奇斯达蓝祭仪"),
        "loc-raktika-3179": ("about", "前往法诺村请教维斯族长老兰栎，追忆光之泛滥前奇塔利族与法诺村往来及同源祭神传统"),
        "loc-raktika-3168": ("mention", "仅以“在星墓塔遗迹群附近就能采集到”提示祭神供品采集方位，未介绍星墓塔遗迹群"),
    }),
    "69492": ("与沙都的贸易交涉", {
        "zone-w1t1-01": ("about", "前往乌尔达哈现世回廊与流沙屋（Map 13），怀蒙德讲述情报在乌尔达哈的价值，埃马内兰与奥诺鲁瓦协助引荐沙都商人与皇都通商"),
        "loc-zone-w1t1-01-640": ("about", "实地走访红玉大路国际市场的喧嚣商铺街景，考察乌尔达哈百货流通与商贸风俗"),
        "firmament": ("about", "弗朗塞尔与埃马内兰为天穹街招募背景透明的乌尔达哈商人进驻开店并拟定通商合同"),
        "zone-f1t2": ("pickup", "承接上一环森都交涉，在格里达尼亚旧街制革匠行会前与弗朗塞尔汇合后前往乌尔达哈（Map 3）"),
    }),
    "69493": ("与海都的贸易交涉", {
        "limsa-lower": ("about", "前往利姆萨·罗敏萨下层甲板梅尔凡海关（Map 12），海关职员讲解加拉迪翁协议私掠船制度、关税检查与海都海盗商会生态"),
        "limsa-upper": ("about", "前往利姆萨·罗敏萨上层甲板工事大厅、永远少女亭与七贤堂（Map 11），与罗丝温及百鬼夜行头领卡尔瓦兰达成香辛料远洋通商合同"),
        "firmament": ("about", "弗朗塞尔与狄兰达尔伯爵促成三大国商会齐聚天穹街开店，打通海都特产与皇都的贸易航路"),
        "zone-w1t1-01": ("pickup", "承接上一环沙都交涉，在乌尔达哈现世回廊流沙屋与弗朗塞尔汇合后动身前往利姆萨·罗敏萨（Map 13）"),
    }),
    "69498": ("冒险者们的据点", {
        "firmament": ("about", "接取和剧情都在天穹街（Map 574），菲莱斯蒂奥商议在落羽商业区为天穹街增设冒险者交流设施"),
        "zone-r1h1-01": ("about", "天穹街位于穹顶皓天重建街区，对白讲述皇都开国后外来冒险者与劳动者移居天穹街的现状"),
        "loc-firmament-3528": ("about", "对白交代白霜官舍已落成，缓解了外来冒险者与劳动者的住所需求"),
        "coerthas": ("summary", "天穹街位于库尔札斯皇都，保留原有地区汇总"),
        "loc-limsa-upper-764": ("mention", "只泛称“相当于冒险者行会那样的设施”，并非介绍利姆萨·罗敏萨行会广场"),
        "loc-zone-w1t1-01-772": ("mention", "只泛称“相当于冒险者行会那样的设施”，并非介绍乌尔达哈行会广场"),
    }),
    "69842": ("缓步急行之像", {
        "zone-n5f1": ("about", "接取和剧情都在厄尔庇斯（Map 700），展现米特隆院水生创造生物审查通过后登记理念前的命名惯例"),
        "loc-zone-n5f1-3928": ("about", "讲述新品种鲨鱼在醒悟天测园完成观察与最终审查并约定前往天测园命名"),
        "loc-zone-n5f1-3938": ("about", "在创作者之家寻访取名人忒拉蒙，讲述“缓步急行之像”取名寓意"),
        "loc-zone-n5f1-3934": ("mention", "仅顺带感叹西风仄费罗斯的喝彩范围广阔难以找人，未介绍该区域"),
    }),
    "69850": ("造物院的贵重记录", {
        "loc-kholusia-3467": ("about", "访客说明借阅造物院审查讨论记录是为了替阿尼德罗追忆馆补充馆藏创造生物理念档案"),
        "loc-zone-n5f1-3938": ("about", "在厄尔庇斯创作者之家接取（Map 700），自突转藏晶院借出造物院记录搬运回创作者之家"),
        "loc-tempest-3194": ("mention", "仅提“原本是我亚马乌罗提的朋友委托我去借的”，未介绍亚马乌罗提"),
    }),
    "69904": ("萨维奈的摇摆之旅", {
        "zone-k5t1": ("pickup", "在正厅（Map 742）接取，前半段剧情在旧萨雷安（Map 693）"),
        "loc-zone-k5t1-3814": ("about", "琪特在旧萨雷安说，新型以太之光一座装在“这个城市的以太之光广场”"),
        "loc-zone-m5f1-3880": ("about", "另一座装在“萨维奈岛的名为新港的港口城市”，后半段剧情也在新港"),
        "zone-m5f1": ("about", "琪特讲选中萨维奈岛的原因，于里昂热介绍岛上的原住民和织物（Map 696）"),
        "zone-m5t1": ("mention", "只说开发时请教过拉札罕的炼金术士，剧情没有进城"),
    }),
    "70043": ("天测园的工作内容", {
        "zone-n5f1": ("about", "接取和剧情都在厄尔庇斯（Map 700），园长索克勒斯与新人观察者卡尔密恩带领认识观察者职责"),
        "loc-zone-n5f1-3928": ("about", "全程游览醒悟天测园，三位职员分别介绍植物长期观测、使魔秉性评估与顶级掠食创造生物观察工作"),
        "loc-tempest-3007": ("mention", "仅为卡尔密恩自我介绍来天测园前曾在阿尼德罗学院做研究的一笔带过，未介绍阿尼德罗学院"),
    }),
    "70044": ("参观天测园", {
        "zone-n5f1": ("about", "接取和剧情都在厄尔庇斯醒悟天测园、新芽玄关与汐沫庭（Map 700），介绍观察者对新物种审查与休憩设施"),
        "ancient-world": ("about", "卡尔密恩阐述古代人以创造魔法让未分裂的亚伊太利斯臻于完美的造物观"),
        "loc-tempest-3194": ("about", "对白交代新创造生物须在亚马乌罗提的创造管理局完成评价与理念登记"),
        "hydaelyn": ("mention", "古代人所说的“这个亚伊太利斯”指分裂前的古代世界，并非分裂后的原初世界"),
    }),
    "70074": ("调查信奉十二神的地域", {
        "zone-g3t1": ("about", "主体实地调查在神拳痕落星池展开（Map 366），介绍神拳痕位于星导寺山脚及解放军重建据点的沿革"),
        "loc-zone-g3t1-2707": ("about", "古·拉哈·提亚与解放军讲述拉尔戈星导教总部星导寺遭废王泰奥德里克焚毁及宗教镇压后留存的破坏神像与神话"),
        "gyr-abania": ("about", "阐述第六灵灾大洪水时人们遵从彗星指引逃往基拉巴尼亚高地及破坏神信仰传承"),
        "aldenard": ("about", "概述第三星历亚拉戈至第五星历魔大战以来艾欧泽亚诸城邦选定十二神守护神的历史习俗"),
        "sharlayan": ("about", "对比伊修加德唯一信仰战神哈罗妮与萨雷安对知识神沙利亚克以外信仰宽容的宗教风气"),
        "zone-l1f1-01": ("pickup", "在摩杜纳银泪湖上空翁法洛斯接取任务后即赴神拳痕"),
        "loc-zone-g3f3-2691": ("mention", "“阿拉米格人世代传承的建国神话”指地区与民族，未赴湖区王城地标"),
    }),
    "70289": ("迈向明日的一步", {
        "tural": ("about", "在所思大书院翻阅四部藏书，系统介绍图拉尔大陆南北纵跨两半球的地政气候、新大陆作物物种、联王统一与瓦拉其族青魔法起源"),
        "aldenard": ("about", "《行星海德林地政学概论》对比三大洲东西走向温差较小、起于阿尔迪纳德次大陆的亚拉戈帝国得以东扩统一"),
        "ilsabard": ("about", "《行星海德林地政学概论》以加雷马帝国在北半球三大洲的扩张动向与图拉尔南北气候阻隔作地政学对比"),
        "zone-k5t1": ("about", "全程在旧萨雷安背水咖啡厅、所思大书院与巴尔德西昂分馆查阅馆藏并筹备西渡航程（Map 693）"),
        "vylbrand": ("mention", "仅在分支问答谈及图拉尔犀蜴时顺带推测威尔布兰德岛或有机会见到，并非介绍威尔布兰德岛"),
    }),
    "70328": ("众神眷爱之地——艾欧泽亚", {
        "aldenard": ("about", "前往黑衣森林十二神大圣堂与拉诺西亚奥修昂大桥，阐述艾欧泽亚接纳十二神信仰的历史、大圣堂重建与神握角地貌成因"),
        "loc-tempest-3007": ("mention", "仅在追述梅茵菲娜与沙利亚克古代人原型出身时提及阿尼德罗学院，且该节点为第一世界黑风海幻影迷宫"),
    }),
    "70399": ("王走过的旅程", {
        "zone-y6t1": ("about", "接取和剧情都在图莱尤拉金曦的旅程至鸟趾大路（Map 857），沿八座石塔解读《图莱尤拉叙事诗》、国徽纹饰、联王宫方位与塔可饼"),
        "yok-tural": ("about", "石塔逐一记载联王古鲁加加建国前走访尤卡图拉尔各族、平息战乱并奠定联合王国根基的历程"),
        "bozja": ("mention", "仅可露儿用“和博兹雅地区的硌狮族相同的种族”作一句生物学对比"),
    }),
    "70452": ("荒野上的老规矩", {
        "zone-x6f1": ("about", "接取和剧情都在夏劳尼荒野（Map 860），泽寇瓦与维胡特讲述荒野决斗旧规与青磷水货运路线"),
        "loc-zone-x6f1-4667": ("about", "维胡特讲述谢申内青磷泉采集青磷水产业兴盛及治安利弊"),
        "loc-zone-w1f5-330": ("mention", "对白说的是夏劳尼荒野的谢申内青磷泉及当地青磷水泉眼，与北萨纳兰青磷泉无关"),
    }),
    "70453": ("萨卡图拉尔铁路公司", {
        "zone-x6f1": ("about", "接取和剧情都在夏劳尼荒野（Map 860），埃伦维尔讲当地的崇灵之民注重传统"),
        "xak-tural": ("summary", "夏劳尼荒野在萨卡图拉尔，标题也写明，保留原有汇总"),
        "loc-zone-x6f1-4667": ("scene", "归还手镯和拜访铁路公司在谢申内青磷泉，对白没有介绍该镇"),
        "loc-zone-x6f1-4664": ("mention", "只说接下来要去美花黑泽恩"),
    }),
    "70464": ("理王斯菲因", {
        "zone-x6f2": ("about", "接取和剧情都在遗产之地（Map 861），斯菲因讲“我们这里”一直下雨、没有阳光和雷转质农场"),
        "tural": ("summary", "遗产之地在图拉尔大陆，保留原有汇总"),
        "loc-zone-x6f2-4685": ("mention", "农场在边郊镇外，说话时还没有进村"),
        "zone-y6t1": ("mention", "只说很多居民来自图莱尤拉"),
    }),
    "70476": ("知晓旧事的骑士", {
        "zone-x6f2": ("about", "接取和剧情都在遗产之地（Map 861），展示雷转质碎片在民间的分发与火属性回路利用"),
        "loc-zone-x6f2-4676": ("about", "在旧亚历山德里亚废墟收集雷转质并听骑士团长欧提斯讲述王国四百余年前雷光灾变、女王驾崩与永久人起源"),
        "xak-tural": ("summary", "遗产之地位于萨卡图拉尔，保留原有地区汇总"),
        "loc-zone-x6f3-3799": ("mention", "“我们亚历山德里亚人”与“亚历山德里亚王家”指王国与国民，并非活着的记忆内的原型亚历山德里亚城堡"),
    }),
    "70487": ("希望的主题乐园", {
        "zone-x6f3": ("about", "接取和剧情都在活着的记忆（Map 862），喀赫奇瓦讲解水之终端关闭后前往东南区域及黄金时代亚历山德里亚盛景重现"),
        "loc-zone-x6f3-4697": ("about", "搭乘飞索进入昨日乐园并游览园区设施、星云纹地砖与深处原型亚历山德里亚城堡布局"),
        "zone-w1eb": ("mention", "仅玩家选项与古·拉哈·提亚用“就像金碟游乐场”打比方，并非介绍金碟游乐场"),
    }),
    "70493": ("追寻一切未知", {
        "zone-x6f3": ("about", "接取和剧情都在活着的记忆（Map 862），介绍雷转质水体循环、风之终端原型伊法之树与克雷拉自然史博物馆"),
        "loc-zone-x6f3-4698": ("about", "在风途园圃探索花园观察树干气候胶囊对濒危植物的保存及人工常绿林生态管理"),
        "sharlayan": ("mention", "仅埃伦维尔顺带将探索花园生态管理类比萨雷安地下的迷津，未介绍萨雷安群岛"),
    }),
    "70550": ("噩梦乐园迷途鬼区", {
        "loc-zone-x6f3-5105": ("about", "康斯坦希与诺斯塔尔吉亚讲述活着的记忆失落的第五区域“美梦园区”化为噩梦缠绕的“迷途鬼区”及永久屋归乡戏剧渊源"),
        "zone-x6t1": ("about", "在九号解决方案接取与收尾（Map 856），忘断军诺斯塔尔吉亚说明利用后房远程操控机器兵调查活着的记忆的方针"),
        "unlost-world": ("summary", "围绕活着的记忆失落园区与永久人夙愿展开，保留原有无失世界汇总"),
        "xak-tural": ("summary", "忘断军自九号解决方案展开的调查支线，保留原有萨卡图拉尔汇总"),
        "loc-zone-x6f3-4697": ("scene", "昨日乐园仅为向导康斯坦希所在的观光车汇合点，未展开昨日乐园介绍"),
    }),
    "70711": ("历史如流水", {
        "zone-x6f3": ("about", "接取和剧情都在活着的记忆（Map 862），讲述雷电治疗术、偏属性病症与雷转质医疗史"),
        "loc-zone-x6f3-4696": ("about", "在运河镇达盖雷奥医疗史博物馆回收馆藏书籍，职员介绍该馆编纂与保存整片大陆医疗史的使命"),
        "loc-zone-x6f3-3799": ("mention", "对白谈的是亚历山德里亚国家的医疗史，剧情全程在运河镇，未涉及原型亚历山德里亚城堡"),
    }),
    "70715": ("活过的证明", {
        "zone-x6f3": ("about", "接取和剧情都在活着的记忆火山庇护所（Map 862），讲述米拉拉族神子传说与中央终端设计来历"),
        "loc-zone-x6f3-5266": ("about", "米拉拉族工程师讲述参照神子像与斯菲因身姿设计中央终端外观的经过"),
        "loc-zone-w1t2-01-774": ("mention", "纸片写的是活着的记忆勇武竞技场的“斗技场的对战表”，并非乌尔达哈剑术师行会斗技场"),
    }),
    "70716": ("林德布鲁姆探究史", {
        "zone-x6f3": ("about", "接取和剧情都在活着的记忆（Map 862），退休历史教师讲述雷光大战前邻国林德布鲁姆的技术、狩猎大会与通婚家族史"),
        "loc-zone-x6f3-4698": ("about", "全程在风途园圃探索花园与地场节点散步长谈"),
        "loc-zone-x6f3-3799": ("mention", "“开战前来到了亚历山德里亚”指战前王国，并非活着的记忆内的原型亚历山德里亚城堡"),
    }),
    "70717": ("旅行的开始魅力无限", {
        "zone-x6f3": ("about", "接取和剧情都在活着的记忆（Map 862），讲述伊蕾娜草在传统菜肴中的风味及同大陆沙暴大树都市克雷拉的博物记载"),
        "loc-zone-x6f3-4698": ("about", "在风途园圃采集植物叶片并在克雷拉自然史博物馆附近交谈"),
        "unlost-world": ("summary", "讲述无失世界亚历山德里亚所在大陆的传统植物饮食与克雷拉地理记载"),
        "loc-zone-x6f3-3799": ("mention", "“亚历山德里亚的传统菜肴”指国家饮食，并非活着的记忆内的原型亚历山德里亚城堡"),
    }),
    "70790": ("对未知宇宙的憧憬", {
        "sea-of-stars": ("about", "命名威介绍运用宙脉实现光速航行的银河威号飞船及兔兔族面向星辰大海的深宇宙探查计划"),
        "sinus-ardorum": ("about", "在月球憧憬湾（Map 1004）游览月门基地、中控水晶、宇宙飞线与纯机械开凿的闪亮山并阐述“憧憬湾”命名由来"),
        "loc-sinus-ardorum-5448": ("about", "实地观察婚庆威的实验园中杂交培育的燃火小菇、松石蓝绒、改善月壤与闲人刺"),
        "hydaelyn": ("mention", "仅谈及未来在其他星球种植亚伊太利斯农作物与曾在亚伊太利斯见过焰火，未介绍原初世界"),
        "sharlayan": ("mention", "仅引用一句萨雷安研究者对月面菌类信息网的假说，未介绍萨雷安群岛"),
    }),
    "70863": ("前往北方大地", {
        "zone-x6f1": ("about", "自朱诺下层（Quest:1642=5139，Issuer{Location}=11826746，Map 955，Territory 1265）启程前往夏劳尼荒野（Map 860），展现穹顶开放后晶灵族经荒野移居的新动向"),
        "loc-zone-x6f1-4667": ("about", "在夏劳尼荒野谢申内青磷泉与准备乘坐犎牛运输移居图莱尤拉的晶灵族父女会合，协助寻回走散幼女并交由普利修（Target{End}=1054326）收束"),
        "yok-tural": ("about", "阿尔萨尔对比尤卡图拉尔的尤卡巨人族与瓦纳·迪尔巨魔族的身形文化特征"),
        "zone-y6t1": ("scene", "中途经图莱尤拉鲜羽兵站办妥通行手续，未展开城市风物介绍"),
        "zone-x6t1": ("mention", "仅交代贾斯帕父女从九号解决方案出发，未介绍九号解决方案"),
        "loc-zone-x6f2-4685": ("mention", "仅提及部分设备先运往边郊镇，未介绍边郊镇"),
        "loc-zone-x6f3-3799": ("mention", "仅提及亚历山德里亚王国国名，并非活着的记忆内的原型亚历山德里亚"),
        "loc-zone-w1f5-330": ("mention", "对白所指为夏劳尼荒野的谢申内青磷泉，不得因名称相似挂到北萨纳兰青磷泉"),
    }),
    "70941": ("苏醒的朝圣交错路", {
        "first-world": ("about", "因克·代恩与妖灵王菲奥·乌儿讲解百年光之泛滥前后第一世界宗教信仰剧变与食罪灵盘踞废弃教会的异变"),
        "norvrandt": ("about", "系统介绍光耀教昔日在诺弗兰特的转世教义、随孚布特王国覆灭而荒废的沿革及遍布诺弗兰特的教会传送网"),
        "il-mheg": ("about", "自“虹彩之国”伊尔美格云村出发调查境内光耀教会遗迹爬出独行食罪灵的事件（Map 493）"),
        "loc-il-mheg-3159": ("about", "实地勘察达穆伦巡礼教会遗迹苏醒的远古传送魔纹，讲解教会葬礼期间隔绝妖灵与不杀生的传统魔咒"),
        "crystarium": ("pickup", "在水晶都接取委托并寻获水妖因克·代恩（Map 497），主体风物叙述均在伊尔美格"),
        "loc-crystarium-3241": ("pickup", "仅在水晶都以太之光广场旁听少女目击水妖族的引子对话，未介绍以太之光广场"),
    }),
    "71009": ("光之所至", {
        "crystarium": ("about", "零说明装置通过人工地脉将第一世界光之泛滥多余的光以太吸收至水晶都的水晶塔，再跨世界传送至虚无界"),
        "loc-crystarium-2982": ("about", "讲述第一世界水晶塔（希尔科斯孪晶塔所在塔体）吸收光属性以太并跨界传输的运作机制"),
        "first-world": ("summary", "讲述第一世界水晶塔吸收并跨界输送光属性以太的机制"),
        "zone-u5f1": ("scene", "任务后半段返回叹息海向生命威汇报（Map 698），未展开月面风物介绍"),
        "loc-zone-l1f1-01-420": ("mention", "对白所指为第一世界水晶都的水晶塔，并非摩杜纳银泪湖畔的水晶塔"),
    }),
}

# 靠同名叫法误挂、还没确认要改的任务：（任务, 地点）。确认后删掉对应行再重新生成，就会按接取区纠正。
SHARED_NAME_PENDING: frozenset[tuple[str, str]] = frozenset()

# --- 十二神 -------------------------------------------------------------------
# 地点 -> (关系, 依据)。城邦守护神见 GuardianDeity 正文，秘石位置见 EObjName 与 Level。
_PATRON = "GuardianDeity 正文写明的城邦守护神"
DEITY_LINKS: dict[str, dict[str, tuple[str, str]]] = {
    "1": {
        **{n: ("patron", _PATRON) for n in ("coerthas", "zone-r2t1", "zone-r2t2", "zone-r1f1", "zone-r2f1", "zone-r1h1-01", "firmament")},
        "zone-r1f1": ("sacred", "EObjName:2004597 哈罗妮秘石，Level:4982870"),
    },
    "2": {
        "coerthas": ("sacred", "EObjName:2004598 梅茵菲娜秘石，Level:4982877"),
        "zone-r1f1": ("sacred", "EObjName:2004598 梅茵菲娜秘石，Level:4982877"),
    },
    "3": {
        **{n: ("patron", _PATRON) for n in ("sharlayan", "zone-k5t1", "zone-k5f1", "isle-of-val")},
        "zone-d2f2": ("sacred", "流经此地的沙利亚克河以该神命名，曾是萨雷安殖民地"),
    },
    "4": {"lower-la-noscea": ("sacred", "EObjName:2004592 妮美雅秘石，Level:4982814")},
    "5": {
        n: ("patron", _PATRON)
        for n in ("la-noscea", "limsa-upper", "limsa-lower", "middle-la-noscea", "lower-la-noscea", "western-la-noscea", "zone-s1h1-01")
    },
    "6": {
        "upper-la-noscea": ("sacred", "PlaceName:240 放浪神古神殿"),
        "outer-la-noscea": ("sacred", "EObjName:2004593 奥修昂秘石，Level:4982830"),
    },
    "7": {"zone-f1f3": ("sacred", "EObjName:2004589 比尔格秘石，Level:4982804")},
    "8": {n: ("patron", _PATRON) for n in ("gyr-abania", "zone-g3t1", "zone-g3f1", "zone-g3f2", "zone-g3f3")},
    "9": {
        "thanalan": ("sacred", "EObjName:2004596 阿泽玛秘石，Level:4982865"),
        "zone-w1f4-01": ("sacred", "Adventure:2162748 喀恩埋没圣堂是祭拜阿泽玛的神殿"),
    },
    "10": {
        n: ("patron", _PATRON)
        for n in ("thanalan", "zone-w1t1-01", "zone-w1t2-01", "zone-w1f1", "zone-w1f2", "zone-w1f3", "zone-w1h1-01")
    },
    "11": {
        n: ("patron", _PATRON)
        for n in ("black-shroud", "zone-f1t1", "zone-f1t2", "zone-f1f1", "zone-f1f2", "zone-f1f3", "zone-f1f4", "zone-f1h1-01")
    },
    "12": {"zone-f1f3": ("sacred", "EObjName:2004590 阿尔基克秘石，Level:4982805")},
}

# --- 政体管辖 -----------------------------------------------------------------
# 未列出的地点按 current 处理。页面照旧显示全部挂接，管辖状态只在内部记录。
POLITY_RELATIONS: dict[str, dict[str, tuple[str, str]]] = {
    "polity-ishgard-see": {"diadem": ("uncertain", "伊修加德组织探索，归属没有写明")},
    "polity-sharlayan-forum": {
        "zone-d2t1": ("historical", "萨雷安大撤退前的殖民地"),
        "zone-d2f2": ("historical", "萨雷安大撤退前的殖民地"),
    },
    "polity-baldesion": {
        n: ("historical", "瓦尔岛消失前的总部与事故波及区域")
        for n in ("isle-of-val", "eureka-anemos", "eureka-pagos", "eureka-pyros", "eureka-hydatos")
    },
    "polity-doma": {"othard": ("partial", "只管辖延夏一带")},
    "polity-garlemald": {
        "ilsabard": ("historical", "帝国扩张时期控制大陆大部，内乱后瓦解"),
        "zone-m5f2": ("uncertain", "帝国本土，帝都内乱后的政权归属没有写明"),
        **{n: ("historical", "帝国占领时期") for n in ("werlyt", "dalmasca", "rabanastre", "corvos", "landis")},
    },
    "polity-dalmasca": {
        **{
            n: ("historical", "旧达尔马斯卡王国时期")
            for n in ("dalmasca", "rabanastre", "valnain", "nalbina", "golmore-jungle", "golmore")
        },
        "ridorana": ("uncertain", "海上古代灯塔，没有写明王国曾管辖"),
    },
    "polity-crystarium": {"norvrandt": ("partial", "只管辖水晶都与雷克兰德")},
    "polity-ancients": {
        "ancient-world": ("historical", "世界分裂以前"),
        "zone-n5f1": ("historical", "世界分裂以前"),
        "tempest": ("historical", "海底的亚马乌罗提是重现的幻影"),
    },
    "polity-tuliyollal": {
        "tural": ("partial", "大陆另有亚历山德里亚等势力"),
        "xak-tural": ("partial", "北部另有自治聚落与亚历山德里亚"),
        "zone-x6f1": ("uncertain", "客户端没有写明管辖关系"),
    },
    "polity-alexandria": {
        "unlost-world": ("uncertain", "活着的记忆停运后的归属没有写明"),
        "zone-x6f3": ("uncertain", "活着的记忆停运后的归属没有写明"),
    },
}

# --- 总述校验例外 --------------------------------------------------------------
# 总述必须讲地点本身。标题与地名不一致但已核对为讲述该地的，在此登记。
OVERVIEW_TITLE_EXCEPTIONS: dict[tuple[str, str], str] = {
    ("aldenard", "ak-57"): "正文讲以阿尔迪纳德次大陆为主体的艾欧泽亚文化圈，地图上没有单独的艾欧泽亚",
    ("xelphatol", "cfc-182"): "正文讲述塞尔法特尔溪谷的来历",
    ("cenote-deepest", "cfc-829"): "最深处是深空天坑的一部分",
    ("loc-zone-x6f2-5126", "cfc-1008"): "正文讲述玉韦亚瓦塔旧聚落",
}

# 允许共用总述的地点（同名地点不用登记）
SHARED_OVERVIEW_NODES: tuple[frozenset[str], ...] = tuple(
    frozenset(group)
    for group in (
        # 同一城市的两层
        ("limsa-upper", "limsa-lower"),
        ("zone-f1t1", "zone-f1t2"),
        ("zone-w1t1-01", "zone-w1t2-01"),
        ("zone-r2t1", "zone-r2t2"),
        # 同一地方的不同地图或不同叫法
        ("xelphatol", "loc-zone-r1f1-1792"),
        ("cenote-deepest", "loc-zone-y6f3-5027"),
        # 同一地区或国家的两张地图，正文讲的是整个地区或国家
        ("bozja", "zadnor"),
        ("yanxia", "doman-enclave"),
    )
)

# 正文所讲的世界与地点所在世界不同的条目
SUBJECT_WORLDS: dict[str, str] = {
    "ak-33": "各镜像世界",
    "ak-77": "第一世界",
    "ak-152": "第九世界",
    "ak-155": "第九世界",
    "ak-161": "第九世界",
    "ak-10": "古代世界",
}
