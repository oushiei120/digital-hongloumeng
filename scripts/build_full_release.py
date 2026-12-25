#!/usr/bin/env python3
"""
构建《红楼梦》多版本影印检索与引证系统 v1.0 全量纯静态发布包（9 部核心版本 / 12,630 页 / 581 回）：
- 公共编号体系：严格使用 001–009（与论文表 1 及 &eds=1-9 对应），不暴露任何内部台账编号（HLMxxx）或本机私有路径。
- 分片静态架构（零后台服务）：
    data/core_meta.json                # 轻量元数据 + 581 回目 + OpenCC/open-guji 双表归一字典
    data/text/{ed_id}.json             # 9 本各自纯文本检索分片（按勾选按需/并行加载，gzip 后合计 ~7.9 MB）
    data/boxes/{ed_id}/ch_{NNN}.json   # 按（版本, 回次）分片的单字像素框（命中后按需加载）
    data/align/ch_{NNN}.json           # 按回次分片的 segments 与 alignments（L3 反向拉齐按需加载）
    data/cite_config.json              # 全量 9 本引用配置（pub_id 001–009，全页公开）
    data/editions_metadata.json        # 精简核验版底本说明（仅保留藏馆、类型、回数、行款、配补与影印页序）
    data/bibframe.jsonld               # BIBFRAME 2.0 基础子集 + Dublin Core + 核验 Wikidata 藏馆关联
    guji/iiif/3/{ed_id}/manifest.json  # 9 套完整 IIIF Presentation API 3.0 清单（含 structures / provider / CNE / BCP-47）
    guji/iiif/3/collection.json        # 全 9 本总集合清单
"""
from __future__ import annotations

import argparse
import json
import os
import sqlite3
import zlib
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

from opencc import OpenCC

REPO = Path(os.environ.get("HLM_REPO", str(Path(__file__).resolve().parents[2])))
SRC_DIR = REPO / "04_古籍IIIF检索台"
DB_PATH = SRC_DIR / "data/guji_index.sqlite"
OUT_DIR = Path(__file__).resolve().parents[1]

PUBLIC_SITE = os.environ.get("PUBLIC_SITE", "https://digitalhongloumeng.com/").rstrip("/") + "/"
COS_BASE = os.environ.get("COS_BASE", "https://dhhongloumeng-1314383219.cos.ap-guangzhou.myqcloud.com/guji").rstrip("/")
PUBLIC_IIIF_BASE = os.environ.get("PUBLIC_IIIF_BASE", COS_BASE).rstrip("/")
RIGHTS_URI = "http://rightsstatements.org/vocab/CNE/1.0/"

VARIANT_TABLE_PATH = OUT_DIR / "data/open_guji_variants.json"
VARIANT_DICT: dict[str, str] = json.loads(VARIANT_TABLE_PATH.read_text(encoding="utf-8"))["map"]
T2S = OpenCC("t2s")
try:
    T2JP = OpenCC("t2jp")
except Exception:
    T2JP = None

# 日本常用新字体 -> 简体/检索字补充映射（避免仅依靠 t2jp 漏掉常见日文教育汉字异形）
SHINJITAI_EXTRA = {
    "仮": "假", "栄": "荣", "観": "观", "実": "实", "処": "处", "児": "儿", "姫": "姬",
    "満": "满", "様": "样", "変": "变", "経": "经", "読": "读", "訳": "译", "顔": "颜",
    "頭": "头", "類": "类", "顕": "显", "驚": "惊", "験": "验", "聴": "听", "声": "声",
    "旧": "旧", "仏": "佛", "縁": "缘", "艶": "艳", "応": "应", "桜": "樱", "価": "价",
    "禍": "祸", "懐": "怀", "楽": "乐", "勧": "劝", "歓": "欢", "帰": "归", "気": "气",
    "戯": "戏", "拠": "据", "挙": "举", "郷": "乡", "暁": "晓", "勲": "勋", "芸": "艺",
    "撃": "击", "倹": "俭", "剣": "剑", "険": "险", "圏": "圈", "検": "检", "権": "权",
    "献": "献", "厳": "严", "広": "广", "国": "国", "黒": "黑", "済": "济", "斎": "斋",
    "剤": "剂", "雑": "杂", "惨": "惨", "桟": "栈", "蚕": "蚕", "讃": "赞", "残": "残",
    "糸": "丝", "視": "视", "歯": "齿", "湿": "湿", "写": "写", "釈": "释", "寿": "寿",
    "収": "收", "従": "从", "渋": "涩", "獣": "兽", "縦": "纵", "粛": "肃", "緒": "绪",
    "諸": "诸", "叙": "叙", "奨": "奖", "将": "将", "焼": "烧", "称": "称", "証": "证",
    "乗": "乘", "剰": "剩", "壌": "壤", "条": "条", "浄": "净", "畳": "叠", "穣": "穰",
    "譲": "让", "醸": "酿", "触": "触", "寝": "寝", "慎": "慎", "尽": "尽", "図": "图",
    "粋": "粹", "酔": "醉", "随": "随", "髄": "髓", "数": "数", "枢": "枢", "瀬": "濑",
    "静": "静", "斉": "齐", "摂": "摄", "窃": "窃", "専": "专", "戦": "战", "浅": "浅",
    "潜": "潜", "繊": "纤", "銭": "钱", "禅": "禅", "曽": "曾", "双": "双", "壮": "壮",
    "捜": "搜", "挿": "插", "争": "争", "痩": "瘦", "荘": "庄", "装": "装", "騒": "骚",
    "増": "增", "臓": "脏", "蔵": "藏", "続": "续", "堕": "堕", "体": "体", "対": "对",
    "帯": "带", "滞": "滞", "台": "台", "滝": "泷", "択": "择", "沢": "泽", "単": "单",
    "嘆": "叹", "団": "团", "断": "断", "弾": "弹", "遅": "迟", "昼": "昼", "鋳": "铸",
    "庁": "厅", "徴": "征", "懲": "惩", "鎮": "镇", "塚": "冢", "逓": "递", "鉄": "铁",
    "点": "点", "転": "转", "伝": "传", "灯": "灯", "当": "当", "党": "党", "盗": "盗",
    "闘": "斗", "徳": "德", "独": "独", "縄": "绳", "弐": "贰", "悩": "恼", "脳": "脑",
    "覇": "霸", "拝": "拜", "廃": "废", "売": "卖", "麦": "麦", "発": "发", "髪": "发",
    "抜": "拔", "晩": "晚", "蛮": "蛮", "浜": "滨", "賓": "宾", "頻": "频", "瓶": "瓶",
    "払": "拂", "併": "并", "塀": "屏", "餅": "饼", "辺": "边", "舗": "铺", "穂": "穗",
    "宝": "宝", "褒": "褒", "豊": "丰", "翻": "翻", "毎": "每", "万": "万", "黙": "默",
    "麺": "面", "戻": "戾", "薬": "药", "与": "与", "予": "予", "余": "余", "誉": "誉",
    "揺": "摇", "謡": "谣", "来": "来", "頼": "赖", "乱": "乱", "覧": "览", "略": "略",
    "竜": "龙", "両": "两", "猟": "猎", "緑": "绿", "涙": "泪", "塁": "垒", "励": "励",
    "礼": "礼", "隷": "隶", "霊": "灵", "齢": "龄", "暦": "历", "歴": "历", "恋": "恋",
    "練": "练", "錬": "炼", "炉": "炉", "労": "劳", "楼": "楼", "禄": "禄", "録": "录",
}

# 经核验的 9 部核心公开版本（公共编号 001–009 与论文表 1 及 &eds=1-9 严格一致）
CORE_EDITIONS: list[dict] = [
    {
        "pub_id": "001", "ed_id": "jiaxu",
        "names": {"zh-Hans": "甲戌本", "zh-Hant": "甲戌本", "ja": "甲戌本", "en": "Jiaxu MS"},
        "short": {"zh-Hans": "甲戌", "zh-Hant": "甲戌", "ja": "甲戌", "en": "Jiaxu"},
        "title_full": {"zh-Hans": "脂砚斋重评石头记（甲戌抄阅再评本）", "zh-Hant": "脂硯齋重評石頭記（甲戌抄閱再評本）", "ja": "脂硯斎重評石頭記（甲戌抄閲再評本）", "en": "Zhiyanzhai's Re-annotated Story of the Stone (Jiaxu MS)"},
        "version_type": {"zh-Hans": "清代写本（过录本）", "zh-Hant": "清代寫本（過錄本）", "ja": "清代写本（過録本）", "en": "Qing manuscript transcript"},
        "line_layout": {"zh-Hans": "半叶12行，行18字；原件朱墨两色（本影印件为黑白二值图，无法区分朱墨）；存双行夹批、眉批、侧批、回前/回后总批及卷首《凡例》", "zh-Hant": "半葉12行，行18字；原件朱墨兩色（本影印件為黑白二值圖，無法區分朱墨）；存雙行夾批、眉批、側批、回前/回後總批及卷首《凡例》", "ja": "半葉12行、行18字。原本は朱墨二色（本影印はモノクロ二値のため朱墨判別不可）。双行夾批・眉批・側批・総批・巻首『凡例』を存す", "en": "12 lines/half-folio, 18 chars/line; B&W facsimile cannot distinguish original vermilion/black ink; extensive Zhiyanzhai notes"},
        "extant": {"zh-Hans": "存 16 回（第 1–8、13–16、25–28 回，4 册）", "zh-Hant": "存 16 回（第 1–8、13–16、25–28 回，4 冊）", "ja": "現存 16 回（第 1–8・13–16・25–28 回、4 冊）", "en": "16 chapters (Chs. 1–8, 13–16, 25–28; 4 fascicles)"},
        "date": {"zh-Hans": "题记乾隆十九年甲戌（1754）；现存为乾隆年间过录本", "zh-Hant": "題記乾隆十九年甲戌（1754）；現存為乾隆年間過錄本", "ja": "乾隆19年甲戌（1754）題記。現存本は乾隆年間の過録本", "en": "Colophon dated 1754 (Qianlong 19); extant copy is a Qianlong transcript"},
        "lineage": {"zh-Hans": "早期脂评抄本系统", "zh-Hant": "早期脂評抄本系統", "ja": "早期脂評鈔本系統", "en": "Early Zhiyanzhai manuscript lineage"},
        "interp": {"zh-Hans": "现存 16 回非后人整回配补", "zh-Hant": "現存 16 回非後人整回配補", "ja": "現存 16 回に後人の整回補配なし", "en": "No later whole-chapter interpolations in extant 16 chapters"},
        "prov": {"zh-Hans": "清代刘铨福旧藏 → 民国胡适购藏（曾寄康奈尔大学图书馆） → 2005 年入藏上海博物馆", "zh-Hant": "清代劉銓福舊藏 → 民國胡適購藏（曾寄康奈爾大學圖書館） → 2005 年入藏上海博物館", "ja": "清・劉銓福旧蔵 → 民国・胡適購入（コーネル大学図書館寄託） → 2005 年上海博物館収蔵", "en": "Liu Quanfu → Hu Shi (deposited at Cornell Univ. Library) → acquired by Shanghai Museum (2005)"},
        "repo": {"zh-Hans": "上海博物馆", "zh-Hant": "上海博物館", "ja": "上海博物館", "en": "Shanghai Museum"},
        "providers": [{"id": "https://www.wikidata.org/entity/Q1051293", "zh-Hans": "上海博物馆", "zh-Hant": "上海博物館", "ja": "上海博物館", "en": "Shanghai Museum"}],
        "facsimile": {"zh-Hans": "黑白二值全本影印（原 PDF 519 页），剔除现代扉页及胡适跋文（p.1–10、500–519）后，纳入 p.11–499 共 489 页影印图（全 16 回完整入检）", "zh-Hant": "黑白二值全本影印（原 PDF 519 頁），剔除現代扉頁及胡適跋文（p.1–10、500–519）後，納入 p.11–499 共 489 頁影印圖（全 16 回完整入檢）", "ja": "モノクロ二値全本影印（元 PDF 519 頁）から現代扉・胡適跋文（p.1–10・500–519）を除外し、p.11–499 の計 489 画像を収録・索引化済", "en": "B&W facsimile (519 PDF pp.); excluding modern front/back matter (p.1–10, 500–519), all 489 digitized pages (p.11–499, 16 chs.) are indexed and published"},
        "ref_fac": {"zh-Hans": "1961 台北商务印书馆（胡适藏本）；1975 上海人民出版社；2005 沈阳出版社", "zh-Hant": "1961 台北商務印書館（胡適藏本）；1975 上海人民出版社；2005 瀋陽出版社", "ja": "1961 台北商務印書館；1975 上海人民出版社；2005 瀋陽出版社", "en": "Commercial Press Taipei (1961); Shanghai People's Publishing House (1975); Shenyang Publishing House (2005)"},
        "notes": {"zh-Hans": "第一回存“至脂砚斋甲戌抄阅再评”题记；学界对其是否最接近最初定稿及过录年代存在不同见解。原书叶码（a/b 面）尚待逐叶核对，当前页序按影印 PDF 顺序标注。", "zh-Hant": "第一回存「至脂硯齋甲戌抄閱再評」題記；學界對其是否最接近最初定稿及過錄年代存在不同見解。原書葉碼（a/b 面）尚待逐葉核對，當前頁序按影印 PDF 順序標註。", "ja": "第1回に「至脂硯齋甲戌抄閱再評」の題記を存す。過録年代や初稿との距離には諸説あり。原本の葉番号（a/b面）は未校合のため、現在は影印 PDF 頁順で表示。", "en": "Features the famous 1754 colophon in Ch. 1. Scholarly views differ on its transcription date. Labels reflect facsimile PDF page sequence rather than verified original folio (a/b) numbers."},
        "date_short": {"zh-Hans": "题记 1754（乾隆甲戌）", "zh-Hant": "題記 1754（乾隆甲戌）", "ja": "1754年題記（乾隆甲戌）", "en": "Colophon 1754"},
        "lineage_short": {"zh-Hans": "早期脂本（16 回）", "zh-Hant": "早期脂本（16 回）", "ja": "早期脂本（16 回）", "en": "Early Zhiyanzhai (16 chs.)"},
        "first_leaf_hint": 11,
        "pure_range_label": "p.11–499",
        "total_pdf_pages": 519,
    },
    {
        "pub_id": "002", "ed_id": "jimao",
        "names": {"zh-Hans": "己卯本", "zh-Hant": "己卯本", "ja": "己卯本", "en": "Jimao MS"},
        "short": {"zh-Hans": "己卯", "zh-Hant": "己卯", "ja": "己卯", "en": "Jimao"},
        "title_full": {"zh-Hans": "脂砚斋重评石头记（己卯冬月定本）", "zh-Hant": "脂硯齋重評石頭記（己卯冬月定本）", "ja": "脂硯斎重評石頭記（己卯冬月定本）", "en": "Zhiyanzhai's Re-annotated Story of the Stone (Jimao MS)"},
        "version_type": {"zh-Hans": "清代写本（过录本，含后补回）", "zh-Hant": "清代寫本（過錄本，含後補回）", "ja": "清代写本（過録本・後補回を含む）", "en": "Qing manuscript transcript (with later-supplied chs.)"},
        "line_layout": {"zh-Hans": "所核正文半叶10行，满行约30字（p.73、100 核见；各册及补抄回密度略有差异）；原抄批语较少", "zh-Hant": "所核正文半葉10行，滿行約30字（p.73、100 核見；各冊及補抄回密度略有差異）；原鈔批語較少", "ja": "確認本文は半葉10行、満行約30字（p.73・100 で確認、冊により差異あり）。原鈔批語は比較的少ない", "en": "10 lines/half-folio, ~30 chars/full line in verified body pages (p.73, p.100; varies across fascicles); sparse original notes"},
        "extant": {"zh-Hans": "原抄存 41 回又两半回（第 1–20、31–40、55下–59上、61–63、65–66、68–70 回，内第 17、18 回原未分）；本影印包另含嘉庆时钞补第 64、67 回（检索导航共 45 回号）", "zh-Hant": "原鈔存 41 回又兩半回（第 1–20、31–40、55下–59上、61–63、65–66、68–70 回，內第 17、18 回原未分）；本影印包另含嘉慶時鈔補第 64、67 回（檢索導航共 45 回號）", "ja": "原鈔現存 41 回余（第 1–20・31–40・55下–59上・61–63・65–66・68–70 回、第 17・18 回原未分）。本影印には嘉慶期補写の第 64・67 回も収録（計 45 回次入口）", "en": "41 full + 2 half original chs. (Chs. 17–18 undivided); facsimile also retains Jiaqing-era supplied Chs. 64 & 67 (45 chapter entries total)"},
        "date": {"zh-Hans": "题记乾隆二十四年己卯（1759）冬月定本", "zh-Hant": "題記乾隆二十四年己卯（1759）冬月定本", "ja": "乾隆24年己卯（1759）冬月定本題記", "en": "Title-page dated winter 1759 (Qianlong 24)"},
        "lineage": {"zh-Hans": "早期脂评抄本系统（与庚辰本亲缘极近）", "zh-Hant": "早期脂評抄本系統（與庚辰本親緣極近）", "ja": "早期脂評鈔本系統（庚辰本と極めて親縁が近い）", "en": "Early Zhiyanzhai lineage (closely related to Gengchen MS)"},
        "interp": {"zh-Hans": "第 64、67 回（p.854、p.920 起）系嘉庆时藏者钞补；据影印本 p.14–15《凡例》，出版整理时已清除民国陶洙据庚辰、甲戌本钞配之残页、过录批语及可确断之朱笔添补，以复清代原抄面貌，并编加页码（属整理影印参考本）", "zh-Hant": "第 64、67 回（p.854、p.920 起）係嘉慶時藏者鈔補；據影印本 p.14–15《凡例》，出版整理時已清除民國陶洙據庚辰、甲戌本鈔配之殘頁、過錄批語及可確斷之朱筆添補，以復清代原鈔面貌，並編加頁碼（屬整理影印參考本）", "ja": "第 64・67 回（p.854・p.920〜）は嘉慶期補写。影印本 p.14–15『凡例』によれば、民国期の陶洙による庚辰・甲戌本からの補写や過録批語を整理時に除去して原状回復を図り頁番号を付す（整理影印本）", "en": "Chs. 64 & 67 (from p.854, p.920) are Jiaqing-era supplied copies. Per the 1980 Fanli (p.14–15), modern editors removed 20th-c. Tao Zhu's Gengchen/Jiaxu additions and copied notes to restore the Qing state and added page numbers (edited facsimile)"},
        "prov": {"zh-Hans": "清怡亲王府旧藏 → 董康、陶洙递藏 → 国家图书馆藏 38 回，中国国家博物馆藏 55 下–59 上残卷", "zh-Hant": "清怡親王府舊藏 → 董康、陶洙遞藏 → 國家圖書館藏 38 回，中國國家博物館藏 55 下–59 上殘卷", "ja": "清・怡親王府旧蔵 → 董康・陶洙旧蔵 → 中国国家図書館（38回）・中国国家博物館（残巻）分蔵", "en": "Prince Yi Mansion → Dong Kang / Tao Zhu → split between NLC (38 chs.) and NMC (Chs. 55b–59a)"},
        "repo": {"zh-Hans": "国家图书馆；中国国家博物馆（分藏）", "zh-Hant": "國家圖書館；中國國家博物館（分藏）", "ja": "中国国家図書館・中国国家博物館（分蔵）", "en": "National Library of China; National Museum of China"},
        "providers": [
            {"id": "https://www.wikidata.org/entity/Q732353", "zh-Hans": "国家图书馆", "zh-Hant": "國家圖書館", "ja": "中国国家図書館", "en": "National Library of China"},
            {"id": "https://www.wikidata.org/entity/Q1074318", "zh-Hans": "中国国家博物馆", "zh-Hant": "中國國家博物館", "ja": "中国国家博物館", "en": "National Museum of China"},
        ],
        "facsimile": {"zh-Hans": "1980 年上海古籍出版社整理影印本体系（黑白二值，原 PDF 1,013 页；卷首《凡例》载明清除民国陶洙补抄与过录批语并编加页码），剔除现代序言与凡例（p.1–16、1013）后，纳入 p.17–1012 共 996 页影印图（全数入检）", "zh-Hant": "1980 年上海古籍出版社整理影印本體系（黑白二值，原 PDF 1,013 頁；卷首《凡例》載明清除民國陶洙補抄與過錄批語並編加頁碼），剔除現代序言與凡例（p.1–16、1013）後，納入 p.17–1012 共 996 頁影印圖（全數入檢）", "ja": "1980年上海古籍出版社整理影印本系（モノクロ二値、元 PDF 1,013 頁。陶洙補写等を除去・頁番号付加）。現代序文・凡例（p.1–16・1013）を除き p.17–1012 の計 996 画像を収録", "en": "1980 Shanghai Ancient Books edited B&W facsimile (1,013 PDF pp.; Tao Zhu additions removed per Fanli, pagination added); 996 pages (p.17–1012) indexed"},
        "ref_fac": {"zh-Hans": "1980 上海古籍出版社影印本；2010 国家图书馆出版社重印本", "zh-Hant": "1980 上海古籍出版社影印本；2010 國家圖書館出版社重印本", "ja": "1980 上海古籍出版社影印本；2010 国家図書館出版社重印本", "en": "Shanghai Ancient Books Publishing House (1980); NLC Press reprint (2010)"},
        "notes": {"zh-Hans": "避讳“祥”“晓”字，反映怡亲王府抄传线索。因本影印包系经现代出版整理（清除陶洙过录批改并编加页码），论证原抄批语有无或细微旁改时须结合《凡例》与原件复核；当前页序按影印 PDF 顺序标注。", "zh-Hant": "避諱「祥」「曉」字，反映怡親王府抄傳線索。因本影印包係經現代出版整理（清除陶洙過錄批改並編加頁碼），論證原鈔批語有無或細微旁改時須結合《凡例》與原件複核；當前頁序按影印 PDF 順序標註。", "ja": "「祥」「暁」の避諱が怡親王府系伝来の根拠。整理影印本のため、批語の有無や微細な旁改を論じる際は『凡例』および原本と照合されたい。影印 PDF 頁順で表示。", "en": "Taboo avoidance of 'Xiang'/'Xiao' links it to Prince Yi's household. As an edited facsimile (Tao Zhu's copied notes removed), verify note absence against original holdings. Labels reflect PDF page sequence."},
        "date_short": {"zh-Hans": "题记 1759（乾隆己卯）", "zh-Hant": "題記 1759（乾隆己卯）", "ja": "1759年題記（乾隆己卯）", "en": "Colophon 1759"},
        "lineage_short": {"zh-Hans": "早期脂本（41 回余）", "zh-Hant": "早期脂本（41 回余）", "ja": "早期脂本（41 回余）", "en": "Early Zhiyanzhai (41+ chs.)"},
        "first_leaf_hint": 17,
        "pure_range_label": "p.17–1012",
        "total_pdf_pages": 1013,
    },
    {
        "pub_id": "003", "ed_id": "gengchen",
        "names": {"zh-Hans": "庚辰本", "zh-Hant": "庚辰本", "ja": "庚辰本", "en": "Gengchen MS"},
        "short": {"zh-Hans": "庚辰", "zh-Hant": "庚辰", "ja": "庚辰", "en": "Gengchen"},
        "title_full": {"zh-Hans": "脂砚斋重评石头记（庚辰秋月定本）", "zh-Hant": "脂硯齋重評石頭記（庚辰秋月定本）", "ja": "脂硯斎重評石頭記（庚辰秋月定本）", "en": "Zhiyanzhai's Re-annotated Story of the Stone (Gengchen MS)"},
        "version_type": {"zh-Hans": "清代写本（过录本，双开合拍）", "zh-Hant": "清代寫本（過錄本，雙開合拍）", "ja": "清代写本（過録本・見開き撮影）", "en": "Qing manuscript transcript (double-page opening)"},
        "line_layout": {"zh-Hans": "半叶10行，行30字；朱墨两色；存双行夹批、眉批、侧批及回前/回后总批逾两千条", "zh-Hant": "半葉10行，行30字；朱墨兩色；存雙行夾批、眉批、側批及回前/回後總批逾兩千條", "ja": "半葉10行、行30字。朱墨二色。双行夾批・眉批・側批・総批が豊富に残存", "en": "10 lines per half-folio, 30 chars/line; black & vermilion ink; richest surviving Zhiyanzhai commentary"},
        "extant": {"zh-Hans": "存 78 回（第 1–80 回，原缺第 64、67 回未补；第 17、18 回未分）", "zh-Hant": "存 78 回（第 1–80 回，原缺第 64、67 回未補；第 17、18 回未分）", "ja": "現存 78 回（第 1–80 回、第 64・67 回原欠・第 17・18 回未分）", "en": "78 chapters (Chs. 1–80 minus 64 and 67; Chs. 17–18 undivided)"},
        "date": {"zh-Hans": "题记乾隆二十五年庚辰（1760）秋月定本，附乾隆二十七年至三十二年批语", "zh-Hant": "題記乾隆二十五年庚辰（1760）秋月定本，附乾隆二十七年至三十二年批語", "ja": "乾隆25年庚辰（1760）秋月定本題記（壬午・丁亥年等の後年批語を併存）", "en": "Title-page dated autumn 1760 (Qianlong 25), with later dated notes through 1767"},
        "lineage": {"zh-Hans": "早期脂评抄本系统核心全本", "zh-Hant": "早期脂評抄本系統核心全本", "ja": "早期脂評鈔本系統の中核本", "en": "Core witness of early Zhiyanzhai lineage"},
        "interp": {"zh-Hans": "第 64、67 回原缺未补，无后四十回", "zh-Hant": "第 64、67 回原缺未補，無後四十回", "ja": "第 64・67 回原欠・未補配、後 40 回なし", "en": "Chs. 64 & 67 missing and unsupplied; no post-Ch. 80 continuation"},
        "prov": {"zh-Hans": "民国间徐星署购藏 → 1949 年后归燕京大学图书馆 → 1952 年并入北京大学图书馆", "zh-Hant": "民國間徐星署購藏 → 1949 年後歸燕京大學圖書館 → 1952 年併入北京大學圖書館", "ja": "民国・徐星署購入 → 燕京大学図書館 → 1952 年北京大学図書館へ移管", "en": "Xu Xingshu → Yenching Univ. Library → Peking Univ. Library (1952)"},
        "repo": {"zh-Hans": "北京大学图书馆", "zh-Hant": "北京大學圖書館", "ja": "北京大学図書館", "en": "Peking University Library"},
        "providers": [{"id": "https://www.wikidata.org/entity/Q10902170", "zh-Hans": "北京大学图书馆", "zh-Hant": "北京大學圖書館", "ja": "北京大学図書館", "en": "Peking University Library"}],
        "facsimile": {"zh-Hans": "双开全幅彩色影印（中华再造善本体系，原 PDF 956 页），剔除民国题记页（p.1）后，纳入 p.2–956 共 955 幅双开图像（全 78 回入检）", "zh-Hant": "雙開全幅彩色影印（中華再造善本體系，原 PDF 956 頁），剔除民國題記頁（p.1）後，納入 p.2–956 共 955 幅雙開圖像（全 78 回入檢）", "ja": "見開きカラー影印（元 PDF 956 頁）から民国題記（p.1）を除外し、p.2–956 の計 955 画像を収録・索引化済", "en": "Color double-page facsimile (956 PDF pp.); excluding 1933 inscription (p.1), all 955 openings (p.2–956, 78 chs.) are indexed and published"},
        "ref_fac": {"zh-Hans": "1955 文学古籍刊行社影印本；1974 人民文学出版社影印本；中华再造善本（北京图书馆出版社）", "zh-Hant": "1955 文學古籍刊行社影印本；1974 人民文學出版社影印本；中華再造善本（北京圖書館出版社）", "ja": "1955 文学古籍刊行社；1974 人民文学出版社；中華再造善本", "en": "Wenxue Guji (1955); People's Literature (1974); Zhonghua Zaizao Shanben facsimile"},
        "notes": {"zh-Hans": "人民文学出版社 1982 年及后续通行校注本前八十回以此本为底本。每幅图像为双半叶连拍（平均 516 字/幅），当前页序按影印 PDF 顺序标注。", "zh-Hant": "人民文學出版社 1982 年及後續通行校註本前八十回以此本為底本。每幅圖像為雙半葉連拍（平均 516 字/幅），當前頁序按影印 PDF 順序標註。", "ja": "現行の通行校注本前80回の底本として広く用いられる。各画像は見開き2面（平均516字）。現在は影印 PDF 頁順で表示。", "en": "Base text for Chs. 1–80 of the widely used 1982 People's Literature critical edition. Each image captures a double-page opening (~516 chars/image)."},
        "date_short": {"zh-Hans": "题记 1760（乾隆庚辰）", "zh-Hant": "題記 1760（乾隆庚辰）", "ja": "1760年題記（乾隆庚辰）", "en": "Colophon 1760"},
        "lineage_short": {"zh-Hans": "早期脂本（78 回）", "zh-Hant": "早期脂本（78 回）", "ja": "早期脂本（78 回）", "en": "Early Zhiyanzhai (78 chs.)"},
        "first_leaf_hint": 2,
        "pure_range_label": "p.2–956",
        "total_pdf_pages": 956,
    },
    {
        "pub_id": "004", "ed_id": "shuxu",
        "names": {"zh-Hans": "舒序本", "zh-Hant": "舒序本", "ja": "舒序本", "en": "Shuxu MS"},
        "short": {"zh-Hans": "舒序", "zh-Hant": "舒序", "ja": "舒序", "en": "Shuxu"},
        "title_full": {"zh-Hans": "红楼梦（乾隆五十四年舒元炜序抄本）", "zh-Hant": "紅樓夢（乾隆五十四年舒元煒序抄本）", "ja": "紅楼夢（乾隆五十四年舒元煒序鈔本）", "en": "Dream of the Red Chamber (Shu Yuanwei 1789 Preface MS)"},
        "version_type": {"zh-Hans": "清代写本（乌丝栏过录本）", "zh-Hant": "清代寫本（烏絲欄過錄本）", "ja": "清代写本（烏絲欄過録本）", "en": "Qing ruled-grid manuscript"},
        "line_layout": {"zh-Hans": "半叶8行，行24字；墨笔清抄，存少量批语；第17、18回分回位置与庚辰本不同", "zh-Hant": "半葉8行，行24字；墨筆清抄，存少量批語；第17、18回分回位置與庚辰本不同", "ja": "半葉8行、行24字。墨筆清鈔、批語少量。第17・18回の分回位置は庚辰本と異なる", "en": "8 lines per half-folio, 24 chars/line; neat ink transcript with sparse commentary"},
        "extant": {"zh-Hans": "存 40 回（第 1–40 回；原为 80 回本）", "zh-Hant": "存 40 回（第 1–40 回；原為 80 回本）", "ja": "現存 40 回（第 1–40 回；元は 80 回本）", "en": "40 chapters (Chs. 1–40; originally 80 chapters)"},
        "date": {"zh-Hans": "序署乾隆五十四年己酉（1789）", "zh-Hant": "序署乾隆五十四年己酉（1789）", "ja": "乾隆54年己酉（1789）舒元煒序", "en": "Preface dated 1789 (Qianlong 54)"},
        "lineage": {"zh-Hans": "晚期脂评抄本系统（与郑藏、列藏接近）", "zh-Hant": "晚期脂評抄本系統（與鄭藏、列藏接近）", "ja": "晩期脂評鈔本系統（鄭蔵・列蔵本に近い）", "en": "Late Zhiyanzhai branch (akin to Zheng and St. Petersburg MSS)"},
        "interp": {"zh-Hans": "后半散佚，存第 1–40 回", "zh-Hant": "後半散佚，存第 1–40 回", "ja": "後半散佚、第 1–40 回のみ現存", "en": "Chs. 41–80 lost"},
        "prov": {"zh-Hans": "清代舒元炜题序 → 近代吴晓铃旧藏（“吴藏本”） → 捐赠首都图书馆", "zh-Hant": "清代舒元煒題序 → 近代吳曉鈴舊藏（“吳藏本”） → 捐贈首都圖書館", "ja": "清・舒元煒序 → 呉暁鈴旧蔵（呉蔵本） → 首都図書館寄贈", "en": "Shu Yuanwei preface → Wu Xiaoling → donated to Capital Library of China"},
        "repo": {"zh-Hans": "首都图书馆", "zh-Hant": "首都圖書館", "ja": "首都図書館", "en": "Capital Library of China"},
        "providers": [{"id": "https://www.wikidata.org/entity/Q15922389", "zh-Hans": "首都图书馆", "zh-Hant": "首都圖書館", "ja": "首都図書館", "en": "Capital Library of China"}],
        "facsimile": {"zh-Hans": "黑白二值影印（《古本小说丛刊》体系，原 PDF 1,246 页），剔除现代扉页与尾页（p.1–3、1246）后，纳入 p.4–1245 共 1,242 页影印图（全 40 回入检）", "zh-Hant": "黑白二值影印（《古本小說叢刊》體系，原 PDF 1,246 頁），剔除現代扉頁與尾頁（p.1–3、1246）後，納入 p.4–1245 共 1,242 頁影印圖（全 40 回入檢）", "ja": "モノクロ二値影印（元 PDF 1,246 頁）から現代扉・奥付（p.1–3・1246）を除外し、p.4–1245 の計 1,242 画像を収録・索引化済", "en": "B&W facsimile (1,246 PDF pp.); excluding modern wrappers (p.1–3, 1246), all 1,242 digitized pages (p.4–1245, 40 chs.) are indexed and published"},
        "ref_fac": {"zh-Hans": "1988 中华书局《古本小说丛刊》影印本", "zh-Hant": "1988 中華書局《古本小說叢刊》影印本", "ja": "1988 中華書局『古本小説叢刊』影印本", "en": "Zhonghua Book Company (1988, Guben Xiaoshuo Congkan)"},
        "notes": {"zh-Hans": "舒序自言曾作局部润改并补缀缺目，异文极具参校价值。原书叶码（a/b 面）尚待逐叶核对，当前页序按影印 PDF 顺序标注。", "zh-Hant": "舒序自言曾作局部潤改並補綴缺目，異文極具參校價值。原書葉碼（a/b 面）尚待逐葉核對，當前頁序按影印 PDF 順序標註。", "ja": "舒序に一部潤改の記載があり、異文校勘上の価値が高い。現在は影印 PDF 頁順で表示。", "en": "Shu's preface notes minor editorial adjustments; valuable witness for Chs. 1–40."},
        "date_short": {"zh-Hans": "序 1789（乾隆己酉）", "zh-Hant": "序 1789（乾隆己酉）", "ja": "1789年序（乾隆己酉）", "en": "Preface 1789"},
        "lineage_short": {"zh-Hans": "晚期脂本（40 回）", "zh-Hant": "晚期脂本（40 回）", "ja": "晚期脂本（40 回）", "en": "Late Zhiyanzhai (40 chs.)"},
        "first_leaf_hint": 4,
        "pure_range_label": "p.4–1245",
        "total_pdf_pages": 1246,
    },
    {
        "pub_id": "005", "ed_id": "zheng",
        "names": {"zh-Hans": "郑藏本", "zh-Hant": "鄭藏本", "ja": "鄭蔵本", "en": "Zheng MS"},
        "short": {"zh-Hans": "郑藏", "zh-Hant": "鄭藏", "ja": "鄭蔵", "en": "Zheng"},
        "title_full": {"zh-Hans": "郑振铎旧藏残抄本石头记（存第 23–24 回）", "zh-Hant": "鄭振鐸舊藏殘抄本石頭記（存第 23–24 回）", "ja": "鄭振鐸旧蔵残鈔本石頭記（第 23–24 回）", "en": "Zheng Zhenduo Fragment Manuscript (Chs. 23–24)"},
        "version_type": {"zh-Hans": "清代写本（乌丝栏残本）", "zh-Hant": "清代寫本（烏絲欄殘本）", "ja": "清代写本（烏絲欄残本）", "en": "Qing ruled-grid fragment manuscript"},
        "line_layout": {"zh-Hans": "半叶8行，行24字；木刻乌丝栏抄写，无脂批；回首题《石头记》，版心题《红楼梦》", "zh-Hant": "半葉8行，行24字；木刻烏絲欄抄寫，無脂批；回首題《石頭記》，版心題《紅樓夢》", "ja": "半葉8行、行24字。烏絲欄鈔本、脂批なし。回首『石頭記』・版心『紅楼夢』の双名併存", "en": "8 lines per half-folio, 24 chars/line; black-ruled grid, no commentary notes"},
        "extant": {"zh-Hans": "存 2 回（仅第 23–24 回，原书 31 筒子叶）", "zh-Hant": "存 2 回（僅第 23–24 回，原書 31 筒子葉）", "ja": "現存 2 回（第 23・24 回のみ、原本 31 葉）", "en": "2 chapters only: Chs. 23–24 (31 folded leaves = 62 pages)"},
        "date": {"zh-Hans": "无纪年题记（约乾隆晚期，程甲本问世前）", "zh-Hant": "無紀年題記（約乾隆晚期，程甲本問世前）", "ja": "年記なし（乾隆晩期頃と推定）", "en": "Undated (ca. late Qianlong era, pre-1791)"},
        "lineage": {"zh-Hans": "晚期脂评抄本残册（行款同舒序本）", "zh-Hant": "晚期脂評抄本殘冊（行款同舒序本）", "ja": "晩期脂評鈔本残冊（行款は舒序本と同型）", "en": "Late Zhiyanzhai fragment (shares layout with Shuxu MS)"},
        "interp": {"zh-Hans": "仅存第 23–24 回，其余散佚", "zh-Hant": "僅存第 23–24 回，其餘散佚", "ja": "第 23–24 回のみ現存、余回散佚", "en": "All other chapters lost"},
        "prov": {"zh-Hans": "郑振铎旧藏（西谛藏书） → 入藏国家图书馆", "zh-Hant": "鄭振鐸舊藏（西諦藏書） → 入藏國家圖書館", "ja": "鄭振鐸旧蔵（西諦蔵書） → 中国国家図書館収蔵", "en": "Zheng Zhenduo collection → National Library of China"},
        "repo": {"zh-Hans": "国家图书馆", "zh-Hant": "國家圖書館", "ja": "中国国家図書館", "en": "National Library of China"},
        "providers": [{"id": "https://www.wikidata.org/entity/Q732353", "zh-Hans": "国家图书馆", "zh-Hant": "國家圖書館", "ja": "中国国家図書館", "en": "National Library of China"}],
        "facsimile": {"zh-Hans": "黑白二值影印（原 PDF 73 页），剔除现代版权页及俞平伯代序（p.1–10、73）后，纳入 p.11–72 共 62 页单面影印图（第 23–24 回全入检）", "zh-Hant": "黑白二值影印（原 PDF 73 頁），剔除現代版權頁及俞平伯代序（p.1–10、73）後，納入 p.11–72 共 62 頁單面影印圖（第 23–24 回全入檢）", "ja": "モノクロ二値影印（元 PDF 73 頁）から現代奥付・兪平伯代序等（p.1–10・73）を除外し、p.11–72 の計 62 画像を収録・索引化済", "en": "B&W facsimile (73 PDF pp.); excluding modern preface/colophon (p.1–10, 73), all 62 digitized pages (p.11–72, Chs. 23–24) are indexed and published"},
        "ref_fac": {"zh-Hans": "1991 书目文献出版社影印本", "zh-Hant": "1991 書目文獻出版社影印本", "ja": "1991 書目文献出版社影印本", "en": "Bibliographic Literature Publishing House (1991)"},
        "notes": {"zh-Hans": "本库检验“缺回零误配”的重要对照残本：除第 23–24 回外不触发任何跨本对位。当前页序按影印 PDF 顺序标注。", "zh-Hant": "本庫檢驗「缺回零誤配」的重要對照殘本：除第 23–24 回外不觸發任何跨本對位。當前頁序按影印 PDF 順序標註。", "ja": "第23–24回以外では対応推定が発火しないことを検証する重要な残本対照資料。影印 PDF 頁順で表示。", "en": "Key control witness validating zero false alignments outside Chs. 23–24."},
        "date_short": {"zh-Hans": "无纪年（约乾隆晚期）", "zh-Hant": "無紀年（約乾隆晚期）", "ja": "無年記（乾隆晩期頃）", "en": "Undated (late Qianlong)"},
        "lineage_short": {"zh-Hans": "脂本残册（仅 23–24 回）", "zh-Hant": "脂本殘冊（僅 23–24 回）", "ja": "脂本残冊（第 23–24 回）", "en": "Fragment (Chs. 23–24)"},
        "first_leaf_hint": 11,
        "pure_range_label": "p.11–72",
        "total_pdf_pages": 73,
    },
    {
        "pub_id": "006", "ed_id": "qixu",
        "names": {"zh-Hans": "戚序本", "zh-Hant": "戚序本", "ja": "戚序本", "en": "Qixu (Youzheng)"},
        "short": {"zh-Hans": "戚序", "zh-Hant": "戚序", "ja": "戚序", "en": "Qixu"},
        "title_full": {"zh-Hans": "国初抄本原本红楼梦（有正书局石印戚序大字本）", "zh-Hant": "國初抄本原本紅樓夢（有正書局石印戚序大字本）", "ja": "国初鈔本原本紅楼夢（有正書局石印戚序大字本）", "en": "Qi Liaosheng Preface Text (Youzheng Large-Type Lithograph, 1911–1912)"},
        "version_type": {"zh-Hans": "清末民初石印本（据戚沪本石印）", "zh-Hant": "清末民初石印本（據戚滬本石印）", "ja": "清末民初石印本（戚滬本拠石印大字本）", "en": "Photolithograph print (1911–1912, after Qihu MS)"},
        "line_layout": {"zh-Hans": "半叶9行，行20字；卷首存戚蓼生序；存双行夹批与回前/回末总评", "zh-Hant": "半葉9行，行20字；卷首存戚蓼生序；存雙行夾批與回前/回末總評", "ja": "半葉9行、行20字。巻首に戚蓼生序。双行夾批および回前/回末総評を存す", "en": "9 lines per half-folio, 20 chars/line; Qi Liaosheng preface, interlinear and chapter-end notes"},
        "extant": {"zh-Hans": "存 80 回（第 1–80 回全）", "zh-Hant": "存 80 回（第 1–80 回全）", "ja": "現存 80 回（第 1–80 回完備）", "en": "80 chapters (Chs. 1–80 complete)"},
        "date": {"zh-Hans": "底本据戚蓼生序抄本；宣统三年至民国元年（1911–1912）有正书局石印，1975 年影印", "zh-Hant": "底本據戚蓼生序抄本；宣統三年至民國元年（1911–1912）有正書局石印，1975 年影印", "ja": "宣統3〜民国元年（1911–1912）上海有正書局石印大字本（1975年影印）", "en": "Lithographed 1911–1912 by Youzheng Book Co. from Qihu MS; 1975 reprint"},
        "lineage": {"zh-Hans": "戚序本系统（历史上首部公开印行之脂评本系统）", "zh-Hant": "戚序本系統（歷史上首部公開印行之脂評本系統）", "ja": "戚序本系統（史上初刊の脂評本系石印本）", "en": "Qixu branch (first published Zhiyanzhai-lineage text)"},
        "interp": {"zh-Hans": "80 回完整，无后四十回；据上海图书馆藏戚沪本石印而成", "zh-Hant": "80 回完整，無後四十回；據上海圖書館藏戚滬本石印而成", "ja": "全 80 回（後 40 回なし）。上海図書館蔵戚滬本を底本に石印", "en": "Complete 80-chapter text; lithographed from the Qihu copy (now at Shanghai Library)"},
        "prov": {"zh-Hans": "祖本系张开模旧藏戚沪本（现藏上海图书馆） → 有正书局狄葆贤石印出版 → 1975 年人民文学出版社影印", "zh-Hant": "祖本系張開模舊藏戚滬本（現藏上海圖書館） → 有正書局狄葆賢石印出版 → 1975 年人民文學出版社影印", "ja": "張開模旧蔵戚滬本（現・上海図書館） → 有正書局狄葆賢石印 → 1975年人民文学出版社影印", "en": "Qihu MS (Shanghai Library) → Youzheng Book Co. (1911–1912) → People's Literature reprint (1975)"},
        "repo": {"zh-Hans": "上海图书馆（所据戚沪本原抄藏馆）", "zh-Hant": "上海圖書館（所據戚滬本原抄藏館）", "ja": "上海図書館（底本戚滬本原鈔所蔵）", "en": "Shanghai Library (holding Qihu MS source)"},
        "providers": [{"id": "https://www.wikidata.org/entity/Q616272", "zh-Hans": "上海图书馆", "zh-Hant": "上海圖書館", "ja": "上海図書館", "en": "Shanghai Library"}],
        "facsimile": {"zh-Hans": "1975 年人民文学出版社影印有正大字石印本（原 PDF 1,604 页；卷首《出版说明》p.5–8 载明对底本局部描改、未印部分眉批及抽去第十三回后重出一叶等出版处理），剔除现代封面、出版说明与尾页（p.1–8、1604）后，纳入 p.9–1603 共 1,595 页影印图（全 80 回入检）", "zh-Hant": "1975 年人民文學出版社影印有正大字石印本（原 PDF 1,604 頁；卷首《出版說明》p.5–8 載明對底本局部描改、未印部分眉批及抽去第十三回後重出一葉等出版處理），剔除現代封面、出版說明與尾頁（p.1–8、1604）後，納入 p.9–1603 共 1,595 頁影印圖（全 80 回入檢）", "ja": "1975年人民文学出版社影印有正大字石印本（元 PDF 1,604 頁。出版説明に一部描改・眉批削除・第13回重出葉除去の記載あり）。p.9–1603 の計 1,595 画像を収録", "en": "1975 People's Literature facsimile of the Youzheng lithograph (1,604 PDF pp.; preface p.5–8 notes retouching, omitted top notes, and removal of a duplicate leaf after Ch. 13); 1,595 pages (p.9–1603) indexed"},
        "ref_fac": {"zh-Hans": "1911–1912 上海有正书局石印大字本；1975 人民文学出版社影印本", "zh-Hant": "1911–1912 上海有正書局石印大字本；1975 人民文學出版社影印本", "ja": "1911–1912 有正書局石印大字本；1975 人民文学出版社影印本", "en": "Youzheng Book Co. (1911–1912); People's Literature reprint (1975)"},
        "notes": {"zh-Hans": "本库所收系 1975 年影印有正石印大字本（整理影印参考本），与上海图书馆藏戚沪本手抄原件及南京图书馆藏戚宁本均有区分；论及眉批或重叶情形须结合原抄复核。当前页序按影印 PDF 顺序标注。", "zh-Hant": "本庫所收係 1975 年影印有正石印大字本（整理影印參考本），與上海圖書館藏戚滬本手抄原件及南京圖書館藏戚寧本均有區分；論及眉批或重葉情形須結合原鈔複核。當前頁序按影印 PDF 順序標註。", "ja": "本庫所収は 1975 年影印の有正石印大字本（整理影印本）であり、上海図書館蔵戚滬本原鈔・南京図書館蔵戚寧本とは区別する。影印 PDF 頁順で表示。", "en": "Digitized copy is the 1975 reprint of the Youzheng lithograph (distinct from Qihu MS and Qining MS); verify marginal notes against original MSS."},
        "date_short": {"zh-Hans": "石印 1911–1912（1975 影印）", "zh-Hant": "石印 1911–1912（1975 影印）", "ja": "1911–12年石印（1975影印）", "en": "Lithograph 1911–1912"},
        "lineage_short": {"zh-Hans": "戚序石印本（80 回）", "zh-Hant": "戚序石印本（80 回）", "ja": "戚序石印本（80 回）", "en": "Qixu lithograph (80 chs.)"},
        "first_leaf_hint": 9,
        "pure_range_label": "p.9–1603",
        "total_pdf_pages": 1604,
    },
    {
        "pub_id": "007", "ed_id": "menggao",
        "names": {"zh-Hans": "杨藏本·梦稿本", "zh-Hant": "楊藏本·夢稿本", "ja": "楊蔵本・夢稿本", "en": "Menggao MS"},
        "short": {"zh-Hans": "梦稿", "zh-Hant": "夢稿", "ja": "夢稿", "en": "Menggao"},
        "title_full": {"zh-Hans": "乾隆抄本百廿回红楼梦稿（杨继震旧藏本）", "zh-Hant": "乾隆抄本百廿回紅樓夢稿（楊繼震舊藏本）", "ja": "乾隆鈔本百廿回紅楼夢稿（楊継震旧蔵本）", "en": "120-Chapter Hongloumeng Draft Manuscript (Yang Jizhen Copy)"},
        "version_type": {"zh-Hans": "清代写本（含程本抄配及后四十回）", "zh-Hant": "清代寫本（含程本抄配及後四十回）", "ja": "清代写本（程本補写・後40回を含む）", "en": "Qing manuscript (mixed transcript with Chs. 81–120)"},
        "line_layout": {"zh-Hans": "半叶7行，行38字；开本宽疏（平均 497 字/页）；多涂改增删及少量批语", "zh-Hant": "半葉7行，行38字；開本寬疏（平均 497 字/頁）；多塗改增刪及少量批語", "ja": "半葉7行、行38字。大判で抹消・補筆跡が多く残る（平均497字/画像）", "en": "7 lines per half-folio, 38 chars/line (~497 chars/image); visible revisions and sparse notes"},
        "extant": {"zh-Hans": "全 120 回（原抄前八十回缺第 22、41–50、53 回；该 12 回及部分残页据程本抄配，后四十回非脂本）", "zh-Hant": "全 120 回（原抄前八十回缺第 22、41–50、53 回；該 12 回及部分殘頁據程本抄配，後四十回非脂本）", "ja": "全 120 回（第 22・41–50・53 回と各冊残葉は程本補写。後 40 回は非脂本）", "en": "120 chapters (Chs. 22, 41–50, 53 and scattered torn leaves supplied from Cheng print; Chs. 81–120 non-Zhiyanzhai)"},
        "date": {"zh-Hans": "约乾隆至嘉庆年间抄成，道光己丑（1829）后经杨继震收藏", "zh-Hant": "約乾隆至嘉慶年間抄成，道光己丑（1829）後經楊繼震收藏", "ja": "乾隆〜嘉慶年間頃書写。楊継震旧蔵本", "en": "Copied ca. late 18th / early 19th c.; formerly owned by Yang Jizhen"},
        "lineage": {"zh-Hans": "脂本与程本过渡混合抄本", "zh-Hant": "脂本與程本過渡混合抄本", "ja": "脂本・程本過渡期の混成鈔本", "en": "Transitional mixed manuscript (Zhiyanzhai + Cheng print)"},
        "interp": {"zh-Hans": "整回据程本配补 12 回（第 22、41–50、53 回），各册首尾另有零星残页抄配；后四十回系非脂本续书", "zh-Hant": "整回據程本配補 12 回（第 22、41–50、53 回），各冊首尾另有零星殘頁抄配；後四十回系非脂本續書", "ja": "第 22・41–50・53 回（計12回）および一部残葉を程本で補写。後40回は非脂本系", "en": "12 full chapters (22, 41–50, 53) plus minor end-leaf repairs supplied from Cheng print"},
        "prov": {"zh-Hans": "清代杨继震旧藏 → 1959 年现身并入藏中国科学院文学研究所（今中国社会科学院文学研究所）", "zh-Hant": "清代楊繼震舊藏 → 1959 年現身並入藏中國科學院文學研究所（今中國社會科學院文學研究所）", "ja": "清・楊継震旧蔵 → 1959 年発見、中国社会科学院文学研究所蔵", "en": "Yang Jizhen → acquired by Institute of Literature, CASS (1959)"},
        "repo": {"zh-Hans": "中国社会科学院文学研究所", "zh-Hant": "中國社會科學院文學研究所", "ja": "中国社会科学院文学研究所", "en": "Institute of Literature, CASS"},
        "providers": [{"id": "https://www.wikidata.org/entity/Q63520124", "zh-Hans": "中国社会科学院文学研究所", "zh-Hant": "中國社會科學院文學研究所", "ja": "中国社会科学院文学研究所", "en": "Institute of Literature, Chinese Academy of Social Sciences"}],
        "facsimile": {"zh-Hans": "黑白二值影印（原 PDF 1,370 页），剔除封面黑页及现代跋文尾页（p.1–2、1367–1370）后，纳入 p.3–1366 共 1,364 页影印图（全 120 回入检）", "zh-Hant": "黑白二值影印（原 PDF 1,370 頁），剔除封面黑頁及現代跋文尾頁（p.1–2、1367–1370）後，納入 p.3–1366 共 1,364 頁影印圖（全 120 回入檢）", "ja": "モノクロ二値影印（元 PDF 1,370 頁）から表紙・現代跋文・奥付（p.1–2・1367–1370）を除外し、p.3–1366 の計 1,364 画像を収録・索引化済", "en": "B&W facsimile (1,370 PDF pp.); excluding wrappers/modern postscript (p.1–2, 1367–1370), all 1,364 digitized pages (p.3–1366, 120 chs.) are indexed and published"},
        "ref_fac": {"zh-Hans": "1963 中华书局《乾隆抄本百廿回红楼梦稿》影印本；1984 上海古籍出版社影印本", "zh-Hant": "1963 中華書局《乾隆抄本百廿回紅樓夢稿》影印本；1984 上海古籍出版社影印本", "ja": "1963 中華書局影印本；1984 上海古籍出版社影印本", "en": "Zhonghua Book Co. (1963); Shanghai Ancient Books (1984)"},
        "notes": {"zh-Hans": "学界对其是否系高鹗整理程甲本时的工作底稿长期存在争论，对勘时应注意区分原抄脂本部分与程本配补部分。", "zh-Hant": "學界對其是否系高鶚整理程甲本時的工作底稿長期存在爭論，對勘時應注意區分原抄脂本部分與程本配補部分。", "ja": "高鶚による整理稿本か否かについては長年議論あり。原鈔部分と補写部分の区別に留意が必要。", "en": "Long debated whether it served as Gao E's draft; distinguish original sections from Cheng-supplied leaves."},
        "date_short": {"zh-Hans": "约乾嘉年间抄本", "zh-Hant": "約乾嘉年間抄本", "ja": "乾嘉年間頃鈔本", "en": "ca. late 18th–early 19th c."},
        "lineage_short": {"zh-Hans": "脂程过渡本（120 回）", "zh-Hant": "脂程過渡本（120 回）", "ja": "脂程過渡本（120 回）", "en": "Mixed transitional (120 chs.)"},
        "first_leaf_hint": 3,
        "pure_range_label": "p.3–1366",
        "total_pdf_pages": 1370,
    },
    {
        "pub_id": "008", "ed_id": "jiachen",
        "names": {"zh-Hans": "甲辰本", "zh-Hant": "甲辰本", "ja": "甲辰本", "en": "Jiachen MS"},
        "short": {"zh-Hans": "甲辰", "zh-Hant": "甲辰", "ja": "甲辰", "en": "Jiachen"},
        "title_full": {"zh-Hans": "梦觉主人序本红楼梦（甲辰本）", "zh-Hant": "夢覺主人序本紅樓夢（甲辰本）", "ja": "夢覚主人序本紅楼夢（甲辰本）", "en": "Mengjue Zhuren 1784 Preface MS (Jiachen)"},
        "version_type": {"zh-Hans": "清代写本（晚期删改过渡本）", "zh-Hant": "清代寫本（晚期刪改過渡本）", "ja": "清代写本（晩期刪改過渡本）", "en": "Qing late-transitional manuscript"},
        "line_layout": {"zh-Hans": "半叶9行，正文行21字（序文行18字）；脂批大幅删削，仅留少量双行夹批", "zh-Hant": "半葉9行，正文行21字（序文行18字）；脂批大幅刪削，僅留少量雙行夾批", "ja": "半葉9行、本文行21字（序文18字）。脂批は大半が刪削され、少数の双行夾批のみ残存", "en": "9 lines per half-folio, 21 chars/line (18 in preface); Zhiyanzhai notes heavily trimmed"},
        "extant": {"zh-Hans": "存 80 回（第 1–80 回全；末页 p.2695 附注“以下據蒙古王府本石頭記補”）", "zh-Hant": "存 80 回（第 1–80 回全；末頁 p.2695 附註「以下據蒙古王府本石頭記補」）", "ja": "現存 80 回（第 1–80 回完備、p.2695 末に「以下據蒙古王府本石頭記補」注記）", "en": "80 chapters (final leaf notes continuation supplemented from Mengfu MS)"},
        "date": {"zh-Hans": "序署乾隆四十九年甲辰（1784）菊月", "zh-Hant": "序署乾隆四十九年甲辰（1784）菊月", "ja": "乾隆49年甲辰（1784）菊月・夢覚主人序", "en": "Preface dated autumn 1784 (Qianlong 49)"},
        "lineage": {"zh-Hans": "晚期脂本，由脂本向程甲本过渡之关键文本", "zh-Hant": "晚期脂本，由脂本向程甲本過渡之關鍵文本", "ja": "晩期脂本（脂本から程甲本への過渡をなす要衝本）", "en": "Late Zhiyanzhai copy bridging manuscript text and 1791 print"},
        "interp": {"zh-Hans": "80 回完整；p.2695 右侧明印「以下據蒙古王府本石頭記補」，其后文字据蒙府本补缀，引用时不可作独立甲辰本证据", "zh-Hant": "80 回完整；p.2695 右側明印「以下據蒙古王府本石頭記補」，其後文字據蒙府本補綴，引用時不可作獨立甲辰本證據", "ja": "全 80 回。p.2695 右側に「以下據蒙古王府本石頭記補」と明記され、以降の本文は蒙府本補綴のため独立の甲辰本根拠とはしない", "en": "80 chs.; p.2695 right margin explicitly notes text below is supplied from Mengfu MS (do not cite that passage as independent Jiachen evidence)"},
        "prov": {"zh-Hans": "山西民间流传 → 1953 年发现后入藏北京图书馆（今国家图书馆）", "zh-Hant": "山西民間流傳 → 1953 年發現後入藏北京圖書館（今國家圖書館）", "ja": "山西民間伝来 → 1953 年発見、北京図書館（現・中国国家図書館）収蔵", "en": "Discovered in Shanxi (1953) → National Library of China"},
        "repo": {"zh-Hans": "国家图书馆", "zh-Hant": "國家圖書館", "ja": "中国国家図書館", "en": "National Library of China"},
        "providers": [{"id": "https://www.wikidata.org/entity/Q732353", "zh-Hans": "国家图书馆", "zh-Hant": "國家圖書館", "ja": "中国国家図書館", "en": "National Library of China"}],
        "facsimile": {"zh-Hans": "黑白二值影印（原 PDF 2,696 页），剔除现代封面、空白页及尾页（p.1–2、2696）后，纳入 p.3–2695 共 2,693 页影印图（全 80 回入检）", "zh-Hant": "黑白二值影印（原 PDF 2,696 頁），剔除現代封面、空白頁及尾頁（p.1–2、2696）後，納入 p.3–2695 共 2,693 頁影印圖（全 80 回入檢）", "ja": "モノクロ二値影印（元 PDF 2,696 頁）から現代表紙・空白頁・奥付（p.1–2・2696）を除外し、p.3–2695 の計 2,693 画像を収録・索引化済", "en": "B&W facsimile (2,696 PDF pp.); excluding wrappers/blank leaf (p.1–2, 2696), all 2,693 content pages (p.3–2695, 80 chs.) are indexed and published"},
        "ref_fac": {"zh-Hans": "1989 书目文献出版社影印《红楼梦》（甲辰本）", "zh-Hant": "1989 書目文獻出版社影印《紅樓夢》（甲辰本）", "ja": "1989 書目文献出版社影印『紅楼夢』（甲辰本）", "en": "Bibliographic Literature Publishing House (1989)"},
        "notes": {"zh-Hans": "现存脂本中首次正式题作《红楼梦》，多处文字润饰接近 1791 年程甲本。当前页序按影印 PDF 顺序标注。", "zh-Hant": "現存脂本中首次正式題作《紅樓夢》，多處文字潤飾接近 1791 年程甲本。當前頁序按影印 PDF 順序標註。", "ja": "現存脂本中で初めて正式に『紅楼夢』と題し、本文・分回とも程甲本に近づく。影印 PDF 頁順で表示。", "en": "Earliest surviving Zhiyanzhai copy titled 'Hongloumeng', showing extensive smoothing prior to Cheng A."},
        "date_short": {"zh-Hans": "序 1784（乾隆甲辰）", "zh-Hant": "序 1784（乾隆甲辰）", "ja": "1784年序（乾隆甲辰）", "en": "Preface 1784"},
        "lineage_short": {"zh-Hans": "晚期过渡本（80 回）", "zh-Hant": "晚期過渡本（80 回）", "ja": "晩期過渡本（80 回）", "en": "Transitional (80 chs.)"},
        "first_leaf_hint": 3,
        "pure_range_label": "p.3–2695",
        "total_pdf_pages": 2696,
    },
    {
        "pub_id": "009", "ed_id": "chengjia",
        "names": {"zh-Hans": "程甲本", "zh-Hant": "程甲本", "ja": "程甲本", "en": "Cheng A (1791)"},
        "short": {"zh-Hans": "程甲", "zh-Hant": "程甲", "ja": "程甲", "en": "Cheng A"},
        "title_full": {"zh-Hans": "新镌全部绣像红楼梦（乾隆辛亥萃文书屋木活字本）", "zh-Hant": "新鐫全部繡像紅樓夢（乾隆辛亥萃文書屋木活字本）", "ja": "新鐫全部繍像紅楼夢（乾隆辛亥萃文書屋木活字本）", "en": "Dream of the Red Chamber (Cheng A, 1791 Wooden Movable-Type Print)"},
        "version_type": {"zh-Hans": "清代木活字印本（程高刻本祖本）", "zh-Hant": "清代木活字印本（程高刻本祖本）", "ja": "清代木活字印本（程高刊本祖本）", "en": "Qing wooden movable-type print (first 120-ch. edition)"},
        "line_layout": {"zh-Hans": "半叶10行，行24字；白口四周双边；卷首存程伟元序、高鹗叙及绣像24幅，无脂批", "zh-Hant": "半葉10行，行24字；白口四周雙邊；卷首存程偉元序、高鶚敘及繡像24幅，無脂批", "ja": "半葉10行、行24字。白口四周双辺。巻首に程偉元序・高鶚叙・木版繍像24幅。脂批なし", "en": "10 lines per half-folio, 24 chars/line; double border, white fold; Cheng Weiyuan & Gao E prefaces + 24 illustrations"},
        "extant": {"zh-Hans": "全 120 回（第 1–120 回完整）", "zh-Hant": "全 120 回（第 1–120 回完整）", "ja": "全 120 回完備", "en": "120 chapters (complete first printed edition)"},
        "date": {"zh-Hans": "乾隆五十六年辛亥（1791）冬至后五日高鹗叙，北京萃文书屋木活字印行", "zh-Hant": "乾隆五十六年辛亥（1791）冬至後五日高鶚敘，北京萃文書屋木活字印行", "ja": "乾隆56年辛亥（1791）萃文書屋刊（高鶚叙記年；程乙本『引言』なし）", "en": "Published late 1791 (Qianlong 56) by Cuiwen Shuwu, Beijing"},
        "lineage": {"zh-Hans": "程高刻本系统祖本（120 回）", "zh-Hant": "程高刻本系統祖本（120 回）", "ja": "程高刊本系統の祖本（120 回）", "en": "Ancestor of the Cheng-Gao 120-chapter printed tradition"},
        "interp": {"zh-Hans": "首部 120 回排印本，无脂批；前八十回与早期脂本存在显著改订差异", "zh-Hant": "首部 120 回排印本，無脂批；前八十回與早期脂本存在顯著改訂差異", "ja": "初の百廿回木活字印本（脂批なし）。前80回に早期脂本との改訂差異あり", "en": "First printed 120-chapter edition; notable revisions relative to early manuscripts"},
        "prov": {"zh-Hans": "马裕藻旧藏（钤“幼漁諷籀”“鄞馬裕藻藏書”等印） → 入藏国家图书馆 → 1992 年书目文献出版社影印", "zh-Hant": "馬裕藻舊藏（鈐「幼漁諷籀」「鄞馬裕藻藏書」等印） → 入藏國家圖書館 → 1992 年書目文獻出版社影印", "ja": "馬裕藻旧蔵 → 中国国家図書館収蔵 → 1992年書目文献出版社影印", "en": "Ma Yuzao collection → National Library of China → Bibliographic Literature facsimile (1992)"},
        "repo": {"zh-Hans": "国家图书馆（马裕藻旧藏本）", "zh-Hant": "國家圖書館（馬裕藻舊藏本）", "ja": "中国国家図書館（馬裕藻旧蔵本）", "en": "National Library of China (Ma Yuzao copy)"},
        "providers": [{"id": "https://www.wikidata.org/entity/Q732353", "zh-Hans": "国家图书馆", "zh-Hant": "國家圖書館", "ja": "中国国家図書館", "en": "National Library of China"}],
        "facsimile": {"zh-Hans": "1992 年书目文献出版社影印本（原 PDF 3,258 页），剔除现代扉页、鲁迅《中国小说史略》附页及空白末页（p.1–23、3258）后，纳入 p.24–3257 共 3,234 页影印图（全 120 回入检）", "zh-Hant": "1992 年書目文獻出版社影印本（原 PDF 3,258 頁），剔除現代扉頁、魯迅《中國小說史略》附頁及空白末頁（p.1–23、3258）後，納入 p.24–3257 共 3,234 頁影印圖（全 120 回入檢）", "ja": "1992年書目文献出版社影印本（元 PDF 3,258 頁）から現代扉・魯迅附録・空白葉（p.1–23・3258）を除外し、p.24–3257 の計 3,234 画像を収録・索引化済", "en": "1992 Bibliographic Literature facsimile (3,258 PDF pp.); excluding modern wrappers and Lu Xun essay (p.1–23, 3258), all 3,234 content pages (p.24–3257, 120 chs.) are indexed and published"},
        "ref_fac": {"zh-Hans": "1992 书目文献出版社影印（国图马裕藻藏本）；2000 吉林文史出版社仿真影印（社科院文学所藏本）", "zh-Hant": "1992 書目文獻出版社影印（國圖馬裕藻藏本）；2000 吉林文史出版社仿真影印（社科院文學所藏本）", "ja": "1992 書目文献出版社（国図馬裕藻本）；2000 吉林文史出版社（社科院文学所本）", "en": "Bibliographic Literature (1992, NLC Ma Yuzao copy); Jilin Wenshi (2000, CASS copy)"},
        "notes": {"zh-Hans": "卷首高鹗叙署“乾隆辛亥冬至後五日”且无程乙本独有之《引言》，经原页核验确系乾隆五十六年（1791）程甲本。当前页序按影印 PDF 顺序标注。", "zh-Hant": "卷首高鶚敘署「乾隆辛亥冬至後五日」且無程乙本獨有之《引言》，經原頁核驗確係乾隆五十六年（1791）程甲本。當前頁序按影印 PDF 順序標註。", "ja": "高鶚叙に「乾隆辛亥冬至後五日」とあり、程乙本特有の『引言』を持たないことを確認済。影印 PDF 頁順で表示。", "en": "Verified as the 1791 Cheng A edition by Gao E's dated preface and absence of Cheng B's 1792 Yinyan."},
        "date_short": {"zh-Hans": "刊 1791（乾隆辛亥）", "zh-Hant": "刊 1791（乾隆辛亥）", "ja": "1791年木活字刊", "en": "Printed 1791"},
        "lineage_short": {"zh-Hans": "程高刻本祖本（120 回）", "zh-Hant": "程高刻本祖本（120 回）", "ja": "程高刊本祖本（120 回）", "en": "Cheng-Gao print (120 chs.)"},
        "first_leaf_hint": 24,
        "pure_range_label": "p.24–3257",
        "total_pdf_pages": 3258,
    },
]

# 仅保留在「参考总谱」中的 3 种待 OCR 版本（供书志弹窗总览展示，不含任何本机路径或 HLMxxx）
REF_ONLY_EDITIONS: list[dict] = [
    {"pub_id": "R01", "ed_id": "mengfu", "zh-Hans": "蒙府本", "zh-Hant": "蒙府本", "ja": "蒙府本", "en": "Mengfu MS", "repo": {"zh-Hans": "国家图书馆", "zh-Hant": "國家圖書館", "ja": "中国国家図書館", "en": "National Library of China"}, "date": {"zh-Hans": "清中期抄本（后补程本回次）", "zh-Hant": "清中期抄本（後補程本回次）", "ja": "清中期鈔本（後補あり）", "en": "Mid-Qing MS (with Cheng supplements)"}, "lineage": {"zh-Hans": "蒙戚系统（120 回，含配补）", "zh-Hant": "蒙戚系統（120 回，含配補）", "ja": "蒙戚系統（120 回・補配あり）", "en": "Meng-Qi branch (120 chs., mixed)"}, "extant": {"zh-Hans": "原抄 73 回，缺第 57–62、67 回；后据程甲配补该 7 回及后四十回", "zh-Hant": "原抄 73 回，缺第 57–62、67 回；後據程甲配補該 7 回及後四十回", "ja": "原鈔 73 回（57–62・67 回欠）。後年程甲本で補配し計120回", "en": "73 original chs.; Chs. 57–62, 67 and 81–120 supplied from Cheng A"}, "line_layout": {"zh-Hans": "清代写本；脂批较早期三本精简", "zh-Hant": "清代寫本；脂批較早期三本精簡", "ja": "清代写本（脂批は早期本より簡略）", "en": "Qing mansion manuscript; trimmed notes"}, "notes": {"zh-Hans": "参考书志著录，暂未纳入 ver1.0 检索库。", "zh-Hant": "參考書誌著錄，暫未納入 ver1.0 檢索庫。", "ja": "書誌参照のみ（ver1.0 検索対象外）。", "en": "Reference bibliography entry only; not indexed in ver1.0."}},
    {"pub_id": "R02", "ed_id": "liecang", "zh-Hans": "列藏本", "zh-Hant": "列藏本", "ja": "列蔵本", "en": "St. Petersburg MS", "repo": {"zh-Hans": "俄罗斯科学院东方文献研究所", "zh-Hant": "俄羅斯科學院東方文獻研究所", "ja": "ロシア科学アカデミー東洋文献研究所", "en": "Institute of Oriental Manuscripts, RAS"}, "date": {"zh-Hans": "约乾嘉年间抄本", "zh-Hant": "約乾嘉年間抄本", "ja": "乾嘉年間頃鈔本", "en": "ca. late 18th–early 19th c."}, "lineage": {"zh-Hans": "晚期脂本（78 回，缺第 5–6 回）", "zh-Hant": "晚期脂本（78 回，缺第 5–6 回）", "ja": "晩期脂本（78 回・5–6 回欠）", "en": "Late Zhiyanzhai (78 chs.)"}, "extant": {"zh-Hans": "存 78 回（缺第 5–6 回）", "zh-Hant": "存 78 回（缺第 5–6 回）", "ja": "現存 78 回（第 5・6 回欠）", "en": "78 chapters (missing Chs. 5–6)"}, "line_layout": {"zh-Hans": "清代写本；眉批、侧批与双行夹批并存", "zh-Hant": "清代寫本；眉批、側批與雙行夾批並存", "ja": "清代写本（眉批・側批・夾批あり）", "en": "Qing manuscript with marginal and interlinear notes"}, "notes": {"zh-Hans": "参考书志著录，暂未纳入 ver1.0 检索库。", "zh-Hant": "參考書誌著錄，暫未納入 ver1.0 檢索庫。", "ja": "書誌参照のみ（ver1.0 検索対象外）。", "en": "Reference bibliography entry only; not indexed in ver1.0."}},
    {"pub_id": "R03", "ed_id": "chengyi", "zh-Hans": "程乙本（仓石本）", "zh-Hant": "程乙本（倉石本）", "ja": "程乙本（倉石本）", "en": "Cheng B (Kuraishi)", "repo": {"zh-Hans": "东京大学东洋文化研究所（仓石文库）", "zh-Hant": "東京大學東洋文化研究所（倉石文庫）", "ja": "東京大学東洋文化研究所（倉石文庫）", "en": "Institute for Advanced Studies on Asia, Univ. of Tokyo"}, "date": {"zh-Hans": "乾隆五十七年壬子（1792）木活字刊", "zh-Hant": "乾隆五十七年壬子（1792）木活字刊", "ja": "乾隆57年壬子（1792）木活字刊", "en": "Printed 1792 (Qianlong 57)"}, "lineage": {"zh-Hans": "程高刻本修订本（120 回）", "zh-Hant": "程高刻本修訂本（120 回）", "ja": "程高刊本改訂本（120 回）", "en": "Revised Cheng-Gao print (120 chs.)"}, "extant": {"zh-Hans": "全 120 回（卷首附程伟元、高鹗《引言》）", "zh-Hant": "全 120 回（卷首附程偉元、高鶚《引言》）", "ja": "全 120 回（『引言』付）", "en": "120 chapters complete (with 1792 Yinyan)"}, "line_layout": {"zh-Hans": "半叶10行，行24字；木活字印本，无脂批", "zh-Hant": "半葉10行，行24字；木活字印本，無脂批", "ja": "半葉10行、行24字。木活字印本、脂批なし", "en": "10 lines per half-folio, 24 chars/line; wooden movable type"}, "notes": {"zh-Hans": "参考书志著录，暂未纳入 ver1.0 检索库。", "zh-Hant": "參考書誌著錄，暫未納入 ver1.0 檢索庫。", "ja": "書誌参照のみ（ver1.0 検索対象外）。", "en": "Reference bibliography entry only; not indexed in ver1.0."}},
]

REQUIRED_STATEMENT = {
    "label": {
        "zh-Hans": ["著录与使用说明"],
        "zh-Hant": ["著錄與使用說明"],
        "ja": ["書誌・利用条件注記"],
        "en": ["Attribution & Use Statement"],
    },
    "value": {
        "zh-Hans": ["清代古籍文本本体属公有领域。本清单所载数字化影印图像整理自网络公开流传影印本，著作权状态标记为 RightsStatements.org CNE/1.0（版权未评估）；本项目仅供非营利古籍比勘与学术研究，如涉权利异议请联系仓库撤除。引用时请同时注明原件藏馆与所据影印版次。"],
        "zh-Hant": ["清代古籍文本本體屬公有領域。本清單所載數位化影印圖像整理自網路公開流傳影印本，著作權狀態標記為 RightsStatements.org CNE/1.0（版權未評估）；本項目僅供非營利古籍比勘與學術研究，如涉權利異議請聯繫倉庫撤除。引用時請同時註明原件藏館與所據影印版次。"],
        "ja": ["清代古籍テキスト自体はパブリックドメインに属します。本マニフェスト収載画像は公開流通影印本由来であり RightsStatements.org CNE/1.0（著作権未評価）を付しています。非営利の学術校勘目的で提供しており、権利上の疑義がある場合はリポジトリへご連絡ください。"],
        "en": ["Underlying Qing texts are in the public domain. Digitized images derive from circulated facsimiles and carry RightsStatements.org CNE/1.0 (Copyright Not Evaluated). Provided for non-commercial scholarly collation; contact the repository for rights inquiries. Cite both original holding and facsimile edition."],
    },
}

PROJECT_PROVIDER = [{
    "id": PUBLIC_SITE,
    "type": "Agent",
    "label": {
        "zh-Hans": ["数字红楼梦项目（开源学术整理，非藏馆官方发布）"],
        "zh-Hant": ["數字紅樓夢項目（開源學術整理，非藏館官方發佈）"],
        "ja": ["デジタル紅楼夢プロジェクト（オープンソース学術整理・所蔵機関公式公開ではない）"],
        "en": ["Digital Hongloumeng Project (Independent Open Scholarly Edition, not official museum release)"],
    },
}]


def build_char_norm_table() -> dict[str, str]:
    cmap: dict[str, str] = {}
    vtrans = str.maketrans(VARIANT_DICT)
    for code in range(0x3400, 0xA000):
        ch = chr(code)
        nc = T2S.convert(ch).translate(vtrans)
        if len(nc) == 1 and nc != ch:
            cmap[ch] = nc
        if T2JP is not None:
            jp_ch = T2JP.convert(ch)
            if len(jp_ch) == 1 and jp_ch != nc and len(nc) == 1 and T2S.convert(jp_ch) == jp_ch and jp_ch not in cmap:
                cmap[jp_ch] = nc
    for k, v in SHINJITAI_EXTRA.items():
        if k != v:
            cmap[k] = v
    for k, v in VARIANT_DICT.items():
        if k != v:
            cmap[k] = v
    for _ in range(3):
        cmap = {k: cmap.get(v, v) for k, v in cmap.items()}
    return {k: v for k, v in cmap.items() if k != v}


def lmap(*pairs) -> dict:
    return {k: [v] for k, v in pairs}


def row_md(label_d: dict, val_d: dict) -> dict:
    return {
        "label": {k: [v] for k, v in label_d.items()},
        "value": {k: [v] for k, v in val_d.items()},
    }


def chapter_of_page_bounds(ch_rows: list[tuple[int, int, int, int, int]], pno: int) -> list[int]:
    """返回包含 pno 的全部回次（跨回共享页同时归入前后两回；无匹配归入 0 序目）。"""
    hits = [r[0] for r in ch_rows if r[1] <= pno <= r[3]]
    return hits if hits else [0]


def chapter_of_pos(ch_rows: list[tuple[int, int, int, int, int]], pno: int, char_pos: int) -> int:
    for ch, sp, sc, ep, ec in ch_rows:
        if (pno > sp or (pno == sp and char_pos >= sc)) and (pno < ep or (pno == ep and char_pos <= ec)):
            return ch
    return 0


def build_public_editions_metadata(ed_stats: dict[str, dict]) -> dict:
    today = datetime.now(timezone(os.environ.get("TZ_OFFSET") or datetime.now().astimezone().utcoffset())).strftime("%Y-%m-%d")
    editions = []
    for e in CORE_EDITIONS:
        st = ed_stats[e["ed_id"]]
        # 仅保留已直接核验的基本元数据（不输出推测年代、递藏链、外部参考影印或学术争论评述）；
        # dated_period / provenance_summary 仅作为旧版地图页只读兼容字段，回填已核验的版本类型与现存藏馆。
        editions.append({
            "id": e["pub_id"],
            "ed_id": e["ed_id"],
            "pub_id": e["pub_id"],
            "in_local_shelf": True,
            "in_public_demo": True,
            "short_name_zh": e["names"]["zh-Hans"],
            "short_name_zh_hant": e["names"]["zh-Hant"],
            "short_name_ja": e["names"]["ja"],
            "short_name_en": e["names"]["en"],
            "canonical_title": e["title_full"]["zh-Hans"],
            "canonical_title_zh_hant": e["title_full"]["zh-Hant"],
            "canonical_title_ja": e["title_full"]["ja"],
            "canonical_title_en": e["title_full"]["en"],
            "version_type": e["version_type"]["zh-Hans"],
            "version_type_zh_hant": e["version_type"]["zh-Hant"],
            "version_type_ja": e["version_type"]["ja"],
            "version_type_en": e["version_type"]["en"],
            "repo_short_zh": e["repo"]["zh-Hans"],
            "repo_short_zh_hant": e["repo"]["zh-Hant"],
            "repo_short_ja": e["repo"]["ja"],
            "repo_short_en": e["repo"]["en"],
            "repository_zh": e["repo"]["zh-Hans"],
            "repository_zh_hant": e["repo"]["zh-Hant"],
            "repository_ja": e["repo"]["ja"],
            "repository_en": e["repo"]["en"],
            "providers": e["providers"],
            "dated_period": e["version_type"]["zh-Hans"],
            "provenance_summary": f"原件现藏{e['repo']['zh-Hans']}",
            "chapters_extant": e["extant"]["zh-Hans"],
            "chapters_extant_zh_hant": e["extant"]["zh-Hant"],
            "chapters_extant_ja": e["extant"]["ja"],
            "chapters_extant_en": e["extant"]["en"],
            "interpolated_chapters": e["interp"]["zh-Hans"],
            "interpolated_chapters_zh_hant": e["interp"]["zh-Hant"],
            "interpolated_chapters_ja": e["interp"]["ja"],
            "interpolated_chapters_en": e["interp"]["en"],
            "physical_format": e["line_layout"]["zh-Hans"],
            "physical_format_zh_hant": e["line_layout"]["zh-Hant"],
            "physical_format_ja": e["line_layout"]["ja"],
            "physical_format_en": e["line_layout"]["en"],
            "rights_uri": RIGHTS_URI,
            "local_facsimile": {
                "total_pages": e["total_pdf_pages"],
                "pure_range": f"{e['pure_range_label']}（共 {st['pages']:,} 页影印图）",
                "pure_range_zh_hant": f"{e['pure_range_label']}（共 {st['pages']:,} 頁影印圖）",
                "pure_range_en": f"{e['pure_range_label']} ({st['pages']:,} digitized pp.)",
                "indexed_pages": st["pages"],
                "indexed_chapters": st["chapters"],
                "notes_zh": e["facsimile"]["zh-Hans"],
                "notes_zh_hant": e["facsimile"]["zh-Hant"],
                "notes_ja": e["facsimile"]["ja"],
                "notes_en": e["facsimile"]["en"],
            },
        })

    for r in REF_ONLY_EDITIONS:
        editions.append({
            "id": r["pub_id"],
            "ed_id": r["ed_id"],
            "pub_id": r["pub_id"],
            "in_local_shelf": False,
            "in_public_demo": False,
            "short_name_zh": r["zh-Hans"],
            "short_name_zh_hant": r["zh-Hant"],
            "short_name_ja": r["ja"],
            "short_name_en": r["en"],
            "canonical_title": r["zh-Hans"],
            "canonical_title_zh_hant": r["zh-Hant"],
            "version_type": r["lineage"]["zh-Hans"],
            "version_type_zh_hant": r["lineage"]["zh-Hant"],
            "version_type_ja": r["lineage"]["ja"],
            "version_type_en": r["lineage"]["en"],
            "repo_short_zh": r["repo"]["zh-Hans"],
            "repo_short_zh_hant": r["repo"]["zh-Hant"],
            "repo_short_ja": r["repo"]["ja"],
            "repo_short_en": r["repo"]["en"],
            "repository_zh": r["repo"]["zh-Hans"],
            "repository_zh_hant": r["repo"]["zh-Hant"],
            "repository_ja": r["repo"]["ja"],
            "repository_en": r["repo"]["en"],
            "dated_period": r["lineage"]["zh-Hans"],
            "provenance_summary": f"原件现藏{r['repo']['zh-Hans']}",
            "chapters_extant": r["extant"]["zh-Hans"],
            "chapters_extant_zh_hant": r["extant"]["zh-Hant"],
            "chapters_extant_ja": r["extant"]["ja"],
            "chapters_extant_en": r["extant"]["en"],
            "physical_format": r["line_layout"]["zh-Hans"],
            "physical_format_zh_hant": r["line_layout"]["zh-Hant"],
            "physical_format_ja": r["line_layout"]["ja"],
            "physical_format_en": r["line_layout"]["en"],
            "local_facsimile": {
                "notes_zh": r["notes"]["zh-Hans"],
                "notes_zh_hant": r["notes"]["zh-Hant"],
                "notes_ja": r["notes"]["ja"],
                "notes_en": r["notes"]["en"],
            },
        })

    return {
        "schema_version": "2.2",
        "standards": ["IIIF Presentation API 3.0", "BIBFRAME 2.0 (subset)", "Dublin Core Terms", "GB/T 3792-2021 (reference)", "RightsStatements.org CNE/1.0"],
        "updated": today,
        "editorial_note_zh": "仅记录可直接核验的基础信息（原件藏馆、版本类型、现存回数、实核行款、整理/配补注记及本系统影印 PDF 页序）；未经逐件考证的推算年代与递藏链不作强行著录。页码均为影印 PDF 页序，尚未与原书版心叶码逐叶核对。",
        "editorial_note_zh_hant": "僅記錄可直接核驗的基礎資訊（原件藏館、版本類型、現存回數、實核行款、整理/配補註記及本系統影印 PDF 頁序）；未經逐件考證的推算年代與遞藏鏈不作強行著錄。頁碼均為影印 PDF 頁序，尚未與原書版心葉碼逐葉核對。",
        "editorial_note_ja": "直接確認可能な基本情報（原本所蔵機関・種別・現存回次・確認行款・整理補配注記・影印PDF頁順）のみを記載し、未検証の推定年代や伝来経緯は省略しています。頁番号は影印 PDF 頁順です（原本葉番号未校合）。",
        "editorial_note_en": "Lists only directly verified baseline facts (holding institution, edition type, extant chapters, checked layout, editing/interpolation notes, and digitized PDF page range); speculative dates and unverified provenance chains are omitted. Page numbers follow PDF order rather than original folio counts.",
        "editions": editions,
    }


def build_bibframe_jsonld(ed_stats: dict[str, dict]) -> dict:
    base = PUBLIC_IIIF_BASE
    today = datetime.now().astimezone().strftime("%Y-%m-%d")
    work_id = f"{base}/bib/work/hongloumeng"
    graph = [
        {
            "@id": f"{base}/bib/bibframe.jsonld",
            "@type": "dcterms:BibliographicResource",
            "dcterms:title": [{"@value": "《红楼梦》九部核心影印材料基础书目（BIBFRAME 2.0 子集）", "@language": "zh-Hans"}, {"@value": "Dream of the Red Chamber Nine-Edition Facsimile Bibliographic Graph (BIBFRAME 2.0 Subset)", "@language": "en"}],
            "dcterms:modified": today,
            "dcterms:description": "Conceptual reference to IFLA LRM separating work, textual branch, digitized facsimile instance, and original holding institution notes; cataloguing refers to GB/T 3792-2021 (superseding historical GB/T 3792.7-2008).",
        },
        {
            "@id": work_id,
            "@type": "bf:Work",
            "dcterms:title": [
                {"@value": "红楼梦", "@language": "zh-Hans"},
                {"@value": "紅樓夢", "@language": "zh-Hant"},
                {"@value": "紅楼夢", "@language": "ja"},
                {"@value": "Dream of the Red Chamber", "@language": "en"},
            ],
            "bf:title": [
                {"@type": "bf:Title", "bf:mainTitle": "紅樓夢"},
                {"@type": "bf:VariantTitle", "bf:mainTitle": "石頭記"},
                {"@type": "bf:VariantTitle", "bf:mainTitle": "脂硯齋重評石頭記"},
                {"@type": "bf:VariantTitle", "bf:mainTitle": "情僧錄"},
                {"@type": "bf:VariantTitle", "bf:mainTitle": "風月寶鑑"},
                {"@type": "bf:VariantTitle", "bf:mainTitle": "金陵十二釵"},
            ],
            "bf:contribution": {
                "@type": "bf:Contribution",
                "bf:agent": {
                    "@id": "https://www.wikidata.org/entity/Q182874",
                    "@type": "bf:Person",
                    "rdfs:label": [
                        {"@value": "曹雪芹", "@language": "zh-Hans"},
                        {"@value": "曹雪芹", "@language": "zh-Hant"},
                        {"@value": "曹雪芹", "@language": "ja"},
                        {"@value": "Cao Xueqin", "@language": "en"},
                    ],
                },
                "bf:role": {"@id": "http://id.loc.gov/vocabulary/relators/aut"},
            },
            "dcterms:language": {"@id": "http://id.loc.gov/vocabulary/languages/chi"},
            "dcterms:conformsTo": [
                "http://iiif.io/api/presentation/3/",
                "http://id.loc.gov/ontologies/bibframe/",
            ],
        },
    ]

    for e in CORE_EDITIONS:
        eid = e["ed_id"]
        st = ed_stats[eid]
        branch_id = f"{base}/bib/branch/{eid}"
        inst_id = f"{base}/bib/facsimile/{eid}"
        manifest_url = f"{base}/iiif/3/{eid}/manifest.json"

        # 文本版本支系（仅保留名称与经核验的原件藏馆关联）
        graph.append({
            "@id": branch_id,
            "@type": "bf:Work",
            "bf:expressionOf": {"@id": work_id},
            "rdfs:label": [{"@value": v, "@language": k} for k, v in e["names"].items()],
            "dcterms:source": [
                {
                    "@id": p["id"],
                    "@type": "bf:Organization",
                    "rdfs:label": [{"@value": p[k], "@language": k} for k in ("zh-Hans", "zh-Hant", "ja", "en")],
                }
                for p in e["providers"]
            ],
        })
        # 本项目数字化影印载体（仅保留已核验的载体信息与 IIIF 清单链接）
        graph.append({
            "@id": inst_id,
            "@type": ["bf:Instance", "bf:Electronic"],
            "bf:instanceOf": {"@id": branch_id},
            "bf:identifiedBy": [
                {"@type": "bf:Local", "rdf:value": e["pub_id"]},
                {"@type": "bf:Identifier", "rdf:value": eid},
            ],
            "dcterms:identifier": e["pub_id"],
            "dcterms:title": [{"@value": v, "@language": k} for k, v in e["title_full"].items()],
            "dcterms:type": e["version_type"]["zh-Hans"],
            "dcterms:extent": f"{st['pages']} digitized facsimile images ({e['pure_range_label']}); {st['chapters']} navigation chapter entries",
            "dcterms:rights": {"@id": RIGHTS_URI},
            "bf:note": [
                {"@type": "bf:Note", "bf:noteType": "layout_and_commentary", "rdfs:label": e["line_layout"]["zh-Hans"]},
                {"@type": "bf:Note", "bf:noteType": "extent_and_interpolation", "rdfs:label": e["interp"]["zh-Hans"]},
                {"@type": "bf:Note", "bf:noteType": "facsimile_source", "rdfs:label": e["facsimile"]["zh-Hans"]},
            ],
            "rdfs:seeAlso": {
                "@id": manifest_url,
                "dcterms:format": "application/ld+json;profile=\"http://iiif.io/api/presentation/3/context.json\"",
            },
        })

    return {
        "@context": {
            "bf": "http://id.loc.gov/ontologies/bibframe/",
            "dcterms": "http://purl.org/dc/terms/",
            "rdfs": "http://www.w3.org/2000/01/rdf-schema#",
            "rdf": "http://www.w3.org/1999/02/22-rdf-syntax-ns#",
        },
        "@graph": graph,
    }


def upload_manifests_to_cos():
    from qcloud_cos import CosConfig, CosS3Client
    cred_p = Path.home() / ".tencent_cos.json"
    cfg = json.loads(cred_p.read_text(encoding="utf-8"))
    cos_cfg = CosConfig(
        Region=cfg["region"], SecretId=cfg["secret_id"], SecretKey=cfg["secret_key"],
        Scheme="https", Proxies={"http": "", "https": ""},
    )
    client = CosS3Client(cos_cfg)
    bucket = cfg["bucket"]

    files = [
        (OUT_DIR / "guji/iiif/3/collection.json", "guji/iiif/3/collection.json"),
        (OUT_DIR / "data/bibframe.jsonld", "guji/bib/bibframe.jsonld"),
    ]
    for e in CORE_EDITIONS:
        eid = e["ed_id"]
        files.append((OUT_DIR / f"guji/iiif/3/{eid}/manifest.json", f"guji/iiif/3/{eid}/manifest.json"))

    for src, key in files:
        client.put_object(
            Bucket=bucket,
            Body=src.read_bytes(),
            Key=key,
            ContentType="application/ld+json; charset=utf-8" if key.endswith((".json", ".jsonld")) else "application/json; charset=utf-8",
            CacheControl="public, max-age=3600",
        )
        print(f"  [COS] uploaded {key} ({src.stat().st_size/1024:.1f} KB)", flush=True)


def upload_data_shards_to_cos():
    import gzip
    from concurrent.futures import ThreadPoolExecutor, as_completed
    from qcloud_cos import CosConfig, CosS3Client
    cred_p = Path.home() / ".tencent_cos.json"
    cfg = json.loads(cred_p.read_text(encoding="utf-8"))
    cos_cfg = CosConfig(
        Region=cfg["region"], SecretId=cfg["secret_id"], SecretKey=cfg["secret_key"],
        Scheme="https", Proxies={"http": "", "https": ""},
    )
    client = CosS3Client(cos_cfg)
    bucket = cfg["bucket"]
    data_root = OUT_DIR / "data"
    items = []
    for name in ("core_meta.json", "cite_config.json", "editions_metadata.json"):
        p = data_root / name
        if p.exists():
            items.append((p, f"guji/data/{name}"))
    for sub in ("text", "align", "boxes"):
        for p in sorted((data_root / sub).rglob("*.json")):
            if not p.name.startswith("._"):
                items.append((p, f"guji/data/{p.relative_to(data_root).as_posix()}"))

    def _put(it):
        src, key = it
        gz = gzip.compress(src.read_bytes(), compresslevel=6)
        client.put_object(
            Bucket=bucket, Body=gz, Key=key,
            ContentType="application/json; charset=utf-8",
            ContentEncoding="gzip", CacheControl="public, max-age=86400",
        )
        return len(gz)

    total_gz = 0
    with ThreadPoolExecutor(max_workers=16) as ex:
        for sz in ex.map(_put, items):
            total_gz += sz
    print(f"  [COS] uploaded {len(items)} gzipped data shards ({total_gz/1024/1024:.2f} MB)", flush=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--upload-manifests", action="store_true")
    ap.add_argument("--upload-data", action="store_true")
    args = ap.parse_args()

    con = sqlite3.connect(str(DB_PATH))
    con.row_factory = sqlite3.Row

    data_dir = OUT_DIR / "data"
    text_dir = data_dir / "text"
    boxes_dir = data_dir / "boxes"
    align_dir = data_dir / "align"
    for d in (text_dir, boxes_dir, align_dir):
        d.mkdir(parents=True, exist_ok=True)
    # 清理旧的 align/text/boxes 分片避免残余（跳过 macOS ._* 元数据）
    for f in list(text_dir.glob("*.json")) + list(align_dir.glob("*.json")):
        if not f.name.startswith("._") and f.exists():
            f.unlink()

    editions_out = []
    cite_editions = {}
    chapters_out = {}
    ed_stats = {}
    col_manifests = []
    page_ch_map: dict[tuple[str, int], int] = {}
    total_pages_all = 0
    total_chars_all = 0

    print("=== [1/4] 导出 9 本全文检索分片、按回字框分片与完整 IIIF v3 清单 ===")
    for e in CORE_EDITIONS:
        eid = e["ed_id"]
        pid = e["pub_id"]
        ed_row = con.execute("SELECT * FROM editions WHERE ed_id=?", (eid,)).fetchone()
        ch_rows_raw = con.execute(
            "SELECT chapter, start_page, start_char, end_page, end_char FROM chapters WHERE ed_id=? ORDER BY chapter",
            (eid,),
        ).fetchall()
        ch_rows = [(r["chapter"], r["start_page"], r["start_char"], r["end_page"], r["end_char"]) for r in ch_rows_raw]
        chapters_out[eid] = [list(x) for x in ch_rows]

        ed_box_dir = boxes_dir / eid
        ed_box_dir.mkdir(parents=True, exist_ok=True)
        for old_b in ed_box_dir.glob("*.json"):
            if not old_b.name.startswith("._") and old_b.exists():
                old_b.unlink()

        text_rows = []
        boxes_by_ch: dict[int, dict[str, list[int]]] = defaultdict(dict)
        all_pnos: list[int] = []
        ch_pno_lists: dict[int, list[int]] = defaultdict(list)
        canvases = []
        ed_chars = 0

        manifest_url = f"{PUBLIC_IIIF_BASE}/iiif/3/{eid}/manifest.json"

        for r in con.execute("SELECT page_no, img_w, img_h, banxin, norm_text, orig_text, boxes_z FROM pages WHERE ed_id=? ORDER BY page_no", (eid,)):
            pno = int(r["page_no"])
            w, h = int(r["img_w"]), int(r["img_h"])
            nt = r["norm_text"]
            ot = r["orig_text"]
            all_pnos.append(pno)
            ed_chars += len(nt)
            text_rows.append([pno, w, h, r["banxin"] or "", nt, ot])

            boxes = json.loads(zlib.decompress(r["boxes_z"]).decode("ascii"))
            flat = []
            for bx in boxes:
                flat.extend(bx)

            chs = chapter_of_page_bounds(ch_rows, pno)
            page_ch_map[(eid, pno)] = chs[0]
            for c_num in chs:
                boxes_by_ch[c_num][str(pno)] = flat
                ch_pno_lists[c_num].append(pno)

            img_url = f"{COS_BASE}/images/{eid}/page_{pno:04d}.jpg"
            canvas_id = f"{PUBLIC_IIIF_BASE}/iiif/3/{eid}/canvas/p{pno}"
            canvases.append({
                "id": canvas_id,
                "type": "Canvas",
                "label": lmap(
                    ("zh-Hans", f"{e['names']['zh-Hans']} 影印 p.{pno}"),
                    ("zh-Hant", f"{e['names']['zh-Hant']} 影印 p.{pno}"),
                    ("ja", f"{e['names']['ja']} 影印 p.{pno}"),
                    ("en", f"{e['names']['en']}, facsimile p.{pno}"),
                ),
                "width": w,
                "height": h,
                "items": [{
                    "id": f"{canvas_id}/page",
                    "type": "AnnotationPage",
                    "items": [{
                        "id": f"{canvas_id}/page/image",
                        "type": "Annotation",
                        "motivation": "painting",
                        "body": {"id": img_url, "type": "Image", "format": "image/jpeg", "width": w, "height": h},
                        "target": canvas_id,
                    }],
                }],
            })

        # 写文本分片
        (text_dir / f"{eid}.json").write_text(json.dumps(text_rows, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
        # 写字框分片（按回次）
        for c_num, bdict in sorted(boxes_by_ch.items()):
            (ed_box_dir / f"ch_{c_num:03d}.json").write_text(json.dumps(bdict, separators=(",", ":")), encoding="utf-8")

        # 构建完整 structures（涵盖全部现存回次 + 未归回页）
        structures = []
        if 0 in ch_pno_lists:
            structures.append({
                "id": f"{PUBLIC_IIIF_BASE}/iiif/3/{eid}/range/front",
                "type": "Range",
                "label": lmap(("zh-Hans", "未归回页（序目/扉页/空页）"), ("zh-Hant", "未歸回頁（序目/扉頁/空頁）"), ("ja", "未帰属頁（序・目録・空白頁等）"), ("en", "Unassigned Pages (Front Matter / Blank)")),
                "items": [{"id": f"{PUBLIC_IIIF_BASE}/iiif/3/{eid}/canvas/p{p}", "type": "Canvas"} for p in ch_pno_lists[0]],
            })
        for c_num, sp, sc, ep, ec in ch_rows:
            cpnos = [p for p in all_pnos if sp <= p <= ep]
            if not cpnos:
                continue
            is_virtual_18 = (c_num == 18 and eid in ("gengchen", "jimao"))
            structures.append({
                "id": f"{PUBLIC_IIIF_BASE}/iiif/3/{eid}/range/ch{c_num}",
                "type": "Range",
                "label": lmap(
                    ("zh-Hans", f"第{c_num}回（原未分回，导航拟分）" if is_virtual_18 else f"第{c_num}回"),
                    ("zh-Hant", f"第{c_num}回（原未分回，導航擬分）" if is_virtual_18 else f"第{c_num}回"),
                    ("ja", f"第{c_num}回（原未分回・便宜区分）" if is_virtual_18 else f"第{c_num}回"),
                    ("en", f"Chapter {c_num} (editorial split; undivided in MS)" if is_virtual_18 else f"Chapter {c_num}"),
                ),
                "items": [{"id": f"{PUBLIC_IIIF_BASE}/iiif/3/{eid}/canvas/p{p}", "type": "Canvas"} for p in cpnos],
            })

        # 动态生成精确的 summary（始终与 len(canvases) 严格相等！）
        n_cv = len(canvases)
        n_ch = len(ch_rows)
        summary_obj = lmap(
            ("zh-Hans", f"{e['extant']['zh-Hans']}；本清单共收 {n_cv:,} 页影印图像（{e['pure_range_label']}）"),
            ("zh-Hant", f"{e['extant']['zh-Hant']}；本清單共收 {n_cv:,} 頁影印圖像（{e['pure_range_label']}）"),
            ("ja", f"{e['extant']['ja']}。本マニフェストは計 {n_cv:,} 画像（{e['pure_range_label']}）を収録"),
            ("en", f"{e['extant']['en']}; this manifest publishes {n_cv:,} digitized facsimile pages ({e['pure_range_label']})"),
        )
        metadata_rows = [
            row_md({"zh-Hans": "公开编号", "zh-Hant": "公開編號", "ja": "公開ID", "en": "Edition ID"}, {k: pid for k in ("zh-Hans", "zh-Hant", "ja", "en")}),
            row_md({"zh-Hans": "标准书名", "zh-Hant": "標準書名", "ja": "標準書名", "en": "Canonical Title"}, e["title_full"]),
            row_md({"zh-Hans": "版本类型", "zh-Hant": "版本類型", "ja": "版本種別", "en": "Edition Type"}, e["version_type"]),
            row_md({"zh-Hans": "原件现存藏馆（非本清单发布方）", "zh-Hant": "原件現存藏館（非本清單發佈方）", "ja": "原本所蔵機関（本公開元ではない）", "en": "Original Holding Institution (not publisher)"}, e["repo"]),
            row_md({"zh-Hans": "现存回数", "zh-Hant": "現存回數", "ja": "現存回次", "en": "Extent"}, e["extant"]),
            row_md({"zh-Hans": "行款版式与批语", "zh-Hant": "行款版式與批語", "ja": "行款・書誌・批語", "en": "Format & Layout"}, e["line_layout"]),
            row_md({"zh-Hans": "整理与配补说明", "zh-Hant": "整理與配補說明", "ja": "整理・補配注記", "en": "Editing & Interpolation Notes"}, e["interp"]),
            row_md({"zh-Hans": "数字化影印载体（本清单所据）", "zh-Hant": "數位化影印載體（本清單所據）", "ja": "デジタル影印資料（本マニフェスト底本）", "en": "Digitized Facsimile Source"}, e["facsimile"]),
        ]

        man_obj = {
            "@context": "http://iiif.io/api/presentation/3/context.json",
            "id": manifest_url,
            "type": "Manifest",
            "label": lmap(
                ("zh-Hans", f"{e['names']['zh-Hans']}（{pid}）"),
                ("zh-Hant", f"{e['names']['zh-Hant']}（{pid}）"),
                ("ja", f"{e['names']['ja']}（{pid}）"),
                ("en", f"{e['names']['en']} ({pid})"),
            ),
            "summary": summary_obj,
            "rights": RIGHTS_URI,
            "requiredStatement": REQUIRED_STATEMENT,
            "provider": PROJECT_PROVIDER,
            "viewingDirection": "right-to-left",
            "behavior": ["paged"],
            "metadata": metadata_rows,
            "seeAlso": [{
                "id": f"{PUBLIC_IIIF_BASE}/bib/bibframe.jsonld",
                "type": "Dataset",
                "label": {"en": ["BIBFRAME 2.0 / IFLA LRM Bibliographic Graph"]},
                "format": "application/ld+json",
            }],
            "items": canvases,
            "structures": structures,
        }
        man_dir = OUT_DIR / f"guji/iiif/3/{eid}"
        man_dir.mkdir(parents=True, exist_ok=True)
        (man_dir / "manifest.json").write_text(json.dumps(man_obj, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")

        col_manifests.append({
            "id": manifest_url,
            "type": "Manifest",
            "label": lmap(
                ("zh-Hans", f"{pid} {e['names']['zh-Hans']}（{n_cv:,} 页 / {n_ch} 回）"),
                ("zh-Hant", f"{pid} {e['names']['zh-Hant']}（{n_cv:,} 頁 / {n_ch} 回）"),
                ("ja", f"{pid} {e['names']['ja']}（{n_cv:,} 画像 / {n_ch} 回）"),
                ("en", f"{pid} {e['names']['en']} ({n_cv:,} pp. / {n_ch} chs.)"),
            ),
        })

        ed_stats[eid] = {"pages": n_cv, "chapters": n_ch, "chars": ed_chars}
        total_pages_all += n_cv
        total_chars_all += ed_chars

        editions_out.append({
            "ed_id": eid,
            "pub_id": pid,
            "mid": pid,
            "zh_name": e["names"]["zh-Hans"],
            "zh_hant_name": e["names"]["zh-Hant"],
            "ja_name": e["names"]["ja"],
            "en_name": e["names"]["en"],
            "short_zh": e["short"]["zh-Hans"],
            "short_zh_hant": e["short"]["zh-Hant"],
            "short_ja": e["short"]["ja"],
            "short_en": e["short"]["en"],
            "zh_desc": f"{e['lineage_short']['zh-Hans']} · 全 {n_cv:,} 页影印图（{e['pure_range_label']}）",
            "zh_hant_desc": f"{e['lineage_short']['zh-Hant']} · 全 {n_cv:,} 頁影印圖（{e['pure_range_label']}）",
            "ja_desc": f"{e['lineage_short']['ja']} ・ 計 {n_cv:,} 画像（{e['pure_range_label']}）",
            "en_desc": f"{e['lineage_short']['en']} · {n_cv:,} facsimile pp. ({e['pure_range_label']})",
            "first_leaf": all_pnos[0],
            "pure_leaves": n_cv,
            "showcase_pnos": all_pnos,
            "max_pno": all_pnos[-1],
            "sample_w": int(ed_row["sample_w"]),
            "sample_h": int(ed_row["sample_h"]),
            "manifest_url": manifest_url,
            "page_chapters": {str(p): chs for p, chs in [(p, chapter_of_page_bounds(ch_rows, p)) for p in all_pnos]},
        })
        cite_editions[eid] = {
            "mid": pid,
            "pub_id": pid,
            "zh": e["names"]["zh-Hans"],
            "zh-Hant": e["names"]["zh-Hant"],
            "ja": e["names"]["ja"],
            "en": e["names"]["en"],
            "short": e["short"],
            "public_pages": all_pnos,
            "w": int(ed_row["sample_w"]),
            "h": int(ed_row["sample_h"]),
            "chapters": [[c, sp, sc, ep] for c, sp, sc, ep, _ in ch_rows],
        }
        print(f"  [{pid} {eid:8s}] {n_cv:4d} 页 | {n_ch:3d} 回 | {ed_chars:7,} 字 | 分片 {len(boxes_by_ch):3d} 个")

    print("\n=== [2/4] 按回次分片导出全部 62,013 个锚点段与 293,474 条跨本对齐 ===")
    seg_by_ch: dict[int, dict[str, list]] = defaultdict(lambda: defaultdict(list))
    al_by_ch: dict[int, dict[str, list]] = defaultdict(dict)
    ch_lookup = {e["ed_id"]: [(r[0], r[1], r[2], r[3], r[4]) for r in chapters_out[e["ed_id"]]] for e in CORE_EDITIONS}

    seg_owner_ch: dict[tuple[str, int, int], int] = {}
    seg_cnt = 0
    for r in con.execute("SELECT ed_id, page_no, seg_idx, char_start, char_end FROM page_segments ORDER BY ed_id, page_no, seg_idx"):
        eid, pno = r["ed_id"], int(r["page_no"])
        if eid not in ch_lookup:
            continue
        sidx = int(r["seg_idx"])
        ch = chapter_of_pos(ch_lookup[eid], pno, (int(r["char_start"]) + int(r["char_end"])) // 2)
        seg_owner_ch[(eid, pno, sidx)] = ch
        seg_by_ch[ch][f"{eid}:{pno}"].append([sidx, int(r["char_start"]), int(r["char_end"])])
        seg_cnt += 1

    al_cnt = 0
    for r in con.execute("SELECT src_ed, src_page, src_seg, dst_ed, dst_page, dst_page_span, dst_char_start, dst_char_end, shared_ngrams, confidence FROM page_alignments"):
        se, sp, de, dp = r["src_ed"], int(r["src_page"]), r["dst_ed"], int(r["dst_page"])
        if se not in ch_lookup or de not in ch_lookup:
            continue
        sidx = int(r["src_seg"])
        ch = seg_owner_ch.get((se, sp, sidx), page_ch_map.get((se, sp), 0))
        key = f"{se}:{sp}:{sidx}:{de}"
        al_by_ch[ch][key] = [dp, int(r["dst_page_span"]), int(r["dst_char_start"]), int(r["dst_char_end"]), int(r["shared_ngrams"]), round(float(r["confidence"]), 3)]
        al_cnt += 1

    all_align_chs = sorted(set(seg_by_ch.keys()) | set(al_by_ch.keys()))
    for ch in all_align_chs:
        obj = {"seg": dict(seg_by_ch[ch]), "al": al_by_ch[ch]}
        (align_dir / f"ch_{ch:03d}.json").write_text(json.dumps(obj, separators=(",", ":")), encoding="utf-8")
    print(f"  导出 {len(all_align_chs)} 个回次对齐分片 | segments={seg_cnt:,} | alignments={al_cnt:,}")

    con.close()

    print("\n=== [3/4] 写入 collection.json / core_meta.json / cite_config.json / editions_metadata.json / bibframe.jsonld ===")
    col_obj = {
        "@context": "http://iiif.io/api/presentation/3/context.json",
        "id": f"{PUBLIC_IIIF_BASE}/iiif/3/collection.json",
        "type": "Collection",
        "label": lmap(
            ("zh-Hans", "《红楼梦》早期九部核心版本影印影像集（IIIF v3）"),
            ("zh-Hant", "《紅樓夢》早期九部核心版本影印影像集（IIIF v3）"),
            ("ja", "『紅楼夢』早期九種核心版本影印画像コレクション（IIIF v3）"),
            ("en", "Nine Core Early Editions of Dream of the Red Chamber (IIIF v3)"),
        ),
        "summary": lmap(
            ("zh-Hans", f"收录甲戌、己卯、庚辰、舒序、郑藏、戚序（有正大字本）、杨藏·梦稿、甲辰及程甲本九部核心版本，共 {total_pages_all:,} 页影印图像。"),
            ("zh-Hant", f"收錄甲戌、己卯、庚辰、舒序、鄭藏、戚序（有正大字本）、楊藏·夢稿、甲辰及程甲本九部核心版本，共 {total_pages_all:,} 頁影印圖像。"),
            ("ja", f"甲戌・己卯・庚辰・舒序・鄭蔵・戚序（有正大字本）・楊蔵夢稿・甲辰・程甲の9種核心版本、計 {total_pages_all:,} 画像を収録。"),
            ("en", f"Includes 9 core early editions ({total_pages_all:,} digitized facsimile pages total) for scholarly collation."),
        ),
        "rights": RIGHTS_URI,
        "requiredStatement": REQUIRED_STATEMENT,
        "items": col_manifests,
    }
    (OUT_DIR / "guji/iiif/3/collection.json").write_text(json.dumps(col_obj, ensure_ascii=False, indent=2), encoding="utf-8")

    cmap = build_char_norm_table()
    cmap_pairs = "".join(f"{k}{v}" for k, v in cmap.items() if len(k) == 1 and len(v) == 1)
    core_meta = {
        "version": "v1.0-full",
        "sharded": True,
        "cos_base": COS_BASE,
        "public_iiif_base": PUBLIC_IIIF_BASE,
        "collection_url": f"{PUBLIC_IIIF_BASE}/iiif/3/collection.json",
        "bibframe_url": "./data/bibframe.jsonld",
        "total_pages": total_pages_all,
        "total_chars": total_chars_all,
        "total_chapters": sum(len(v) for v in chapters_out.values()),
        "scope_zh": f"九部早期核心版本全量收录（共 {total_pages_all:,} 页 / 581 回 · 标准 IIIF v3）",
        "scope_zh_hant": f"九部早期核心版本全量收錄（共 {total_pages_all:,} 頁 / 581 回 · 標準 IIIF v3）",
        "scope_ja": f"早期九種核心版本全量収録（計 {total_pages_all:,} 画像 / 581 回 ・ IIIF v3 準拠）",
        "scope_en": f"All 9 core early editions ({total_pages_all:,} facsimile pp. / 581 chs. · IIIF v3)",
        "cmap_pairs": cmap_pairs,
        "editions": editions_out,
        "chapters": chapters_out,
    }
    (data_dir / "core_meta.json").write_text(json.dumps(core_meta, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")

    cite_cfg = {
        "public_site": PUBLIC_SITE,
        "public_iiif_base": PUBLIC_IIIF_BASE,
        "editions": cite_editions,
    }
    (data_dir / "cite_config.json").write_text(json.dumps(cite_cfg, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")

    pub_ed_meta = build_public_editions_metadata(ed_stats)
    (data_dir / "editions_metadata.json").write_text(json.dumps(pub_ed_meta, ensure_ascii=False, indent=2), encoding="utf-8")

    bibframe = build_bibframe_jsonld(ed_stats)
    (data_dir / "bibframe.jsonld").write_text(json.dumps(bibframe, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"  [OK] 全量静态发布包完成！共 {len(CORE_EDITIONS)} 本 / {total_pages_all:,} 页 / {total_chars_all:,} 字 / cmap={len(cmap):,}")
    if args.upload_manifests:
        print("\n=== [4/4] 上传 9 套 manifest.json / collection.json / bibframe.jsonld 至腾讯云 COS ===")
        upload_manifests_to_cos()
    if args.upload_data:
        print("\n=== [5/5] 上传全部预压缩 data/ 分片至腾讯云 COS ===")
        upload_data_shards_to_cos()


if __name__ == "__main__":
    main()
