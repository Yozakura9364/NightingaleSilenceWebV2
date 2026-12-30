#!/usr/bin/env python3
"""
「幻想」数据检查：空名、空正文、占位编号、废弃记录、无人引用的记录、失效关联、资料主题错配和各语言缺口。

- 两个生成脚本写文件前调用 `require_clean`，有错误就停止，不覆盖现有数据。
- 单独运行会检查已提交的数据，有错误时退出码为 1：npm run check:chronicle-data
- 提醒不算错误。明细写入 local-assets/chronicle/reports/data-check.json（不进 Git，不进构建，页面不读取）。
"""

from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path
import re
import sys

from encyclopaedia_lore_seeds import (
    ENCYCLOPAEDIA_LOCALITY_SEEDS,
    ENCYCLOPAEDIA_MAIN_NODE_SEEDS,
    ENCYCLOPAEDIA_PEOPLE_SEEDS,
)
from source_links import (
    DEITY_LINKS,
    FAUNA_LINKS,
    OVERVIEW_TITLE_EXCEPTIONS,
    PEOPLE_ADVENTURES,
    QUEST_LINKS,
    SHARED_OVERVIEW_NODES,
    shown,
)

ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = ROOT / "src" / "lib" / "chronicle" / "data"
REVIEW_PATH = Path(__file__).resolve().parent / "source_review.json"
REPORT_PATH = ROOT / "local-assets" / "chronicle" / "reports" / "data-check.json"

LORE_LOCALES = ("zh-CN", "ja", "en", "de", "fr")
NAME_LOCALES = ("zh-CN", "ja", "ko", "en", "de", "fr")
ERROR, WARNING = "error", "warning"
REVIEW_STATUS = ("confirmed", "rejected")

# 页面文字只允许换行，其余控制符和“�”都是没有转换成功的客户端文字。
RAW_TEXT = re.compile(r"[\x00-\x09\x0b-\x1f\x7f\ufffd]")
# 没有处理完的标签，和去掉标签后留下的一对颜色编号，例如“F201F4F201F5”
LEFT_TAG = re.compile(r"<(?:Split|Highlight|UI\w+|If|Switch|Case|Else)\b|\b(?:Integer|Object|Player|String|TopLevel)Parameter\(|(?:F2[0-9A-F]{4}){2}")
# UNUSED 只认全大写标记，正常英文句子里也会出现 unused。
RETIRED_TEXT = re.compile(r"未使用|削除予定|预计删除|\bUNUSED\b|※.{0,8}不要")
ZERO_ID = re.compile(r"(?:^|[-_])0+$")
KANA = re.compile(r"[\u3041-\u3096\u30a1-\u30fa]")
HAN = re.compile(r"[\u4e00-\u9fff]")

Issue = dict[str, str]


def is_retired_text(text: str) -> bool:
    """客户端里标记为停用的记录，不应进入页面数据。"""
    return bool(RETIRED_TEXT.search(text or ""))


def foreign_script(locale: str, text: str) -> bool:
    """正文没有译成该语言。日文长句不含假名、中文出现假名、西文出现汉字或假名都算。"""
    if locale == "zh-CN":
        return bool(KANA.search(text))
    if locale == "ja":
        return len(text) >= 10 and bool(HAN.search(text)) and not KANA.search(text)
    return bool(KANA.search(text) or HAN.search(text))


class Collector:
    def __init__(self) -> None:
        self.issues: list[Issue] = []

    def add(self, level: str, code: str, target: object, detail: str = "") -> None:
        self.issues.append({"level": level, "code": code, "id": str(target), "detail": detail})

    def error(self, code: str, target: object, detail: str = "") -> None:
        self.add(ERROR, code, target, detail)

    def warn(self, code: str, target: object, detail: str = "") -> None:
        self.add(WARNING, code, target, detail)

    def ids(self, label: str, values: list) -> set:
        for value, count in Counter(values).items():
            if count > 1:
                self.error("duplicate-id", value, label)
            if value in ("", None) or ZERO_ID.search(str(value)):
                self.error("placeholder-id", value, label)
        return set(values)

    def refs(self, label: str, owner: object, targets, known) -> None:
        for target in targets:
            if target not in known:
                self.error("broken-link", owner, f"{label} -> {target}")

    def names(self, label: str, owner: object, names: dict) -> None:
        for loc in NAME_LOCALES:
            if not str(names.get(loc) or "").strip():
                self.error("empty-name", owner, f"{label} {loc}")
        if any(is_retired_text(str(v)) for v in names.values()):
            self.error("retired-record", owner, label)


def check_gazetteer(gaz: dict) -> list[Issue]:
    out = Collector()
    nodes, peoples, maps, quests = gaz["nodes"], gaz["peoples"], gaz["maps"], gaz["quests"]
    node_ids = out.ids("node", [n["id"] for n in nodes])
    people_ids = out.ids("people", [p["id"] for p in peoples])
    map_ids = out.ids("map", [m["id"] for m in maps])
    quest_ids = out.ids("quest", [q["id"] for q in quests])

    out.refs("rootIds", "gazetteer", gaz["rootIds"], node_ids)
    used_maps, used_quests, used_peoples = set(), set(), set()
    for node in nodes:
        nid = node["id"]
        out.names("node", nid, node["names"])
        out.refs("mapId", nid, [node["mapId"]], map_ids)
        out.refs("parentId", nid, [node["parentId"]] if node["parentId"] else [], node_ids)
        out.refs("jumpNodeId", nid, [node["jumpNodeId"]] if node.get("jumpNodeId") else [], node_ids)
        out.refs("peoples", nid, node["peoples"], people_ids)
        out.refs("questIds", nid, node["questIds"], quest_ids)
        used_maps.add(node["mapId"])
        used_quests.update(node["questIds"])
        used_peoples.update(node["peoples"])
        for link in node.get("mapLinks") or []:
            out.refs("mapLinks", nid, [link["targetNodeId"]], node_ids)
            out.names("mapLinks", link["id"], link["names"])
    for tex in maps:
        for pin in tex.get("directPins") or []:
            out.refs("directPins", tex["id"], [pin["targetNodeId"]], node_ids)
        if tex["id"] not in used_maps:
            out.warn("unused-record", tex["id"], "map")

    races = {p["id"] for p in peoples if p["kind"] == "race"}
    for person in peoples:
        out.names("people", person["id"], person["names"])
        if person["kind"] == "clan":
            out.refs("raceId", person["id"], [person.get("raceId")], races)
            used_peoples.update([person["raceId"]] if person["id"] in used_peoples and person.get("raceId") else [])
        elif person.get("raceId"):
            out.error("broken-link", person["id"], "只有部族可以有 raceId")
    for person in peoples:
        if person["id"] not in used_peoples:
            out.warn("unused-record", person["id"], "people")

    for quest in quests:
        out.names("quest", quest["id"], quest["names"])
        out.refs("zoneId", quest["id"], [quest["zoneId"]] if quest["zoneId"] else [], node_ids)
        if quest["id"] not in used_quests:
            out.error("unused-record", quest["id"], "quest 没有任何地点收录")
    return out.issues


def check_quest_links(gaz: dict) -> list[Issue]:
    """任务挂接：核对过的任务必须与核对表一致，其他任务不得挂到别的地区的同名聚落。"""
    out = Collector()
    nodes = {n["id"]: n for n in gaz["nodes"]}
    quests = {str(q["id"]): q for q in gaz["quests"]}
    places: dict[str, set[str]] = {}
    zones: dict[str, set[str]] = {}
    for nid, node in nodes.items():
        for qid in node["questIds"]:
            places.setdefault(str(qid), set()).add(nid)
        if node["tier"] == "locality":
            zones.setdefault(node["names"]["zh-CN"], set()).add(node["parentId"])

    for qid, (name, links) in QUEST_LINKS.items():
        out.refs("任务核对表", qid, links, nodes)
        expected = {nid for nid, (relation, _) in links.items() if shown(relation)}
        if places.get(qid, set()) != expected:
            out.error("quest-link", qid, f"应挂在 {sorted(expected)}，实际 {sorted(places.get(qid, set()))}")
        elif quests[qid]["names"]["zh-CN"] != name:
            out.error("quest-link", qid, f"核对表名称 {name} 与数据 {quests[qid]['names']['zh-CN']} 不一致")
    for qid in sorted(places.keys() & quests.keys() - QUEST_LINKS.keys(), key=int):
        for nid in sorted(places[qid]):
            node = nodes[nid]
            shared = node["tier"] == "locality" and len(zones[node["names"]["zh-CN"]]) > 1
            if shared and node["parentId"] != quests[qid]["zoneId"]:
                out.error("quest-shared-name", qid, f"{nid} 在多个地区同名，任务不在该地区接取，需要登记核对表")
    return out.issues


def check_quests(gaz: dict, shards: dict[str, dict]) -> list[Issue]:
    out = Collector()
    out.issues.extend(check_quest_links(gaz))
    known = {str(q["id"]) for q in gaz["quests"]}
    for loc in LORE_LOCALES:
        shard = shards.get(loc)
        if not shard or shard.get("locale") != loc:
            out.error("missing-locale", loc, "quests")
            continue
        for qid in sorted(known ^ shard["dialogues"].keys()):
            out.error("broken-link", qid, f"quests {loc} 与任务目录不一致")
        for qid, blocks in shard["dialogues"].items():
            if not blocks or any(not b["speaker"].strip() or not b["line"].strip() for b in blocks):
                out.error("empty-body", qid, f"quests {loc}")
            if any(is_retired_text(b["line"]) for b in blocks):
                out.error("retired-record", qid, f"quests {loc}")
    return out.issues


def has_raw_text(value: object) -> bool:
    if isinstance(value, dict):
        return any(map(has_raw_text, value.values()))
    if isinstance(value, list):
        return any(map(has_raw_text, value))
    return isinstance(value, str) and bool(RAW_TEXT.search(value) or LEFT_TAG.search(value))


def check_lore(gaz: dict, shards: dict[str, dict]) -> list[Issue]:
    out = Collector()
    node_ids = {n["id"] for n in gaz["nodes"]}
    people_ids = {p["id"] for p in gaz["peoples"]}
    base = shards.get("zh-CN")
    if not base:
        out.error("missing-locale", "zh-CN", "lore")
        return out.issues

    def body(owner: str, loc: str, label: str, text: str) -> None:
        if not text.strip():
            out.error("empty-body", owner, f"{label} {loc}")
        elif is_retired_text(text):
            out.error("retired-record", owner, f"{label} {loc}")
        elif foreign_script(loc, text):
            out.warn("untranslated", owner, f"{label} {loc}")

    out.ids("item", list(base["items"]))
    for loc in LORE_LOCALES:
        shard = shards.get(loc)
        if not shard or shard.get("locale") != loc:
            out.error("missing-locale", loc, "lore")
            continue
        for part in ("items", "nodeOverviews", "nodeItemIds", "peopleOverviews",
                     "nodeChronologyIds", "polities", "nodePolityIds", "weathers", "nodeWeatherIds", "nodeBgm"):
            for key in sorted(base[part].keys() ^ shard[part].keys()):
                out.error("locale-mismatch", key, f"{part} {loc}")
        for part, group in shard.items():
            if isinstance(group, list):
                group = {entry["id"]: entry for entry in group}
            elif not isinstance(group, dict):
                group = {part: group}
            for key, value in group.items():
                if has_raw_text(value):
                    out.error("raw-text", key, f"{part} {loc} 有没转换的客户端控制符")

        for key, item in shard["items"].items():
            if item["id"] != key or not item["name"].strip():
                out.error("empty-name", key, f"item {loc}")
            if is_retired_text(item["name"]):
                out.error("retired-record", key, f"item {loc}")
            body(key, loc, item["kind"], item["body"])
            out.refs("zoneId", key, [item["zoneId"]] if item.get("zoneId") else [], node_ids)
        for nid, paras in shard["nodeOverviews"].items():
            body(nid, loc, "overview", "\n".join(paras))
        for pid, text in shard["peopleOverviews"].items():
            body(pid, loc, "people", text)
        for pid, polity in shard["polities"].items():
            if not polity["name"].strip():
                out.error("empty-name", pid, f"polity {loc}")
            body(pid, loc, "polity", polity["body"])
        for wid, weather in shard["weathers"].items():
            if not weather["name"].strip():
                out.error("empty-name", wid, f"weather {loc}")
        for nid, tracks in shard["nodeBgm"].items():
            if not tracks or not all(t.strip() for t in tracks):
                out.error("empty-name", nid, f"bgm {loc}")
        out.refs("nodeOverviews", loc, shard["nodeOverviews"], node_ids)
        out.refs("peopleOverviews", loc, shard["peopleOverviews"], people_ids)
        out.refs("nodeBgm", loc, shard["nodeBgm"], node_ids)

        chron_ids = out.ids(f"chronology {loc}", [c["id"] for c in shard["chronology"]])
        for entry in shard["chronology"]:
            if not entry["title"].strip() or not entry["year"].strip():
                out.error("empty-name", entry["id"], f"chronology {loc}")
            body(entry["id"], loc, "chronology", entry["body"])
            out.refs("chronology", entry["id"], entry["nodeIds"], node_ids)

        for part, known in (("nodeItemIds", shard["items"]), ("nodeChronologyIds", chron_ids),
                            ("nodePolityIds", shard["polities"]), ("nodeWeatherIds", shard["weathers"])):
            links = shard[part]
            out.refs(part, loc, links, node_ids)
            used: set = set()
            for nid, targets in links.items():
                out.refs(part, nid, targets, known)
                used.update(targets)
            for key in sorted(set(known) - used):
                out.error("unused-record", key, f"{part} {loc} 没有任何地点引用")
    return out.issues


HUNT_RANK = {
    "zh-CN": re.compile(r"^([BAS])级怪物[：:]"),
    "ja": re.compile(r"^ランク([BAS])："),
    "en": re.compile(r"\brank ([BAS])\b"),
    "de": re.compile(r"\bRang ([BAS])\b"),
    "fr": re.compile(r"\brang ([BAS])\b"),
}


def check_hunts(gaz: dict, shards: dict[str, dict]) -> list[Issue]:
    """狩猎传闻：五语等级一致，标题和正文不重复、不串接，每条恰好属于一张野外地图。"""
    out = Collector()
    tiers = {n["id"]: n["tier"] for n in gaz["nodes"]}
    ranks: dict[str, set[str]] = {}
    for loc, pattern in HUNT_RANK.items():
        shard = shards.get(loc, {"items": {}, "nodeItemIds": {}})
        hunts = {k: v for k, v in shard["items"].items() if v["kind"] == "hunt"}
        titles = Counter(v["name"] for v in hunts.values())
        for key, item in hunts.items():
            hit = pattern.search(item["name"])
            ranks.setdefault(key, set()).add(hit[1] if hit else f"{loc} 无等级")
            if titles[item["name"]] > 1:
                out.error("duplicate-hunt", key, f"{loc} 标题重复")
            for other, text in hunts.items():
                if other != key and text["body"] in item["body"]:
                    out.error("merged-hunt", key, f"{loc} 正文里混入了 {other}")
        zones = Counter(i for nid, ids in shard["nodeItemIds"].items() if tiers.get(nid) == "zone" for i in ids if i in hunts)
        for key in hunts:
            if zones[key] != 1:
                out.error("hunt-place", key, f"{loc} 挂在 {zones[key]} 张地图上")
    for key, found in ranks.items():
        if len(found) != 1:
            out.error("hunt-rank", key, "、".join(sorted(found)))
    return out.issues


def check_seeds(
    gaz: dict,
    node_seeds=(*ENCYCLOPAEDIA_MAIN_NODE_SEEDS, *ENCYCLOPAEDIA_LOCALITY_SEEDS),
    people_seeds=tuple(ENCYCLOPAEDIA_PEOPLE_SEEDS),
) -> list[Issue]:
    """百科种子要对得上地点或族群。编号写错时种子不会显示，页面会悄悄换成别的正文。"""
    out = Collector()
    out.refs("百科种子", "encyclopaedia_lore_seeds.py", node_seeds, {n["id"] for n in gaz["nodes"]})
    out.refs("百科种子", "encyclopaedia_lore_seeds.py", people_seeds, {p["id"] for p in gaz["peoples"]})
    return out.issues


def place_core(name: str) -> str:
    """地名去掉括注、空白和引号，用来与条目标题比较。"""
    return re.sub(r"[\s“”「」『』《》]", "", re.sub(r"（.*?）|\[.*?\]", "", name))


def title_matches_place(title: str, place: str) -> bool:
    """条目标题是否就是这个地点。允许“副本名＋地名”和“地名＋章节”，不允许只是名字里含有地名。"""
    core, heading = place_core(place), place_core(title)
    if not core or not heading:
        return False
    if heading == core or (len(core) >= 3 and heading.endswith(core)):
        return True
    return any(place_core(part) == core for part in re.split(r"[\s：]", title))


def overview_fits(node_id: str, place: str, item: dict) -> bool:
    """该条目能否当这个地点的总述。探索笔记有客户端坐标，标题与聚落名互相包含即可（如“多玛城”与“多玛”）。"""
    core, heading = place_core(place), place_core(item["name"])
    return (
        title_matches_place(item["name"], place)
        or (node_id, item["id"]) in OVERVIEW_TITLE_EXCEPTIONS
        or (item["kind"] == "sightseeing" and node_id.startswith("loc-")
            and (core in heading or heading in core or heading in place))
    )


def check_subjects(gaz: dict, base: dict) -> list[Issue]:
    """资料主题：总述、族群简介、政体正文不得借用别的主题；坐骑宠物和十二神只按核对表挂接。"""
    out = Collector()
    places = {n["id"]: n["names"]["zh-CN"] for n in gaz["nodes"]}
    names = {p["id"]: p["names"]["zh-CN"] for p in gaz["peoples"]}
    entries: dict[str, list[dict]] = {}
    for item in base["items"].values():
        entries.setdefault(item["body"].strip(), []).append(item)
    overview_owner: dict[str, set[str]] = {}
    for nid, paras in base["nodeOverviews"].items():
        for para in paras:
            overview_owner.setdefault(para.strip(), set()).add(nid)
            same = entries.get(para.strip(), [])
            if same and not any(overview_fits(nid, places.get(nid, ""), i) for i in same):
                out.error("overview-subject", nid, "总述用的是其他条目：" + "、".join(i["name"] for i in same))
    for owners in overview_owner.values():
        same_place = len({places.get(n) for n in owners}) == 1
        if len(owners) > 1 and not same_place and not any(owners <= group for group in SHARED_OVERVIEW_NODES):
            out.error("overview-shared", " ".join(sorted(owners)), "多个地点共用同一段总述")

    for pid, text in base["peopleOverviews"].items():
        if text.strip() in overview_owner:
            out.error("people-subject", pid, "族群简介用的是地点总述：" + "、".join(sorted(overview_owner[text.strip()])))
        allowed = f"adv-{PEOPLE_ADVENTURES.get(pid, '')}"
        own_name = names.get(pid, "").split(" | ")[-1]
        same = [i for i in entries.get(text.strip(), []) if i["id"] != allowed and i["name"] != own_name]
        if same:
            out.error("people-subject", pid, "族群简介用的是其他条目：" + "、".join(i["name"] for i in same))
    for pid, polity in base["polities"].items():
        same = entries.get(polity["body"].strip(), [])
        if same and all(i["name"] != polity["name"] for i in same):
            out.error("polity-subject", pid, "政体正文用的是其他条目：" + "、".join(i["name"] for i in same))
        if polity["body"].strip() in overview_owner:
            out.error("polity-subject", pid, "政体正文用的是地点总述：" + "、".join(sorted(overview_owner[polity["body"].strip()])))

    fauna_nodes: dict[str, set[str]] = {}
    for nid, ids in base["nodeItemIds"].items():
        for iid in ids:
            if base["items"].get(iid, {}).get("kind") == "fauna":
                fauna_nodes.setdefault(iid, set()).add(nid)
    for iid in sorted(fauna_nodes.keys() | FAUNA_LINKS.keys()):
        name, links = FAUNA_LINKS.get(iid, ("", {}))
        expected = {nid for nid, relation in links.items() if shown(relation)}
        actual = fauna_nodes.get(iid, set())
        if actual != expected:
            out.error("fauna-link", iid, f"应挂在 {sorted(expected)}，实际 {sorted(actual)}")
        elif actual and base["items"][iid]["name"] != name:
            out.error("fauna-link", iid, f"核对表名称 {name} 与数据 {base['items'][iid]['name']} 不一致")

    for number, links in DEITY_LINKS.items():
        pid = f"deity-{int(number):02d}"
        actual = {nid for nid, ids in base["nodePolityIds"].items() if pid in ids}
        if actual != set(links):
            out.error("deity-link", pid, f"应挂在 {sorted(links)}，实际 {sorted(actual)}")
    return out.issues


def load_reviews(path: Path = REVIEW_PATH) -> dict[str, dict[str, str]]:
    return json.loads(path.read_text(encoding="utf-8"))["entries"]


def check_reviews(reviews: dict[str, dict[str, str]], base_shard: dict) -> list[Issue]:
    """人工核验结论：格式要完整，已否决的内容不得再出现，已确认的内容不得丢失。"""
    out = Collector()
    for key, entry in reviews.items():
        owner, _, content = key.partition("|")
        if owner == "people":
            present = content in base_shard["peopleOverviews"]
        elif content == "overview":
            present = owner in base_shard["nodeOverviews"]
        else:
            present = (content in base_shard["nodeItemIds"].get(owner, [])
                       or content in base_shard["nodePolityIds"].get(owner, []))
        status = entry.get("status")
        if status not in REVIEW_STATUS or not entry.get("reviewer") or not entry.get("date"):
            out.error("review-invalid", key, "需要 status、reviewer 和 date")
        elif status == "rejected" and present:
            out.error("review-rejected", key, "人工已否决，但仍在数据里")
        elif status == "confirmed" and not present:
            out.error("review-stale", key, "人工已确认，但数据里已没有")
    return out.issues


def summarize(issues: list[Issue]) -> str:
    counts = Counter((i["level"], i["code"]) for i in issues)
    lines = [f"  {level:<7} {code:<16} {n}" for (level, code), n in sorted(counts.items())]
    gaps = Counter(i["detail"].split()[-1] for i in issues if i["code"] == "untranslated")
    if gaps:
        lines.append("  未译正文 " + ", ".join(f"{loc}={gaps[loc]}" for loc in LORE_LOCALES if gaps[loc]))
    return "\n".join(lines) or "  没有问题"


def require_clean(label: str, issues: list[Issue]) -> None:
    """生成脚本写文件前调用。"""
    errors = [i for i in issues if i["level"] == ERROR]
    print(f"[check] {label}\n{summarize(issues)}")
    if errors:
        for item in errors[:40]:
            print(f"  ! {item['code']} {item['id']} {item['detail']}", file=sys.stderr)
        raise SystemExit(f"[check] {label} 有 {len(errors)} 个错误，未写入任何文件")


def write_report(path: Path, issues: list[Issue]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    ordered = sorted(issues, key=lambda i: (i["level"], i["code"], i["detail"], i["id"]))
    path.write_text(json.dumps(ordered, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")


def load_shards(folder: Path) -> dict[str, dict]:
    return {p.stem: json.loads(p.read_text(encoding="utf-8")) for p in sorted(folder.glob("*.json"))}


def check_aliases(gaz: dict, aliases: dict[str, list[str]]) -> list[Issue]:
    out = Collector()
    nodes = {node["id"] for node in gaz["nodes"]}
    for alias, node_ids in aliases.items():
        if not alias.strip() or not node_ids:
            out.error("alias-empty", alias)
        for node_id in node_ids:
            if node_id not in nodes:
                out.error("alias-node-missing", alias, node_id)
    return out.issues


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="检查「幻想」页面数据")
    parser.add_argument("--data-dir", type=Path, default=DATA_DIR)
    parser.add_argument("--report", type=Path, default=REPORT_PATH)
    args = parser.parse_args()

    gaz = json.loads((args.data_dir / "gazetteer.json").read_text(encoding="utf-8"))
    aliases = json.loads((args.data_dir / "place-aliases.json").read_text(encoding="utf-8"))
    lore = load_shards(args.data_dir / "lore")
    issues = [
        *check_gazetteer(gaz),
        *check_aliases(gaz, aliases),
        *check_quests(gaz, load_shards(args.data_dir / "quests")),
        *check_lore(gaz, lore),
        *check_hunts(gaz, lore),
        *check_seeds(gaz),
        *check_subjects(gaz, lore["zh-CN"]),
        *check_reviews(load_reviews(), lore["zh-CN"]),
    ]
    write_report(args.report, issues)
    errors = [i for i in issues if i["level"] == ERROR]
    print(f"[check] 幻想数据：{len(errors)} 个错误，{len(issues) - len(errors)} 个提醒\n{summarize(issues)}")
    for item in errors[:40]:
        print(f"  ! {item['code']} {item['id']} {item['detail']}")
    print(f"  明细 {args.report}")
    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
