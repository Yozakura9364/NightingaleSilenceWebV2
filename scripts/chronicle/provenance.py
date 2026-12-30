#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""幻想图鉴的内部来源记录与校验。只供维护和生成数据时使用，页面不读取。

build-gazetteer-lore.py 每次生成数据时重建两个文件（不进 Git，不进构建）：
- local-assets/chronicle/reports/provenance.json：每条内容的原始表和行号、已有语言、客户端版本、
  所属世界与时期，以及它和每个地点的关系、依据、核验状态。
- local-assets/chronicle/reports/source-review.md：需要人工判断的项目。

人工核验结论写进 source_review.json，格式：
  "entries": {"<地点ID>|<内容ID>": {"status": "confirmed 或 rejected", "reviewer": "", "date": "", "note": ""}}
总述的内容ID写 overview，族群简介的键写 "people|<族群ID>"。
写成 rejected 的内容仍出现在数据里时，生成和检查都会报错。

正文优先级不受这里影响：custom-notes.json 的人工正文在页面里始终最先采用（src/lib/chronicle/lore.ts 的 getNodeOverviewParagraphs）。
"""

from __future__ import annotations

from collections import Counter
import json
from pathlib import Path
import re

from check_chronicle_data import ERROR, Issue, check_reviews, title_matches_place
from source_links import (
    DEITY_LINKS,
    FAUNA_EVIDENCE,
    FAUNA_LINKS,
    PEOPLE_WITHOUT_SOURCE,
    POLITY_RELATIONS,
    RELATIONS,
    SUBJECT_WORLDS,
    shown,
)

REPORT_DIR = Path("local-assets/chronicle/reports")

REVIEW_STATES = {
    "human": "人工核验",
    "ai": "AI 逐条对照客户端原文，尚未人工核验",
    "rule": "按客户端坐标、地图编号或绑定表自动挂接，未逐条核验",
    "seed": "本地资料种子，沿用原有考据，未逐条核验",
}

# 内容编号 -> 原始表。同一编号里有几段数字，就对应几张表的行号。
CLIENT_ITEMS: tuple[tuple[re.Pattern[str], tuple[str, ...], str, str], ...] = tuple(
    (re.compile(pattern), sheets, relation, review)
    for pattern, sheets, relation, review in (
        (r"ak-(\d+)", ("AkatsukiNoteString",), "about", "ai"),
        (r"cfc-(\d+)", ("ContentFinderConditionTransient",), "about", "rule"),
        (r"myc-(\d+)", ("MYCWarResultNotebook",), "about", "ai"),
        (r"vvd-(\d+)", ("VVDNotebookContents",), "about", "ai"),
        (r"mkd-(\d+)", ("MKDLore",), "about", "rule"),
        (r"wks-trail-(\d+)", ("WKSPioneeringTrailString",), "about", "rule"),
        (r"adv-(\d+)", ("Adventure",), "located", "rule"),
        (r"fish-(\d+)-(\d+)", ("FishingSpot", "FishParameter"), "located", "rule"),
        (r"fish-(\d+)", ("FishParameter",), "about", "ai"),
        (r"spear-(\d+)-(\d+)", ("SpearfishingNotebook", "SpearfishingItem"), "located", "rule"),
        (r"mji-item-(\d+)", ("Item",), "located", "rule"),
        (r"prod-(\d+)-(\d+)", ("GatheringPointBase", "Item"), "located", "rule"),
        (r"dish-(\d+)", ("Item",), "about", "ai"),
        (r"leve-(\d+)", ("Leve",), "located", "rule"),
        (r"fate-(\d+)", ("Fate",), "located", "rule"),
        (r"dynev-(\d+)", ("DynamicEvent",), "located", "rule"),
        (r"mount-(\d+)", ("MountTransient",), "about", "ai"),
        (r"comp-(\d+)", ("CompanionTransient",), "about", "ai"),
    )
)
CONTROL_TEXT = re.compile(r"\d{4}※|※以下情报将在")
HUNT_ID = re.compile(r"hunt-(.+_\d{5})-(\d+)")
WORLD_NAMES = {"hydaelyn": "原初世界", "first-world": "第一世界", "ancient-world": "古代世界", "unlost-world": "无失世界"}
UNKNOWN_PERIOD = "原文未写明"


def client_versions(wb_csv: Path, cn_sqpack: Path, gl_sqpack: Path | None) -> dict[str, str]:
    """CSV 快照与两个本机客户端的版本号。"""
    manifest = json.loads((wb_csv.parent / "manifest.json").read_text(encoding="utf-8"))
    out = {"snapshot": manifest["exportId"]}
    out.update({f"snapshot-{s['id']}": s["gameVersion"] for s in manifest["sources"]})
    for key, sqpack in (("cn", cn_sqpack), ("global", gl_sqpack)):
        if sqpack:
            out[key] = (Path(sqpack).parent / "ffxivgame.ver").read_text(encoding="utf-8").strip()
    return out


def describe_item(item_id: str, seeds: dict[str, dict]) -> tuple[list[str], str, str] | None:
    """返回 (来源, 默认关系, 核验状态)。认不出的编号返回 None，由校验报错。"""
    for pattern, sheets, relation, review in CLIENT_ITEMS:
        hit = pattern.fullmatch(item_id)
        if hit:
            return [f"{sheet}:{row}" for sheet, row in zip(sheets, hit.groups())], relation, review
    hit = HUNT_ID.fullmatch(item_id)
    if hit:
        return [f"custom/{hit.group(1)}"], "located", "rule"
    if item_id == "codex-three-continents":
        return ["build-gazetteer-lore.py:codex-three-continents"], "about", "seed"
    seed_id = item_id.removeprefix("lore-")
    if item_id != seed_id and seed_id in seeds:
        return [f"ready.jsonl:{seed_id}"], "about", "seed"
    return None


def source_review(source: str) -> str:
    """总述、简介的来源说明 -> 核验状态。"""
    return "seed" if source.startswith("ready.jsonl:") or ".py:" in source else "ai"


def build_provenance(
    *,
    nodes: list[dict],
    items: dict[str, dict],
    node_item_ids: dict[str, list[str]],
    node_overviews: dict[str, list[dict[str, str]]],
    overview_sources: dict[str, list[str]],
    people_overviews: dict[str, dict[str, str]],
    people_sources: dict[str, dict[str, str]],
    polities: dict[str, dict],
    node_polity_ids: dict[str, list[str]],
    chronology: list[dict],
    seeds: list[dict],
    versions: dict[str, str],
    reviews: dict[str, dict[str, str]],
    hunt_sources: dict[str, dict],
) -> dict:
    by_id = {n["id"]: n for n in nodes}
    seed_by_id = {r["id"]: r for r in seeds}

    def world_of(node_id: str) -> str:
        while by_id[node_id]["parentId"]:
            node_id = by_id[node_id]["parentId"]
        return WORLD_NAMES.get(node_id, by_id[node_id]["names"]["zh-CN"])

    def text_meta(langs, sources: list[str], node_ids: list[str]) -> dict:
        seed = next((seed_by_id[s.split(":", 1)[1]] for s in sources if s.startswith("ready.jsonl:")), None)
        client = any(source_review(s) == "ai" for s in sources)
        meta = {
            "sources": sources,
            "languages": sorted(langs),
            "clientVersion": "" if not client else versions.get("cn", versions["snapshot"]),
            "worlds": sorted({world_of(n) for n in node_ids}),
            "period": seed["period"] if seed and seed.get("period") else UNKNOWN_PERIOD,
        }
        if seed:
            meta["seed"] = {k: seed.get(k) for k in ("reference", "version", "account", "confidence", "needs_review")}
        return meta

    def link(node_id: str, content_id: str, relation: str, evidence: str, review: str) -> dict:
        human = reviews.get(f"{node_id}|{content_id}")
        return {
            "node": node_id,
            "id": content_id,
            "relation": relation,
            "evidence": evidence,
            "review": "human" if human and human.get("status") == "confirmed" else review,
        }

    nodes_of: dict[str, list[str]] = {}
    for nid, ids in node_item_ids.items():
        for iid in ids:
            nodes_of.setdefault(iid, []).append(nid)

    contents: dict[str, dict] = {}
    links: list[dict] = []
    for iid, item in items.items():
        found = describe_item(iid, seed_by_id)
        sources, relation, review = found or ([], "about", "rule")
        targets = nodes_of.get(iid, [])
        hunt = hunt_sources.get(iid)
        meta = text_meta(item["body"], hunt["sources"] if hunt else sources, targets)
        if hunt:
            meta["hunt"] = {k: v for k, v in hunt.items() if k != "sources"}
        if iid in SUBJECT_WORLDS:
            meta["worlds"] = [SUBJECT_WORLDS[iid]]
        if CONTROL_TEXT.search(item["body"].get("zh-CN", "")):
            meta["controlText"] = True
        contents[iid] = {"kind": item["kind"], "title": item["names"].get("zh-CN", ""), **meta}
        fauna = FAUNA_LINKS.get(iid)
        for nid in targets:
            node = by_id[nid]
            rel, evidence, state = relation, "", review
            if fauna:
                rel, evidence = fauna[1].get(nid, "mention"), FAUNA_EVIDENCE.get(iid, "")
            elif iid.startswith("cfc-") and not title_matches_place(contents[iid]["title"], node["names"]["zh-CN"]):
                rel, evidence = "located", "副本入口或事件所在地，按绑定表"
            elif relation == "located" and node["tier"] == "locality" and not iid.startswith("adv-"):
                rel = "near"
            links.append(link(nid, iid, rel, evidence, state))

    overviews: dict[str, dict] = {}
    for nid, paras in node_overviews.items():
        # 用条目补上的总述，来源写条目编号，这里换成原始表
        sources = [s if ":" in s else describe_item(s, seed_by_id)[0][-1] for s in overview_sources.get(nid, [])]
        overviews[nid] = {
            "title": by_id[nid]["names"]["zh-CN"],
            **text_meta(set().union(*paras), sources, [nid]),
            "paragraphs": len(paras),
            "review": "human" if reviews.get(f"{nid}|overview", {}).get("status") == "confirmed"
            else "seed" if any(source_review(s) == "seed" for s in sources) else "ai",
        }

    peoples = {
        pid: {
            "sources": people_sources.get(pid, {}),
            "languages": sorted(text),
            "clientVersion": versions.get("cn", versions["snapshot"]),
            "review": "human" if reviews.get(f"people|{pid}", {}).get("status") == "confirmed"
            else "seed" if any(source_review(s) == "seed" for s in people_sources.get(pid, {}).values()) else "ai",
        }
        for pid, text in people_overviews.items()
    }

    polity_out: dict[str, dict] = {}
    for pid, polity in polities.items():
        targets = [nid for nid, ids in node_polity_ids.items() if pid in ids]
        if polity["kind"] == "deity":
            number = str(int(pid.removeprefix("deity-")))
            sources = [f"GuardianDeity:{number}"]
            for nid in targets:
                rel, evidence = DEITY_LINKS[number].get(nid, ("mention", ""))
                links.append(link(nid, pid, rel, evidence, "ai"))
        else:
            sources = [polity["source"]]
            for nid in targets:
                rel, evidence = POLITY_RELATIONS.get(pid, {}).get(nid, ("current", ""))
                links.append(link(nid, pid, rel, evidence, "ai"))
        polity_out[pid] = {"title": polity["names"].get("zh-CN", ""), **text_meta(polity["body"], sources, targets)}

    return {
        "_说明": "内部来源记录，由 build-gazetteer-lore.py 生成，不要手改。页面不读取。人工结论写进 scripts/chronicle/source_review.json。",
        "versions": versions,
        "relations": {code: text for code, (text, _) in RELATIONS.items()},
        "reviewStates": REVIEW_STATES,
        "contents": contents,
        "overviews": overviews,
        "peoples": peoples,
        "polities": polity_out,
        "chronology": {
            entry["id"]: {
                "title": entry["titleMap"]["zh-CN"],
                "sources": [f"chronology_seed.py:{entry['id']}"],
                "languages": sorted(entry["bodyMap"]),
                "worlds": sorted({world_of(n) for n in entry["nodeIds"]}),
                "period": entry["yearMap"]["zh-CN"],
                "review": "seed",
            }
            for entry in chronology
        },
        "links": links,
        "nodesWithoutOverview": [
            {"id": n["id"], "title": n["names"]["zh-CN"], "tier": n["tier"]}
            for n in nodes
            if n["id"] not in node_overviews and n["tier"] != "locality" and not n.get("jumpNodeId")
        ],
    }


def check_provenance(record: dict, base_shard: dict, reviews: dict[str, dict[str, str]]) -> list[Issue]:
    """每条可见正文都要能追溯到来源；人工否决的内容不得再出现。"""
    issues: list[Issue] = []

    def error(code: str, target: str, detail: str) -> None:
        issues.append({"level": ERROR, "code": code, "id": target, "detail": detail})

    for part, visible in (("contents", base_shard["items"]), ("overviews", base_shard["nodeOverviews"]),
                          ("peoples", base_shard["peopleOverviews"]), ("polities", base_shard["polities"])):
        for key in visible:
            if not record[part].get(key, {}).get("sources"):
                error("missing-source", key, f"{part} 没有登记来源")
    for key, item in base_shard["items"].items():
        if item.get("kind") == "hunt" and not record["contents"].get(key, {}).get("hunt"):
            error("missing-source", key, "没有登记剧本选项、正文行和怪物编号")
    for nid, paras in base_shard["nodeOverviews"].items():
        if len(record["overviews"].get(nid, {}).get("sources", [])) != len(paras):
            error("missing-source", nid, "总述段落数与来源数不一致")
    for pid, text in record["peoples"].items():
        if set(text["sources"]) != set(text["languages"]):
            error("missing-source", pid, "族群简介的语言与来源不一致")
    linked = {f"{row['node']}|{row['id']}" for row in record["links"]}
    for nid, ids in (*base_shard["nodeItemIds"].items(), *base_shard["nodePolityIds"].items()):
        for iid in ids:
            if f"{nid}|{iid}" not in linked:
                error("missing-source", iid, f"没有登记与 {nid} 的关系")
    for row in record["links"]:
        if not shown(row["relation"]):
            error("hidden-relation", row["id"], f"{row['node']}：{RELATIONS[row['relation']][0]}，不应显示")
    issues.extend(check_reviews(reviews, base_shard))
    return issues


def render_review(record: dict, base_names: dict[str, str], *, unlisted_fauna: list[dict], offmap_seeds: list[dict]) -> str:
    versions = record["versions"]
    lines = [
        "# 幻想：资料审核报告（仅供开发者）",
        "",
        "由 build-gazetteer-lore.py 生成，页面不读取。结论写进 scripts/chronicle/source_review.json。",
        "",
        f"国服客户端 {versions.get('cn', '未读取')}，国际服客户端 {versions.get('global', '未读取')}，"
        f"CSV 快照 {versions['snapshot']}（{versions.get('snapshot-cn', '')} / {versions.get('snapshot-global', '')}）",
        "",
    ]

    def section(title: str, rows: list[str], note: str = "") -> None:
        lines.extend([f"## {title}（{len(rows)}）", ""])
        if note:
            lines.extend([note, ""])
        lines.extend([f"- {row}" for row in rows] or ["- 无"])
        lines.append("")

    name = lambda nid: f"{base_names.get(nid, nid)} `{nid}`"  # noqa: E731
    mismatch = [
        f"{key}：游戏 {versions[key]}，快照 {versions[f'snapshot-{key}']}"
        for key in ("cn", "global")
        if key in versions and f"snapshot-{key}" in versions and versions[key] != versions[f"snapshot-{key}"]
    ]
    section("客户端与 CSV 快照版本不一致", mismatch)
    counts = Counter(row["review"] for row in record["links"])
    section("挂接关系的核验状态", [f"{REVIEW_STATES[k]}：{v}" for k, v in sorted(counts.items())])
    section("没有可靠总述、页面留空的地点", [name(n["id"]) for n in record["nodesWithoutOverview"]],
            "客户端没有找到直接介绍该地点的文字。")
    section("没有可靠简介、页面留空的族群", [f"{base_names.get(p, p)} `{p}`：{why}" for p, why in PEOPLE_WITHOUT_SOURCE.items()])

    def fauna_places(places: dict[str, str], visible: bool) -> str:
        return "、".join(f"{base_names.get(n, n)}（{RELATIONS[r][0]}）" for n, r in places.items() if shown(r) == visible)

    hidden = [(i, n, p) for i, (n, p) in FAUNA_LINKS.items() if any(not shown(r) for r in p.values())]
    section("正文提到但不挂接的坐骑宠物地点", [
        f"{n} `{i}`：{fauna_places(p, False)}" + (f"；显示在 {fauna_places(p, True)}" if fauna_places(p, True) else "；页面不显示")
        + (f"。依据：{FAUNA_EVIDENCE[i]}" if i in FAUNA_EVIDENCE else "")
        for i, n, p in hidden
    ])
    section("正文含地名但还没核对的坐骑宠物", [
        f"{u['name']} `{u['id']}`（{u['place']}）：{u['body']}" for u in unlisted_fauna
    ], "没有核对前不显示。核对后加入 source_links.py 的坐骑宠物表。")
    section("管辖时期或范围需要确认的政体", [
        f"{record['polities'][row['id']]['title']} → {name(row['node'])}：{RELATIONS[row['relation']][0]}。{row['evidence']}"
        for row in record["links"] if row["relation"] in ("historical", "partial", "uncertain")
    ], "页面照旧显示，时期只记在这里。")
    section("政体正文由本地编写、没有对应客户端条目", [
        f"{p['title']} `{pid}`" for pid, p in record["polities"].items() if any(".py:" in s for s in p["sources"])
    ])
    section("所属世界没有地图、因此不显示的资料种子", [
        f"{r['name_zh']} `{r['id']}`：{' > '.join(r.get('region_path') or [])}" for r in offmap_seeds
    ])
    section("标记为需要复核的资料种子", [
        f"{c['title']} `{iid}`" for iid, c in record["contents"].items() if (c.get("seed") or {}).get("needs_review")
    ])
    zh_only = Counter(c["kind"] for c in record["contents"].values() if c["languages"] == ["zh-CN"])
    section("只有中文正文的内容数量", [
        *(f"条目 {k}：{v}" for k, v in sorted(zh_only.items())),
        f"总述：{sum(1 for o in record['overviews'].values() if o['languages'] == ['zh-CN'])}",
        f"政体：{sum(1 for p in record['polities'].values() if p['languages'] == ['zh-CN'])}",
        f"纪年：{sum(1 for c in record['chronology'].values() if c['languages'] == ['zh-CN'])}",
    ], "其他语言界面显示中文，不使用别的条目的外文代替。")
    section("正文里残留的客户端控制文字", [
        f"{c['title']} `{iid}`" for iid, c in record["contents"].items() if c.get("controlText")
    ])
    return "\n".join(lines)


def write_reports(repo_root: Path, record: dict, base_names: dict[str, str], *, unlisted_fauna: list[dict],
                  offmap_seeds: list[dict]) -> Path:
    folder = repo_root / REPORT_DIR
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "provenance.json").write_text(
        json.dumps(record, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    (folder / "source-review.md").write_text(
        render_review(record, base_names, unlisted_fauna=unlisted_fauna, offmap_seeds=offmap_seeds) + "\n", encoding="utf-8", newline="\n")
    return folder
