# -*- coding: utf-8 -*-
"""任务对白说话人真实身份判定器（基于 0b0000 .luab 字节码、Quest.exd 监听表与本任务演员表）。

判定优先级：
1. 台词自身携带的客户端括号署名 `(-姓名-)`（排除 `(-？？？？-)` 未知占位与 2.0 镜头控制码 `(-K-)`）；
2. 客户端 `.luab` 场景脚本中 `CreateCharacter` / `BindCharacter` / `BindObject` 显式绑定的 `Script{Instruction}` 演员；
3. 客户端 `Quest.exd` 监听表（`QuestListenerParams`）与 `.luab` `OnSceneNNNNN` 的约束单调对齐场景触发演员（`R(2)`）；
4. 本任务实际参与的 `ENpcResident` 集合（`Issuer{Start}`、`Target{End}`、`Script{Arg}`、`Level` 绑定与监听表）内的唯一英文名匹配；
5. 同一任务内同 `SpeakerToken` 在其他已确认场景中的唯一演员传播；
6. 具名角色（非编号通用词）在标志性角色表或全表 `ENpcResident` 精确全名唯一译名命中；
7. 仍无法确认真实身份的（如过场动画画外音/未具名群演），保留客户端标准未知署名（中日韩 `？？？？`，英德法 `????`），绝不跨资料片拼凑同名通用词 NPC。
"""

from __future__ import annotations

import re
import struct
from pathlib import Path

from client_text import ADJECTIVE_ENDINGS, FastExdSqPack, read_cells, read_file

LUA_OPCODES = [
    "MOVE", "LOADK", "LOADBOOL", "LOADNIL", "GETUPVAL", "GETGLOBAL", "GETTABLE",
    "SETGLOBAL", "SETUPVAL", "SETTABLE", "NEWTABLE", "SELF", "ADD", "SUB", "MUL",
    "DIV", "MOD", "POW", "UNM", "NOT", "LEN", "CONCAT", "JMP", "EQ", "LT", "LE",
    "TEST", "TESTSET", "CALL", "TAILCALL", "RETURN", "FORLOOP", "FORPREP", "TFORLOOP",
    "SETLIST", "CLOSE", "CLOSURE", "VARARG",
]

UNKNOWN_SPEAKER_I18N: dict[str, str] = {
    "zh-CN": "？？？？",
    "ja": "？？？？",
    "ko": "？？？？",
    "en": "????",
    "de": "????",
    "fr": "????",
}

NON_SPEAKER_TOKENS = frozenset({
    "SEQ", "TODO", "SYSTEM", "QIB", "BALLOON", "POP", "ACCESS",
})

# 客户端开发期日语罗马音/拼写异体代号 -> 正式英文 ENpcResident 名归一化代号
DEV_TOKEN_ALIASES: dict[str, str] = {
    "AWAHEEN": "AHEWANN",
    "TSUNAGITOMESHIMONO": "OVERMIND",
}


def normalize_token(text: str) -> str:
    return re.sub(r"[^A-Z0-9]", "", text.upper())


def extract_quest_speaker_token(line_key: str, qcode: str = "") -> str:
    """从客户端行键提取说话人代号，兼容 2.0 过场动画 `TEXT_<CODE>_<6位序号>_<SPEAKER>` 格式。"""
    if not line_key.startswith("TEXT_"):
        return ""
    if qcode:
        prefix = f"TEXT_{qcode.upper()}_"
        rem = line_key[len(prefix) :] if line_key.upper().startswith(prefix) else ""
        parts = rem.split("_") if rem else line_key.split("_")[3:]
    else:
        raw_parts = line_key.split("_")
        if len(raw_parts) < 5:
            return ""
        parts = raw_parts[3:]
    if not parts:
        return ""
    tok = parts[0].upper()
    if tok.isdigit() and len(parts) >= 2 and re.search(r"[A-Z]", parts[1], re.I):
        tok = parts[1].upper()
    if not tok or tok.isdigit() or tok in NON_SPEAKER_TOKENS or re.fullmatch(r"[QA]\d+", tok):
        return ""
    return tok


def parse_inline_speaker(raw_line: str) -> tuple[str | None, str]:
    """提取行首 `(-说话人-)`：若为 `(-K-)` 等单字母控制标记则剥离但不作说话人；若为 `(-？？？？-)` 则剥离并返回未知标记 `''`。"""
    m = re.match(r"^\(-([^-]{1,48})-\)\s*", raw_line)
    if not m:
        return None, raw_line
    tag = m.group(1).strip()
    rest = raw_line[m.end() :].strip()
    if re.fullmatch(r"[A-Za-z]", tag):
        return None, rest
    if set(tag).issubset({"?", "？", " ", "・", "·"}):
        return "", rest
    return tag, rest


class QuestScriptBinaryPack:
    """只读 0b0000 `game_script/quest/*/*.luab` 解包器（支持 ffxiv 与 ex1..ex5）。"""

    def __init__(self, sqpack_dir: Path) -> None:
        self.sqpack_dir = sqpack_dir
        self.entries: dict[int, tuple[Path, int]] = {}
        self.fps: dict[Path, object] = {}
        for sub in ("ffxiv", "ex1", "ex2", "ex3", "ex4", "ex5"):
            cat = "0b0000" if sub == "ffxiv" else f"0b0{sub[-1]}00"
            idx_p = sqpack_dir / sub / f"{cat}.win32.index"
            if not idx_p.is_file():
                continue
            buf = idx_p.read_bytes()
            seg_off, seg_sz = struct.unpack_from("<II", buf, 0x408)
            for pos in range(seg_off, seg_off + seg_sz, 16):
                h64, data = struct.unpack_from("<QI", buf, pos)
                dat_num = (data & 0x0E) >> 1
                foff = (data & 0xFFFFFFF0) << 3
                dat_p = sqpack_dir / sub / f"{cat}.win32.dat{dat_num}"
                self.entries[h64] = (dat_p, foff)

    def close(self) -> None:
        for fp in self.fps.values():
            try:
                fp.close()  # type: ignore[attr-defined]
            except Exception:
                pass
        self.fps.clear()

    def read_luab(self, qcode: str) -> bytes:
        import zlib

        sub = qcode.rsplit("_", 1)[-1][:3]
        vpath = f"game_script/quest/{sub}/{qcode}.luab"
        h64 = FastExdSqPack.hash_vpath(vpath)
        hit = self.entries.get(h64)
        if not hit:
            return b""
        dat_p, off = hit
        fp = self.fps.get(dat_p)
        if fp is None:
            fp = dat_p.open("rb")
            self.fps[dat_p] = fp
        fp.seek(off)  # type: ignore[attr-defined]
        hdr_sz, _ftype, raw_sz, _, _, num_blocks = struct.unpack("<IIIIIH", fp.read(22))  # type: ignore[attr-defined]
        fp.seek(off + 24)  # type: ignore[attr-defined]
        blocks = [struct.unpack("<IHH", fp.read(8)) for _ in range(num_blocks)]  # type: ignore[attr-defined]
        out = bytearray()
        for boff, _, _ in blocks:
            fp.seek(off + hdr_sz + boff)  # type: ignore[attr-defined]
            _bsz, _, csz, usz = struct.unpack("<IIII", fp.read(16))  # type: ignore[attr-defined]
            if csz < 32000:
                out.extend(zlib.decompress(fp.read(csz), -15))  # type: ignore[attr-defined]
            else:
                out.extend(fp.read(usz))  # type: ignore[attr-defined]
        return bytes(out[:raw_sz])


def _parse_lua51_protos(raw: bytes) -> list[dict]:
    idx = raw.find(b"\x1bLuaQ")
    if idx < 0:
        return []
    buf = raw[idx:]
    pos = 12
    protos: list[dict] = []

    def r_int() -> int:
        nonlocal pos
        v = struct.unpack_from("<I", buf, pos)[0]
        pos += 4
        return v

    def r_str() -> str:
        nonlocal pos
        sz = struct.unpack_from("<I", buf, pos)[0]
        pos += 4
        if sz == 0:
            return ""
        s = buf[pos : pos + sz - 1].decode("utf-8", errors="replace")
        pos += sz
        return s

    def r_proto() -> dict:
        nonlocal pos
        _src = r_str()
        pos += 8 + 4
        ncode = r_int()
        code = list(struct.unpack_from(f"<{ncode}I", buf, pos))
        pos += 4 * ncode
        nk = r_int()
        consts: list[object] = []
        for _ in range(nk):
            kt = buf[pos]
            pos += 1
            if kt == 0:
                consts.append(None)
            elif kt == 1:
                consts.append(bool(buf[pos]))
                pos += 1
            elif kt == 3:
                v = struct.unpack_from("<d", buf, pos)[0]
                pos += 8
                consts.append(int(v) if v == int(v) else v)
            elif kt == 4:
                consts.append(r_str())
        np = r_int()
        children = [r_proto() for _ in range(np)]
        nlineinfo = r_int()
        pos += 4 * nlineinfo
        nlocvars = r_int()
        for _ in range(nlocvars):
            r_str()
            pos += 8
        nupvals = r_int()
        for _ in range(nupvals):
            r_str()
        p = {"code": code, "consts": consts, "children": children}
        protos.append(p)
        return p

    try:
        r_proto()
    except Exception:
        return []
    return protos


class QuestSpeakerResolver:
    """结合客户端二进制剧本与演员表，确定性还原每句任务对白的五语说话人。"""

    def __init__(
        self,
        *,
        cn_sqpack_dir: Path,
        global_sqpack_dir: Path | None,
        enpc_i18n: dict[str, dict[str, str]],
        eobj_ids: set[str],
        bnpc_ids: set[str],
        level_by_id: dict[str, list[str]],
        lv_cols: dict[str, int],
        q_cols: dict[str, int],
        iconic_fallback: dict[str, dict[str, str]],
        locales: tuple[str, ...],
    ) -> None:
        self.enpc_i18n = enpc_i18n
        self.eobj_ids = eobj_ids
        self.bnpc_ids = bnpc_ids
        self.level_obj: dict[str, str] = {}
        obj_col = lv_cols.get("Object", -1)
        if obj_col >= 0:
            for lid, row in level_by_id.items():
                if len(row) > obj_col and row[obj_col]:
                    self.level_obj[lid] = row[obj_col]
        self.q_cols = q_cols
        self.iconic_fallback = iconic_fallback
        self.locales = locales
        self.script_pack = QuestScriptBinaryPack(cn_sqpack_dir)
        self.raw_quest_exd = self._load_raw_quest_exd(cn_sqpack_dir)
        self.gl_exd = FastExdSqPack(global_sqpack_dir) if (global_sqpack_dir and global_sqpack_dir.is_dir()) else None
        self._de_attr_cache: dict[tuple[int, int], str] = {}
        self._de_enpc_cache: dict[str, str] = {}
        if self.gl_exd is not None:
            self._preload_german_attributive()

        # 精确英文全名唯一索引：仅当全表所有同名 ENpc 的中文译名完全一致（或英文大写专名去掉揭示前“的”字泛称后完全一致）时才允许全表精确匹配
        en_groups: dict[str, list[str]] = {}
        en_is_proper: dict[str, bool] = {}
        for eid in sorted(enpc_i18n.keys(), key=lambda x: (int(x) if x.isdigit() else 0, x)):
            raw_en = enpc_i18n[eid].get("en", "").strip()
            en_v = normalize_token(raw_en)
            zh_v = enpc_i18n[eid].get("zh-CN", "").strip()
            if len(en_v) >= 3 and zh_v:
                is_prop = bool(raw_en[:1].isupper())
                en_groups.setdefault(en_v, []).append(eid)
                en_is_proper[en_v] = en_is_proper.get(en_v, False) or is_prop
                words = [normalize_token(w) for w in raw_en.split() if normalize_token(w)]
                if len(words) >= 3:
                    fl_v = words[0] + words[-1]
                    if len(fl_v) >= 8:
                        en_groups.setdefault(fl_v, []).append(eid)
                        en_is_proper[fl_v] = en_is_proper.get(fl_v, False) or is_prop
        self.unanimous_exact_en_to_eid: dict[str, str] = {}
        for en_v, eids in en_groups.items():
            zh_set = {enpc_i18n[e].get("zh-CN", "").strip() for e in eids}
            if len(zh_set) == 1:
                self.unanimous_exact_en_to_eid[en_v] = eids[0]
            elif en_is_proper.get(en_v):
                proper_eids = [e for e in eids if "的" not in enpc_i18n[e].get("zh-CN", "")]
                if proper_eids and len({enpc_i18n[e].get("zh-CN", "").strip() for e in proper_eids}) == 1:
                    self.unanimous_exact_en_to_eid[en_v] = proper_eids[0]

    def close(self) -> None:
        self.script_pack.close()
        if self.gl_exd is not None:
            self.gl_exd.close()

    @staticmethod
    def _load_raw_quest_exd(cn_sqpack_dir: Path) -> dict[int, bytes]:
        pack = FastExdSqPack(cn_sqpack_dir)
        try:
            head = read_file(pack, "exd/Quest.exh")
            fixed, ncols, npages = struct.unpack_from(">HHH", head, 6)
            pages = [struct.unpack_from(">II", head, 0x20 + 4 * ncols + 8 * i) for i in range(npages)]
            out: dict[int, bytes] = {}
            for first, _cnt in pages:
                page = read_file(pack, f"exd/Quest_{first}_chs.exd")
                dsz = struct.unpack_from(">I", page, 8)[0]
                for at in range(0x20, 0x20 + dsz, 8):
                    rid, roff = struct.unpack_from(">II", page, at)
                    out[rid] = page[roff + 6 : roff + 6 + fixed]
            return out
        finally:
            pack.close()

    def _preload_german_attributive(self) -> None:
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
                            self._de_attr_cache[(rid, col_i)] = page[beg:end].decode("utf-8", errors="replace")
        except Exception:
            self._de_attr_cache.clear()

    def format_enpc_i18n(self, eid: str) -> dict[str, str]:
        raw = self.enpc_i18n.get(eid, {})
        out: dict[str, str] = {}
        for loc in self.locales:
            val = raw.get(loc, "")
            if loc == "de" and ("[" in val) and self.gl_exd is not None and self._de_attr_cache and eid.isdigit():
                if eid not in self._de_enpc_cache:
                    try:
                        from quest_sestring import decode_quest_sestring

                        cells = read_cells(self.gl_exd, "ENpcResident", "de", int(eid))
                        # 说话人名牌采用无冠词主格（强变化词尾第 38 行，第一格 case=1，不加不定冠词 ein/eine）
                        col_de = 4 * 1 + 4 + int(cells[6])
                        de_raw, _ = decode_quest_sestring(cells[0], "de", _inline=True)
                        n_end = self._de_attr_cache.get((26 + int(cells[1]), col_de), "")
                        de_txt = de_raw.replace("[p]", n_end) if "[p]" in de_raw else de_raw + n_end
                        de_txt = de_txt.replace("[a]", self._de_attr_cache.get((ADJECTIVE_ENDINGS[5], col_de), ""))
                        inflected = de_txt.strip()
                        if inflected:
                            inflected = inflected[0].upper() + inflected[1:]
                        self._de_enpc_cache[eid] = inflected
                    except Exception:
                        self._de_enpc_cache[eid] = re.sub(r"\[[A-Za-z]+\]", "", val).strip()
                val = self._de_enpc_cache[eid]
            else:
                val = re.sub(r"\[[A-Za-z]+\]", "", val).strip()
            out[loc] = val
        return out

    def _resolve_arg_entity(self, arg_val: str) -> tuple[str, str]:
        if not arg_val or arg_val == "0":
            return ("", "")
        if arg_val in self.enpc_i18n:
            return ("enpc", arg_val)
        if arg_val in self.eobj_ids:
            return ("eobj", arg_val)
        if arg_val in self.level_obj:
            obj = self.level_obj[arg_val]
            if obj in self.enpc_i18n:
                return ("enpc", obj)
            if obj in self.eobj_ids:
                return ("eobj", obj)
            if obj in self.bnpc_ids:
                return ("bnpc", obj)
        if arg_val in self.bnpc_ids:
            return ("bnpc", arg_val)
        return ("", "")

    def _trace_scene_proto(
        self,
        proto: dict,
        script_map: dict[str, tuple[str, str]],
    ) -> tuple[list[str], dict[str, str], set[str]]:
        r2_talks: list[str] = []
        bound_talks: dict[str, str] = {}
        all_str_consts: set[str] = set()

        def walk(p: dict) -> None:
            consts = p["consts"]
            for c in consts:
                if isinstance(c, str):
                    all_str_consts.add(c)
            code = p["code"]
            regs: dict[int, tuple[str, str] | str] = {2: "R2_TRIGGER"}
            n = len(code)
            i = 0

            def kconst(val: int) -> object:
                if val >= 256 and (val - 256) < len(consts):
                    return consts[val - 256]
                return None

            while i < n:
                ins = code[i]
                op = LUA_OPCODES[ins & 0x3F]
                a = (ins >> 6) & 0xFF
                c = (ins >> 14) & 0x1FF
                b = (ins >> 23) & 0x1FF
                if op == "MOVE":
                    if b in regs:
                        regs[a] = regs[b]
                    else:
                        regs.pop(a, None)
                elif op in ("LOADK", "LOADBOOL", "GETUPVAL", "GETGLOBAL", "NEWTABLE"):
                    regs.pop(a, None)
                elif op == "LOADNIL":
                    for r_nil in range(a, b + 1):
                        regs.pop(r_nil, None)
                elif op == "CALL":
                    for r_clob in range(a, a + 4):
                        regs.pop(r_clob, None)
                elif op == "GETTABLE":
                    kc = kconst(c)
                    if b == 0 and isinstance(kc, str):
                        regs[a] = f"SELF.{kc}"
                    else:
                        regs.pop(a, None)
                elif op == "SELF":
                    method = kconst(c)
                    target_reg = b
                    call_i = None
                    for j in range(i + 1, min(n, i + 12)):
                        ins_j = code[j]
                        if LUA_OPCODES[ins_j & 0x3F] == "CALL" and ((ins_j >> 6) & 0xFF) == a:
                            call_i = j
                            break
                        op_j = LUA_OPCODES[ins_j & 0x3F]
                        aj = (ins_j >> 6) & 0xFF
                        cj = (ins_j >> 14) & 0x1FF
                        bj = (ins_j >> 23) & 0x1FF
                        if op_j == "MOVE":
                            if bj in regs:
                                regs[aj] = regs[bj]
                        elif op_j == "GETTABLE" and bj == 0:
                            kcj = kconst(cj)
                            if isinstance(kcj, str):
                                regs[aj] = f"SELF.{kcj}"
                    if call_i is not None:
                        if method in ("CreateCharacter", "BindCharacter", "BindObject"):
                            arg1 = regs.get(a + 2)
                            if isinstance(arg1, str) and arg1.startswith("SELF."):
                                svar = arg1[5:]
                                if svar in script_map and script_map[svar][1]:
                                    regs[a] = script_map[svar]
                                else:
                                    regs.pop(a, None)
                            i = call_i + 1
                            continue
                        if method in ("Talk", "Balloon", "NpcTalk"):
                            spk_ent = regs.get(target_reg)
                            for r_arg in range(a + 2, a + 8):
                                aval = regs.get(r_arg)
                                if isinstance(aval, str) and aval.startswith("SELF.TEXT_"):
                                    tkey = aval[5:]
                                    if isinstance(spk_ent, tuple) and spk_ent[0] == "enpc":
                                        bound_talks[tkey] = spk_ent[1]
                                    elif spk_ent == "R2_TRIGGER":
                                        r2_talks.append(tkey)
                            for r_clob in range(a, a + 4):
                                regs.pop(r_clob, None)
                            i = call_i + 1
                            continue
                i += 1
            for ch in p["children"]:
                walk(ch)

        walk(proto)
        return r2_talks, bound_talks, all_str_consts

    def _enpc_matches_token(self, eid: str, tok: str) -> bool:
        if not tok:
            return False
        en_n = normalize_token(self.enpc_i18n.get(eid, {}).get("en", ""))
        if not en_n:
            return False
        clean_t = re.sub(r"\d+$", "", tok)
        alias_t = DEV_TOKEN_ALIASES.get(clean_t, DEV_TOKEN_ALIASES.get(tok, ""))
        for ct_cand in (tok, clean_t, alias_t):
            if not ct_cand:
                continue
            if en_n == ct_cand:
                return True
            if len(ct_cand) >= 4 and len(en_n) >= 4 and (
                en_n.startswith(ct_cand) or ct_cand.startswith(en_n) or en_n in ct_cand or ct_cand in en_n
            ):
                return True
        return False

    def analyze_quest(self, qid: str, qcode: str, qrow: list[str]) -> dict:
        issuer_col = self.q_cols.get("Issuer{Start}", 40)
        target_col = self.q_cols.get("Target{End}", 43)
        issuer_ent = self._resolve_arg_entity(qrow[issuer_col] if issuer_col < len(qrow) else "")
        target_ent = self._resolve_arg_entity(qrow[target_col] if target_col < len(qrow) else "")

        script_map: dict[str, tuple[str, str]] = {}
        quest_enpc_pool: list[str] = []
        for ent in (issuer_ent, target_ent):
            if ent[0] == "enpc" and ent[1] not in quest_enpc_pool:
                quest_enpc_pool.append(ent[1])
        for k in range(50):
            ic = self.q_cols.get(f"Script{{Instruction}}[{k}]", -1)
            ac = self.q_cols.get(f"Script{{Arg}}[{k}]", -1)
            if 0 <= ic < len(qrow) and 0 <= ac < len(qrow) and qrow[ic]:
                ent = self._resolve_arg_entity(qrow[ac])
                script_map[qrow[ic]] = ent
                if ent[0] == "enpc" and ent[1] not in quest_enpc_pool:
                    quest_enpc_pool.append(ent[1])

        listeners: list[tuple[str, str, int, int, int]] = []
        qdata = self.raw_quest_exd.get(int(qid), b"")
        if len(qdata) >= 0x194 + 20:
            for k in range(64):
                off = 0x194 + 20 * k
                if off + 20 > len(qdata):
                    break
                chunk = qdata[off : off + 20]
                lid = struct.unpack_from(">I", chunk, 0)[0]
                if lid == 0:
                    break
                b10, b11, b14 = chunk[10], chunk[11], chunk[14]
                ent = self._resolve_arg_entity(str(lid))
                if ent[0] == "enpc" and ent[1] not in quest_enpc_pool:
                    quest_enpc_pool.append(ent[1])
                listeners.append((ent[0], ent[1], b10, b11, b14))

        bound_line_to_eid: dict[str, str] = {}
        r2_line_to_eid: dict[str, str] = {}
        scene_tok_eids: dict[str, set[str]] = {}

        luab_bytes = self.script_pack.read_luab(qcode)
        protos = _parse_lua51_protos(luab_bytes) if luab_bytes else []
        reg_proto = next(
            (p for p in protos if any(isinstance(c, str) and c.startswith("OnScene") for c in p["consts"])),
            None,
        )
        scene_protos: dict[int, dict] = {}
        if reg_proto is not None:
            last_cl = None
            for ins in reg_proto["code"]:
                op = LUA_OPCODES[ins & 0x3F]
                bx = (ins >> 14) & 0x3FFFF
                b = (ins >> 23) & 0x1FF
                if op == "CLOSURE":
                    last_cl = bx
                elif op == "SETTABLE" and last_cl is not None:
                    if b >= 256 and (b - 256) < len(reg_proto["consts"]):
                        kn = reg_proto["consts"][b - 256]
                        if isinstance(kn, str) and kn.startswith("OnScene") and kn[7:].isdigit():
                            if last_cl < len(reg_proto["children"]):
                                scene_protos[int(kn[7:])] = reg_proto["children"][last_cl]
                    last_cl = None

        scenes_info: dict[int, dict] = {}
        for sidx, sp in sorted(scene_protos.items()):
            r2_tks, b_tks, sconsts = self._trace_scene_proto(sp, script_map)
            for tk, eid in b_tks.items():
                bound_line_to_eid[tk] = eid
                stok = extract_quest_speaker_token(tk, qcode)
                if stok:
                    scene_tok_eids.setdefault(stok, set()).add(eid)
            scenes_info[sidx] = {
                "ncode": len(sp["code"]),
                "r2": r2_tks,
                "toks": [t for t in (extract_quest_speaker_token(x, qcode) for x in r2_tks) if t],
                "offer": "QuestOffer" in sconsts,
                "accept": "QuestAccepted" in sconsts,
                "reward": "QuestReward" in sconsts or "QuestCompleted" in sconsts,
                "trade_open": "NpcTrade" in sconsts or "SetNpcTradeItem" in sconsts,
                "trade_close": "CancelNpcTrade" in sconsts,
                "sys": "SystemTalk" in sconsts,
                "bnpc": "IsBattleNpcOwner" in sconsts or "IsBattleNpcTriggerOwner" in sconsts,
                "cut": ("PlayCutScene" in sconsts or "BeginCutScene" in sconsts) and not r2_tks and "QuestReward" not in sconsts,
                "gate": ("IsQuestEffect" in sconsts or "YesNo" in sconsts) and len(sp["code"]) <= 45,
                "empty": len(sp["code"]) <= 4 and not r2_tks,
            }

        # 锚定接取场景（OnScene00000 / OnScene00001）到 Issuer{Start}
        anchored: dict[int, str] = {}
        ordered_sidxs = sorted(scenes_info.keys())
        if 0 in scenes_info and scenes_info[0]["offer"]:
            if issuer_ent[0] == "enpc":
                anchored[0] = issuer_ent[1]
            if 1 in scenes_info and (
                scenes_info[1]["accept"]
                or (not scenes_info[0]["r2"] and not scenes_info[1]["trade_open"] and (
                    scenes_info[1]["empty"]
                    or (issuer_ent[0] == "enpc" and any(self._enpc_matches_token(issuer_ent[1], t) for t in scenes_info[1]["toks"]))
                    or len(ordered_sidxs) > len(listeners) + 1
                ))
            ):
                if issuer_ent[0] == "enpc":
                    anchored[1] = issuer_ent[1]

        has_legacy_99 = 99 in scenes_info and scenes_info[99]["empty"] and 100 in scenes_info
        rem_sidxs = [s for s in ordered_sidxs if s not in anchored and not (has_legacy_99 and s == 99)]

        # 约束单调动态规划：将 listeners[0..M-1] 对齐到 rem_sidxs[0..K-1]
        m_len = len(listeners)
        k_len = len(rem_sidxs)
        if m_len > 0 and k_len > 0:
            NEG_INF = -10**9

            def score_1(li: int, si: int) -> int:
                kind, eid, b10, _b11, _b14 = listeners[li]
                sc = scenes_info[rem_sidxs[si]]
                if kind == "enpc":
                    pts = 5
                    if sc["sys"] or sc["bnpc"]:
                        return -120
                    if sc["trade_open"]:
                        pts -= 35
                    if sc["reward"] and (b10 == 255 or (target_ent[0] == "enpc" and eid == target_ent[1])):
                        pts += 55
                    if any(self._enpc_matches_token(eid, t) for t in sc["toks"]):
                        pts += 45
                    elif sc["r2"]:
                        pts += 8
                    return pts
                if sc["r2"]:
                    return -150
                return 25 if (sc["sys"] or sc["bnpc"] or sc["empty"] or sc["cut"]) else 5

            def score_2(li: int, si: int) -> int:
                kind, eid, b10, _b11, b14 = listeners[li]
                sa = scenes_info[rem_sidxs[si]]
                sb = scenes_info[rem_sidxs[si + 1]]
                if kind == "enpc":
                    if sa["sys"] or sa["bnpc"] or sb["sys"] or sb["bnpc"]:
                        return -150
                    pts = -35
                    if sa["trade_open"] and (sb["r2"] or sb["trade_close"] or sb["reward"]):
                        pts = 70
                    elif sa["gate"] and sb["r2"]:
                        pts = 55
                    elif (sa["r2"] or sa["cut"]) and (sb["cut"] or (sb["reward"] and b10 == 255)):
                        pts = 55
                    elif b14 in (8, 9, 13, 19, 25):
                        pts = 45
                    if any(self._enpc_matches_token(eid, t) for t in sa["toks"] + sb["toks"]):
                        pts += 45
                    return pts
                if sa["r2"] or sb["r2"]:
                    return -200
                if sa["empty"] and (sb["sys"] or sb["bnpc"] or sb["cut"] or sb["empty"] or sb["ncode"] == 18):
                    return 45
                return -20

            dp = [[NEG_INF] * (k_len + 1) for _ in range(m_len + 1)]
            choice: list[list[int]] = [[0] * (k_len + 1) for _ in range(m_len + 1)]
            dp[0][0] = 0
            for li in range(m_len):
                allow_zero = has_legacy_99 and listeners[li][0] != "enpc"
                for si in range(k_len + 1):
                    cur_v = dp[li][si]
                    if cur_v <= NEG_INF // 2:
                        continue
                    if allow_zero and cur_v > dp[li + 1][si]:
                        dp[li + 1][si] = cur_v
                        choice[li + 1][si] = 0
                    if si < k_len:
                        v1 = cur_v + score_1(li, si)
                        if v1 > dp[li + 1][si + 1]:
                            dp[li + 1][si + 1] = v1
                            choice[li + 1][si + 1] = 1
                    if si + 1 < k_len:
                        v2 = cur_v + score_2(li, si)
                        if v2 > dp[li + 1][si + 2]:
                            dp[li + 1][si + 2] = v2
                            choice[li + 1][si + 2] = 2

            best_end_si = -1
            best_end_v = NEG_INF
            for end_si in range(k_len + 1):
                if dp[m_len][end_si] <= NEG_INF // 2:
                    continue
                if all(scenes_info[rem_sidxs[x]]["empty"] for x in range(end_si, k_len)):
                    if dp[m_len][end_si] > best_end_v:
                        best_end_v = dp[m_len][end_si]
                        best_end_si = end_si

            if best_end_si >= 0:
                cur_si = best_end_si
                for li in range(m_len - 1, -1, -1):
                    step = choice[li + 1][cur_si]
                    cur_si -= step
                    kind, eid, _, _, _ = listeners[li]
                    if kind == "enpc" and step > 0:
                        for off in range(step):
                            anchored[rem_sidxs[cur_si + off]] = eid

        for sidx, eid in anchored.items():
            for tk in scenes_info[sidx]["r2"]:
                r2_line_to_eid[tk] = eid
                stok = extract_quest_speaker_token(tk, qcode)
                if stok:
                    scene_tok_eids.setdefault(stok, set()).add(eid)

        return {
            "qcode": qcode,
            "pool": quest_enpc_pool,
            "bound": bound_line_to_eid,
            "r2": r2_line_to_eid,
            "tok_eids": scene_tok_eids,
        }

    def resolve_line_speaker(
        self,
        analysis: dict,
        line_key: str,
        journal_i18n: dict[str, str],
    ) -> dict[str, str]:
        qcode = analysis["qcode"]
        if "_SEQ_" in line_key:
            return {loc: journal_i18n.get(loc, "Journal") for loc in self.locales}

        # 1. `.luab` 显式 CreateCharacter / BindCharacter 绑定
        if line_key in analysis["bound"]:
            return self.format_enpc_i18n(analysis["bound"][line_key])

        tok = extract_quest_speaker_token(line_key, qcode)
        clean_tok = re.sub(r"\d+$", "", tok) if tok else ""

        # 2. `QuestListenerParams` <-> `OnScene` 对齐的触发演员 R(2)
        if line_key in analysis["r2"]:
            r2_eid = analysis["r2"][line_key]
            if not tok or self._enpc_matches_token(r2_eid, tok):
                return self.format_enpc_i18n(r2_eid)
            other_pool_hits = [
                eid
                for eid in analysis["pool"]
                if eid != r2_eid and self._enpc_matches_token(eid, tok)
            ]
            if other_pool_hits and len({self.enpc_i18n[e].get("zh-CN", "") for e in other_pool_hits}) == 1:
                return self.format_enpc_i18n(other_pool_hits[0])
            if not re.search(r"\d{4,5}[A-Z]?$", tok):
                for cand_tok in ([tok, clean_tok] if clean_tok != tok else [tok]):
                    if cand_tok in self.iconic_fallback:
                        base = self.iconic_fallback[cand_tok]
                        return {loc: base.get(loc) or base["en"] for loc in self.locales}
            return self.format_enpc_i18n(r2_eid)

        if not tok:
            return {loc: UNKNOWN_SPEAKER_I18N.get(loc, "????") for loc in self.locales}
        alias_tok = DEV_TOKEN_ALIASES.get(clean_tok, DEV_TOKEN_ALIASES.get(tok, ""))
        cand_toks = [t for t in dict.fromkeys((tok, clean_tok, alias_tok)) if t]

        # 3. 本任务演员表内按英文名唯一匹配
        for cand_tok in cand_toks:
            exact_hits = [
                eid
                for eid in analysis["pool"]
                if normalize_token(self.enpc_i18n.get(eid, {}).get("en", "")) == cand_tok
            ]
            if exact_hits and len({self.enpc_i18n[e].get("zh-CN", "") for e in exact_hits}) == 1:
                return self.format_enpc_i18n(exact_hits[0])

        # 4. 同一任务内该 Token 在其他已确认 `.luab` 场景中的唯一演员传播
        if tok in analysis["tok_eids"]:
            eids = sorted(analysis["tok_eids"][tok], key=int)
            if len({self.enpc_i18n[e].get("zh-CN", "") for e in eids}) == 1:
                return self.format_enpc_i18n(eids[0])

        # 5. 本任务演员表内前缀/包含唯一匹配
        for cand_tok in cand_toks:
            if len(cand_tok) < 4:
                continue
            sub_hits = [eid for eid in analysis["pool"] if self._enpc_matches_token(eid, cand_tok)]
            if sub_hits and len({self.enpc_i18n[e].get("zh-CN", "") for e in sub_hits}) == 1:
                return self.format_enpc_i18n(sub_hits[0])

        # 6. 仅非任务编号的具名角色代号允许查标志性角色表或全表精确全名唯一译名
        is_numbered_generic = bool(re.search(r"\d{4,5}[A-Z]?$", tok))
        if not is_numbered_generic:
            for cand_tok in cand_toks:
                if cand_tok in self.iconic_fallback:
                    base = self.iconic_fallback[cand_tok]
                    return {loc: base.get(loc) or base["en"] for loc in self.locales}
                if cand_tok in self.unanimous_exact_en_to_eid:
                    return self.format_enpc_i18n(self.unanimous_exact_en_to_eid[cand_tok])

        # 7. 无法确认真实身份：保留客户端未知占位，绝不跨任务编造同名通用词 NPC
        return {loc: UNKNOWN_SPEAKER_I18N.get(loc, "????") for loc in self.locales}
