# Digital Hongloumeng · IIIF Multi-Edition Facsimile Search (ver1.0)

**Language**: [简体中文](README.md) | [繁體中文](README.zh-Hant.md) | [日本語](README.ja.md) | **English**

- **Live Workspace (opens directly to Search)**: https://digitalhongloumeng.com/?lang=en
- **Interactive Manual (with looping video demos, 4 languages)**: [`manual.html?lang=en`](https://digitalhongloumeng.com/manual.html?lang=en)
- **IIIF v3 Collection**: https://dhhongloumeng-1314383219.cos.ap-guangzhou.myqcloud.com/guji/iiif/3/collection.json
- **BIBFRAME 2.0 Bibliographic Graph**: [`data/bibframe.jsonld`](data/bibframe.jsonld)

> **Scope**: A lightweight, serverless IIIF Presentation API 3.0 retrieval, collation, and citation platform built on early Qing-dynasty manuscript and movable-type print facsimiles of *Dream of the Red Chamber* (《红楼梦》). Machine OCR serves strictly as a guide for locating leaves — **always inspect and cite the facsimile image directly.**

![Cross-Edition Search & Zoom Demo](manual_assets/demo_01_search.gif)

*Demo 1: Side-by-side retrieval for Ch. 3 "病如西子胜三分" across seven witnesses, click-to-zoom inspection, and `M`-key single-viewer toggle.*

## Key Features

- **4-Language UI Parity**: Full support for **Simplified Chinese (`zh`), Traditional Chinese (`zh-Hant`), Japanese (`ja`), and English (`en`)**.
- **Single-Box Compound Search**: Operates on within-chapter cross-page text streams (with chapter-bounded adjacent-page stitching for long passages), normalizing SC/TC, Japanese Shinjitai, and Qing variants via OpenCC + `open-guji/hanzi` without altering original glyphs.
- **L1–L3 Three-Layer Anti-Miss Retrieval**:
  - **L1 (Red / Gold solid boxes)**: Exact normalized match (red = surface match; gold = variant glyph, textual variant, or OCR misread).
  - **L2**: Skips 1–2 intruding interlinear-note/noise characters and powers `?`, `*`, `NEAR/N`, and `BEFORE/N`.
  - **L3 (Blue dashed box)**: Recovers severe OCR misreads (e.g., Zheng MS p.20 `襲` → `龍`) via 100-char segment cross-edition alignments (62,013 segments / 293,474 links) and base-witness context. Missing-chapter witnesses are blocked by the chapter-coverage table without cross-chapter fallback.
- **Synced Page Turning, Edge Arrows & `Tab` Step-Reading (Mac & Windows)**: Click any viewer to make it active (red frame), turn leaves with the floating left/right edge arrows or `←` / `→`; with **Sync On (`S`)**, all other open editions follow automatically (missing chapters and unassigned blank pages stay put). Press `Tab` / `Shift+Tab` to advance/retreat clause-by-clause (default 20 chars, configurable 12–300 chars or full page) with synced blue highlights across follower editions. Click `⌨ Keys` (or `?`) to customize any single-key shortcut (`M` maximize/parallel, `B` boxes, `F` refocus, `C` clip, `W` / `1–9` select viewer).
- **Verifiable Citations & Client-Side Clipping**: `cite.js` switches between Search Result Group and Currently Viewed Pages, outputs clean merged footnotes with fixed `?at=` coordinate links (never turning raw OCR into fake textual variants), and exports CSV + W3C Web Annotation JSON-LD. `clip.js` renders captioned PNG crops entirely in-browser via Canvas.

## Single-Box Search Syntax

| Syntax | Rule | Example | Use Case |
|---|---|---|---|
| Plain text | SC / TC / variant-normalized match | `病如西子胜三分` | Standard cross-edition lookup |
| `?` | Any 1 character | `似?非?` | Lacuna, blotted ink, or 1-char variant |
| `*` | Skip 0–30 characters | `病如*三分` | Phrase fragments or bridging notes |
| `NEAR` / `NEAR/N` | Unordered proximity (default ≤20 chars) | `宝玉 NEAR/15 袭人` | Character or motif co-occurrence |
| `BEFORE/N` | Ordered proximity (`AFTER/N` supported) | `宝玉 BEFORE/10 黛玉` | Narrative or syntactic order |
| `\|` & `-term` | OR union / exclude within ±50 chars | `石头记 \| 红楼梦`, `宝玉 -通灵` | Variant union & noise filtering |

![Compound Search & L3 Alignment Demo](manual_assets/demo_02_compound_l3.gif)

*Demo 2: "宝玉 NEAR/15 袭人" filtered to Ch. 23 (set 1 / 3), recovering Zheng MS p.20 via L3 blue dashed alignment.*

## Synced Leaf Turning & `Tab` Step-Reading

![Synced Leaf Turning & Tab Step-Reading Demo](manual_assets/demo_03_sync_tab.gif)

*Demo 3: Select Gengchen MS → press `S` for Sync → press `Tab` to step clause-by-clause with synced follower highlights → click the right edge arrow to sync-flip all four editions.*

## Citations & Client-Side Leaf Clipping

![Clip and Cite Demo](manual_assets/demo_04_clip_cite.gif)

*Demo 4: Browser-side `✂ Clip` PNG exporter and fixed-coordinate (`?at=`) citation modal.*

## URL Deep-Link Parameters

| Parameter | Example | Description |
|---|---|---|
| `?q=` | `病如西子胜三分` | Pre-fill and execute query |
| `&lang=` | `zh` / `zh-Hant` / `ja` / `en` | Force UI language |
| `&eds=` | `1-4,6-9` | Compact edition range (1=Jiaxu … 9=Cheng A) |
| `&ch=` | `23` | Restrict search to a single chapter (1–120) |
| `&hit=` | `1` | Open the Nth comparison set directly |
| `&base=` | `gengchen` | Lock a fixed base edition ID (default `auto`) |
| `?at=` | `jiaxu:101:x,y,w,h` | Fixed coordinate deep link (chain with `;`; omit box for whole page) |
| `?tab=` | `gengchen` / `map` | Jump directly to TEI Reader or Holdings Map |

## Core Editions Matrix (ver1.0 · 12,630 Pages / 581 Chapters)

| ID | Edition | Type, Extant Scope & Editing Notes | Digitized Pages |
|---|---|---|---|
| `001` | Jiaxu MS | Qing MS (B&W facsimile), 16 chs. (1–8, 13–16, 25–28) | 489 pp. |
| `002` | Jimao MS | Edited Qing MS facsimile (1980 Fanli removed Tao Zhu's additions/notes), 41.5+ orig. chs. + Jiaqing-era 64, 67 | 996 pp. |
| `003` | Gengchen MS | Qing MS (double-page openings), 78 chs. (lacks 64, 67; Chs. 17–18 undivided) | 955 openings |
| `004` | Shuxu MS | Qing MS, 40 chs. (1–40) | 1,242 pp. |
| `005` | Zheng MS | Qing fragment MS, 2 chs. (23–24) | 62 pp. |
| `006` | Qixu (Youzheng) | 1975 reprint of 1911–12 stone lithograph (preface notes retouching & omitted top notes), 80 chs. | 1,595 pp. |
| `007` | Menggao MS | Qing MS, 120 chs. (12 Cheng-supplied chs. + back 40) | 1,364 pp. |
| `008` | Jiachen MS | Qing MS, 80 chs. (p.2695 right margin notes continuation supplied from Mengfu MS) | 2,693 pp. |
| `009` | Cheng A (1791) | Cuiwen Shuwu wooden movable-type print, 120 chs. | 3,234 pp. |

## Origin Note: Why Build *Digital Hongloumeng*?

In the second half of 2024, I first encountered the Japanese digital humanities team's *Digital Genji* (*Dejitaru Genji Monogatari*) project and translated the September 2024 article by Misato Nakamura, Michi Kigoshi, and Kayoko Ogawa in the *Journal of College and University Libraries* (*Daigaku Toshokan Kenkyū*), *"Utilizing Digital Data to Build a Research Platform: A Collaborative Effort by Faculty and Librarians to Launch Digital Genji."*

When publishing the Chinese translation on a Renmin University of China academic channel, I wrote the following translator's note:

> Beyond actively digitizing and opening cultural collections, another central question in classical-text digital humanities is how emerging technologies can carry digital resources past mere "digitization" to generate broader, more inclusive humanistic value. This paper by Misato Nakamura, Michi Kigoshi, and Kayoko Ogawa offers an exemplary practical model. What moved me most was the team's non-utilitarian ethos born of shared intellectual curiosity, their readiness to experiment in DH practice, their commitment to drawing from and giving back to open source, and a collaborative culture in which every member plays to their strengths while genuinely benefiting from the work. The project also brought home the vital importance of accessibility, usability, and openness—open digital resources are, quite simply, the bedrock on which digital humanities grows.

Even as I wrote those words in tribute to the Japanese team, a question began to take root in my own mind. My doctoral dissertation examines Japanese translations of *Dream of the Red Chamber* (*Hongloumeng*), which constantly requires tracing source witnesses and comparing textual variants across multiple early Qing manuscripts and prints. Flipping back and forth through heavy printed facsimiles was exhausting, and citing exact passages cleanly was harder still. Time and again I wondered: if classical Japanese literature has *Digital Genji*, could we build a *Digital Hongloumeng* for multi-edition textual collation?

Limited by my own coding capacity and time, the idea initially stayed on paper. By 2026, however, rapid advances in AI tools dramatically compressed the hours needed for software engineering and data preparation, enabling an individual humanities scholar to turn a long-held vision into working infrastructure. Working alongside Gemini and other AI tools, I organized nine core early facsimile editions, packaged them as IIIF Presentation API 3.0 manifests, and built cross-edition search, synchronized leaf turning, client-side page clipping, and fixed-coordinate citations—resulting in this rough yet immediately usable **ver1.0**.

It is still a long way from an ideal *Digital Hongloumeng*, and its underlying text remains an unproofread machine-OCR draft. Yet precisely because AI now saves so much of the time once consumed by low-level technical implementation, I want to invest the energy it frees up into what machines cannot replace: stewarding shared public resources over the long term, passing on the ethos of open scholarly sharing, and gradually building and sustaining a well-governed collaborative research community. Following the example of the Japanese team that inspired me, I am releasing this first version freely and openly—born of open source, returned to open source—to use, refine, and strengthen step by step alongside fellow scholars.

## License

- Source code & build scripts: MIT License
- Original manuals, metadata notes & search indices: [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/)
- Digitized facsimile images: Underlying Qing texts are in the public domain; digitized scans carry [RightsStatements.org CNE/1.0](http://rightsstatements.org/vocab/CNE/1.0/) (Copyright Not Evaluated; non-commercial scholarly collation). Please contact the repository for rights inquiries.

## Feedback & Maintenance Support

- **Errata & Suggestions**: Click `✉ Feedback` in the bottom-left footer (auto-attaching edition, page, and deep link, with direct email submission) or join [GitHub Discussions](https://github.com/oushiei120/digital-hongloumeng/discussions) / open a [GitHub Issue](https://github.com/oushiei120/digital-hongloumeng/issues).

<details>
<summary>☕ Support Maintenance (Voluntary Hosting & OCR Tip)</summary>

<br>

> **Notice**: This platform is completely free and open-access with no paid features. Voluntary tips only help cover cloud image bandwidth and ancient-book OCR costs, and never constitute a sale of facsimile images. Thank you for your support!

<p align="center">
  <img src="manual_assets/alipay_sponsor.jpg" alt="Alipay Voluntary Tip QR" width="220" />
</p>

</details>
