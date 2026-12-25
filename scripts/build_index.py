#!/usr/bin/env python3
"""
构建后端私有检索库 data/guji_index.sqlite（不暴露原始 OCR JSON）
- 读取已完成看典 v2 OCR 的古籍目录（当前 5 部 3,807 页，后续新增抄本重跑本脚本即可自动纳入）
- 执行单字框 IoU 去重 + 古籍从右至左竖列几何重排 + 天头眉批/版心剥离
- 存储紧凑压缩的页面单字流与像素坐标（前端无法下载原始 JSON，后端仅按检索命中切片返回 #xywh）
"""
import json
import os
import re
import sqlite3
import statistics
import time
import zlib
from pathlib import Path

import fitz
from opencc import OpenCC

import os
REPO = Path(os.environ.get("HLM_REPO", str(Path(__file__).resolve().parents[2])))
HERE = Path(__file__).resolve().parent
DATA_DIR = HERE / "data"
DB_PATH = DATA_DIR / "guji_index.sqlite"

T2S = OpenCC("t2s")

VARIANT_TABLE_PATH = HERE.parent / "data" / "open_guji_variants.json"
VARIANT_DICT: dict[str, str] = json.loads(VARIANT_TABLE_PATH.read_text(encoding="utf-8"))["map"]
VARIANT_MAP = str.maketrans(VARIANT_DICT)

REPEAT_MARKS = {"冫", "々", "ゝ", "ヽ"}
PUNCT_RE = re.compile(r"[\s，。、；：？！“”‘’「」『』﹃﹄（）()\[\]【】《》〈〉—…·.,:;?!\"'`~\\/\-*&^%$#@+=<>|〇○uoc]")

# 各版本经逐页核验的「100% 纯清代古籍原叶」起止区间（物理剔除现代封面、版权页、俞平伯/冯其庸/胡适等现代序跋与电子书尾页）
PURE_ANCIENT_RANGES = {
    "jiaxu":    (11, 499),   # 剔除 p1-10 现代扉页/重印说明/胡适缘起，及 p500-519 胡适现代跋文与尾页
    "jimao":    (17, 1012),  # 剔除 p1-16 现代版权页/冯其庸现代序/整理凡例，及 p1013 尾页
    "gengchen": (2, 956),    # 剔除 p1 民国廿二年题记，保留 p2-956 纯清代庚辰钞本原叶
    "shuxu":    (4, 1245),   # 剔除 p1-3 中华书局现代封面扉页，及 p1246 尾页（p4 起即乾隆五十四年舒元炜原序）
    "zheng":    (11, 72),    # 剔除 p1-10 书目文献社版权页/俞平伯代序，及 p73 尾页
    "qixu":     (9, 1603),   # 剔除 p1-8 现代封面/版权页/1975出版说明，及 p1604 尾页（p9起即戚蓼生原序与目录）
    "menggao":  (3, 1366),   # 剔除 p1-2 封面黑页，及 p1367-1370 现代跋文与尾页（p3起即原书总目与百廿回正文）
    "jiachen":  (3, 2695),   # 剔除 p1 现代封面、p2 空白页与 p2696 电子书尾页（p3 起为乾隆甲辰梦觉主人原序，p2695 末注「以下據蒙古王府本石頭記補」）
    "chengjia": (24, 3257),  # 剔除 p1 现代扉页、p2-23 鲁迅《中国小说史略》现代附页与 p3258 空白末页（p24 起为乾隆辛亥程伟元序、高鹗叙、绣像及百廿回正文）
}

# 全部 11 部本地主要古籍底本配置（全部纳入 IIIF 书架，有 OCR 的自动建立单字坐标索引）
EDITIONS_CATALOG = [
    ("jiaxu",   "HLM044", "甲戌本",       "乾隆甲戌脂砚斋重评石头记",       "存16回（1–8、13–16、25–28）", "03_古籍底本/甲戌本/扫描/[影印][黑白]石头记(甲戌本).pdf",             "03_古籍底本/甲戌本/OCR"),
    ("jimao",   "HLM045", "己卯本",       "乾隆己卯脂砚斋重评石头记",       "存41回又两半回",               "03_古籍底本/己卯本/扫描/脂砚斋重评石头记[己卯本].pdf",               "03_古籍底本/己卯本/OCR"),
    ("gengchen","HLM001", "庚辰本",       "乾隆庚辰脂砚斋重评石头记·再造善本","存78回（1–80回，缺64、67）",  "01_庚辰本/扫描/石头记庚辰本（红楼梦）再造善本.pdf",                 "01_庚辰本/OCR"),
    ("shuxu",   "HLM049", "舒序本",       "乾隆五十四年舒元炜序钞本",       "存40回（1–40回）",             "03_古籍底本/舒序本/扫描/古本小说丛刊—红楼梦(舒元炜序本).pdf",       "03_古籍底本/舒序本/OCR"),
    ("zheng",   "HLM052", "郑藏本",       "郑振铎藏清抄残本石头记",         "存2回（23–24回）",             "03_古籍底本/郑藏本/扫描/郑振铎藏残本红楼梦.pdf",                   "03_古籍底本/郑藏本/OCR"),
    ("qixu",    "HLM047", "戚序本",       "戚蓼生序本石头记（1975影印）",   "存80回（1–80回）",             "03_古籍底本/戚序本/扫描/人民文学影印《戚蓼生序本石头记》1975.pdf",   "03_古籍底本/戚序本/OCR"),
    ("menggao", "HLM050", "杨藏本·梦稿本","乾隆抄本百廿回红楼梦稿",         "存120回（1–120回）",           "03_古籍底本/杨藏本_梦稿本/扫描/《红楼梦稿》本（杨继震藏本、全抄本）.pdf","03_古籍底本/杨藏本_梦稿本/OCR"),
    ("jiachen", "HLM051", "甲辰本",       "乾隆甲辰梦觉主人序本石头记",     "存80回（1–80回）",             "03_古籍底本/甲辰本/扫描/甲辰本（梦觉主人序本）石头记.pdf",           "03_古籍底本/甲辰本/OCR"),
    ("chengjia","HLM053", "程甲本",       "乾隆辛亥萃文书屋木活字原刻影印", "存120回（1–120回）",           "03_古籍底本/程甲本/扫描/紅樓夢_程甲本_萃文書屋原版.pdf",             "03_古籍底本/程甲本/OCR"),
    ("liecang", "HLM048", "列藏本",       "圣彼得堡藏抄本石头记",           "存78回（1–80回，缺5、6）",     "03_古籍底本/列藏本/扫描/曹雪芹：石头记(列藏本·新版).pdf",           "03_古籍底本/列藏本/OCR"),
    ("mengfu",  "HLM046", "蒙府本",       "蒙古王府藏抄本石头记",           "存120回（1–120回）",           "03_古籍底本/蒙府本/扫描/蒙古王府本石头记.pdf",                     "03_古籍底本/蒙府本/OCR"),
    ("chengyi", "HLM054", "程乙本·仓石本","乾隆五十七年萃文书屋活字本影印", "存120回（1–120回）",           "03_古籍底本/程乙本_仓石本/扫描/程乙本红楼梦(仓石本).pdf",           "03_古籍底本/程乙本_仓石本/OCR"),
]


def norm_char(ch: str) -> str:
    return T2S.convert(ch).translate(VARIANT_MAP)


def box_iou(a: list[int], b: list[int]) -> float:
    ix0, iy0 = max(a[0], b[0]), max(a[1], b[1])
    ix1, iy1 = min(a[2], b[2]), min(a[3], b[3])
    iw, ih = max(0, ix1 - ix0), max(0, iy1 - iy0)
    inter = iw * ih
    if inter == 0:
        return 0.0
    area_a = max(1, (a[2] - a[0]) * (a[3] - a[1]))
    area_b = max(1, (b[2] - b[0]) * (b[3] - b[1]))
    return inter / min(area_a, area_b)


def dedup_and_sort_vertical(raw_items: list[tuple[str, list[int], float]]) -> list[tuple[str, list[int]]]:
    if not raw_items:
        return []
    by_conf = sorted(raw_items, key=lambda x: -x[2])
    kept = []
    for ch, box, conf in by_conf:
        if any(box_iou(box, k[1]) > 0.62 for k in kept):
            continue
        kept.append((ch, box))

    widths = [max(1, b[2] - b[0]) for _, b in kept]
    med_w = statistics.median(widths) if widths else 50.0
    col_thresh = med_w * 0.62

    pts = [(((b[0] + b[2]) * 0.5), ((b[1] + b[3]) * 0.5), ch, b) for ch, b in kept]
    pts.sort(key=lambda x: -x[0])

    cols = []
    col_means = []
    for pt in pts:
        placed = False
        for ci in range(max(0, len(cols) - 2), len(cols)):
            if abs(pt[0] - col_means[ci]) <= col_thresh:
                cols[ci].append(pt)
                col_means[ci] = sum(p[0] for p in cols[ci]) / len(cols[ci])
                placed = True
                break
        if not placed:
            cols.append([pt])
            col_means.append(pt[0])

    cols_sorted = sorted(cols, key=lambda c: -sum(p[0] for p in c) / len(c))
    ordered = []
    for c in cols_sorted:
        c.sort(key=lambda p: p[1])
        for _, _, ch, b in c:
            ordered.append((ch, b))
    return ordered


def build_db():
    t0 = time.time()
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    tmp_db = DB_PATH.with_suffix(".tmp.sqlite")
    if tmp_db.exists():
        tmp_db.unlink()

    con = sqlite3.connect(str(tmp_db))
    con.execute("PRAGMA journal_mode=OFF")
    con.execute("PRAGMA synchronous=OFF")

    con.executescript("""
    CREATE TABLE editions (
        ed_id TEXT PRIMARY KEY,
        sort_order INTEGER,
        material_id TEXT,
        short_name TEXT,
        full_title TEXT,
        coverage TEXT,
        pdf_rel TEXT,
        ocr_rel TEXT,
        total_pages INTEGER,
        ocr_pages INTEGER,
        sample_w INTEGER,
        sample_h INTEGER
    );
    CREATE TABLE pages (
        ed_id TEXT,
        page_no INTEGER,
        img_w INTEGER,
        img_h INTEGER,
        banxin TEXT,
        norm_text TEXT,
        orig_text TEXT,
        boxes_z BLOB,
        PRIMARY KEY (ed_id, page_no)
    );
    CREATE INDEX idx_pages_ed ON pages(ed_id);
    """)

    total_indexed_pages = 0
    total_indexed_chars = 0

    for order_i, (ed_id, mid, sname, ftitle, cov, pdf_rel, ocr_rel) in enumerate(EDITIONS_CATALOG):
        pdf_p = REPO / pdf_rel
        ocr_d = REPO / ocr_rel
        total_pages = 0
        sample_w, sample_h = 1696, 2400
        if pdf_p.exists():
            doc = fitz.open(str(pdf_p))
            total_pages = len(doc)
            if total_pages > 0:
                r0 = doc[min(10, total_pages - 1)].rect
                sc = min(220.0 / 72.0, 2400.0 / max(r0.width, r0.height, 1.0))
                sample_w = int(round(r0.width * sc))
                sample_h = int(round(r0.height * sc))
            doc.close()

        ocr_cnt = 0
        if ocr_d.exists():
            rows_batch = []
            for f in sorted(ocr_d.glob("page_*.json")):
                if f.name.startswith("._"):
                    continue
                m = re.match(r"^page_(\d+)\.json$", f.name)
                if not m:
                    continue
                pno = int(m.group(1))
                if ed_id in PURE_ANCIENT_RANGES:
                    s_p, e_p = PURE_ANCIENT_RANGES[ed_id]
                    if pno < s_p or pno > e_p:
                        continue
                d = json.loads(f.read_text(encoding="utf-8"))
                chars = d.get("chars", [])
                coors = d.get("coors", [])
                probs = d.get("char_probs", [1.0] * len(chars))
                is_small = d.get("is_small_char", [False] * len(chars))
                lcls = d.get("layout_classes", [0] * len(chars))
                W, H = int(d.get("Width", sample_w)), int(d.get("Height", sample_h))

                rd = d.get("raw_data", {}) or {}
                main_y_top = 0
                body_layouts = [
                    ly["position"] for ly in (rd.get("layout") or [])
                    if ly.get("classes") == 0 and isinstance(ly.get("position"), list) and len(ly["position"]) == 4
                    and (ly["position"][3] - ly["position"][1]) > H * 0.42
                ]
                if body_layouts:
                    main_y_top = min(pos[1] for pos in body_layouts) - 18

                banxin_chars = []
                raw_main = []
                for idx, ch in enumerate(chars):
                    if idx < len(lcls) and lcls[idx] == 1:
                        banxin_chars.append(ch)
                        continue
                    box = coors[idx]
                    if main_y_top > 0 and box[3] <= main_y_top:
                        continue
                    if idx < len(is_small) and is_small[idx]:
                        continue
                    pr = probs[idx] if idx < len(probs) else 1.0
                    raw_main.append((ch, box, pr))

                ordered_main = dedup_and_sort_vertical(raw_main)
                norm_list = []
                orig_list = []
                box_list = []
                prev_nc = ""
                for ch, box in ordered_main:
                    if PUNCT_RE.match(ch):
                        continue
                    if ch in REPEAT_MARKS and prev_nc:
                        nc = prev_nc
                    else:
                        nc = norm_char(ch)
                    if len(nc) == 1 and not PUNCT_RE.match(nc):
                        norm_list.append(nc)
                        orig_list.append(ch)
                        # 存储 xywh (x, y, w, h)
                        x0, y0, x1, y1 = box
                        box_list.append([int(x0), int(y0), max(2, int(x1 - x0)), max(2, int(y1 - y0))])
                        prev_nc = nc

                boxes_blob = zlib.compress(json.dumps(box_list, separators=(",", ":")).encode("ascii"), level=6)
                rows_batch.append((
                    ed_id, pno, W, H,
                    "".join(banxin_chars)[:24],
                    "".join(norm_list),
                    "".join(orig_list),
                    boxes_blob,
                ))
                ocr_cnt += 1
                total_indexed_pages += 1
                total_indexed_chars += len(norm_list)

            con.executemany("INSERT INTO pages VALUES (?,?,?,?,?,?,?,?)", rows_batch)

        con.execute(
            "INSERT INTO editions VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
            (ed_id, order_i, mid, sname, ftitle, cov, pdf_rel, ocr_rel, total_pages, ocr_cnt, sample_w, sample_h),
        )
        print(f"  [{ed_id:8s}] {sname:10s} | PDF总页={total_pages:4d} | 已入库OCR页={ocr_cnt:4d}", flush=True)

    con.commit()
    con.close()
    os.replace(tmp_db, DB_PATH)
    sz_mb = DB_PATH.stat().st_size / 1024 / 1024
    print(f"\n[DONE] 私有索引构建完成：{DB_PATH} ({sz_mb:.2f} MB) | 共 {total_indexed_pages} 页 / {total_indexed_chars:,} 字 | 耗时 {time.time()-t0:.1f}s")


if __name__ == "__main__":
    build_db()
