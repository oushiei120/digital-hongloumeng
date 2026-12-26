/* 多版本引用工具（本地检索台与公开站共用）。
   用法：HLMCite.init('cite_config.json 的地址')；HLMCite.open(results, 'zh' | 'zh-Hant' | 'ja' | 'en', { viewResults, flipped })
   results 为检索结果数组：[{ query, by_edition: { ed_id: [hit, ...] } }]
   hit 需有 ed_id、page_no，可有 region_xywh、matched_text、hit_type、char_start。 */
(function () {
  const T = {
    zh: {
      title: '生成引用', scope: '引用范围', s_hit: '本组检索结果', s_view: '当前可见页面',
      flippedNote: '检测到您已手动翻页，已自动切换为「当前可见页面」（可切回原检索结果）。',
      eds: '要引用的底本', fmt: '格式', copy: '全部复制', copyNote: '复制脚注', copyLink: '复制链接', linkLab: '固定坐标并观链接（?at=）', copied: '已复制', close: '关闭',
      f_note: '脚注简注', f_detail: '逐本分条', f_md: 'Markdown', f_bib: 'BibTeX', f_key: '仅引用键', f_pid: '持久标识 (PID)',
      none: '当前范围内，所选底本没有可引用的页面。',
      hint: '默认仅输出版本、回次、影印页序及固定页区坐标并观链接（?at=），不自动改写或判定异文；正式引用正文请核对影印原图。',
      ch: n => `第${n}回`, pg: n => `影印p.${n}`, sep: '，', aligned: '据他本推定', approx: '近似匹配，请核图', noimg: '影像未公开',
      ocrTag: txt => `OCR「${txt}」`,
      mergedLink: '并观：', mergedBtn: n => `一键并观 ${n} 本`, mergedCount: n => `${n}本并观`,
      bookTitle: '《红楼梦》',
      site: '数字红楼梦 · 诸本原页检索',
      listSep: '、', headSep: '：', endPunc: '。', colon: '：',
    },
    'zh-Hant': {
      title: '產生引用', scope: '引用範圍', s_hit: '本組檢索結果', s_view: '目前可見頁面',
      flippedNote: '偵測到您已手動翻頁，已自動切換為「目前可見頁面」（可切回原檢索結果）。',
      eds: '要引用的底本', fmt: '格式', copy: '全部複製', copyNote: '複製腳註', copyLink: '複製連結', linkLab: '固定座標併觀連結（?at=）', copied: '已複製', close: '關閉',
      f_note: '腳註簡註', f_detail: '逐本分條', f_md: 'Markdown', f_bib: 'BibTeX', f_key: '僅引用鍵', f_pid: '持久標識 (PID)',
      none: '目前範圍內，所選底本沒有可引用的頁面。',
      hint: '預設僅輸出版本、回次、影印頁序及固定頁區座標併觀連結（?at=），不自動判定異文；正式引用正文請核對影印原圖。',
      ch: n => `第${n}回`, pg: n => `影印p.${n}`, sep: '，', aligned: '據他本推定', approx: '近似比對，請核圖', noimg: '影像未公開',
      ocrTag: txt => `OCR「${txt}」`,
      mergedLink: '併觀：', mergedBtn: n => `一鍵併觀 ${n} 本`, mergedCount: n => `${n}本併觀`,
      bookTitle: '《紅樓夢》',
      site: '數字紅樓夢 · 諸本原頁檢索',
      listSep: '、', headSep: '：', endPunc: '。', colon: '：',
    },
    ja: {
      title: '引用を作成', scope: '引用対象', s_hit: 'この検索結果', s_view: '現在表示中のページ',
      flippedNote: '手動でページ送りされたため「現在表示中のページ」に自動切替しました（切替可）。',
      eds: '引用する底本', fmt: '形式', copy: 'すべてコピー', copyNote: '脚注のみコピー', copyLink: 'リンクのみコピー', linkLab: '固定座標の併観リンク（?at=）', copied: 'コピーしました', close: '閉じる',
      f_note: '脚注（簡略）', f_detail: '底本別一覧', f_md: 'Markdown', f_bib: 'BibTeX', f_key: '引用キーのみ', f_pid: '永続識別子 (PID)',
      none: 'この範囲で選択中の底本に引用可能なページがありません。',
      hint: '既定では版本・回次・影印頁順および固定座標リンク（?at=）のみ出力し、異文を自動判定しません。本文引用時は必ず原本画像を確認してください。',
      ch: n => `第${n}回`, pg: n => `影印p.${n}`, sep: '、', aligned: '他本推定', approx: '近似一致・要確認', noimg: '画像未公開',
      ocrTag: txt => `OCR「${txt}」`,
      mergedLink: '併観：', mergedBtn: n => `${n}本を一括併観`, mergedCount: n => `${n}本併観`,
      bookTitle: '『紅楼夢』',
      site: 'デジタル紅楼夢 · 諸本原葉検索',
      listSep: '、', headSep: '：', endPunc: '。', colon: '：',
    },
    en: {
      title: 'Cite', scope: 'Scope', s_hit: 'Search Result Group', s_view: 'Currently Viewed Pages',
      flippedNote: 'Manual page turning detected; switched to "Currently Viewed Pages" (you may switch back).',
      eds: 'Editions to cite', fmt: 'Format', copy: 'Copy All', copyNote: 'Copy Text', copyLink: 'Copy Link', linkLab: 'Fixed-coordinate parallel link (?at=)', copied: 'Copied', close: 'Close',
      f_note: 'Merged Footnote', f_detail: 'Per-Edition', f_md: 'Markdown', f_bib: 'BibTeX', f_key: 'Cite Keys', f_pid: 'Persistent ID',
      none: 'No citable pages for the selected editions in this scope.',
      hint: 'Default outputs edition, chapter, facsimile page, and fixed coordinate link (?at=) without asserting OCR readings as textual variants. Always verify readings on the facsimile image.',
      ch: n => `Ch. ${n}`, pg: n => `facsimile p.${n}`, sep: ', ', aligned: 'aligned fallback', approx: 'approx. match, verify image', noimg: 'image not public',
      ocrTag: txt => `OCR "${txt}"`,
      mergedLink: 'Parallel view: ', mergedBtn: n => `Open ${n} editions`, mergedCount: n => `${n}-edition view`,
      bookTitle: 'Dream of the Red Chamber',
      site: 'Digital Hongloumeng · IIIF Facsimile Search',
      listSep: ', ', headSep: ': ', endPunc: '.', colon: ': ',
    },
  };
  let CFG = null, cfgPromise = null, lang = 'zh', hitResults = [], viewResults = [], scope = 'hit', flippedNotice = false, dlg = null;
  const store = (k, v) => { try { if (v === undefined) return localStorage.getItem(k); localStorage.setItem(k, v); } catch (e) { return null; } };
  let fmt = store('hlmCiteFmt') || 'note';
  let off = new Set((store('hlmCiteOff') || '').split(',').filter(Boolean));

  function init(url) {
    cfgPromise = fetch(url).then(r => r.json()).then(c => { CFG = c; return c; });
    return cfgPromise;
  }

  function chapterOf(ed, page, charStart) {
    let found = null;
    for (const [n, sp, sc, ep] of (CFG.editions[ed] || {}).chapters || []) {
      if ((sp < page || (sp === page && sc <= (charStart || 0))) && page <= ep) found = n;
    }
    return found;
  }

  function hasValidBox(xywh) {
    return Array.isArray(xywh) && xywh.length === 4 && xywh[2] > 0 && xywh[3] > 0;
  }

  function atToken(ed, page, xywh, status, ver) {
    const edPart = (ver && ver !== 'V01') ? `${ed}@${ver}` : ed;
    const st = status ? `:${status}` : '';
    if (hasValidBox(xywh)) return `${edPart}:${page}:${xywh.join(',')}${st}`;
    return st ? `${edPart}:${page}:${st}` : `${edPart}:${page}`;
  }

  function entryOf(hit, query) {
    const ed = CFG.editions[hit.ed_id];
    if (!ed || !Number.isFinite(hit.page_no)) return null;
    const t = T[lang];
    const xywh = hasValidBox(hit.region_xywh) ? hit.region_xywh.map(Math.round) : null;
    const isPublic = hit.release ? !!HLMPid.url(hit.release, hit.page_no) : ed.public_pages.includes(hit.page_no);
    const ch = hit.img_version_status === 'archived' ? null : chapterOf(hit.ed_id, hit.page_no, hit.char_start);
    const aligned = hit.hit_type === 'aligned';
    const isRange = aligned && hit.align_precision === 'range';
    const approx = !aligned && hit.hit_type !== 'proximity' && typeof hit.score === 'number' && hit.score < 0.8;
    const status = aligned ? (isRange ? 'r' : 'a') : (approx ? 'x' : '');
    const ver = (hit.img_version || 'V01').toUpperCase();
    const pubId = ed.pub_id || ed.mid;
    const pno4 = String(hit.page_no).padStart(4, '0');
    const pid = `DHL-${pubId}-${ver}-P${pno4}`;
    const tok = atToken(hit.ed_id, hit.page_no, xywh, status, ver);
    const pidParams = [`p=${encodeURIComponent(pid)}`];
    if (xywh) pidParams.push(`xywh=${xywh.join(',')}`);
    if (status) pidParams.push(`status=${status}`);
    pidParams.push(`lang=${encodeURIComponent(lang)}`);
    return {
      ed: hit.ed_id, name: ed[lang] || ed.zh, page: hit.page_no, ch, query,
      xywh, isPublic, status, ver, pid,
      key: `${pubId}-p${pno4}`,
      text: hit.matched_text || '',
      aligned,
      approx,
      url: isPublic ? `${CFG.public_site}?at=${tok}&lang=${lang}` : '',
      pidUrl: isPublic ? `${CFG.public_site}id/?${pidParams.join('&')}` : '',
      where: [ch ? t.ch(ch) : '', t.pg(hit.page_no)].filter(Boolean),
    };
  }

  const SHORT_NAMES = {
    zh: { jiaxu: '甲戌', jimao: '己卯', gengchen: '庚辰', shuxu: '舒序', zheng: '郑藏', qixu: '戚序', menggao: '梦稿', jiachen: '甲辰', chengjia: '程甲' },
    'zh-Hant': { jiaxu: '甲戌', jimao: '己卯', gengchen: '庚辰', shuxu: '舒序', zheng: '鄭藏', qixu: '戚序', menggao: '夢稿', jiachen: '甲辰', chengjia: '程甲' },
    ja: { jiaxu: '甲戌', jimao: '己卯', gengchen: '庚辰', shuxu: '舒序', zheng: '鄭蔵', qixu: '戚序', menggao: '夢稿', jiachen: '甲辰', chengjia: '程甲' },
    en: { jiaxu: 'Jiaxu', jimao: 'Jimao', gengchen: 'Gengchen', shuxu: 'Shuxu', zheng: 'Zheng', qixu: 'Qixu', menggao: 'Menggao', jiachen: 'Jiachen', chengjia: 'Cheng A' },
  };

  function shortName(edId, ed) {
    return (SHORT_NAMES[lang] && SHORT_NAMES[lang][edId]) || (ed[lang] || ed.zh).replace(/本$/, '');
  }

  // 正式引证链接固定绑定各版本、影印页序、像素区域及可选定位性质 (?at=ed[@V01]:page:x,y,w,h[:a|r|x])
  function groupUrl(g) {
    const pub = g.list.filter(e => e.isPublic);
    if (!pub.length) return '';
    const items = pub.map(e => atToken(e.ed, e.page, e.xywh, e.status, e.ver)).join(';');
    return `${CFG.public_site}?at=${items}&lang=${lang}`;
  }

  function activeResults() {
    if (scope === 'view' && viewResults.length) return viewResults;
    if (hitResults.length) return hitResults;
    return viewResults;
  }

  function collect(srcRes) {
    const res = srcRes || activeResults();
    const groups = [];
    res.forEach(item => {
      const list = [];
      Object.keys(CFG.editions).forEach(edId => {
        const arr = (item.by_edition || {})[edId];
        if (!arr || !arr.length || off.has(edId)) return;
        const e = entryOf(arr[0], item.query);
        if (e) list.push(e);
      });
      if (list.length) groups.push({ query: item.query || '', list });
    });
    return groups;
  }

  function formatGroupNote(g, t, includeUrl = true) {
    const chs = [...new Set(g.list.map(e => e.ch).filter(Boolean))];
    const chLabel = chs.length === 1 ? t.ch(chs[0]) : '';
    const isEn = lang === 'en';
    const items = g.list.map(e => {
      const extras = [];
      if (e.aligned) extras.push(t.aligned);
      else if (e.approx) extras.push(t.approx);
      if (!e.isPublic) extras.push(t.noimg);
      const pgStr = isEn ? `facsimile p.${e.page}` : `影印p.${e.page}`;
      const loc = chLabel ? pgStr : `${e.ch ? t.ch(e.ch) + ' ' : ''}${pgStr}`;
      const sn = shortName(e.ed, CFG.editions[e.ed]);
      return isEn
        ? `${sn} ${loc}${extras.length ? ` (${extras.join(', ')})` : ''}`
        : `${sn}${loc}${extras.length ? `（${extras.join('，')}）` : ''}`;
    });
    const qWrap = g.query ? (isEn ? ` "${g.query}"` : `「${g.query}」`) : '';
    const head = isEn
      ? `${t.bookTitle}${chLabel ? ', ' + chLabel : ''}${qWrap}`
      : `${t.bookTitle}${chLabel}${qWrap}`;
    const body = `${head}${t.headSep}${items.join(t.listSep)}${t.endPunc}`;
    if (!includeUrl) return body;
    const u = groupUrl(g);
    return u ? `${body}\n${t.mergedLink}${u}` : body;
  }

  function render(groups, opts = {}) {
    const t = T[lang];
    const isEn = lang === 'en';
    const ocrNote = e => {
      const tags = [];
      if (e.text) tags.push(t.ocrTag(e.text));
      if (e.aligned) tags.push(t.aligned);
      else if (e.approx) tags.push(t.approx);
      return tags.length ? (isEn ? ` [${tags.join('; ')}]` : `（${tags.join('，')}）`) : '';
    };
    if (fmt === 'key') return groups.map(g => g.list.map(e => e.key).join('; ')).join('\n');
    if (fmt === 'pid') {
      return groups.map(g => g.list.map(e =>
        `${e.pid}  (${e.key}, ${e.name}${e.where.join('')})${e.pidUrl ? '\n  ' + e.pidUrl : ''}`
      ).join('\n')).join('\n\n');
    }
    if (fmt === 'detail') {
      return groups.map(g => g.list.map(e =>
        isEn
          ? `${e.name}, ${e.where.join(t.sep)} (${e.key})${ocrNote(e)}${e.url ? ' ' + e.url : ` (${t.noimg})`}`
          : `${e.name}${e.where.join(t.sep)}（${e.key}）${ocrNote(e)}${e.url ? ' ' + e.url : `（${t.noimg}）`}`
      ).join('\n')).join('\n\n');
    }
    if (fmt === 'md') {
      return groups.map(g => {
        const chs = [...new Set(g.list.map(e => e.ch).filter(Boolean))];
        const chLabel = chs.length === 1 ? t.ch(chs[0]) : '';
        const items = g.list.map(e => {
          const extras = [];
          if (e.aligned) extras.push(t.aligned);
          else if (e.approx) extras.push(t.approx);
          if (!e.isPublic) extras.push(t.noimg);
          const loc = chLabel ? t.pg(e.page) : e.where.join(' ');
          return isEn
            ? `${e.name} ${loc} (${e.key}${extras.length ? ', ' + extras.join(', ') : ''})`
            : `${e.name}${loc}（${e.key}${extras.length ? '，' + extras.join('，') : ''}）`;
        }).join(isEn ? '; ' : '；');
        const u = groupUrl(g);
        const head = g.query ? (isEn ? `**"${g.query}"**` : `**「${g.query}」**`) : '';
        const meta = [chLabel, t.mergedCount(g.list.length)].filter(Boolean).join(isEn ? ', ' : '，');
        return isEn
          ? `- ${head}${meta ? ` (${meta})` : ''}: ${items}${u ? ` — [${t.mergedBtn(g.list.filter(e => e.isPublic).length)}](${u})` : ''}`
          : `- ${head}${meta ? `（${meta}）` : ''}：${items}${u ? ` — [${t.mergedBtn(g.list.filter(e => e.isPublic).length)}](${u})` : ''}`;
      }).join('\n');
    }
    if (fmt === 'bib') {
      const today = new Date().toISOString().slice(0, 10);
      const esc = s => s.replace(/[{}\\%&#_]/g, c => '\\' + c);
      const citeKeys = [];
      const items = groups.map((g, gi) => {
        const firstKey = 'hlm' + g.list[0].key.replace('-', '');
        const k = groups.length > 1 ? `${firstKey}g${gi + 1}` : `${firstKey}multi`;
        citeKeys.push(k);
        const noteStr = g.list.map(e => `${e.name}${e.where.join('')}(${e.key})`).join('；');
        const u = groupUrl(g);
        return [
          `@misc{${k},`,
          `  title = {${esc(`${g.query ? `「${g.query}」` : ''}${t.mergedCount(g.list.length)}`)}} ,`.replace('} ,', '},'),
          `  note = {${esc(noteStr)}},`,
          `  howpublished = {${esc(t.site)}},`,
          u ? `  url = {${u}},\n  urldate = {${today}},` : null,
          `}`,
        ].filter(Boolean).join('\n');
      });
      return `% \\cite{${citeKeys.join(',')}}\n\n` + items.join('\n\n');
    }
    return groups.map(g => formatGroupNote(g, t, opts.includeUrl !== false)).join('\n\n');
  }

  let lastGroups = [];

  function build() {
    if (dlg) return;
    const style = document.createElement('style');
    style.textContent = `
      dialog.hlm-cite { border: none; border-radius: 8px; padding: 0; width: min(680px, calc(100vw - 28px)); max-height: calc(100vh - 40px);
        background: #fcfbf8; color: #1c1917; box-shadow: 0 24px 70px rgba(0,0,0,.45); font-family: -apple-system, BlinkMacSystemFont, "Hiragino Sans", "PingFang SC", sans-serif; }
      dialog.hlm-cite::backdrop { background: rgba(15,13,11,.6); }
      .hlm-cite header { all: unset; display: flex; justify-content: space-between; align-items: center; padding: 14px 20px; border-bottom: 1px solid rgba(42,35,29,.12); }
      .hlm-cite h2 { margin: 0; font-size: 17px; font-family: "Songti SC", "Hiragino Mincho ProN", serif; letter-spacing: .06em; }
      .hlm-cite .body { padding: 14px 20px 18px; font-size: 13px; }
      .hlm-cite .lab { font-size: 12px; font-weight: 600; color: #4a433c; margin: 0 0 6px; }
      .hlm-cite .row { display: flex; flex-wrap: wrap; gap: 6px; margin-bottom: 12px; }
      .hlm-cite .scope-note { margin: -6px 0 11px; font-size: 11.5px; color: #8c261d; }
      .hlm-cite .tg { border: 1px solid rgba(42,35,29,.22); background: transparent; color: #6f665c; padding: 4px 11px; border-radius: 3px; font-size: 13px; cursor: pointer; font-family: inherit; }
      .hlm-cite .tg.on { background: #25211e; border-color: #25211e; color: #f7f3eb; }
      .hlm-cite .tg:disabled { opacity: .4; cursor: default; }
      .hlm-cite textarea { display: block; width: 100%; height: 142px; box-sizing: border-box; resize: vertical; padding: 11px 13px; border: 1px solid rgba(42,35,29,.22); border-radius: 4px;
        background: #f7f4ee; color: #1c1917; font: 12.8px/1.68 "SF Mono", Menlo, "PingFang SC", monospace; }
      .hlm-cite .link-box { margin-top: 10px; }
      .hlm-cite .link-input { display: block; width: 100%; box-sizing: border-box; padding: 7px 10px; border: 1px solid rgba(42,35,29,.18); border-radius: 4px;
        background: #f3efe6; color: #4a433c; font: 11.5px/1.4 "SF Mono", Menlo, monospace; }
      .hlm-cite .foot { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 10px 14px; margin-top: 12px; }
      .hlm-cite .hint { flex: 1 1 260px; margin: 0; font-size: 11.8px; line-height: 1.6; color: #6f665c; }
      .hlm-cite .btn-bar { display: flex; flex-wrap: wrap; gap: 7px; align-items: center; }
      .hlm-cite .go { background: #a83228; color: #fcf9f2; border: none; padding: 8px 16px; border-radius: 4px; font-size: 13px; font-weight: 600; cursor: pointer; white-space: nowrap; font-family: inherit; }
      .hlm-cite .go-sub { border: 1px solid rgba(42,35,29,.26); background: #fff; color: #2b241d; padding: 7px 12px; border-radius: 4px; font-size: 12.8px; font-weight: 500; cursor: pointer; white-space: nowrap; font-family: inherit; }
      .hlm-cite .go-sub:hover { border-color: #a83228; color: #a83228; }
      .hlm-cite .go-sub:disabled, .hlm-cite .go:disabled { opacity: .45; cursor: default; }
      .hlm-cite .x { border: 1px solid rgba(42,35,29,.25); background: transparent; color: #4a433c; padding: 6px 12px; border-radius: 4px; font-size: 12.5px; cursor: pointer; font-family: inherit; }`;
    document.head.appendChild(style);
    dlg = document.createElement('dialog');
    dlg.className = 'hlm-cite';
    dlg.innerHTML = `<header><h2 data-k="title"></h2><button class="x" data-k="close" data-act="close"></button></header>
      <div class="body">
        <div data-sec="scope" hidden>
          <p class="lab" data-k="scope"></p>
          <div class="row" data-box="scope"></div>
          <p class="scope-note" data-el="flippedNote" hidden></p>
        </div>
        <p class="lab" data-k="eds"></p><div class="row" data-box="eds"></div>
        <p class="lab" data-k="fmt"></p><div class="row" data-box="fmt"></div>
        <textarea readonly spellcheck="false"></textarea>
        <div class="link-box" data-sec="link" hidden>
          <p class="lab" data-k="linkLab"></p>
          <input class="link-input" data-el="linkInput" type="text" readonly spellcheck="false" onclick="this.select()" />
        </div>
        <div class="foot">
          <p class="hint" data-k="hint"></p>
          <div class="btn-bar">
            <button class="go-sub" data-act="copyNote"></button>
            <button class="go-sub" data-act="copyLink"></button>
            <button class="go" data-act="copy"></button>
          </div>
        </div>
      </div>`;
    document.body.appendChild(dlg);
    dlg.addEventListener('click', ev => {
      const b = ev.target.closest('button');
      if (ev.target === dlg || (b && b.dataset.act === 'close')) return dlg.close();
      if (!b) return;
      if (b.dataset.scope) { scope = b.dataset.scope; refresh(); }
      if (b.dataset.ed) { off.has(b.dataset.ed) ? off.delete(b.dataset.ed) : off.add(b.dataset.ed); store('hlmCiteOff', [...off].join(',')); refresh(); }
      if (b.dataset.fmt) { fmt = b.dataset.fmt; store('hlmCiteFmt', fmt); refresh(); }
      if (b.dataset.act === 'copy') copyText(b, 'copy', fullCopyPayload());
      if (b.dataset.act === 'copyNote') copyText(b, 'copyNote', dlg.querySelector('textarea').value);
      if (b.dataset.act === 'copyLink') copyText(b, 'copyLink', mergedLinksPayload());
    });
  }

  function mergedLinksPayload() {
    return lastGroups.map(g => groupUrl(g)).filter(Boolean).join('\n');
  }

  function fullCopyPayload() {
    if (!lastGroups.length) return '';
    return render(lastGroups, { includeUrl: true });
  }

  function copyText(btn, labelKey, text) {
    if (!text) return;
    const origLabel = T[lang][labelKey];
    const done = () => { btn.textContent = T[lang].copied; setTimeout(() => { btn.textContent = origLabel; }, 1400); };
    const fallback = () => {
      const tmp = document.createElement('textarea');
      tmp.value = text;
      tmp.style.position = 'fixed';
      tmp.style.opacity = '0';
      document.body.appendChild(tmp);
      tmp.select();
      try { document.execCommand('copy'); done(); } catch (e) {}
      tmp.remove();
    };
    if (navigator.clipboard && navigator.clipboard.writeText) navigator.clipboard.writeText(text).then(done, fallback);
    else fallback();
  }

  function refresh() {
    const t = T[lang];
    dlg.querySelectorAll('[data-k]').forEach(el => { el.textContent = t[el.dataset.k]; });
    const btnAll = dlg.querySelector('[data-act=copy]');
    const btnNote = dlg.querySelector('[data-act=copyNote]');
    const btnLink = dlg.querySelector('[data-act=copyLink]');
    btnAll.textContent = t.copy;
    btnNote.textContent = t.copyNote;
    btnLink.textContent = t.copyLink;

    const showScope = hitResults.length > 0 && viewResults.length > 0;
    const scopeSec = dlg.querySelector('[data-sec=scope]');
    scopeSec.hidden = !showScope;
    if (showScope) {
      dlg.querySelector('[data-box=scope]').innerHTML = [
        `<button class="tg ${scope === 'hit' ? 'on' : ''}" data-scope="hit">${t.s_hit}</button>`,
        `<button class="tg ${scope === 'view' ? 'on' : ''}" data-scope="view">${t.s_view}</button>`,
      ].join('');
      const fn = dlg.querySelector('[data-el=flippedNote]');
      fn.textContent = t.flippedNote;
      fn.hidden = !(flippedNotice && scope === 'view');
    }

    const cur = activeResults();
    const hasHit = edId => cur.some(r => ((r.by_edition || {})[edId] || []).length);
    dlg.querySelector('[data-box=eds]').innerHTML = Object.entries(CFG.editions).map(([edId, ed]) =>
      `<button class="tg ${!off.has(edId) && hasHit(edId) ? 'on' : ''}" data-ed="${edId}" role="switch" aria-checked="${!off.has(edId)}" ${hasHit(edId) ? '' : 'disabled'}>${ed[lang] || ed.zh}</button>`).join('');
    dlg.querySelector('[data-box=fmt]').innerHTML = ['note', 'detail', 'md', 'bib', 'key', 'pid'].map(f =>
      `<button class="tg ${f === fmt ? 'on' : ''}" data-fmt="${f}">${t['f_' + f]}</button>`).join('');
    const groups = collect(cur);
    lastGroups = groups;
    const linkStr = mergedLinksPayload();
    const linkSec = dlg.querySelector('[data-sec=link]');
    const linkInp = dlg.querySelector('[data-el=linkInput]');
    // 脚注模式下正文与链接分离预览，避免超长链接挤占脚注阅读空间
    dlg.querySelector('textarea').value = groups.length ? render(groups, { includeUrl: fmt !== 'note' }) : t.none;
    linkSec.hidden = !linkStr;
    if (linkInp) linkInp.value = linkStr;
    btnNote.hidden = (fmt !== 'note');
    btnLink.disabled = !linkStr;
    btnNote.disabled = !groups.length;
    btnAll.disabled = !groups.length;
  }

  async function open(res, lng, opts = {}) {
    if (!cfgPromise) throw new Error('HLMCite.init(url) 尚未调用');
    await cfgPromise;
    hitResults = res || [];
    viewResults = opts.viewResults || [];
    flippedNotice = Boolean(opts.flipped && viewResults.length);
    scope = (flippedNotice || (!hitResults.length && viewResults.length)) ? 'view' : 'hit';
    lang = T[lng] ? lng : 'zh';
    build();
    refresh();
    if (!dlg.open) dlg.showModal();
  }

  // 解析引用链接里的 at=版本[@V01]:页[:x,y,w,h][:a|r|x]（向后兼容旧链接；支持 ; 分隔多本）
  function parseAtList(search) {
    const raw = new URLSearchParams(search).get('at') || '';
    if (!raw) return [];
    return raw.split(';').map(part => {
      const s = part.trim();
      if (!s) return null;
      const m = /^([a-z]+)(?:@(V\d+))?:(\d+)(?::(?:(\d+),(\d+),(\d+),(\d+))?)?(?::([arx]))?$/i.exec(s);
      if (!m) return { invalid: true, raw: s };
      const xywh = m[4] !== undefined ? [+m[4], +m[5], +m[6], +m[7]] : null;
      return {
        ed: m[1].toLowerCase(),
        ver: m[2] ? m[2].toUpperCase() : '',
        page: +m[3],
        xywh,
        status: (m[8] || '').toLowerCase(),
        raw: s,
      };
    }).filter(Boolean);
  }

  // 解析单页/多页版本化持久标识 ?pid=DHL-001-V01-P0101[&xywh=...][&status=...]
  function parsePidList(search) {
    const qs = new URLSearchParams(search);
    const raw = (qs.get('pid') || '').trim();
    if (!raw) return [];
    const globalXywhRaw = (qs.get('xywh') || '').trim();
    const globalStatus = (qs.get('status') || '').trim().toLowerCase();
    const parseBox = s => {
      const bm = /^(\d+),(\d+),(\d+),(\d+)$/.exec(s || '');
      return bm ? [+bm[1], +bm[2], +bm[3], +bm[4]] : null;
    };
    const gBox = parseBox(globalXywhRaw);
    return raw.split(';').map(part => {
      const s = part.trim();
      if (!s) return null;
      const m = /^DHL-(\d{3})-(V\d+)-P(\d{1,5})(?::(\d+),(\d+),(\d+),(\d+))?(?::([arx]))?$/i.exec(s);
      if (!m || (globalXywhRaw && !gBox)) return { invalid: true, raw: s };
      const xywh = m[4] !== undefined ? [+m[4], +m[5], +m[6], +m[7]] : gBox;
      const st = (m[8] || globalStatus || '').toLowerCase();
      return {
        pubId: m[1],
        ver: m[2].toUpperCase(),
        page: parseInt(m[3], 10),
        xywh,
        status: /^[arx]$/.test(st) ? st : '',
        pid: `DHL-${m[1]}-${m[2].toUpperCase()}-P${String(parseInt(m[3], 10)).padStart(4, '0')}`,
        raw: s,
      };
    }).filter(Boolean);
  }

  function parseAt(search) {
    return parseAtList(search).find(x => !x.invalid) || null;
  }

  window.HLMCite = { init, open, parseAt, parseAtList, parsePidList, _render: (res, lng, f) => { hitResults = res; viewResults = []; scope = 'hit'; lang = lng; fmt = f; return render(collect(res)); } };
})();
