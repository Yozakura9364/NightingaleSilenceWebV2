# -*- coding: utf-8 -*-
"""任务剧本五语二进制 SeString 完整还原器（chs / ja / en / de / fr）。"""

from __future__ import annotations

import difflib
from pathlib import Path
import re
import struct

from client_text import ADJECTIVE_ENDINGS, FastExdSqPack, german_noun, read_cells, read_file

PLAYER_PLACEHOLDER: dict[str, str] = {
    "zh-CN": "冒险者",
    "chs": "冒险者",
    "ja": "冒険者",
    "en": "adventurer",
    "de": "Abenteurer",
    "fr": "aventurier",
    "ko": "모험가",
}

SHEET_TAG_TABLE_MAP: dict[str, str] = {
    "EObj": "EObjName",
    "EObjName": "EObjName",
    "EventItem": "EventItem",
    "KeyItem": "EventItem",
    "Item": "Item",
    "ItemHQ": "Item",
    "BNpcName": "BNpcName",
    "ENpcResident": "ENpcResident",
    "PlaceName": "PlaceName",
    "Companion": "Companion",
    "Mount": "Mount",
}


def read_se_int(buf: bytes, pos: int) -> tuple[int, int]:
    """读取 SeString 整数；越界或非整数编码时抛出 ValueError。"""
    if pos >= len(buf):
        raise ValueError("EOF in read_se_int")
    code = buf[pos]
    if code == 0:
        return 0, pos + 1
    if code < 0xD0:
        return code - 1, pos + 1
    if 0xF0 <= code <= 0xFE:
        mask = (code + 1) & 0x0F
        pos += 1
        val = 0
        for shift in (24, 16, 8, 0):
            if mask & (1 << (shift // 8)):
                if pos >= len(buf):
                    raise ValueError("EOF in multi-byte int")
                val |= buf[pos] << shift
                pos += 1
        return val, pos
    raise ValueError(f"Not a direct int opcode: 0x{code:02x}")


def read_se_tag_len(buf: bytes, pos: int) -> tuple[int, int]:
    """读取 0x02 <tag> 之后的长度字段（支持 1~239 直接值与 0xF0..0xFE 多字节整数）。"""
    if pos >= len(buf):
        raise ValueError("EOF in tag len")
    code = buf[pos]
    if 0 < code < 0xF0:
        return code - 1, pos + 1
    return read_se_int(buf, pos)


def parse_se_expr(buf: bytes, pos: int) -> tuple[tuple[str, object], int]:
    """解析 SeString 内部表达式节点，返回 ((kind, value), next_pos)。"""
    if pos >= len(buf):
        return (("eof", None), pos)
    b = buf[pos]
    if b == 0xFF:
        sz, p1 = read_se_tag_len(buf, pos + 1)
        end = min(len(buf), p1 + sz)
        return (("bytes", buf[p1:end]), end)
    if b == 0 or b < 0xD0 or (0xF0 <= b <= 0xFE):
        val, p1 = read_se_int(buf, pos)
        return (("int", val), p1)
    if 0xD0 <= b <= 0xE5:
        left, p1 = parse_se_expr(buf, pos + 1)
        right, p2 = parse_se_expr(buf, p1)
        return (("binop", (b, left, right)), p2)
    if 0xE8 <= b <= 0xEF:
        arg, p1 = parse_se_expr(buf, pos + 1)
        return (("param", (b, arg)), p1)
    return (("raw", b), pos + 1)


def _eval_gender_expr(expr: tuple[str, object]) -> int | None:
    kind, val = expr
    if kind == "int" and isinstance(val, int):
        return val
    if kind == "param" and isinstance(val, tuple) and len(val) == 2:
        op, arg = val
        if op == 0xE9 and arg == ("int", 4):
            # 客户端 PlayerParameter(4)：0 = 男性（与默认占位词 adventurer / Abenteurer / aventurier 一致），1 = 女性
            return 0
    if kind == "binop" and isinstance(val, tuple) and len(val) == 3:
        op, left, right = val
        lv = _eval_gender_expr(left)  # type: ignore[arg-type]
        rv = _eval_gender_expr(right)  # type: ignore[arg-type]
        if lv is not None and rv is not None:
            if op == 0xE4:
                return 1 if lv == rv else 0
            if op == 0xE5:
                return 1 if lv != rv else 0
            if op == 0xE0:
                return 1 if lv >= rv else 0
            if op == 0xE1:
                return 1 if lv > rv else 0
            if op == 0xE2:
                return 1 if lv <= rv else 0
            if op == 0xE3:
                return 1 if lv < rv else 0
    return None


class MultilingualSeStringHelper:
    """提供德语/法语客户端名词变格与多语种动态表缓存。"""

    def __init__(self, gl_sqpack_dir: Path | None) -> None:
        self.gl_exd = FastExdSqPack(gl_sqpack_dir) if (gl_sqpack_dir and gl_sqpack_dir.is_dir()) else None
        self.de_attr: dict[tuple[int, int], str] = {}
        self._de_cell_cache: dict[tuple[str, int], dict[int, bytes | int] | None] = {}
        self._fr_cell_cache: dict[tuple[str, int], dict[int, bytes | int] | None] = {}
        if self.gl_exd is not None:
            self._load_de_attributive()

    def close(self) -> None:
        if self.gl_exd is not None:
            self.gl_exd.close()

    def _load_de_attributive(self) -> None:
        assert self.gl_exd is not None
        try:
            head = read_file(self.gl_exd, "exd/Attributive.exh")
            fixed, ncols, npages = struct.unpack_from(">HHH", head, 6)
            kinds = [struct.unpack_from(">HH", head, 0x20 + 4 * i) for i in range(ncols)]
            first, _ = struct.unpack_from(">II", head, 0x20 + 4 * ncols)
            if npages > 0:
                page = read_file(self.gl_exd, f"exd/Attributive_{first}_de.exd")
                dsz = struct.unpack_from(">I", page, 8)[0]
                for at in range(0x20, 0x20 + dsz, 8):
                    rid, start = struct.unpack_from(">II", page, at)
                    data = start + 6
                    for col_i, (knd, off) in enumerate(kinds):
                        if knd == 0:
                            beg = data + fixed + struct.unpack_from(">I", page, data + off)[0]
                            end = page.index(b"\0", beg)
                            self.de_attr[(rid, col_i)] = page[beg:end].decode("utf-8", errors="replace")
        except Exception:
            self.de_attr.clear()

    def inflect_de(
        self,
        table: str,
        row_id: int,
        article: int,
        amount: int,
        case: int,
        fallback: str,
    ) -> str:
        if self.gl_exd is None or not self.de_attr or row_id <= 0:
            return re.sub(r"\[[A-Za-z]+\]", "", fallback).strip()
        ck = (table, row_id)
        if ck not in self._de_cell_cache:
            try:
                self._de_cell_cache[ck] = read_cells(self.gl_exd, table, "de", row_id)
            except Exception:
                self._de_cell_cache[ck] = None
        cells = self._de_cell_cache[ck]
        if not cells:
            return re.sub(r"\[[A-Za-z]+\]", "", fallback).strip()
        try:
            eff_art = article if 1 <= article <= 6 else 5
            eff_case = case if 1 <= case <= 4 else 1
            if amount == 1:
                res = german_noun(
                    cells,
                    lambda r, c: self.de_attr.get((r, c), ""),
                    eff_art,
                    eff_case,
                )
            else:
                col_pl = 4 * eff_case + 7
                raw_pl = cells.get(2, b"")
                raw_b = raw_pl if isinstance(raw_pl, bytes) and raw_pl else cells[0]
                base, _ = (
                    decode_quest_sestring(raw_b, "de", _inline=True)
                    if isinstance(raw_b, bytes)
                    else (str(raw_b), False)
                )
                n_end = self.de_attr.get((26 + int(cells.get(1, 0)), col_pl), "")
                txt = base.replace("[p]", n_end) if "[p]" in base else base
                txt = txt.replace("[a]", self.de_attr.get((ADJECTIVE_ENDINGS[eff_art], col_pl), ""))
                art_s = "" if cells.get(7) else self.de_attr.get((eff_art, col_pl), "")
                res = art_s + txt
            res = re.sub(r"\[[A-Za-z]+\]", "", res)
            return res
        except Exception:
            return re.sub(r"\[[A-Za-z]+\]", "", fallback).strip()

    def inflect_fr(
        self,
        table: str,
        row_id: int,
        article: int,
        amount: int,
        fallback: str,
    ) -> str:
        clean_fb = re.sub(r"\[[A-Za-z]+\]", "", fallback).strip()
        if self.gl_exd is None or row_id <= 0:
            return clean_fb
        ck = (table, row_id)
        if ck not in self._fr_cell_cache:
            try:
                self._fr_cell_cache[ck] = read_cells(self.gl_exd, table, "fr", row_id)
            except Exception:
                self._fr_cell_cache[ck] = None
        cells = self._fr_cell_cache[ck]
        if not cells:
            return clean_fb
        try:
            is_pl = amount > 1
            raw_b = cells.get(2, b"") if is_pl else cells.get(0, b"")
            if not isinstance(raw_b, bytes) or not raw_b:
                raw_b = cells.get(0, b"")
            noun, _ = decode_quest_sestring(raw_b, "fr") if isinstance(raw_b, bytes) else (clean_fb, False)
            noun = re.sub(r"\[[A-Za-z]+\]", "", noun).strip() or clean_fb
            if not noun:
                return clean_fb
            is_fem = int(cells.get(5, 0)) == 1 or int(cells.get(6, 0)) == 1
            starts_vowel = noun[0].lower() in "aeiouyâàéèêëîïôùûüœæh"
            if article == 2:
                prefix = "des " if is_pl else ("une " if is_fem else "un ")
                return prefix + noun
            if article == 1:
                if is_pl:
                    return "les " + noun
                if starts_vowel:
                    return "l'" + noun
                return ("la " if is_fem else "le ") + noun
            return noun
        except Exception:
            return clean_fb


_HELPER_CACHE: dict[str, MultilingualSeStringHelper] = {}


def get_sestring_helper(gl_sqpack_dir: Path | None) -> MultilingualSeStringHelper | None:
    if gl_sqpack_dir is None or not gl_sqpack_dir.is_dir():
        return None
    key = str(gl_sqpack_dir.resolve())
    if key not in _HELPER_CACHE:
        _HELPER_CACHE[key] = MultilingualSeStringHelper(gl_sqpack_dir)
    return _HELPER_CACHE[key]


def _extract_sheet_args(
    payload: bytes,
    lang: str,
    sheet_lookup: dict[tuple[str, str], str] | None,
    helper: MultilingualSeStringHelper | None,
) -> list[object]:
    pos = 0
    args: list[object] = []
    while pos < len(payload):
        try:
            expr, next_pos = parse_se_expr(payload, pos)
        except Exception:
            break
        if next_pos <= pos:
            break
        pos = next_pos
        kind, val = expr
        if kind == "int":
            args.append(int(val))  # type: ignore[arg-type]
        elif kind == "bytes" and isinstance(val, bytes):
            txt, _ = decode_quest_sestring(val, lang, sheet_lookup=sheet_lookup, helper=helper, _inline=True)
            args.append(txt)
        else:
            args.append(val)
    return args


def _coerce_row_id(val: object) -> int:
    if isinstance(val, int):
        return val
    if isinstance(val, str):
        s = val.strip().strip("\u3000")
        if s.isdigit():
            return int(s)
    return -1


def decode_quest_sestring(
    raw_bytes: bytes,
    lang: str,
    sheet_lookup: dict[tuple[str, str], str] | None = None,
    helper: MultilingualSeStringHelper | None = None,
    *,
    _inline: bool = False,
) -> tuple[str, bool]:
    """完整解析 EXD 任务对白二进制 SeString，保留客户端原文与语法词形。"""
    segments: list[str] = []
    cur = bytearray()
    has_macro = False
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
        try:
            plen, pstart = read_se_tag_len(raw_bytes, i + 2)
        except Exception:
            end3 = raw_bytes.find(b"\x03", i + 2)
            i = (end3 + 1) if end3 != -1 else n
            continue
        pend = min(n, pstart + plen)
        payload = raw_bytes[pstart:pend]

        if tag == 0x10:
            if _inline:
                cur.extend(b"" if lang in ("chs", "ja", "zh-CN") else b" ")
            elif cur:
                segments.append(cur.decode("utf-8", errors="replace").strip(" \t\u3000"))
                cur.clear()
        elif tag in (0x16, 0x1A, 0x48, 0x49):
            pass
        elif tag == 0x1D:
            cur.extend(b" ")
        elif tag == 0x1F:
            cur.extend(b"-")
        elif tag == 0x4A:
            try:
                base_expr, _ = parse_se_expr(payload, 0)
                if base_expr[0] == "bytes" and isinstance(base_expr[1], bytes):
                    rb_txt, rb_mac = decode_quest_sestring(
                        base_expr[1], lang, sheet_lookup=sheet_lookup, helper=helper, _inline=True
                    )
                    cur.extend(rb_txt.encode("utf-8"))
                    has_macro = has_macro or rb_mac
            except Exception:
                pass
        elif tag == 0x2B:
            try:
                inner_expr, _ = parse_se_expr(payload, 0)
                if inner_expr[0] == "bytes" and isinstance(inner_expr[1], bytes):
                    in_txt, in_mac = decode_quest_sestring(
                        inner_expr[1], lang, sheet_lookup=sheet_lookup, helper=helper, _inline=True
                    )
                    if in_txt:
                        in_txt = in_txt[0].upper() + in_txt[1:]
                        cur.extend(in_txt.encode("utf-8"))
                    has_macro = has_macro or in_mac
            except Exception:
                pass
        elif tag in (0x22, 0x29):
            has_macro = True
            cur.extend(PLAYER_PLACEHOLDER.get(lang, "adventurer").encode("utf-8"))
        elif tag == 0x2C:
            has_macro = True
            resolved_2c = ""
            try:
                inner_expr, _ = parse_se_expr(payload, 0)
                if inner_expr[0] == "bytes" and isinstance(inner_expr[1], bytes):
                    resolved_2c, _ = decode_quest_sestring(
                        inner_expr[1], lang, sheet_lookup=sheet_lookup, helper=helper, _inline=True
                    )
            except Exception:
                resolved_2c = ""
            if not resolved_2c:
                resolved_2c = PLAYER_PLACEHOLDER.get(lang, "adventurer")
            cur.extend(resolved_2c.encode("utf-8"))
        elif tag == 0x08:
            has_macro = True
            try:
                cond_expr, p1 = parse_se_expr(payload, 0)
                t_expr, p2 = parse_se_expr(payload, p1)
                f_expr, _ = parse_se_expr(payload, p2) if p2 < len(payload) else (("bytes", b""), p2)
                t_bytes = t_expr[1] if (t_expr[0] == "bytes" and isinstance(t_expr[1], bytes)) else b""
                f_bytes = f_expr[1] if (f_expr[0] == "bytes" and isinstance(f_expr[1], bytes)) else b""
                t_txt, _ = decode_quest_sestring(t_bytes, lang, sheet_lookup=sheet_lookup, helper=helper, _inline=True) if t_bytes else ("", False)
                f_txt, _ = decode_quest_sestring(f_bytes, lang, sheet_lookup=sheet_lookup, helper=helper, _inline=True) if f_bytes else ("", False)
                g_eval = _eval_gender_expr(cond_expr)
                if g_eval is not None:
                    chosen_txt = t_txt if g_eval != 0 else f_txt
                else:
                    chosen_txt = f_txt if f_txt.strip() else t_txt
                if chosen_txt:
                    cur.extend(chosen_txt.encode("utf-8"))
            except Exception:
                pass
        elif tag == 0x09:
            has_macro = True
            try:
                _sel_expr, p_cur = parse_se_expr(payload, 0)
                chosen_case = ""
                while p_cur < len(payload):
                    c_expr, p_next = parse_se_expr(payload, p_cur)
                    if p_next <= p_cur:
                        break
                    p_cur = p_next
                    if c_expr[0] == "bytes" and isinstance(c_expr[1], bytes) and c_expr[1]:
                        c_txt, _ = decode_quest_sestring(
                            c_expr[1], lang, sheet_lookup=sheet_lookup, helper=helper, _inline=True
                        )
                        if c_txt.strip():
                            chosen_case = c_txt
                            break
                if chosen_case:
                    cur.extend(chosen_case.encode("utf-8"))
            except Exception:
                pass
        elif tag == 0x28:
            args = _extract_sheet_args(payload, lang, sheet_lookup, helper)
            canon_table = SHEET_TAG_TABLE_MAP.get(str(args[0]), "") if args else ""
            rid = _coerce_row_id(args[1]) if len(args) >= 2 else -1
            resolved = sheet_lookup.get((canon_table, str(rid)), "") if (canon_table and rid >= 0 and sheet_lookup) else ""
            resolved = re.sub(r"\[[A-Za-z]+\]", "", resolved).strip()
            if resolved:
                cur.extend(resolved.encode("utf-8"))
            else:
                has_macro = True
        elif tag == 0x32:
            args = _extract_sheet_args(payload, lang, sheet_lookup, helper)
            canon_table = SHEET_TAG_TABLE_MAP.get(str(args[0]), "") if args else ""
            art = _coerce_row_id(args[1]) if len(args) >= 2 else 1
            rid = _coerce_row_id(args[2]) if len(args) >= 3 else -1
            amt = _coerce_row_id(args[3]) if len(args) >= 4 else 1
            case_id = _coerce_row_id(args[4]) if len(args) >= 5 else 1
            fb = sheet_lookup.get((canon_table, str(rid)), "") if (canon_table and rid >= 0 and sheet_lookup) else ""
            resolved = helper.inflect_de(canon_table, rid, art, amt, case_id, fb) if (helper and canon_table and rid > 0) else re.sub(r"\[[A-Za-z]+\]", "", fb).strip()
            if resolved:
                cur.extend(resolved.encode("utf-8"))
            else:
                has_macro = True
        elif tag == 0x33:
            args = _extract_sheet_args(payload, lang, sheet_lookup, helper)
            canon_table = SHEET_TAG_TABLE_MAP.get(str(args[0]), "") if args else ""
            art = _coerce_row_id(args[1]) if len(args) >= 2 else 0
            rid = _coerce_row_id(args[2]) if len(args) >= 3 else -1
            amt = _coerce_row_id(args[3]) if len(args) >= 4 else 1
            fb = sheet_lookup.get((canon_table, str(rid)), "") if (canon_table and rid >= 0 and sheet_lookup) else ""
            resolved = helper.inflect_fr(canon_table, rid, art, amt, fb) if (helper and canon_table and rid > 0) else re.sub(r"\[[A-Za-z]+\]", "", fb).strip()
            if resolved:
                cur.extend(resolved.encode("utf-8"))
            else:
                has_macro = True

        i = pend + (1 if pend < n and raw_bytes[pend] == 0x03 else 0)

    if _inline:
        raw_out = cur.decode("utf-8", errors="replace")
        return re.sub(r"[\ue000-\uf8ff]", "", raw_out), has_macro

    if cur:
        segments.append(cur.decode("utf-8", errors="replace").strip(" \t\u3000"))
    segments = [s for s in segments if s]
    if not segments:
        return "", has_macro

    joined = "".join(segments) if lang in ("chs", "ja", "zh-CN") else " ".join(segments)
    joined = re.sub(r"[\ue000-\uf8ff]", "", joined)
    joined = re.sub(r"\s{2,}", " ", joined).strip()
    return joined, has_macro


DANGLING_OPENERS: tuple[str, ...] = (
    "可把它们", "可它们", "可这里", "可那里", "可这", "可那",
    "不过，", "不过这", "但它们", "但这", "但那", "然而，",
    "因此，", "所以，", "而且，", "另一方面", "不管怎样",
    "与此同时", "不仅如此", "还有，", "那片土地", "这座", "那里",
)

PRESERVED_REGRESSION_QIDS = frozenset({"69904", "70464", "70453"})


def _parse_dialogue_key_seq(line_key: str) -> tuple[str, str, int] | None:
    m = re.match(r"^(TEXT_[A-Z0-9]+_\d+_[A-Z0-9]+)_(\d{2,3})_(\d{1,4})$", line_key)
    if m:
        return (m.group(1), m.group(2), int(m.group(3)))
    m2 = re.match(r"^(TEXT_[A-Z0-9]+_\d+)_(\d{4,6})_([A-Z0-9]+)$", line_key)
    if m2:
        return (f"{m2.group(1)}_{m2.group(3)}", "CUT", int(m2.group(2)))
    return None


def are_branch_or_duplicate_siblings(k_a: str, txt_a: str, k_b: str, txt_b: str) -> bool:
    ta = txt_a.strip()
    tb = txt_b.strip()
    if not ta or not tb:
        return False
    if ta == tb:
        return True
    if min(len(ta), len(tb)) >= 10 and (ta in tb or tb in ta):
        return True
    if "_A" in k_a and "_A" in k_b and k_a != k_b:
        ma = re.match(r"^(TEXT_[A-Z0-9]+_\d+_[A-Z0-9]+)_A\d+_", k_a)
        mb = re.match(r"^(TEXT_[A-Z0-9]+_\d+_[A-Z0-9]+)_A\d+_", k_b)
        if ma and mb and ma.group(1) == mb.group(1):
            return True
    if len(ta) >= 12 and len(tb) >= 12 and difflib.SequenceMatcher(None, ta, tb).ratio() >= 0.78:
        return True
    return False


def _is_consecutive_same_speaker(k_prev: str, k_next: str) -> bool:
    if any(tok in k_prev or tok in k_next for tok in ("_SEQ_", "_TODO_", "_SYSTEM_", "_QIB_", "_POP_", "_ACCESS_")):
        return False
    pa = _parse_dialogue_key_seq(k_prev)
    pb = _parse_dialogue_key_seq(k_next)
    if not pa or not pb or pa[0] != pb[0]:
        return False
    if pa[1] == "CUT" or pb[1] == "CUT":
        return pa[1] == "CUT" and pb[1] == "CUT" and 0 < (pb[2] - pa[2]) <= 30
    if pb[2] == pa[2]:
        return pa[1].isdigit() and pb[1].isdigit() and 0 < (int(pb[1]) - int(pa[1])) <= 200
    return 0 < (pb[2] - pa[2]) <= 2


def refine_selected_quest_windows(
    *,
    needed_quests: dict[str, dict],
    picked_per_node: dict[str, list[dict]],
    cn_sq: object,
    chs_sheet_lookup: dict[tuple[str, str], str],
    match_targets: list[tuple[str, str, str | None, tuple[str, ...]]],
    trim_errands: tuple[str, ...],
    lore_indicators: tuple[tuple[str, int], ...],
    errand_penalties: tuple[tuple[str, int], ...],
) -> None:
    """对已入选任务的展示台词窗口做原文级去分支重复、补前导主语、补跨230字地名尾句与挂接地名对齐。"""
    aliases_by_nid: dict[str, tuple[str, ...]] = {}
    tier_by_nid: dict[str, str] = {}
    for nid, tier, _oz, aliases in match_targets:
        tier_by_nid[nid] = tier
        ext_aliases = [a for a in aliases if len(a) >= 2]
        for city_base in ("格里达尼亚", "利姆萨·罗敏萨", "乌尔达哈", "伊修加德"):
            if any(a.startswith(city_base) for a in ext_aliases) and city_base not in ext_aliases:
                ext_aliases.append(city_base)
        aliases_by_nid[nid] = tuple(ext_aliases)

    attached_nids_by_qid: dict[str, list[str]] = {}
    for nid, arr in picked_per_node.items():
        for e in arr:
            attached_nids_by_qid.setdefault(e["qid"], []).append(nid)

    def clean_chs(v: str) -> str:
        s = re.sub(r"^特殊规则：\s*等级调整\s*", "", v).strip()
        s = re.sub(r"^\(-[^-]{1,48}-\)\s*", "", s).strip()
        return s

    def covered_nodes(blob: str, nids: list[str]) -> set[str]:
        cov: set[str] = set()
        for nid in nids:
            if any(al in blob for al in aliases_by_nid.get(nid, ())):
                cov.add(nid)
        return cov

    def specificity_weight(cov: set[str]) -> int:
        total = 0
        for nid in cov:
            t = tier_by_nid.get(nid, "")
            total += 4 if t == "locality" else (2 if t == "zone" else 1)
        return total

    for qid in sorted(needed_quests.keys(), key=int):
        entry = needed_quests[qid]
        cur_keys = list(entry.get("lineKeys", []))
        if not cur_keys:
            continue
        raw_tuples = cn_sq.read_quest_lines(entry["qcode"], "chs", sheet_lookup=chs_sheet_lookup)  # type: ignore[attr-defined]
        if not raw_tuples:
            continue

        ordered_keys: list[str] = []
        text_by_key: dict[str, str] = {}
        macro_by_key: dict[str, bool] = {}
        for lk, lv, mac in raw_tuples:
            cl = clean_chs(lv)
            if cl:
                ordered_keys.append(lk)
                text_by_key[lk] = cl
                macro_by_key[lk] = mac
        idx_by_key = {k: i for i, k in enumerate(ordered_keys)}

        # A. 剔除同一窗口内混入的条件分支重复句 / 近似异体句
        dedup_keys: list[str] = []
        for lk in cur_keys:
            lt = text_by_key.get(lk, "")
            if not lt:
                continue
            if any(are_branch_or_duplicate_siblings(pk, text_by_key[pk], lk, lt) for pk in dedup_keys):
                continue
            dedup_keys.append(lk)
        if not dedup_keys:
            continue

        nids = attached_nids_by_qid.get(qid, [])
        all_att_kws = [al for nid in nids for al in aliases_by_nid.get(nid, ())]

        if qid not in PRESERVED_REGRESSION_QIDS:
            # B. 首句以悬空指代/转折连词起头时，补回同场景紧邻前导句
            for _ in range(2):
                first_k = dedup_keys[0]
                first_t = text_by_key.get(first_k, "")
                if not first_t.startswith(DANGLING_OPENERS):
                    break
                i0 = idx_by_key.get(first_k, -1)
                if i0 <= 0:
                    break
                pk = ordered_keys[i0 - 1]
                pt = text_by_key.get(pk, "")
                if not pt or not _is_consecutive_same_speaker(pk, first_k):
                    break
                if any(ew in pt for ew in trim_errands):
                    break
                if any(are_branch_or_duplicate_siblings(pk, pt, ek, text_by_key[ek]) for ek in dedup_keys):
                    break
                cur_len = sum(len(text_by_key[k]) for k in dedup_keys)
                if len(dedup_keys) < 3 and cur_len + len(pt) <= 290:
                    dedup_keys.insert(0, pk)
                elif (
                    len(dedup_keys) == 3
                    and not any(ak in text_by_key[dedup_keys[-1]] for ak in all_att_kws)
                    and sum(len(text_by_key[k]) for k in dedup_keys[:-1]) + len(pt) <= 285
                ):
                    dedup_keys = [pk, dedup_keys[0], dedup_keys[1]]
                else:
                    break

            # C. 尾句因旧 230 字硬上限被截断、且紧邻下一句恰好点出当前缺失挂接地名时，补齐该收束句
            cur_blob = "\n".join(text_by_key[k] for k in dedup_keys)
            missing_kws = [ak for ak in all_att_kws if ak not in cur_blob]
            if missing_kws and len(dedup_keys) < 3:
                il = idx_by_key.get(dedup_keys[-1], -1)
                if 0 <= il + 1 < len(ordered_keys):
                    nk = ordered_keys[il + 1]
                    nt = text_by_key.get(nk, "")
                    if (
                        nt
                        and _is_consecutive_same_speaker(dedup_keys[-1], nk)
                        and not any(ew in nt for ew in trim_errands)
                        and not any(are_branch_or_duplicate_siblings(ek, text_by_key[ek], nk, nt) for ek in dedup_keys)
                        and any(mk in nt for mk in missing_kws)
                        and len(cur_blob) + len(nt) <= 295
                    ):
                        dedup_keys.append(nk)

            # D. 若该任务仍未覆盖全部挂接地点，而同任务剧本内存在严格超集（或覆盖更多具体聚落/区域层级）的高风物原文段落，则选用该原文段落
            cur_blob = "\n".join(text_by_key[k] for k in dedup_keys)
            cur_cov = covered_nodes(cur_blob, nids)
            cur_spec = specificity_weight(cur_cov)
            if len(cur_cov) < len(nids):
                best_alt_keys: list[str] | None = None
                best_alt_rank: tuple[int, int, int, int] = (cur_spec, len(cur_cov), -999, 0)
                n_ord = len(ordered_keys)
                is_spoken_cur = not all("_SEQ_" in k for k in dedup_keys)
                for idx in range(n_ord):
                    k0 = ordered_keys[idx]
                    if any(tok in k0 for tok in ("_TODO_", "_SYSTEM_", "_QIB_", "_POP_", "_ACCESS_")):
                        continue
                    if is_spoken_cur and "_SEQ_" in k0:
                        continue
                    t0 = text_by_key[k0]
                    if any(ew in t0 for ew in trim_errands) or t0.startswith(DANGLING_OPENERS):
                        continue
                    w_keys = [k0]
                    w_txts = [t0]
                    m_cnt = 1 if macro_by_key.get(k0) else 0
                    for step in (1, 2, 3):
                        if len(w_keys) >= 3 or idx + step >= n_ord:
                            break
                        kn = ordered_keys[idx + step]
                        tn = text_by_key[kn]
                        if not _is_consecutive_same_speaker(w_keys[-1], kn):
                            break
                        if any(ew in tn for ew in trim_errands):
                            break
                        if any(are_branch_or_duplicate_siblings(ek, text_by_key[ek], kn, tn) for ek in w_keys):
                            continue
                        if sum(len(x) for x in w_txts) + len(tn) > 280:
                            break
                        w_keys.append(kn)
                        w_txts.append(tn)
                        if macro_by_key.get(kn):
                            m_cnt += 1

                    cand_blob = "\n".join(w_txts)
                    if len(cand_blob) < 28 or "名为的" in cand_blob or "称为的" in cand_blob:
                        continue
                    cand_cov = covered_nodes(cand_blob, nids)
                    cand_spec = specificity_weight(cand_cov)
                    is_strict_superset = len(cand_cov) > len(cur_cov) and cand_cov.issuperset(cur_cov)
                    has_new_specific = (
                        cand_spec > cur_spec + 1
                        and len(cand_cov) >= len(cur_cov)
                        and any(tier_by_nid.get(x) in ("locality", "zone") for x in (cand_cov - cur_cov))
                    )
                    if not (is_strict_superset or has_new_specific):
                        continue
                    l_pts = 0
                    l_dist = 0
                    for lw, pts in lore_indicators:
                        if lw in cand_blob:
                            l_pts += pts
                            l_dist += 1
                    e_pts = sum(pts for ew, pts in errand_penalties if ew in cand_blob)
                    if l_dist < 2 or l_pts < 5 or e_pts >= 3:
                        continue
                    sc = l_pts - e_pts - m_cnt * 2
                    rank = (cand_spec, len(cand_cov), sc, len(cand_blob))
                    if rank > best_alt_rank:
                        best_alt_rank = rank
                        best_alt_keys = list(w_keys)

                if best_alt_keys is not None:
                    dedup_keys = best_alt_keys

        if dedup_keys != cur_keys:
            entry["lineKeys"] = dedup_keys
            for nid in nids:
                for pe in picked_per_node.get(nid, []):
                    if pe["qid"] == qid:
                        pe["lineKeys"] = list(dedup_keys)
