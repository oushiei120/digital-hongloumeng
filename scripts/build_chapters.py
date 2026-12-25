#!/usr/bin/env python3
"""
回目表：每回在各本的起止页与页内位置，写入 data/guji_index.sqlite 的 chapters 表。
build_index.py 会重建整个库，重建后需重跑本脚本（顺序：build_index → build_page_alignment → build_chapters）。

定位方法（method 列）：
  title    在正文里检出「第X回」回目，取回数递增、间隔合理的一串（排除目录页和批语里提到的回数）
  opening  回目未识别时，用子康校本该回开头正文在前后两回之间找最相近的位置
  content  仍未找到时，逐页与校本各回比对，取前后两回之间第一张与该回最相近的页（只定到页）
  manual   据上一回结尾「且听下回分解」、回前批页或内容比对人工指定，见 MANUAL
位置都是 pages.norm_text 里的字序号。结果未逐页对照原图，note 列写明存疑之处。
"""
import glob
import re
import sqlite3
from pathlib import Path

from build_index import PUNCT_RE, norm_char

import os
REPO = Path(os.environ.get("HLM_REPO", str(Path(__file__).resolve().parents[2])))
DB_PATH = Path(__file__).resolve().parent / "data/guji_index.sqlite"
REF_DIR = REPO / "01_庚辰本/文本_子康四校本_2024/正文_按回"

# 各本应有的回（据台账现存回目）
EXPECT = {
    "jiaxu": [*range(1, 9), *range(13, 17), *range(25, 29)],
    # 己卯本第64、67回台账记原缺，影印本收有后人配补的这两回，一并列出并在 note 标明
    "jimao": [*range(1, 21), *range(31, 41), *range(55, 60), *range(61, 71)],
    "gengchen": [n for n in range(1, 81) if n not in (64, 67)],
    "shuxu": [*range(1, 41)],
    "zheng": [23, 24],
    "qixu": [*range(1, 81)],
    "menggao": [*range(1, 121)],
    "jiachen": [*range(1, 81)],
    "chengjia": [*range(1, 121)],
}
# (版本, 回): (起始页, 页内位置, 说明)
MANUAL = {
    ("jimao", 1): (19, 0, "回首残缺，无回目；第17页为护官符夹条，第18页空白"),
    ("jimao", 19): (385, 0, "原书此回无回目；第385页为回目与批语页，正文自第386页「话说贾妃回宫」起"),
    ("jimao", 55): (664, 0, "只存下半回，无回目；第662页为第40回末，第664页起内容与校本第55回相合"),
    ("menggao", 59): (699, 0, "回目误识为「第五十九日」，正文自本页起"),
    ("menggao", 72): (835, 0, "回首「王熙凤恃强羞说病」起页误识未抓出回数"),
    ("menggao", 73): (845, 0, "回目误识为「第七十三田」，正文自本页起"),
    ("menggao", 81): (931, 0, "回首「占旺相四美钓游鱼」起页未题回数"),
    ("menggao", 91): (1027, 0, "回目「纵淫心宝蟾…」行首误识缺回数"),
    ("menggao", 92): (1033, 0, "回目误识为「第九十面」"),
    ("menggao", 95): (1071, 0, "回目误识为「地不九十五四」"),
    ("menggao", 97): (1093, 0, "回目误识为「弟九十乙回」"),
    ("menggao", 101): (1143, 0, "回目误识为「奥一五一回」"),
    ("menggao", 104): (1173, 0, "回目误识为「第百四四」"),
    ("menggao", 111): (1255, 0, "回目「鸳鸯女殉主登太虚」起页未识出回数"),
    ("menggao", 114): (1289, 0, "回目误识为「诗卯十百十四回」"),
    ("jiachen", 20): (609, 0, "回目误识为「第二十凹」，p.608为第十九回末"),
    ("jiachen", 21): (633, 0, "p.632为第二十回尾题页，正文自p.633「第二十一回」起"),
    ("jiachen", 22): (659, 0, "p.658为第二十一回尾题页，正文自p.659「第二十二回」起"),
    ("jiachen", 23): (689, 0, "p.688为第二十二回末，正文自p.689「第二十三回」起"),
    ("jiachen", 24): (715, 0, "p.714为第二十三回尾题页，正文自p.715「第二十四回」起"),
    ("jiachen", 25): (751, 0, "p.750为第二十四回尾题页，正文自p.751「第二十五回」起"),
    ("jiachen", 78): (2601, 0, "回目误识缺「七」字，正文自p.2601起"),
    ("chengjia", 92): (2508, 0, "回目误识为「第九十二山」，p.2507为第九十一回尾题页"),
}
NOTES = {
    ("gengchen", 18): "原书第17、18回未分回，此为据校本回首正文取的近似位置",
    ("jimao", 18): "原书第17、18回未分回，此为据校本回首正文取的近似位置",
    ("jimao", 64): "台账记此回原缺，影印本有回目，应为后人配补，待对照原页",
    ("jimao", 67): "台账记此回原缺，应为后人配补；回目误识，第949页有「石头记第六十七回终」题记，待对照原页",
    ("shuxu", 18): "本书分回处与校本不同：校本第18回开头的内容在第515–528页，本书仍属第17回",
    ("jiachen", 18): "本书分回处与校本不同：校本第18回开头的内容在p.529–535，本书p.537起才题「第十八回」",
    ("jiachen", 80): "第2695页有「以下據蒙古王府本石頭記補」注记",
    ("chengjia", 18): "本书分回处与校本不同：校本第18回开头的内容在p.491–496，本书p.498起才题「第十八回」",
}
DIGITS = {c: i for i, c in enumerate("〇一二三四五六七八九")}


def cn_num(s):
    s = s.replace("零", "〇").replace("廿", "二十").replace("卅", "三十")
    if s == "十":
        return 10
    if "百" in s:
        a, _, b = s.partition("百")
        if a not in ("一", ""):
            return None
        if not b:
            return 100
        if b.startswith("〇"):
            b = b[1:]
            return 100 + DIGITS[b] if len(b) == 1 and b in DIGITS else None
        if b == "十":
            return 110
        if len(b) == 1 and b in DIGITS and DIGITS[b] >= 1:
            return 100 + DIGITS[b]
        sub = cn_num(b)
        return 100 + sub if sub is not None else None
    m = re.fullmatch(r"([一二三四五六七八九])?十([一二三四五六七八九])?", s)
    if m:
        return (DIGITS[m.group(1)] if m.group(1) else 1) * 10 + (DIGITS[m.group(2)] if m.group(2) else 0)
    if len(s) == 2 and all(c in DIGITS and DIGITS[c] >= 1 for c in s):
        return DIGITS[s[0]] * 10 + DIGITS[s[1]]
    return DIGITS.get(s) if len(s) == 1 else None


def norm(s):
    return "".join(norm_char(ch) for ch in s if not PUNCT_RE.match(ch))


def ref_opening(n, length=40):
    files = glob.glob(str(REF_DIR / f"{n:02d}*"))
    return norm(Path(files[0]).read_text(encoding="utf-8"))[:length] if files else ""


_REF = {}


def ref_grams():
    """子康校本各回正文的三字组。"""
    if not _REF:
        for f in sorted(glob.glob(str(REF_DIR / "[0-9][0-9]*"))):
            n = int(Path(f).name[:2])
            if n and n not in _REF:
                t = norm(Path(f).read_text(encoding="utf-8"))
                _REF[n] = {t[i:i + 3] for i in range(len(t) - 2)}
    return _REF


def detect_titles(pages):
    """pages: [(页, 正文)]。返回 {回: (页, 页内位置)}。"""
    cands, base = [], 0
    pat = r"(?:第|弟)([一二三四五六七八九十百廿卅〇零]{1,5})回"
    for pno, text in pages:
        if len({m.group(1) for m in re.finditer(pat, text)}) >= 3:
            continue                                   # 一页里出现三个以上不同回数的是目录页
        for m in re.finditer(pat, text):
            n = cn_num(m.group(1))
            tail = text[m.end():m.end() + 8]
            if text[m.end():m.end() + 1] in ("终", "评", "至", "内", "前", "后", "页") or re.match(r"(?:第|弟).{0,6}页", tail):     # 回末题记、评语页、分册目录、版心页眉、批语里提到的回数
                continue
            if n and n <= 120:
                cands.append((base + m.start(), pno, m.start(), n))
        base += len(text)
    best = [(1, -1)] * len(cands)
    for i, (pos, _, _, n) in enumerate(cands):
        for j in range(i):
            if cands[j][3] < n and pos - cands[j][0] >= 750 * (n - cands[j][3]) and best[j][0] + 1 > best[i][0]:
                best[i] = (best[j][0] + 1, j)
    out, i = {}, max(range(len(cands)), key=lambda k: best[k][0]) if cands else -1
    while i >= 0:
        _, pno, off, n = cands[i]
        out[n] = (pno, 0 if off < 30 else off)      # 回目在页首的标题行里，整页归本回
        i = best[i][1]
    return out


def build():
    con = sqlite3.connect(str(DB_PATH))
    con.executescript("""
    DROP TABLE IF EXISTS chapters;
    CREATE TABLE chapters (
        ed_id TEXT, chapter INTEGER, start_page INTEGER, start_char INTEGER,
        end_page INTEGER, end_char INTEGER, method TEXT, note TEXT,
        PRIMARY KEY (ed_id, chapter)
    );""")
    for ed, expect in EXPECT.items():
        pages = con.execute("SELECT page_no, norm_text FROM pages WHERE ed_id=? ORDER BY page_no", (ed,)).fetchall()
        text_of = dict(pages)
        order = [p for p, _ in pages]
        full = "".join(t for _, t in pages)
        base, b = {}, 0
        for p, t in pages:
            base[p] = b
            b += len(t)

        def locate(pos):
            p = max((q for q in order if base[q] <= pos), default=order[0])
            return p, pos - base[p]

        found = {n: (p, off, "title") for n, (p, off) in detect_titles(pages).items()}
        for (e, n), (p, off, _) in MANUAL.items():
            if e == ed:
                found[n] = (p, off, "manual")
        for n in expect:                                  # 回目未识别的，用校本回首正文补找
            if n in found:
                continue
            head = ref_opening(n)
            grams = {head[i:i + 2] for i in range(len(head) - 1)}
            prev = max((k for k in found if k < n), default=None)
            nxt = min((k for k in found if k > n), default=None)
            lo = base[found[prev][0]] + found[prev][1] if prev else 0
            hi = base[found[nxt][0]] + found[nxt][1] if nxt else len(full)
            score = lambda i: len(grams & {full[j:j + 2] for j in range(i, i + 50)})
            pos = max(range(lo, max(lo + 1, hi - 40), 3), key=score, default=lo)
            if grams and score(pos) / len(grams) >= 0.4:
                p, off = locate(pos)
                if off < 60 and re.search("石头记|卷之", text_of[p][:off]):   # 前面是没认对的回目行，整页归本回
                    off = 0
                found[n] = (p, off, "opening")
        ref = ref_grams()
        for n in expect:                                  # 仍未找到的，逐页与校本比对
            if n in found or n not in ref:
                continue
            prev = max((k for k in found if k < n), default=None)
            nxt = min((k for k in found if k > n), default=None)
            for p in order:
                if (prev and p <= found[prev][0]) or (nxt and p >= found[nxt][0]):
                    continue
                grams = {text_of[p][i:i + 3] for i in range(len(text_of[p]) - 2)}
                if len(grams) >= 60 and max(ref, key=lambda k: len(grams & ref[k])) == n and len(grams & ref[n]) / len(grams) >= 0.3:
                    found[n] = (p, 0, "content")
                    break
        for n, (p, off, how) in list(found.items()):      # 回目前一页若是回前批页，起点前移到该页
            i = order.index(p) - 1
            while i > 0 and len(text_of[order[i]]) < 3:   # 跳过空白页
                i -= 1
            if off == 0 and i >= 0:
                prev_text = text_of[order[i]]
                if "石头记" in prev_text[:12] and not re.search(r"(?:第|弟)[一二三四五六七八九十百廿卅〇零]{1,5}回", prev_text[:40]):
                    found[n] = (order[i], 0, how)

        nums = sorted(found)
        rows = []
        for k, n in enumerate(nums):
            p, off, how = found[n]
            if k + 1 < len(nums):
                np_, noff, _ = found[nums[k + 1]]
                end = locate(base[np_] + noff - 1) if base[np_] + noff > 0 else (p, off)
            else:
                end = (order[-1], max(0, len(text_of[order[-1]]) - 1))
            note = NOTES.get((ed, n)) or (MANUAL[(ed, n)][2] if (ed, n) in MANUAL else "")
            if n not in expect and not note:
                note = "不在台账现存回目内，待核"
            rows.append((ed, n, p, off, end[0], end[1], how, note))
        con.executemany("INSERT INTO chapters VALUES (?,?,?,?,?,?,?,?)", rows)
        missing = [n for n in expect if n not in found]
        by = {h: sum(r[6] == h for r in rows) for h in ("title", "opening", "content", "manual")}
        print(f"[{ed}] 应有 {len(expect)} 回 | 定出 {len(expect) - len(missing)} {by} | 未定出 {missing} | 台账外 {[n for n in nums if n not in expect]}")
    con.commit()
    check(con)
    con.close()


def check(con):
    """逐页核对：每页正文与子康校本哪一回最相近，是否就是回目表划给它的那一回。"""
    ref = ref_grams()
    print("\n逐页核对（校本为近似参照；批语页、配补页与校本不相近的不计）")
    for ed in EXPECT:
        rows = con.execute("SELECT chapter, start_page, start_char, end_page FROM chapters WHERE ed_id=? ORDER BY chapter", (ed,)).fetchall()
        ok = n_checked = 0
        wrong = []
        for pno, text in con.execute("SELECT page_no, norm_text FROM pages WHERE ed_id=? ORDER BY page_no", (ed,)):
            grams = {text[i:i + 3] for i in range(len(text) - 2)}
            if len(grams) < 60:
                continue
            best = max(ref, key=lambda n: len(grams & ref[n]))
            if len(grams & ref[best]) / len(grams) < 0.3:
                continue
            mine = [ch for ch, sp, sc, ep in rows if (sp < pno or (sp == pno and sc < len(text) / 2)) and pno <= ep]
            mine = mine[-1] if mine else None
            n_checked += 1
            if mine == best:
                ok += 1
            else:
                wrong.append((pno, mine, best))
        print(f"  [{ed}] 可核对 {n_checked} 页 | 一致 {ok} | 不一致 {len(wrong)}: {wrong[:12]}")


if __name__ == "__main__":
    build()
