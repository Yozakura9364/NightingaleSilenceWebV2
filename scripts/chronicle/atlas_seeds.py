"""百科种子 eorzea-atlas-ready.jsonl 的输入检查。

种子只存在本机（local-assets/，不进 Git）。少一条，页面就少一段资料，所以缺失、损坏和改动都在写文件前停止。
登记表 atlas_seeds.json 逐条记录内容摘要、用途，以及实际挂在哪个条目、哪些地点和哪个族群上，挂错、少挂、多挂也停止。

种子或挂接结果确实要变时，用 build-gazetteer-lore.py --accept-seeds 预览全部差异，核对后再带上它给出的确认码重新登记。
确认码由待登记的全部内容算出，预览之后种子、挂接或删除清单再变，旧的确认码就失效。
预览逐个字段列出改动前后的原文。改动前的原文来自登记时留在本机的副本 registered.jsonl，同样不进 Git。
种子文件少了编号时不给确认码，确实要删除的，用 --drop-seeds 逐个写明编号。
"""

from __future__ import annotations

from collections import Counter
from difflib import SequenceMatcher
import hashlib
import json
from pathlib import Path
from typing import Iterable
import zipfile

from check_chronicle_data import Collector, Issue

REGISTRY = Path(__file__).with_name("atlas_seeds.json")
USES = {
    "item": "风物条目",
    "overview": "地点总述",
    "fish": "鱼类挂接，正文取自客户端",
    "client": "已由客户端探索笔记取代",
    "offmap": "地图上没有对应地点",
    "duplicate": "同一地点已有同名条目或总述，不显示",
}
SHOWN = ("item", "overview", "fish")
HASH = 12
PREVIEW = "预览"
REQUIRED_TEXT = ("id", "section", "name_zh", "summary_zh")


def read_seed_bytes(path: Path, atlas_zip: str = "") -> bytes:
    """取种子原文。取不到就返回空，由 parse_seeds 报错。"""
    try:
        if atlas_zip:
            with zipfile.ZipFile(atlas_zip) as pack:
                return pack.read("ready.jsonl")
        return path.read_bytes()
    except (OSError, KeyError, zipfile.BadZipFile) as exc:
        print(f"[seed] 读不到种子：{exc}")
        return b""


def parse_seeds(raw: bytes) -> tuple[list[dict], list[Issue]]:
    """逐行解析。任何一行读不出来，都当作文件损坏。"""
    out = Collector()
    rows: list[dict] = []
    if not raw.strip():
        out.error("seed-empty", "ready.jsonl", "种子文件不存在或为空，可用 --atlas-zip 从资料包恢复")
        return rows, out.issues
    for number, line in enumerate(raw.removeprefix(b"\xef\xbb\xbf").splitlines(), 1):
        if not line.strip():
            continue
        try:
            row = json.loads(line.decode("utf-8"))
        except ValueError:
            out.error("seed-broken", f"第 {number} 行", "不是完整的一条资料，文件可能被截断")
            continue
        if not isinstance(row, dict):
            out.error("seed-broken", f"第 {number} 行", "不是一条资料")
            continue
        name = row["id"] if isinstance(row.get("id"), str) and row["id"] else f"第 {number} 行"
        empty = [key for key in REQUIRED_TEXT if not isinstance(row.get(key), str) or not row[key].strip()]
        if not isinstance(row.get("region_path"), list) or not row["region_path"]:
            empty.append("region_path")
        if empty:
            out.error("seed-field", name, f"缺少 {'、'.join(empty)}")
        else:
            rows.append(row)
    for seed_id, count in Counter(row["id"] for row in rows).items():
        if count > 1:
            out.error("seed-duplicate", seed_id, f"编号出现 {count} 次")
    return rows, out.issues


def digest(value: object) -> str:
    """只看内容，不受换行符和空行影响。"""
    return hashlib.sha256(json.dumps(value, ensure_ascii=False, sort_keys=True).encode("utf-8")).hexdigest()


def load_registry() -> dict:
    """没有登记表时按空表处理，所有种子都会报没有登记。"""
    if not REGISTRY.is_file():
        return {"sha256": "", "seeds": {}}
    return json.loads(REGISTRY.read_text(encoding="utf-8"))


def check_registered(rows: list[dict], registry: dict, dropped: Iterable[str] = ()) -> list[Issue]:
    """与登记表对照：编号一个不能少，也不能多出没登记的，内容不能变。"""
    out = Collector()
    known: dict[str, dict] = registry["seeds"]
    present = {row["id"]: row for row in rows}
    for seed_id in dropped:
        if seed_id in present or seed_id not in known:
            out.error("seed-drop", seed_id, "种子文件里还有这条，不能写成删除" if seed_id in present else "登记表里没有这条")
    for seed_id, entry in known.items():
        if seed_id not in present:
            use = f"{entry['name']}，{'关键编号，' if entry['use'] in SHOWN else ''}用途：{USES[entry['use']]}{'，族群简介' if 'peoples' in entry else ''}"
            out.error(*(("seed-dropped", seed_id, f"删除：{use}") if seed_id in dropped else ("seed-missing", seed_id, use)))
        elif digest(present[seed_id])[:HASH] != entry["hash"]:
            out.error("seed-changed", seed_id, f"{entry['name']}，内容与登记时不同")
    for seed_id in present:
        if seed_id not in known:
            out.error("seed-unregistered", seed_id, f"{present[seed_id]['name_zh']}，没有登记")
    if not out.issues and digest(rows) != registry["sha256"]:
        out.error("seed-order", "ready.jsonl", "每条内容都没变，但先后顺序与登记时不同")
    return out.issues


def seed_links(
    rows: list[dict],
    placed: dict[str, tuple[str, str]],
    node_item_ids: dict[str, list[str]],
    overview_sources: dict[str, list[str]],
    people_sources: dict[str, dict[str, str]],
) -> dict[str, dict]:
    """按最终结果记录每条种子的用途，以及实际挂在哪些条目、地点和族群上。

    placed 是 {编号: (打算怎么用, 条目编号)}。地点和族群从成品数据反查，不看生成脚本打算挂到哪里。
    """
    item_nodes: dict[str, list[str]] = {}
    overview_nodes: dict[str, list[str]] = {}
    seed_peoples: dict[str, set[str]] = {}
    for node, items in node_item_ids.items():
        for item in items:
            item_nodes.setdefault(item, []).append(node)
    for node, sources in overview_sources.items():
        for source in sources:
            overview_nodes.setdefault(source, []).append(node)
    for people, sources in people_sources.items():
        for source in sources.values():
            seed_peoples.setdefault(source, set()).add(people)
    links: dict[str, dict] = {}
    for row in rows:
        seed_id, source = row["id"], f"ready.jsonl:{row['id']}"
        use, item = placed[seed_id]
        nodes = item_nodes.get(item, []) if use in ("item", "fish") else overview_nodes.get(source, []) if use == "overview" else []
        if use in SHOWN and not nodes:
            use = "duplicate"
        entry = {"name": row["name_zh"], "hash": digest(row)[:HASH], "use": use}
        if nodes:
            entry |= {"item": item, "nodes": sorted(nodes)} if item else {"nodes": sorted(nodes)}
        if source in seed_peoples:
            entry["peoples"] = sorted(seed_peoples[source])
        links[seed_id] = entry
    return links


def check_links(links: dict[str, dict], registry: dict, names: dict[str, str]) -> list[Issue]:
    """种子齐全也可能挂错，例如地点改了名、别称指向了别处。每条种子的用途、条目、地点、族群都要与登记相同。"""
    out = Collector()
    show = lambda ids: "、".join(f"{names.get(i, '名称不详')}（{i}）" for i in ids)  # noqa: E731
    for seed_id, now in links.items():
        before = registry["seeds"].get(seed_id)
        if before is None:
            places = show(now.get("nodes", []))
            out.error("seed-new", seed_id, f"{now['name']}，将登记为{USES[now['use']]}{f'，挂到 {places}' if places else ''}")
            continue
        if now["use"] != before["use"]:
            out.error("seed-use", seed_id, f"{now['name']}，{USES[before['use']]} → {USES[now['use']]}")
        if now.get("item", "") != before.get("item", ""):
            out.error("seed-item", seed_id, f"{now['name']}，条目 {before.get('item', '无')} → {now.get('item', '无')}")
        for field, label in (("nodes", "地点"), ("peoples", "族群")):
            old, new = before.get(field, []), now.get(field, [])
            lost, more = [i for i in old if i not in new], [i for i in new if i not in old]
            if lost and more:
                out.error("seed-relinked", seed_id, f"{now['name']}，{label}错挂：{show(lost)} → {show(more)}")
            elif lost:
                out.error("seed-unlinked", seed_id, f"{now['name']}，{label}少挂：{show(lost)}")
            elif more:
                out.error("seed-overlinked", seed_id, f"{now['name']}，{label}多挂：{show(more)}")
    return out.issues


def registry_text(rows: list[dict], links: dict[str, dict]) -> str:
    """登记表全文。每条种子一行，方便在 Git 里看差异。"""
    dump = lambda value: json.dumps(value, ensure_ascii=False)  # noqa: E731
    note = "百科种子登记表，由 build-gazetteer-lore.py --accept-seeds 写入，不要手改。格式见 atlas_seeds.py。"
    body = ",\n".join(f"  {dump(seed_id)}: {dump(links[seed_id])}" for seed_id in sorted(links))
    return f"{{\n \"_说明\": {dump(note)},\n \"sha256\": {dump(digest(rows))},\n \"seeds\": {{\n{body}\n }}\n}}\n"


def confirm_code(changes: list[Issue], rows: list[dict], links: dict[str, dict], dropped: Iterable[str] = ()) -> str:
    """由待登记的种子全文、挂接、删除清单和差异算出，其中任何一项再变，旧的确认码就失效。"""
    return digest([registry_text(rows, links), sorted(dropped), sorted(f"{c['code']} {c['id']} {c['detail']}" for c in changes)])[:8]


def rows_text(rows: list[dict]) -> str:
    return "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows)


def read_registered(path: Path, registry: dict) -> list[dict]:
    """登记时的种子原文。副本不存在，或与登记表对不上，就返回空。"""
    rows = parse_seeds(path.read_bytes())[0] if path.is_file() else []
    return rows if digest(rows) == registry["sha256"] else []


def write_registered(path: Path, rows: list[dict]) -> None:
    text = rows_text(rows)
    if not path.is_file() or path.read_text(encoding="utf-8") != text:
        path.write_text(text, encoding="utf-8", newline="\n")


def describe(rows: list[dict], registered: list[dict], registry: dict) -> list[str]:
    """逐条列出种子内容的改动：改了的字段列原文和现文，新增和删除的列全文。"""
    known = registry["seeds"]
    old, new = ({row["id"]: row for row in group} for group in (registered, rows))
    text = lambda value: value if isinstance(value, str) else json.dumps(value, ensure_ascii=False)  # noqa: E731
    full = lambda row: [f"    {key}：{text(value)}" for key, value in row.items() if value not in ("", None, [])]  # noqa: E731
    out: list[str] = []
    for seed_id, row in new.items():
        if seed_id not in known:
            out += [f"  新增 {seed_id}", *full(row)]
        elif digest(row)[:HASH] == known[seed_id]["hash"]:
            continue
        elif seed_id not in old:
            out += [f"  改动 {seed_id}，本机没有登记时的原文，只能列出现在的全文", *full(row)]
        else:
            out.append(f"  改动 {seed_id}")
            for key in dict.fromkeys((*old[seed_id], *row)):
                before, after = (text(source[key]) if key in source else "（没有这一项）" for source in (old[seed_id], row))
                if before != after:
                    out += [f"    {key} 原：{before}", f"    {key} 现：{after}"]
    for seed_id in known:
        if seed_id not in new:
            out += [f"  删除 {seed_id}", *(full(old[seed_id]) if seed_id in old else ["    本机没有登记时的原文"])]
    before, after = ([i for i in group if i in old and i in new] for group in (old, new))
    if before != after:
        for tag, start, end, *_ in SequenceMatcher(None, before, after, autojunk=False).get_opcodes():
            if tag in ("delete", "replace"):
                out += [f"  移动 {i}，从第 {list(old).index(i) + 1} 条到第 {list(new).index(i) + 1} 条" for i in before[start:end]]
    return out


def review(changes: list[Issue], confirm: str, rows: list[dict], links: dict[str, dict], registered: list[dict], registry: dict, dropped: Iterable[str] = ()) -> None:
    """重新登记前先列出全部差异。确认码只在这里给出，对上才放行。"""
    if not changes:
        raise SystemExit("[seed] 与登记表完全相同，不需要重新登记，未写入任何文件")
    print(f"[seed] 与登记表有 {len(changes)} 处不同")
    for change in changes:
        print(f"  ! {change['code']} {change['id']} {change['detail']}")
    for line in describe(rows, registered, registry):
        print(line)
    code = confirm_code(changes, rows, links, dropped)
    if confirm != code:
        reason = "这是预览" if confirm == PREVIEW else f"确认码 {confirm} 不对应现在的内容"
        raise SystemExit(f"[seed] {reason}，未写入任何文件。逐条核对无误后，用 --accept-seeds {code} 重新登记")


def write_registry(rows: list[dict], links: dict[str, dict]) -> None:
    REGISTRY.write_text(registry_text(rows, links), encoding="utf-8", newline="\n")
