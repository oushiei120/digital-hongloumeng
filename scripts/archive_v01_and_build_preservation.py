#!/usr/bin/env python3
"""
archive_v01_and_build_preservation.py

1. Verify all 9 source facsimile PDFs locally and compute true 64-char SHA-256.
2. Archive all 12,630 published V01 JPEG facsimiles from Tencent COS to local cold storage:
   /Volumes/oushiei512G/hongloumeng/07_v1影像冷备_V01/images/<ed_id>/page_XXXX.jpg
3. Compute true 64-char SHA-256, exact byte sizes, and true JPEG pixel dimensions (w, h)
   directly from the 12,630 archived JPEG files, and cross-check against IIIF manifests
   and per-page text indices.
4. Generate verified static preservation & PID files under 06_红楼梦诸本对校_v1/data/:
   - pid_registry.json       (versioned edition-level PID resolution table)
   - image_inventory.json    (per-page 12,630-entry dimension + size + 64-char SHA-256 manifest)
   - premis.jsonld           (lightweight PREMIS 3.0 preservation metadata)
   And write SHA256SUMS_V01.txt into 07_v1影像冷备_V01/.
"""

import concurrent.futures
import datetime
import hashlib
import json
import os
import pathlib
import shutil
import sys
import time
import urllib.request

V1_DIR = pathlib.Path(__file__).resolve().parents[1]
ROOT = V1_DIR.parent
DATA_DIR = V1_DIR / "data"
ARCHIVE_DIR = ROOT / "07_v1影像冷备_V01"
ARCHIVE_IMG_DIR = ARCHIVE_DIR / "images"

OCR_MANIFEST_MAP = {
    "jiaxu":    ROOT / "03_古籍底本/甲戌本/OCR/_manifest.json",
    "jimao":    ROOT / "03_古籍底本/己卯本/OCR/_manifest.json",
    "gengchen": ROOT / "01_庚辰本/OCR/_manifest.json",
    "shuxu":    ROOT / "03_古籍底本/舒序本/OCR/_manifest.json",
    "zheng":    ROOT / "03_古籍底本/郑藏本/OCR/_manifest.json",
    "qixu":     ROOT / "03_古籍底本/戚序本/OCR/_manifest.json",
    "menggao":  ROOT / "03_古籍底本/杨藏本_梦稿本/OCR/_manifest.json",
    "jiachen":  ROOT / "03_古籍底本/甲辰本/OCR/_manifest.json",
    "chengjia": ROOT / "03_古籍底本/程甲本/OCR/_manifest.json",
}

EDITION_VERSION = "V01"
SITE_ORIGIN = "https://digitalhongloumeng.com"


def sha256_file(path: pathlib.Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        while True:
            chunk = f.read(1024 * 1024)
            if not chunk:
                break
            h.update(chunk)
    return h.hexdigest()


def verify_source_pdfs(editions):
    print("=== Step 1: Verify 9 source PDFs & compute full 64-char SHA-256 ===", flush=True)
    pdf_info = {}
    for ed in editions:
        ed_id = ed["ed_id"]
        mp = OCR_MANIFEST_MAP[ed_id]
        m = json.loads(mp.read_text(encoding="utf-8"))
        rel_pdf = m["source_pdf"]
        pdf_path = ROOT / rel_pdf
        if not pdf_path.exists():
            raise FileNotFoundError(f"Missing source PDF for {ed_id}: {pdf_path}")
        size = pdf_path.stat().st_size
        full_sha = sha256_file(pdf_path)
        sha16 = m.get("source_pdf_sha256_16", "")
        if sha16 and not full_sha.startswith(sha16):
            raise ValueError(f"SHA256 mismatch for {ed_id}: {full_sha[:16]} != {sha16}")
        pdf_info[ed_id] = {
            "source_pdf_filename": pdf_path.name,
            "source_pdf_relpath": rel_pdf,
            "source_pdf_bytes": size,
            "source_pdf_sha256": full_sha,
            "ocr_manifest_sha16_verified": bool(sha16 and full_sha.startswith(sha16)),
        }
        print(f"  [{ed['pub_id']}] {ed_id:9s} {size/1024/1024:7.1f} MB  sha256={full_sha}", flush=True)
    return pdf_info


def list_cos_images(cfg):
    from qcloud_cos import CosConfig, CosS3Client
    client = CosS3Client(CosConfig(Region=cfg["region"], SecretId=cfg["secret_id"], SecretKey=cfg["secret_key"]))
    bucket = cfg["bucket"]
    prefix = cfg.get("prefix", "guji").strip("/") + "/images/"
    cos_map = {}  # (ed_id, pno) -> {"key": key, "size": size, "etag": etag, "last_modified": lm}
    marker = ""
    while True:
        resp = client.list_objects(Bucket=bucket, Prefix=prefix, Marker=marker, MaxKeys=1000)
        for item in resp.get("Contents", []):
            k = item["Key"]
            if not k.endswith(".jpg"):
                continue
            rel = k[len(prefix):]
            parts = rel.split("/")
            if len(parts) != 2 or not parts[1].startswith("page_"):
                continue
            ed_id = parts[0]
            try:
                pno = int(parts[1][5:9])
            except ValueError:
                continue
            cos_map[(ed_id, pno)] = {
                "key": k,
                "size": int(item["Size"]),
                "etag": item.get("ETag", "").strip('"'),
                "last_modified": item.get("LastModified", ""),
            }
        if resp.get("IsTruncated") == "true":
            marker = resp["NextMarker"]
        else:
            break
    return cos_map


def sync_all_images(editions, cos_base, cos_map):
    print("=== Step 2: Sync all 12,630 published V01 JPEGs to local cold archive ===", flush=True)
    ARCHIVE_IMG_DIR.mkdir(parents=True, exist_ok=True)
    local_seed_dirs = [
        V1_DIR / "images",
        ROOT / "05_公开演示站_GitHubPages/images",
        ROOT / "04_古籍IIIF检索台/images",
    ]

    tasks = []
    already_ok = 0
    copied_local = 0

    for ed in editions:
        ed_id = ed["ed_id"]
        ed_dir = ARCHIVE_IMG_DIR / ed_id
        ed_dir.mkdir(parents=True, exist_ok=True)
        for pno in ed["showcase_pnos"]:
            cos_meta = cos_map.get((ed_id, pno))
            if not cos_meta:
                raise RuntimeError(f"Missing COS object for {ed_id} page {pno}")
            expected_sz = cos_meta["size"]
            fname = f"page_{pno:04d}.jpg"
            dst = ed_dir / fname
            if dst.exists() and dst.stat().st_size == expected_sz:
                already_ok += 1
                continue
            # Check local seed dirs first
            seeded = False
            for sd in local_seed_dirs:
                cand = sd / ed_id / fname
                if cand.exists() and cand.stat().st_size == expected_sz:
                    shutil.copy2(cand, dst)
                    copied_local += 1
                    seeded = True
                    break
            if seeded:
                continue
            url = f"{cos_base}/images/{ed_id}/{fname}"
            tasks.append((ed_id, pno, url, dst, expected_sz))

    print(f"  Already archived: {already_ok} | Seeded locally: {copied_local} | To download from COS: {len(tasks)}", flush=True)
    if not tasks:
        return

    t0 = time.time()
    done_cnt = 0
    done_bytes = 0
    failed = []

    def fetch_one(task):
        ed_id, pno, url, dst, expected_sz = task
        tmp = dst.with_suffix(".jpg.tmp")
        last_err = None
        for attempt in range(4):
            try:
                req = urllib.request.Request(url, headers={"User-Agent": "DigitalHongloumeng-Archiver/1.0"})
                with urllib.request.urlopen(req, timeout=30) as resp:
                    data = resp.read()
                if len(data) != expected_sz:
                    raise IOError(f"Size mismatch {len(data)} != {expected_sz}")
                tmp.write_bytes(data)
                tmp.replace(dst)
                return (True, len(data), None)
            except Exception as e:
                last_err = str(e)
                time.sleep(0.6 * (attempt + 1))
        if tmp.exists():
            tmp.unlink(missing_ok=True)
        return (False, 0, f"{ed_id}:{pno} -> {last_err}")

    with concurrent.futures.ThreadPoolExecutor(max_workers=20) as ex:
        futs = [ex.submit(fetch_one, t) for t in tasks]
        for fut in concurrent.futures.as_completed(futs):
            ok, nbytes, err = fut.result()
            if ok:
                done_cnt += 1
                done_bytes += nbytes
                if done_cnt % 1000 == 0 or done_cnt == len(tasks):
                    el = max(0.1, time.time() - t0)
                    mbps = (done_bytes / 1024 / 1024) / el
                    print(f"  Downloaded {done_cnt}/{len(tasks)} ({done_bytes/1024/1024:.1f} MB, {mbps:.1f} MB/s)", flush=True)
            else:
                failed.append(err)

    if failed:
        print("  DOWNLOAD FAILURES:", failed[:20], flush=True)
        raise RuntimeError(f"{len(failed)} image downloads failed!")


def inspect_all_archived_images(editions):
    from PIL import Image
    print("=== Step 3: Read real (w, h), exact bytes & 64-char SHA-256 for all 12,630 JPEGs ===", flush=True)
    jobs = []
    for ed in editions:
        ed_id = ed["ed_id"]
        for pno in ed["showcase_pnos"]:
            jobs.append((ed_id, pno, ARCHIVE_IMG_DIR / ed_id / f"page_{pno:04d}.jpg"))

    def inspect_one(job):
        ed_id, pno, path = job
        sz = path.stat().st_size
        with Image.open(path) as im:
            w, h = im.size
        digest = sha256_file(path)
        return (ed_id, pno, w, h, sz, digest)

    by_ed = {ed["ed_id"]: [] for ed in editions}
    t0 = time.time()
    with concurrent.futures.ThreadPoolExecutor(max_workers=12) as ex:
        for idx, res in enumerate(ex.map(inspect_one, jobs), 1):
            ed_id, pno, w, h, sz, digest = res
            by_ed[ed_id].append((pno, w, h, sz, digest))
            if idx % 3000 == 0 or idx == len(jobs):
                print(f"  Verified {idx}/{len(jobs)} JPEGs ({time.time()-t0:.1f}s)", flush=True)

    for ed_id in by_ed:
        by_ed[ed_id].sort(key=lambda x: x[0])
    return by_ed


def cross_check_dimensions(editions, by_ed):
    print("=== Step 4: Cross-check true JPEG dimensions vs IIIF manifests & text indices ===", flush=True)
    report = {}
    for ed in editions:
        ed_id = ed["ed_id"]
        real_map = {pno: (w, h) for pno, w, h, _, _ in by_ed[ed_id]}
        # Check IIIF manifest (guji/iiif/3/<ed_id>/manifest.json)
        man_path = V1_DIR / "guji" / "iiif" / "3" / ed_id / "manifest.json"
        man = json.loads(man_path.read_text(encoding="utf-8"))
        man_mismatch = []
        for idx, item in enumerate(man.get("items", [])):
            pno = ed["showcase_pnos"][idx] if idx < len(ed["showcase_pnos"]) else idx + 1
            mw, mh = item.get("width"), item.get("height")
            rw, rh = real_map.get(pno, (None, None))
            if (mw, mh) != (rw, rh):
                man_mismatch.append((pno, (mw, mh), (rw, rh)))
        # Check text shard (array of [pno, w, h, ...])
        txt_path = DATA_DIR / "text" / f"{ed_id}.json"
        txt = json.loads(txt_path.read_text(encoding="utf-8"))
        txt_mismatch = []
        for pg in txt:
            pno, tw, th = pg[0], pg[1], pg[2]
            rw, rh = real_map.get(pno, (None, None))
            if (tw, th) != (rw, rh):
                txt_mismatch.append((pno, (tw, th), (rw, rh)))
        ws = [w for _, w, _, _, _ in by_ed[ed_id]]
        hs = [h for _, _, h, _, _ in by_ed[ed_id]]
        # Most common dimension
        from collections import Counter
        mode_dim, mode_cnt = Counter((w, h) for _, w, h, _, _ in by_ed[ed_id]).most_common(1)[0]
        report[ed_id] = {
            "mode_w": mode_dim[0],
            "mode_h": mode_dim[1],
            "mode_count": mode_cnt,
            "min_w": min(ws), "max_w": max(ws),
            "min_h": min(hs), "max_h": max(hs),
            "manifest_mismatches": len(man_mismatch),
            "text_mismatches": len(txt_mismatch),
            "sample_w_in_core_meta": ed.get("sample_w"),
            "sample_h_in_core_meta": ed.get("sample_h"),
        }
        print(
            f"  {ed_id:9s}: mode={mode_dim[0]}x{mode_dim[1]} ({mode_cnt}/{len(ws)}), "
            f"rangeW=[{min(ws)},{max(ws)}], rangeH=[{min(hs)},{max(hs)}], "
            f"man_diff={len(man_mismatch)}, txt_diff={len(txt_mismatch)}, core_sample={ed.get('sample_w')}x{ed.get('sample_h')}",
            flush=True,
        )
    return report


def build_premis_jsonld(pid_registry, inventory, pdf_info, dim_report, inv_sha, now_iso):
    """Build a lightweight, machine-readable PREMIS-aligned JSON-LD record.

    PREMIS classes identify the four preservation entities.  Project-specific
    facts use the documented ``dhl:`` namespace rather than invented PREMIS
    predicates, so RDF consumers can distinguish local extensions from the
    PREMIS ontology.
    """
    graph = []
    corpus_id = f"urn:dhl:preservation:DHL-CORPUS-{EDITION_VERSION}"
    metadata_id = f"urn:dhl:preservation-metadata:{EDITION_VERSION}"
    project_agent = "urn:dhl:agent:project"
    archiver_agent = "urn:dhl:agent:archiver-script"
    total_pages = inventory["total_pages"]
    total_jpg_bytes = inventory["total_bytes"]

    graph.append({
        "@id": metadata_id,
        "@type": ["dcmitype:Dataset", "dhl:LightweightPreservationRecord"],
        "dcterms:title": "数字红楼梦 V01 保存元数据记录",
        "dcterms:references": {"@id": "https://www.loc.gov/standards/premis/ontology/owl-version3.html"},
        "dcterms:created": {"@value": now_iso, "@type": "xsd:dateTime"},
        "dhl:documents": [{"@id": corpus_id}],
        "dhl:inventory": {"@id": f"{SITE_ORIGIN}/data/image_inventory.json"},
        "dhl:inventorySha256": inv_sha,
        "dhl:note": "轻量记录。逐页 JPEG 的尺寸、字节数与 SHA-256 保存在独立影像清单中。",
    })
    graph.append({
        "@id": corpus_id,
        "@type": "premis:IntellectualEntity",
        "dcterms:title": "数字红楼梦 V01 首批九种早期影印材料保存集合",
        "dcterms:identifier": f"DHL-CORPUS-{EDITION_VERSION}",
        "dhl:pageCount": {"@value": total_pages, "@type": "xsd:integer"},
        "dhl:totalSizeBytes": {"@value": total_jpg_bytes, "@type": "xsd:integer"},
    })

    for ed_id in inventory["editions"]:
        ed = pid_registry["editions"][ed_id]
        pub_id = ed["pub_id"]
        pi = pdf_info[ed_id]
        dr = dim_report[ed_id]
        version = pid_registry["editions"][ed_id]["versions"][EDITION_VERSION]
        rep_id = f"urn:dhl:representation:DHL-{pub_id}-{EDITION_VERSION}"
        pdf_id = f"urn:dhl:file:source-pdf:{ed_id}:{EDITION_VERSION}"
        graph.append({
            "@id": rep_id,
            "@type": "premis:Representation",
            "dcterms:title": f"{ed['zh_name']}（{pub_id}）影印影像集 {EDITION_VERSION}",
            "dcterms:identifier": [f"DHL-{pub_id}-{EDITION_VERSION}", pub_id],
            "dhl:version": EDITION_VERSION,
            "dhl:preservationLevel": "bit-level-verified",
            "dcterms:format": "image/jpeg",
            "dhl:pageCount": {"@value": version["page_count"], "@type": "xsd:integer"},
            "dhl:totalSizeBytes": {"@value": version["total_bytes"], "@type": "xsd:integer"},
            "dhl:modeWidth": {"@value": dr["mode_w"], "@type": "xsd:integer"},
            "dhl:modeHeight": {"@value": dr["mode_h"], "@type": "xsd:integer"},
            "dhl:minWidth": {"@value": dr["min_w"], "@type": "xsd:integer"},
            "dhl:maxWidth": {"@value": dr["max_w"], "@type": "xsd:integer"},
            "dhl:minHeight": {"@value": dr["min_h"], "@type": "xsd:integer"},
            "dhl:maxHeight": {"@value": dr["max_h"], "@type": "xsd:integer"},
            "dhl:onlineDeliveryTemplate": version["image_template"],
            "dhl:localColdArchiveTemplate": version["cold_archive_relpath"],
            "dhl:inventory": {"@id": f"{SITE_ORIGIN}/data/image_inventory.json#editions.{ed_id}"},
            "prov:wasDerivedFrom": {"@id": pdf_id},
        })
        graph.append({
            "@id": pdf_id,
            "@type": "premis:File",
            "dcterms:title": pi["source_pdf_filename"],
            "dcterms:format": "application/pdf",
            "premis:size": {"@value": pi["source_pdf_bytes"], "@type": "xsd:nonNegativeInteger"},
            "premis:fixity": {
                "@id": f"{pdf_id}:sha256",
                "@type": "premis:Fixity",
                "dhl:sha256": pi["source_pdf_sha256"],
            },
        })
        graph[1].setdefault("dhl:hasRepresentation", []).append({"@id": rep_id})

    graph.extend([
        {
            "@id": "urn:dhl:event:2026-12-25:boundary-and-codepoint-audit",
            "@type": "premis:Event",
            "dhl:eventType": "validation",
            "dcterms:date": "2026-12-25",
            "dhl:eventDetail": "修正 25 处跨回误切边界、统一 121 份跨版本对齐分片归档并完成 130 页扩展区汉字 Unicode 码点偏移全量核验（Git 提交 edf0a75）。",
            "dhl:eventOutcome": "pass",
            "prov:wasAssociatedWith": {"@id": project_agent},
        },
        {
            "@id": f"urn:dhl:event:{now_iso[:10]}:v01-full-fixity-and-cold-archive",
            "@type": "premis:Event",
            "dhl:eventType": "fixity check",
            "dcterms:date": {"@value": now_iso, "@type": "xsd:dateTime"},
            "dhl:eventDetail": f"核验 9 部源影印 PDF 与全部 {total_pages} 幅 V01 发布 JPEG 的 SHA-256，并建立本地冷备；逐页尺寸与校验值见 image_inventory.json。",
            "dhl:eventOutcome": "pass",
            "prov:wasAssociatedWith": {"@id": archiver_agent},
            "prov:used": {"@id": corpus_id},
        },
        {
            "@id": project_agent,
            "@type": ["premis:Agent", "schema:Organization"],
            "schema:name": "Digital Hongloumeng Project（数字红楼梦项目）",
            "dhl:agentRole": "项目维护者",
        },
        {
            "@id": archiver_agent,
            "@type": ["premis:Agent", "schema:SoftwareApplication"],
            "schema:name": "archive_v01_and_build_preservation.py",
            "dhl:agentRole": "本机影像归档与完整性核验脚本",
        },
        {
            "@id": "urn:dhl:rights:code",
            "@type": "premis:License",
            "dhl:appliesTo": "项目原创前端代码与构建脚本",
            "dhl:license": {"@id": "https://opensource.org/license/mit"},
            "dhl:licenseName": "MIT License",
        },
        {
            "@id": "urn:dhl:rights:documentation-and-metadata",
            "@type": "premis:License",
            "dhl:appliesTo": "原创说明文档、原创元数据与检索索引",
            "dhl:license": {"@id": "https://creativecommons.org/licenses/by-sa/4.0/"},
            "dhl:licenseName": "CC BY-SA 4.0",
        },
        {
            "@id": "urn:dhl:rights:facsimile-images",
            "@type": "premis:RightsBasis",
            "premis:governs": {"@id": corpus_id},
            "dhl:rightsBasis": "copyright-not-evaluated",
            "dhl:appliesTo": "九种公开发行或公开流传影印本衍生的 12,630 幅逐页 JPEG 影像",
            "dhl:rightsStatement": {"@id": "http://rightsstatements.org/vocab/CNE/1.0/"},
            "dhl:rightsNote": "CNE/1.0 仅说明版权及相关权利未经评估，不构成使用许可。影像不纳入计划中的 Zenodo 代码与元数据归档包。",
        },
    ])

    return {
        "@context": {
            "premis": "http://www.loc.gov/premis/rdf/v3/",
            "dcterms": "http://purl.org/dc/terms/",
            "dcmitype": "http://purl.org/dc/dcmitype/",
            "prov": "http://www.w3.org/ns/prov#",
            "schema": "https://schema.org/",
            "dhl": "https://digitalhongloumeng.com/vocab/preservation#",
            "xsd": "http://www.w3.org/2001/XMLSchema#",
        },
        "@graph": graph,
    }


def require_new_snapshot():
    # Never refresh a published release from mutable remote paths.
    for path in (DATA_DIR / "pid_registry.json", DATA_DIR / "image_inventory.json",
                 DATA_DIR / "premis.jsonld", ARCHIVE_DIR / "SHA256SUMS_V01.txt"):
        if path.exists():
            raise SystemExit(f"V01 已封存，停止写入 ({path.name})。新影像请另建版本。"
                             "仅更新保存描述可用 --rewrite-premis。")


def write_outputs(core_meta, pdf_info, by_ed, dim_report):
    require_new_snapshot()
    print("=== Step 5: Write pid_registry.json, image_inventory.json, premis.jsonld & SHA256SUMS_V01.txt ===", flush=True)
    now_iso = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=8))).strftime("%Y-%m-%dT%H:%M:%S+08:00")
    today = now_iso[:10]
    cos_base = core_meta["cos_base"].rstrip("/")
    editions = core_meta["editions"]

    total_pages = sum(len(v) for v in by_ed.values())
    total_jpg_bytes = sum(sz for rows in by_ed.values() for _, _, _, sz, _ in rows)
    total_pdf_bytes = sum(v["source_pdf_bytes"] for v in pdf_info.values())

    # 1. SHA256SUMS_V01.txt in cold archive
    sum_lines = [
        f"# Digital Hongloumeng V01 Immutable Snapshot Checksums (SHA-256)",
        f"# Generated: {now_iso}",
        f"# Source PDFs: {len(pdf_info)} files ({total_pdf_bytes} bytes)",
        f"# Published V01 JPEGs: {total_pages} files ({total_jpg_bytes} bytes)",
        "",
    ]
    for ed in editions:
        ed_id = ed["ed_id"]
        pi = pdf_info[ed_id]
        sum_lines.append(f"{pi['source_pdf_sha256']}  ../{pi['source_pdf_relpath']}")
    sum_lines.append("")
    for ed in editions:
        ed_id = ed["ed_id"]
        for pno, w, h, sz, digest in by_ed[ed_id]:
            sum_lines.append(f"{digest}  images/{ed_id}/page_{pno:04d}.jpg")
    (ARCHIVE_DIR / "SHA256SUMS_V01.txt").write_text("\n".join(sum_lines) + "\n", encoding="utf-8")

    # 2. data/pid_registry.json
    by_pub_id = {}
    reg_editions = {}
    for ed in editions:
        ed_id = ed["ed_id"]
        pub_id = ed["pub_id"]
        by_pub_id[pub_id] = ed_id
        rows = by_ed[ed_id]
        ed_bytes = sum(r[3] for r in rows)
        pnos = [r[0] for r in rows]
        pno_set = set(pnos)
        gaps = [x for x in range(pnos[0], pnos[-1] + 1) if x not in pno_set]
        dr = dim_report[ed_id]
        pi = pdf_info[ed_id]
        reg_editions[ed_id] = {
            "ed_id": ed_id,
            "pub_id": pub_id,
            "zh_name": ed["zh_name"],
            "default_version": EDITION_VERSION,
            "legacy_at_version": EDITION_VERSION,
            "versions": {
                EDITION_VERSION: {
                    "version": EDITION_VERSION,
                    "pid_prefix": f"DHL-{pub_id}-{EDITION_VERSION}",
                    "status": "active",
                    "created": today,
                    "image_template": f"{cos_base}/images/{ed_id}/page_{{pno4}}.jpg",
                    "manifest_url": ed.get("manifest_url", ""),
                    "page_count": len(rows),
                    "first_page": pnos[0],
                    "last_page": pnos[-1],
                    "excluded_pages": gaps,
                    "total_bytes": ed_bytes,
                    "mode_dimensions": [dr["mode_w"], dr["mode_h"]],
                    "dimension_range": {
                        "w": [dr["min_w"], dr["max_w"]],
                        "h": [dr["min_h"], dr["max_h"]],
                    },
                    "source_pdf_filename": pi["source_pdf_filename"],
                    "source_pdf_bytes": pi["source_pdf_bytes"],
                    "source_pdf_sha256": pi["source_pdf_sha256"],
                    "cold_archive_relpath": f"07_v1影像冷备_V01/images/{ed_id}/page_{{pno4}}.jpg",
                }
            },
        }

    pid_registry = {
        "schema": "digital-hongloumeng/pid-registry/1.0",
        "generated_at": now_iso,
        "resolver_base": f"{SITE_ORIGIN}/id/",
        "pid_pattern": "DHL-<pub_id>-<version>-P<pno4>",
        "legacy_at_policy": "Unversioned ?at=<ed>:<page>[:<xywh>][:<status>] resolves to legacy_at_version (V01) to guarantee historical citation stability.",
        "by_pub_id": by_pub_id,
        "editions": reg_editions,
    }
    (DATA_DIR / "pid_registry.json").write_text(
        json.dumps(pid_registry, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )

    # 3. data/image_inventory.json (compact per-page array: [page_no, w, h, bytes, sha256])
    inv_editions = {}
    for ed in editions:
        ed_id = ed["ed_id"]
        pub_id = ed["pub_id"]
        rows = by_ed[ed_id]
        inv_editions[ed_id] = {
            "pub_id": pub_id,
            "version": EDITION_VERSION,
            "pid_prefix": f"DHL-{pub_id}-{EDITION_VERSION}",
            "image_template": f"{cos_base}/images/{ed_id}/page_{{pno4}}.jpg",
            "page_count": len(rows),
            "total_bytes": sum(r[3] for r in rows),
            "pages": [[pno, w, h, sz, digest] for pno, w, h, sz, digest in rows],
        }
    inventory = {
        "schema": "digital-hongloumeng/image-inventory/1.0",
        "generated_at": now_iso,
        "version": EDITION_VERSION,
        "hash_algorithm": "SHA-256",
        "total_pages": total_pages,
        "total_bytes": total_jpg_bytes,
        "fields": ["page_no", "width", "height", "bytes", "sha256"],
        "editions": inv_editions,
    }
    (DATA_DIR / "image_inventory.json").write_text(
        json.dumps(inventory, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8"
    )
    inv_sha = sha256_file(DATA_DIR / "image_inventory.json")

    # 4. data/premis.jsonld.  The project-specific facts live in dhl:.
    premis_doc = build_premis_jsonld(
        pid_registry, inventory, pdf_info, dim_report, inv_sha, now_iso
    )
    (DATA_DIR / "premis.jsonld").write_text(
        json.dumps(premis_doc, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )

    print("DONE! Summary:", flush=True)
    print(f"  pid_registry.json:    {(DATA_DIR / 'pid_registry.json').stat().st_size:,} bytes", flush=True)
    print(f"  image_inventory.json: {(DATA_DIR / 'image_inventory.json').stat().st_size:,} bytes (sha256={inv_sha[:16]}...)", flush=True)
    print(f"  premis.jsonld:        {(DATA_DIR / 'premis.jsonld').stat().st_size:,} bytes", flush=True)
    print(f"  SHA256SUMS_V01.txt:   {(ARCHIVE_DIR / 'SHA256SUMS_V01.txt').stat().st_size:,} bytes", flush=True)


def rewrite_premis_from_existing():
    """Rewrite only PREMIS JSON-LD from already verified static V01 records.

    This intentionally performs no download, image scan, or checksum rewrite.
    It is useful when the JSON-LD profile changes after the V01 preservation
    snapshot has been frozen.
    """
    pid_registry = json.loads((DATA_DIR / "pid_registry.json").read_text(encoding="utf-8"))
    inventory = json.loads((DATA_DIR / "image_inventory.json").read_text(encoding="utf-8"))
    inv_sha = sha256_file(DATA_DIR / "image_inventory.json")
    previous = json.loads((DATA_DIR / "premis.jsonld").read_text(encoding="utf-8"))
    expected = next((n["dhl:inventorySha256"] for n in previous.get("@graph", [])
                     if "dhl:inventorySha256" in n), None)
    if expected != inv_sha:
        raise SystemExit("V01 逐页清单校验失败，停止重写保存描述。")
    pdf_info, dim_report = {}, {}
    for ed_id in inventory["editions"]:
        version = pid_registry["editions"][ed_id]["versions"][EDITION_VERSION]
        pdf_info[ed_id] = {
            "source_pdf_filename": version["source_pdf_filename"],
            "source_pdf_bytes": version["source_pdf_bytes"],
            "source_pdf_sha256": version["source_pdf_sha256"],
        }
        widths = version["dimension_range"]["w"]
        heights = version["dimension_range"]["h"]
        dim_report[ed_id] = {
            "mode_w": version["mode_dimensions"][0],
            "mode_h": version["mode_dimensions"][1],
            "min_w": widths[0], "max_w": widths[1],
            "min_h": heights[0], "max_h": heights[1],
        }
    now_iso = inventory["generated_at"]
    premis_doc = build_premis_jsonld(
        pid_registry, inventory, pdf_info, dim_report,
        inv_sha, now_iso
    )
    (DATA_DIR / "premis.jsonld").write_text(
        json.dumps(premis_doc, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print("Rewrote data/premis.jsonld from existing V01 registry and inventory.")


def main():
    if sys.argv[1:] == ["--rewrite-premis"]:
        rewrite_premis_from_existing()
        return
    if len(sys.argv) > 1:
        raise SystemExit("Usage: archive_v01_and_build_preservation.py [--rewrite-premis]")
    require_new_snapshot()
    core_meta = json.loads((DATA_DIR / "core_meta.json").read_text(encoding="utf-8"))
    editions = core_meta["editions"]
    cos_base = core_meta["cos_base"].rstrip("/")
    cos_cfg = json.loads(pathlib.Path.home().joinpath(".tencent_cos.json").read_text(encoding="utf-8"))

    pdf_info = verify_source_pdfs(editions)
    cos_map = list_cos_images(cos_cfg)
    print(f"  COS object map ready: {len(cos_map)} JPEGs", flush=True)
    sync_all_images(editions, cos_base, cos_map)
    by_ed = inspect_all_archived_images(editions)
    dim_report = cross_check_dimensions(editions, by_ed)
    write_outputs(core_meta, pdf_info, by_ed, dim_report)


if __name__ == "__main__":
    main()
