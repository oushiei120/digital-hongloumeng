#!/usr/bin/env python3
"""
构建可复现的清代异体字检索归一表：data/open_guji_variants.json

仅使用两套公开标准，无任何手工补丁或形近硬并：
  1. OpenCC 标准繁简转换表 (t2s)
  2. open-guji/hanzi 汇总字典 (variants.json 的 directed 表 + never_group.json 负边表)
过滤规则：
  - 跳过 OpenCC t2s 已能直接转换的字符
  - 保护 GB2312 一级常用简体字（3,755 字），绝不将「也/去/找/声/孩/抬」等常用字改写为生僻字
  - 跳过重文号（冫/々/ゝ/ヽ）与 never_group 负边字对
  - 要求同一目标简体字（位于 GB2312 字符集内）至少获得 >= 2 个独立字典来源共识，且无歧义（唯一共识目标）
  - 做一步传递闭包收敛并移除自环

用法：
  python3 scripts/build_variant_table.py --from-dir <包含 og_variants.json 与 og_never_group.json 的目录>
  python3 scripts/build_variant_table.py --fetch
"""
from __future__ import annotations

import argparse
import json
import urllib.request
from pathlib import Path

from opencc import OpenCC

REPO_ROOT = Path(__file__).resolve().parent.parent
OUT_PATH = REPO_ROOT / "data" / "open_guji_variants.json"

VARIANTS_URL = "https://raw.githubusercontent.com/open-guji/hanzi/main/config/variants/variants.json"
NEVER_URL = "https://raw.githubusercontent.com/open-guji/hanzi/main/config/variants/never_group.json"
REPEAT_MARKS = {"冫", "々", "ゝ", "ヽ"}


def is_gb1(ch: str) -> bool:
    """GB2312 一级常用简体字（3,755 字）保护门槛。"""
    if len(ch) != 1:
        return False
    try:
        b = ch.encode("gb2312")
        return len(b) == 2 and 0xB0 <= b[0] <= 0xD7 and 0xA1 <= b[1] <= 0xFE
    except UnicodeEncodeError:
        return False


def is_gb2312(ch: str) -> bool:
    if len(ch) != 1:
        return False
    try:
        b = ch.encode("gb2312")
        return len(b) == 2 and 0xB0 <= b[0] <= 0xF7
    except UnicodeEncodeError:
        return False


def load_inputs(from_dir: Path | None, fetch: bool) -> tuple[dict, dict]:
    if fetch:
        with urllib.request.urlopen(VARIANTS_URL, timeout=30) as r:
            vraw = json.loads(r.read().decode("utf-8"))
        with urllib.request.urlopen(NEVER_URL, timeout=30) as r:
            nraw = json.loads(r.read().decode("utf-8"))
        return vraw, nraw
    if from_dir is None:
        raise ValueError("请指定 --from-dir 或 --fetch")
    vraw = json.loads((from_dir / "og_variants.json").read_text(encoding="utf-8"))
    nraw = json.loads((from_dir / "og_never_group.json").read_text(encoding="utf-8"))
    return vraw, nraw


def build_map(vraw: dict, nraw: dict) -> dict[str, str]:
    t2s = OpenCC("t2s")
    directed = vraw["directed"]

    never_pairs: set[tuple[str, str]] = set()
    for item in nraw.get("pairs", []):
        if isinstance(item, list) and len(item) >= 2:
            never_pairs.add((item[0], item[1]))
            never_pairs.add((item[1], item[0]))

    raw_map: dict[str, str] = {}
    for ch, tgt_dict in directed.items():
        if len(ch) != 1 or ch in REPEAT_MARKS:
            continue
        if t2s.convert(ch) != ch:
            continue
        if is_gb1(ch):
            continue
        tgt_srcs: dict[str, set[str]] = {}
        for tgt, srcs in tgt_dict.items():
            if len(tgt) != 1:
                continue
            st = t2s.convert(tgt)
            if len(st) != 1 or st == ch:
                continue
            if (ch, st) in never_pairs or (ch, tgt) in never_pairs:
                continue
            if not is_gb2312(st):
                continue
            tgt_srcs.setdefault(st, set()).update(srcs)
        good = [st for st, srcs in tgt_srcs.items() if len(srcs) >= 2]
        if len(good) == 1:
            raw_map[ch] = good[0]

    # 传递闭包收敛（保护 GB2312 一级字且不形成自环）
    for _ in range(3):
        next_map = {}
        for k, v in raw_map.items():
            nv = raw_map.get(v, v)
            if nv != k and len(nv) == 1:
                next_map[k] = nv
        raw_map = next_map

    return dict(sorted(raw_map.items(), key=lambda kv: ord(kv[0])))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--from-dir", type=Path, default=None)
    ap.add_argument("--fetch", action="store_true")
    ap.add_argument("--out", type=Path, default=OUT_PATH)
    args = ap.parse_args()

    vraw, nraw = load_inputs(args.from_dir, args.fetch)
    vmap = build_map(vraw, nraw)

    # 基础断言：核心清代异体字都在，常用字与形近字绝不误并
    must_have = {"呌": "叫", "鳯": "凤", "徃": "往", "寳": "宝", "㑹": "会", "囬": "回", "邉": "边"}
    for k, v in must_have.items():
        assert vmap.get(k) == v, f"Missing expected mapping {k} -> {v} (got {vmap.get(k)!r})"
    must_not_have = ["也", "去", "找", "声", "孩", "抬", "曰", "戚", "兜", "冫", "々", "ゝ", "ヽ"]
    for k in must_not_have:
        assert k not in vmap, f"Unexpected unsafe mapping: {k} -> {vmap[k]}"

    payload = {
        "meta": {
            "source_repo": "https://github.com/open-guji/hanzi",
            "source_files": ["config/variants/variants.json", "config/variants/never_group.json"],
            "base_converter": "OpenCC t2s",
            "rules": [
                "skip chars already converted by OpenCC t2s",
                "protect GB2312 Level-1 common Simplified Chinese chars (3,755 chars)",
                "skip repetition marks (冫/々/ゝ/ヽ) and open-guji never_group pairs",
                "require >=2 independent dictionary sources agreeing on a single unambiguous GB2312 target",
                "no manual ad-hoc patches or OCR confusable hacks",
            ],
            "count": len(vmap),
        },
        "map": vmap,
    }
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"[OK] wrote {args.out}: {len(vmap)} consensus variant mappings (assertions passed)")


if __name__ == "__main__":
    main()
