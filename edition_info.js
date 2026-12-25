(function (global) {
  'use strict';

  const I18N = {
    zh: {
      modalTitle: '底本说明 · 九种核心影印材料（附三种参考）',
      close: '关闭',
      originalSec: '一、已核验的基本信息',
      localSec: '二、本系统影印载体与接口',
      fRepo: '原件现存藏馆',
      fExtant: '现存回数',
      fInterp: '整理与配补说明',
      fLineage: '版本类型',
      fFormat: '版式与批语',
      fPureRange: '影印入检页序区间',
      fTotalPages: (n) => `PDF 共 ${n.toLocaleString()} 页`,
      manifestLink: 'IIIF v3 Manifest ↗',
      statusSearchable: '可逐字检索',
      statusLocalOnly: '本地可阅原图',
      statusPending: '原刻待收集',
      statusPublic: '已全本接入',
      statusRefOnly: '参考条目（未入检）',
      noFacFile: '待收集（暂未入库原刻影印PDF）',
      briefPrefixRepo: '藏馆：',
    },
    'zh-Hant': {
      modalTitle: '底本說明 · 九種核心影印材料（附三種參考）',
      close: '關閉',
      originalSec: '一、已核驗的基本資訊',
      localSec: '二、本系統影印載體與介面',
      fRepo: '原件現存藏館',
      fExtant: '現存回數',
      fInterp: '整理與配補說明',
      fLineage: '版本類型',
      fFormat: '版式與批語',
      fPureRange: '影印入檢頁序區間',
      fTotalPages: (n) => `PDF 共 ${n.toLocaleString()} 頁`,
      manifestLink: 'IIIF v3 Manifest ↗',
      statusSearchable: '可逐字檢索',
      statusLocalOnly: '本機可閱原圖',
      statusPending: '原刻待收集',
      statusPublic: '已全本接入',
      statusRefOnly: '參考條目（未入檢）',
      noFacFile: '待收集（暫未入庫原刻影印PDF）',
      briefPrefixRepo: '藏館：',
    },
    ja: {
      modalTitle: '底本注記 ・ 核心九種（附・参考三種）',
      close: '閉じる',
      originalSec: '一、確認済みの基本情報',
      localSec: '二、本システム収録影印資料',
      fRepo: '原本所蔵機関',
      fExtant: '現存回次',
      fInterp: '整理・補配注記',
      fLineage: '版本種別',
      fFormat: '行款・批語形態',
      fPureRange: '収録影印頁序区間',
      fTotalPages: (n) => `PDF 全 ${n.toLocaleString()} 頁`,
      manifestLink: 'IIIF v3 Manifest ↗',
      statusSearchable: '全文単字検索可',
      statusLocalOnly: '原葉閲覧対応',
      statusPending: '原刻未収集',
      statusPublic: '全本収録済',
      statusRefOnly: '参考項目（検索対象外）',
      noFacFile: '未収集（原刻影印PDF未収録）',
      briefPrefixRepo: '所蔵：',
    },
    en: {
      modalTitle: 'Edition Notes · 9 Core Facsimiles (+ 3 Reference)',
      close: 'Close',
      originalSec: 'I. Verified Edition Facts',
      localSec: 'II. Digitized Facsimile & Links',
      fRepo: 'Original Holding',
      fExtant: 'Extant Chapters',
      fInterp: 'Editing & Supplied Leaves',
      fLineage: 'Edition Type',
      fFormat: 'Layout & Notes',
      fPureRange: 'Indexed PDF Page Range',
      fTotalPages: (n) => `${n.toLocaleString()} PDF pp.`,
      manifestLink: 'IIIF v3 Manifest ↗',
      statusSearchable: 'Full-text searchable',
      statusLocalOnly: 'Local facsimile ready',
      statusPending: 'Pending acquisition',
      statusPublic: 'Full edition live',
      statusRefOnly: 'Reference only',
      noFacFile: 'Pending acquisition (no facsimile PDF archived yet).',
      briefPrefixRepo: 'Held: ',
    }
  };

  function normLang(l) {
    if (l === 'ja' || l === 'en' || l === 'zh-Hant') return l;
    return 'zh';
  }

  let DATA = null;
  let BY_ED = {};
  let LANG = 'zh';
  let CUR_ED = null;
  let CUR_OPTS = {};
  let DLG = null;
  let STYLED = false;
  let initPromise = null;

  function esc(s) {
    return String(s || '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  }

  function ensureStyle() {
    if (STYLED) return;
    STYLED = true;
    const st = document.createElement('style');
    st.textContent = `
      dialog.hlm-edinfo {
        border: none; border-radius: 8px; padding: 0; width: min(780px, calc(100vw - 24px));
        max-height: calc(100vh - 32px); background: #fcfbf8; color: #1c1917;
        box-shadow: 0 24px 70px rgba(0, 0, 0, 0.48);
        font-family: -apple-system, BlinkMacSystemFont, "Hiragino Sans", "PingFang SC", sans-serif;
      }
      dialog.hlm-edinfo::backdrop { background: rgba(15, 13, 11, 0.62); }
      .hlm-edinfo header {
        all: unset; display: flex; justify-content: space-between; align-items: center; gap: 10px;
        padding: 13px 18px; border-bottom: 1px solid rgba(42, 35, 29, 0.14);
        position: sticky; top: 0; background: #fcfbf8; z-index: 3;
      }
      .hlm-edinfo h2 {
        margin: 0; font-size: 16.5px; font-family: "Songti SC", "Hiragino Mincho ProN", serif;
        letter-spacing: 0.04em; color: #1c1917;
      }
      .hlm-edinfo .x {
        border: 1px solid rgba(42, 35, 29, 0.25); background: transparent; color: #4a433c;
        padding: 4px 11px; border-radius: 4px; font-size: 12.5px; cursor: pointer; font-family: inherit;
        white-space: nowrap; flex-shrink: 0;
      }
      .hlm-edinfo .x:hover { background: rgba(42, 35, 29, 0.06); color: #1c1917; }
      .hlm-edinfo-tabs {
        display: flex; flex-wrap: wrap; gap: 5px; padding: 10px 18px;
        background: #f4efe6; border-bottom: 1px solid rgba(42, 35, 29, 0.1);
      }
      .hlm-ed-tab {
        border: 1px solid rgba(42, 35, 29, 0.18); background: #fffcf7; color: #4a433c;
        border-radius: 4px; padding: 4px 8px; font-size: 11.5px; cursor: pointer; font-family: inherit;
        display: inline-flex; align-items: center; gap: 4px; transition: all 0.12s;
      }
      .hlm-ed-tab:hover { border-color: #a83228; color: #1c1917; }
      .hlm-ed-tab.active { background: #a83228; border-color: #a83228; color: #fcf9f2; font-weight: 600; }
      .hlm-ed-tab .ed-num { opacity: 0.72; font-family: "SF Mono", Menlo, monospace; font-size: 10.5px; }
      .hlm-ed-tab.is-muted { opacity: 0.72; border-style: dashed; }
      .hlm-edinfo-body { padding: 14px 18px 20px; overflow-y: auto; max-height: calc(100vh - 150px); }
      .hlm-ed-head { margin-bottom: 12px; padding-bottom: 10px; border-bottom: 1px solid rgba(42, 35, 29, 0.1); }
      .hlm-ed-canon {
        margin: 0 0 5px; font-size: 17px; font-weight: 700; color: #1c1917;
        font-family: "Songti SC", "Hiragino Mincho ProN", serif; display: flex; align-items: center; gap: 8px; flex-wrap: wrap;
      }
      .hlm-ed-mid {
        font: 600 11px/1.2 "SF Mono", Menlo, monospace; background: #25211e; color: #f7f3eb;
        padding: 2px 7px; border-radius: 3px;
      }
      .hlm-ed-tag {
        font-size: 11px; padding: 1px 7px; border-radius: 999px; border: 1px solid rgba(168, 50, 40, 0.35);
        color: #a83228; background: rgba(168, 50, 40, 0.06); font-weight: 500;
      }
      .hlm-ed-tag.muted { border-color: rgba(42, 35, 29, 0.25); color: #6a6258; background: rgba(42, 35, 29, 0.05); }
      .hlm-ed-subnames { font-size: 12px; color: #6a6258; line-height: 1.5; }
      .hlm-ed-sec {
        margin: 14px 0 8px; font-size: 13px; font-weight: 700; color: #8c261d;
        letter-spacing: 0.03em; display: flex; align-items: center; justify-content: space-between; gap: 8px;
      }
      .hlm-ed-dl {
        margin: 0; display: grid; grid-template-columns: 126px minmax(0, 1fr); gap: 7px 12px;
        font-size: 12.6px; line-height: 1.62;
      }
      .hlm-ed-dl dt { font-weight: 600; color: #544c43; }
      .hlm-ed-dl dd { margin: 0; color: #1c1917; word-break: break-word; }
      .hlm-ed-dl ul { margin: 0; padding-left: 1.2em; }
      .hlm-ed-dl li { margin: 1px 0; }
      .hlm-ed-localbox {
        background: #f2ede3; border-left: 3px solid #a83228; border-radius: 4px;
        padding: 11px 13px; font-size: 12.5px; line-height: 1.65; color: #3a332d;
      }
      .hlm-ed-localmeta {
        margin-top: 6px; font-size: 11.5px; color: #685e54; display: flex; flex-wrap: wrap; gap: 6px 14px;
        font-family: "SF Mono", Menlo, monospace;
      }
      .hlm-ed-localmeta a { color: #a83228; text-decoration: none; font-family: -apple-system, sans-serif; font-weight: 500; }
      .hlm-ed-localmeta a:hover { text-decoration: underline; }
      .hlm-ed-foot {
        margin: 14px 0 0; padding-top: 10px; border-top: 1px dashed rgba(42, 35, 29, 0.16);
        font-size: 11.5px; color: #786f64; line-height: 1.55;
      }
      @media (max-width: 600px) {
        .hlm-ed-dl { grid-template-columns: 1fr; gap: 2px; }
        .hlm-ed-dl dt { margin-top: 6px; font-size: 12px; }
        .hlm-edinfo-tabs { padding: 8px 12px; }
        .hlm-edinfo-body { padding: 12px; }
      }
    `;
    document.head.appendChild(st);
  }

  function init(url) {
    initPromise = fetch(url || './data/editions_metadata.json')
      .then(r => (r.ok ? r.json() : null))
      .then(d => {
        if (!d || !Array.isArray(d.editions)) return null;
        DATA = d;
        BY_ED = {};
        d.editions.forEach(item => {
          if (item.ed_id) BY_ED[item.ed_id] = item;
        });
        return d;
      })
      .catch(() => null);
    return initPromise;
  }

  function get(edId) {
    return BY_ED[edId] || null;
  }

  function all() {
    return (DATA && DATA.editions) || [];
  }

  function pickField(ed, base, lang) {
    if (lang === 'ja') return ed[base + '_ja'] || ed[base] || ed[base + '_zh'] || '';
    if (lang === 'en') return ed[base + '_en'] || ed[base + '_zh_hant'] || ed[base] || ed[base + '_zh'] || '';
    if (lang === 'zh-Hant') return ed[base + '_zh_hant'] || ed[base] || ed[base + '_zh'] || '';
    return ed[base] || ed[base + '_zh'] || '';
  }

  function briefHtml(edId, lang) {
    const ed = BY_ED[edId];
    if (!ed) return '';
    const lng = normLang(lang);
    const t = I18N[lng];
    const repo = lng === 'ja' ? (ed.repo_short_ja || ed.repository_ja)
      : lng === 'en' ? (ed.repo_short_en || ed.repository_en || ed.repository_zh)
      : lng === 'zh-Hant' ? (ed.repo_short_zh_hant || ed.repo_short_zh || ed.repository_zh)
      : (ed.repo_short_zh || ed.repository_zh);
    const vtype = lng === 'ja' ? (ed.version_type_ja || ed.version_type || '')
      : lng === 'en' ? (ed.version_type_en || ed.version_type || '')
      : lng === 'zh-Hant' ? (ed.version_type_zh_hant || ed.version_type || '')
      : (ed.version_type || '');
    return `<div class="cat-bib">`
      + `<span>${esc(t.briefPrefixRepo + repo)}</span>`
      + (vtype ? `<span class="bib-sep">·</span><span>${esc(vtype)}</span>` : '')
      + `</div>`;
  }

  function statusTag(ed, t, mode) {
    if (mode === 'public') {
      return ed.in_public_demo
        ? `<span class="hlm-ed-tag">${esc(t.statusPublic)}</span>`
        : `<span class="hlm-ed-tag muted">${esc(t.statusRefOnly)}</span>`;
    }
    if (!ed.in_local_shelf) return `<span class="hlm-ed-tag muted">${esc(t.statusPending)}</span>`;
    if (['jiaxu', 'jimao', 'gengchen', 'shuxu', 'zheng', 'qixu', 'menggao', 'jiachen', 'chengjia'].includes(ed.ed_id)) {
      return `<span class="hlm-ed-tag">${esc(t.statusSearchable)}</span>`;
    }
    return `<span class="hlm-ed-tag muted">${esc(t.statusLocalOnly)}</span>`;
  }

  function renderModal() {
    if (!DATA || !DLG) return;
    const lng = normLang(LANG);
    const t = I18N[lng];
    const list = DATA.editions || [];
    const ed = BY_ED[CUR_ED] || list[0];
    if (!ed) return;
    CUR_ED = ed.ed_id;

    DLG.querySelector('[data-k="title"]').textContent = t.modalTitle;
    DLG.querySelector('[data-act="close"]').textContent = t.close;

    const mode = CUR_OPTS.mode || 'local';
    const tabsEl = DLG.querySelector('.hlm-edinfo-tabs');
    tabsEl.innerHTML = list.map(item => {
      const rawLbl = lng === 'ja' ? item.short_name_ja
        : lng === 'en' ? item.short_name_en
        : lng === 'zh-Hant' ? (item.short_name_zh_hant || item.short_name_zh)
        : item.short_name_zh;
      const lbl = String(rawLbl || '').replace(/（.*?）/, '').replace(/ manuscript$/i, '');
      const muted = mode === 'public' ? !item.in_public_demo : !item.in_local_shelf;
      return `<button type="button" class="hlm-ed-tab ${item.ed_id === ed.ed_id ? 'active' : ''} ${muted ? 'is-muted' : ''}" data-ed="${esc(item.ed_id)}">`
        + `<span class="ed-num">${esc(item.id)}</span><span>${esc(lbl)}</span>`
        + `</button>`;
    }).join('');
    tabsEl.querySelectorAll('.hlm-ed-tab').forEach(btn => {
      btn.onclick = () => {
        CUR_ED = btn.dataset.ed;
        if (CUR_OPTS.manifestByEd && CUR_OPTS.manifestByEd[CUR_ED]) {
          CUR_OPTS.manifestUrl = CUR_OPTS.manifestByEd[CUR_ED];
        } else if (CUR_OPTS.edId !== CUR_ED) {
          delete CUR_OPTS.manifestUrl;
        }
        renderModal();
      };
    });

    const repo = lng === 'ja' ? ed.repository_ja
      : lng === 'en' ? (ed.repository_en || ed.repository_zh)
      : lng === 'zh-Hant' ? (ed.repository_zh_hant || ed.repository_zh)
      : ed.repository_zh;
    const vtype = pickField(ed, 'version_type', lng);
    const extant = pickField(ed, 'chapters_extant', lng);
    const interp = pickField(ed, 'interpolated_chapters', lng);
    const fmt = pickField(ed, 'physical_format', lng);
    const fac = ed.local_facsimile || {};
    const facNotes = (lng === 'ja' ? fac.notes_ja
      : lng === 'en' ? fac.notes_en
      : lng === 'zh-Hant' ? fac.notes_zh_hant
      : fac.notes_zh) || fac.notes_zh || t.noFacFile;
    const pureRange = (lng === 'en' ? fac.pure_range_en : lng === 'zh-Hant' ? fac.pure_range_zh_hant : fac.pure_range) || fac.pure_range || '';
    const canon = lng === 'zh-Hant' ? (ed.canonical_title_zh_hant || ed.canonical_title) : ed.canonical_title;
    const manUrl = CUR_OPTS.manifestUrl || (CUR_OPTS.manifestByEd && CUR_OPTS.manifestByEd[ed.ed_id]) || '';
    const edNote = lng === 'ja' ? DATA.editorial_note_ja
      : lng === 'en' ? (DATA.editorial_note_en || DATA.editorial_note_zh)
      : lng === 'zh-Hant' ? (DATA.editorial_note_zh_hant || DATA.editorial_note_zh)
      : DATA.editorial_note_zh;

    // 仅展示已直接核验的基本信息，不堆叠未经逐件考证的推算年代、递藏史或无关参考书目
    const body = DLG.querySelector('.hlm-edinfo-body');
    body.innerHTML = `
      <div class="hlm-ed-head">
        <h3 class="hlm-ed-canon">
          <span>${esc(canon)}</span>
          <span class="hlm-ed-mid">${esc(ed.pub_id || ed.id)}</span>
          ${statusTag(ed, t, mode)}
        </h3>
        <div class="hlm-ed-subnames">
          简：${esc(ed.short_name_zh)} ｜ 繁：${esc(ed.short_name_zh_hant || ed.short_name_zh)} ｜ 日：${esc(ed.short_name_ja)} ｜ EN：${esc(ed.short_name_en)}
        </div>
      </div>
      <div class="hlm-ed-sec"><span>${esc(t.originalSec)}</span></div>
      <dl class="hlm-ed-dl">
        <dt>${esc(t.fRepo)}</dt><dd>${esc(repo)}${lng !== 'en' && ed.repository_en ? ` <span style="color:#786f64">(${esc(ed.repository_en)})</span>` : ''}${Array.isArray(ed.providers) && ed.providers.length ? ' ' + ed.providers.map(p => `<a href="${esc(p.id)}" target="_blank" rel="noopener" style="font-size:11px;color:#8c261d;text-decoration:none;border:1px solid rgba(140,38,29,0.28);padding:0 5px;border-radius:3px;margin-left:4px;">Wikidata ↗</a>`).join('') : ''}</dd>
        ${vtype ? `<dt>${esc(t.fLineage)}</dt><dd>${esc(vtype)}</dd>` : ''}
        ${extant ? `<dt>${esc(t.fExtant)}</dt><dd>${esc(extant)}</dd>` : ''}
        ${fmt ? `<dt>${esc(t.fFormat)}</dt><dd>${esc(fmt)}</dd>` : ''}
        ${interp ? `<dt>${esc(t.fInterp)}</dt><dd>${esc(interp)}</dd>` : ''}
      </dl>
      <div class="hlm-ed-sec"><span>${esc(t.localSec)}</span></div>
      <div class="hlm-ed-localbox">
        <div>${esc(facNotes)}</div>
        <div class="hlm-ed-localmeta">
          ${fac.total_pages ? `<span>${esc(t.fTotalPages(fac.total_pages))}</span>` : ''}
          ${(fac.pure_range || '') ? `<span>${esc(t.fPureRange)}: ${esc(pureRange)}</span>` : ''}
          ${manUrl ? `<a href="${esc(manUrl)}" target="_blank" rel="noopener">${esc(t.manifestLink)}</a>` : ''}
          <a href="./data/bibframe.jsonld" target="_blank" rel="noopener">BIBFRAME 2.0 ↗</a>
        </div>
      </div>
      <p class="hlm-ed-foot">${esc(edNote)}</p>
    `;
  }

  async function open(edId, lang, opts) {
    if (lang) LANG = normLang(lang);
    CUR_ED = edId || 'jiaxu';
    CUR_OPTS = Object.assign({ edId: CUR_ED }, opts || {});
    ensureStyle();
    if (!DATA && initPromise) await initPromise;
    if (!DATA) return;
    if (!DLG) {
      DLG = document.createElement('dialog');
      DLG.className = 'hlm-edinfo';
      DLG.innerHTML = `<header><h2 data-k="title"></h2><button type="button" class="x" data-act="close"></button></header><div class="hlm-edinfo-tabs"></div><div class="hlm-edinfo-body"></div>`;
      document.body.appendChild(DLG);
      DLG.addEventListener('click', (ev) => {
        if (ev.target === DLG || ev.target.closest('[data-act="close"]')) DLG.close();
      });
    }
    renderModal();
    if (DLG.showModal) DLG.showModal(); else DLG.setAttribute('open', '');
  }

  function setLang(lang) {
    LANG = normLang(lang);
    if (DLG && DLG.open) renderModal();
  }

  global.HLMEditionInfo = { init, get, all, briefHtml, open, setLang };
})(window);
