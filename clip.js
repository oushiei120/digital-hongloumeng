/* 单本引证切片工具（纯前端 Canvas，本地检索台与公开站共用）。
   用法：HLMClip.open(spec, 'zh' | 'ja')
   spec: {
     ed_id, short_name, material_id, page_no, chapter, banxin,
     img_url, canvas_w, canvas_h, cite_key,
     hit: { char_boxes, region_xywh, matched_text, hit_type, align_precision, score } | null,
     viewport_rect: [x, y, w, h] | null
   } */
(function () {
  const T = {
    zh: {
      title: '单本引证切片',
      scope: '裁切范围',
      s_medium: '适中',
      s_tight: '紧凑',
      s_viewport: '当前视窗',
      s_full: '整叶',
      style: '标框样式',
      b_char: '单字细框',
      b_region: '句段外框',
      b_wash: '浅红底高亮',
      b_none: '无框纯原图',
      caption: '学术题签',
      capOn: '显示',
      capOff: '隐藏',
      copyImg: '复制图片',
      copiedImg: '已复制图片',
      copyImgFail: '当前环境不支持直接复制图片，请点「下载 PNG」',
      download: '下载 PNG',
      copyQuote: '复制引文',
      copiedQuote: '已复制引文',
      close: '关闭',
      loading: '正在加载原叶图像…',
      loadFail: '原叶图像加载失败，请重试或检查图像源。',
      tainted: '当前图像源跨域限制了画布导出，请改用同源图像或检查 CORS 设置。',
      ch: n => `第${n}回`,
      pg: n => `影印 p.${n}`,
      aligned: '推定对应',
      range: '推算区间',
      approx: '近似匹配',
      noHitTip: '当前页无命中标框，默认按「当前视窗」裁切。',
    },
    'zh-Hant': {
      title: '單本引證切片',
      scope: '裁切範圍',
      s_medium: '適中',
      s_tight: '緊湊',
      s_viewport: '目前視窗',
      s_full: '整葉',
      style: '標框樣式',
      b_char: '單字細框',
      b_region: '句段外框',
      b_wash: '淺紅底高亮',
      b_none: '無框純原圖',
      caption: '學術題籤',
      capOn: '顯示',
      capOff: '隱藏',
      copyImg: '複製圖片',
      copiedImg: '已複製圖片',
      copyImgFail: '目前環境不支援直接複製圖片，請點「下載 PNG」',
      download: '下載 PNG',
      copyQuote: '複製引文',
      copiedQuote: '已複製引文',
      close: '關閉',
      loading: '正在載入原葉影像…',
      loadFail: '原葉影像載入失敗，請重試或檢查影像來源。',
      tainted: '目前影像來源跨網域限制了畫布匯出，請改用同源影像或檢查 CORS 設定。',
      ch: n => `第${n}回`,
      pg: n => `影印 p.${n}`,
      aligned: '推定對應',
      range: '推算區間',
      approx: '近似比對',
      noHitTip: '目前頁面無命中標框，預設按「目前視窗」裁切。',
    },
    ja: {
      title: '単本引用切り抜き',
      scope: '切り抜き範囲',
      s_medium: '標準',
      s_tight: 'コンパクト',
      s_viewport: '表示範囲',
      s_full: '全葉',
      style: '枠のスタイル',
      b_char: '一字細枠',
      b_region: '句単位枠',
      b_wash: '淡朱ハイライト',
      b_none: '枠なし原図',
      caption: '書誌キャプション',
      capOn: '表示',
      capOff: '非表示',
      copyImg: '画像をコピー',
      copiedImg: 'コピーしました',
      copyImgFail: 'この環境では画像の直接コピーに未対応です。「PNG 保存」をご利用ください。',
      download: 'PNG 保存',
      copyQuote: '引用文をコピー',
      copiedQuote: '引用文をコピーしました',
      close: '閉じる',
      loading: '原葉画像を読み込み中…',
      loadFail: '原葉画像の読み込みに失敗しました。',
      tainted: '画像ソースの CORS 制限により書き出せません。',
      ch: n => `第${n}回`,
      pg: n => `影印 p.${n}`,
      aligned: '対応推定',
      range: '推定範囲',
      approx: '近似一致',
      noHitTip: 'この葉に一致枠がないため、「表示範囲」で切り抜きます。',
    },
    en: {
      title: 'Facsimile Leaf Clip',
      scope: 'Crop Scope',
      s_medium: 'Medium',
      s_tight: 'Tight',
      s_viewport: 'Current View',
      s_full: 'Full Leaf',
      style: 'Box Style',
      b_char: 'Char Boxes',
      b_region: 'Passage Box',
      b_wash: 'Soft Wash',
      b_none: 'Clean Image',
      caption: 'Caption Bar',
      capOn: 'Show',
      capOff: 'Hide',
      copyImg: 'Copy Image',
      copiedImg: 'Image Copied',
      copyImgFail: 'Direct image copy is unavailable here. Click "Download PNG" instead.',
      download: 'Download PNG',
      copyQuote: 'Copy Citation',
      copiedQuote: 'Citation Copied',
      close: 'Close',
      loading: 'Loading facsimile leaf…',
      loadFail: 'Failed to load the facsimile image. Please retry.',
      tainted: 'Canvas export is blocked by cross-origin (CORS) restrictions.',
      ch: n => `Ch. ${n}`,
      pg: n => `p.${n}`,
      aligned: 'aligned fallback',
      range: 'est. range',
      approx: 'approx. match',
      noHitTip: 'No highlight boxes on this leaf; defaulting to "Current View".',
    },
  };

  const store = (k, v) => {
    try {
      if (v === undefined) return localStorage.getItem(k);
      localStorage.setItem(k, v);
    } catch (e) {
      return null;
    }
  };

  let state = {
    scope: store('hlmClipScope') || 'medium',
    boxStyle: store('hlmClipStyle') || 'char',
    caption: store('hlmClipCap') !== '0',
  };
  let curSpec = null;
  let curLang = 'zh';
  let curImg = null;
  let loadSeq = 0;
  let dlg = null;

  function ensureDialog() {
    if (dlg) return dlg;
    const style = document.createElement('style');
    style.textContent = `
      dialog.hlm-clip {
        border: none; border-radius: 8px; padding: 0;
        width: min(820px, calc(100vw - 28px)); max-height: calc(100vh - 32px);
        background: #fcfbf8; color: #1c1917;
        box-shadow: 0 24px 70px rgba(0,0,0,.48);
        font-family: -apple-system, BlinkMacSystemFont, "Noto Sans SC", "Hiragino Sans", "PingFang SC", sans-serif;
        overflow: hidden;
      }
      dialog.hlm-clip[open] { display: flex; flex-direction: column; }
      dialog.hlm-clip::backdrop { background: rgba(12,10,9,.66); }
      .hlm-clip header {
        all: unset; display: flex; justify-content: space-between; align-items: center;
        padding: 13px 18px; border-bottom: 1px solid rgba(42,35,29,.12); background: #f8f4ec;
      }
      .hlm-clip h2 {
        margin: 0; font-size: 16px; font-weight: 600;
        font-family: "Source Han Serif SC", "Songti SC", "Hiragino Mincho ProN", serif;
        letter-spacing: .05em; color: #1c1917;
      }
      .hlm-clip .hc-sub { font-size: 11.5px; color: #7a7064; margin-left: 10px; font-family: "SF Mono", ui-monospace, monospace; }
      .hlm-clip .hc-close {
        border: 1px solid rgba(42,35,29,.18); background: #fff; color: #4a433c;
        border-radius: 4px; padding: 4px 10px; font-size: 12px; cursor: pointer;
      }
      .hlm-clip .hc-close:hover { background: #ede7dc; color: #1c1917; }
      .hlm-clip .hc-body {
        padding: 14px 18px 16px; overflow-y: auto; display: flex; flex-direction: column; gap: 12px;
      }
      .hlm-clip .hc-controls {
        display: flex; flex-wrap: wrap; gap: 10px 18px; align-items: center;
        padding: 9px 12px; background: #f3eee5; border: 1px solid rgba(42,35,29,.09); border-radius: 6px;
        font-size: 12px;
      }
      .hlm-clip .hc-grp { display: flex; align-items: center; gap: 6px; flex-wrap: wrap; }
      .hlm-clip .hc-lab { font-weight: 600; color: #4a433c; margin-right: 2px; white-space: nowrap; }
      .hlm-clip .hc-seg {
        border: 1px solid rgba(42,35,29,.18); background: #fcfbf8; color: #3d352e;
        border-radius: 4px; padding: 3px 9px; font-size: 11.5px; cursor: pointer; transition: all .12s;
      }
      .hlm-clip .hc-seg:hover { border-color: #a83228; color: #a83228; }
      .hlm-clip .hc-seg.on { background: #a83228; border-color: #a83228; color: #fff; }
      .hlm-clip .hc-seg:disabled { opacity: .4; cursor: not-allowed; }
      .hlm-clip .hc-stage {
        position: relative; min-height: 220px; max-height: min(56vh, 480px);
        background: #23201d; border-radius: 6px; padding: 14px;
        display: flex; align-items: center; justify-content: center; overflow: auto;
      }
      .hlm-clip canvas {
        max-width: 100%; max-height: min(52vh, 450px); height: auto; width: auto;
        box-shadow: 0 8px 28px rgba(0,0,0,.42); background: #fcfbf8; border-radius: 2px;
      }
      .hlm-clip .hc-msg {
        position: absolute; inset: 0; display: flex; align-items: center; justify-content: center;
        color: #e8e1d5; font-size: 13px; text-align: center; padding: 20px;
      }
      .hlm-clip .hc-msg[hidden] { display: none; }
      .hlm-clip .hc-note { font-size: 11.5px; color: #7a6f62; min-height: 16px; }
      .hlm-clip footer {
        display: flex; flex-wrap: wrap; justify-content: space-between; align-items: center; gap: 10px;
        padding: 11px 18px; border-top: 1px solid rgba(42,35,29,.12); background: #f8f4ec;
      }
      .hlm-clip .hc-dim { font-size: 11.5px; color: #7a7064; font-family: "SF Mono", ui-monospace, monospace; }
      .hlm-clip .hc-actions { display: flex; flex-wrap: wrap; gap: 8px; }
      .hlm-clip .hc-btn {
        border: 1px solid rgba(42,35,29,.22); background: #fff; color: #2b2520;
        border-radius: 4px; padding: 6px 13px; font-size: 12.5px; font-weight: 500; cursor: pointer;
      }
      .hlm-clip .hc-btn:hover { background: #ede7dc; }
      .hlm-clip .hc-btn.primary { background: #a83228; border-color: #a83228; color: #fff; }
      .hlm-clip .hc-btn.primary:hover { background: #8e2820; }
      .hlm-clip .hc-btn:disabled { opacity: .45; cursor: not-allowed; }
    `;
    document.head.appendChild(style);

    dlg = document.createElement('dialog');
    dlg.className = 'hlm-clip';
    dlg.innerHTML = `
      <header>
        <div style="display:flex;align-items:baseline;flex-wrap:wrap;">
          <h2 id="hcTitle"></h2>
          <span class="hc-sub" id="hcSub"></span>
        </div>
        <button class="hc-close" id="hcClose"></button>
      </header>
      <div class="hc-body">
        <div class="hc-controls">
          <div class="hc-grp">
            <span class="hc-lab" id="hcLabScope"></span>
            <button class="hc-seg" data-scope="medium"></button>
            <button class="hc-seg" data-scope="tight"></button>
            <button class="hc-seg" data-scope="viewport"></button>
            <button class="hc-seg" data-scope="full"></button>
          </div>
          <div class="hc-grp">
            <span class="hc-lab" id="hcLabStyle"></span>
            <button class="hc-seg" data-style="char"></button>
            <button class="hc-seg" data-style="region"></button>
            <button class="hc-seg" data-style="wash"></button>
            <button class="hc-seg" data-style="none"></button>
          </div>
          <div class="hc-grp">
            <span class="hc-lab" id="hcLabCap"></span>
            <button class="hc-seg" id="hcCapBtn"></button>
          </div>
        </div>
        <div class="hc-stage">
          <canvas id="hcCanvas"></canvas>
          <div class="hc-msg" id="hcMsg"></div>
        </div>
        <div class="hc-note" id="hcNote"></div>
      </div>
      <footer>
        <span class="hc-dim" id="hcDim"></span>
        <div class="hc-actions">
          <button class="hc-btn" id="hcCopyQuote"></button>
          <button class="hc-btn" id="hcDownload"></button>
          <button class="hc-btn primary" id="hcCopyImg"></button>
        </div>
      </footer>
    `;
    document.body.appendChild(dlg);

    dlg.querySelector('#hcClose').addEventListener('click', () => dlg.close());
    dlg.addEventListener('click', e => { if (e.target === dlg) dlg.close(); });

    dlg.querySelectorAll('[data-scope]').forEach(btn => {
      btn.addEventListener('click', () => {
        state.scope = btn.dataset.scope;
        store('hlmClipScope', state.scope);
        syncControls();
        renderCanvas();
      });
    });
    dlg.querySelectorAll('[data-style]').forEach(btn => {
      btn.addEventListener('click', () => {
        state.boxStyle = btn.dataset.style;
        store('hlmClipStyle', state.boxStyle);
        syncControls();
        renderCanvas();
      });
    });
    dlg.querySelector('#hcCapBtn').addEventListener('click', () => {
      state.caption = !state.caption;
      store('hlmClipCap', state.caption ? '1' : '0');
      syncControls();
      renderCanvas();
    });
    dlg.querySelector('#hcCopyImg').addEventListener('click', copyImage);
    dlg.querySelector('#hcDownload').addEventListener('click', downloadPng);
    dlg.querySelector('#hcCopyQuote').addEventListener('click', copyQuote);
    return dlg;
  }

  function hasHitBoxes(spec) {
    return Boolean(spec && spec.hit && spec.hit.region_xywh && spec.hit.char_boxes && spec.hit.char_boxes.length);
  }

  function effectiveScope(spec) {
    if (!hasHitBoxes(spec) && (state.scope === 'medium' || state.scope === 'tight')) {
      return spec.viewport_rect ? 'viewport' : 'full';
    }
    if (state.scope === 'viewport' && !spec.viewport_rect) return hasHitBoxes(spec) ? 'medium' : 'full';
    return state.scope;
  }

  function syncControls() {
    if (!dlg || !curSpec) return;
    const t = T[curLang];
    const hasHit = hasHitBoxes(curSpec);
    const hasVp = Boolean(curSpec.viewport_rect && curSpec.viewport_rect[2] > 10 && curSpec.viewport_rect[3] > 10);
    const effScope = effectiveScope(curSpec);

    dlg.querySelector('#hcTitle').textContent = t.title;
    dlg.querySelector('#hcSub').textContent = `${curSpec.short_name} · ${curSpec.cite_key || ''}`;
    dlg.querySelector('#hcClose').textContent = t.close;
    dlg.querySelector('#hcLabScope').textContent = t.scope;
    dlg.querySelector('#hcLabStyle').textContent = t.style;
    dlg.querySelector('#hcLabCap').textContent = t.caption;
    dlg.querySelector('#hcCopyQuote').textContent = t.copyQuote;
    dlg.querySelector('#hcDownload').textContent = t.download;
    dlg.querySelector('#hcCopyImg').textContent = t.copyImg;

    dlg.querySelectorAll('[data-scope]').forEach(btn => {
      const s = btn.dataset.scope;
      btn.textContent = t['s_' + s];
      btn.disabled = ((s === 'medium' || s === 'tight') && !hasHit) || (s === 'viewport' && !hasVp);
      btn.classList.toggle('on', s === effScope);
    });
    dlg.querySelectorAll('[data-style]').forEach(btn => {
      const b = btn.dataset.style;
      btn.textContent = t['b_' + b];
      btn.disabled = (b !== 'none' && !hasHit);
      btn.classList.toggle('on', b === (hasHit ? state.boxStyle : 'none'));
    });
    const capBtn = dlg.querySelector('#hcCapBtn');
    capBtn.textContent = state.caption ? t.capOn : t.capOff;
    capBtn.classList.toggle('on', state.caption);
    dlg.querySelector('#hcNote').textContent = hasHit ? '' : t.noHitTip;
  }

  function boxPalette(hit, cb) {
    const isAl = (hit.hit_type === 'aligned' || cb.a);
    if (hit.hit_type === 'proximity') {
      if (cb.p === 2) return { stroke: '#d97706', fill: 'rgba(217,119,6,0.18)', dash: [] };
      return { stroke: '#b91c1c', fill: 'rgba(185,28,28,0.16)', dash: [] };
    }
    if (isAl) return { stroke: '#0284c7', fill: 'rgba(2,132,199,0.16)', dash: [8, 5] };
    if (cb.v) return { stroke: '#b45309', fill: 'rgba(217,119,6,0.18)', dash: [] };
    return { stroke: '#b91c1c', fill: 'rgba(185,28,28,0.15)', dash: [] };
  }

  function groupBoxesByColumn(hit) {
    const boxes = (hit.char_boxes || []).filter(cb => !(hit.hit_type === 'proximity' && cb.p === 0));
    if (!boxes.length) return [];
    const sorted = boxes.slice().sort((a, b) => (b.xywh[0] + b.xywh[2] / 2) - (a.xywh[0] + a.xywh[2] / 2));
    const cols = [];
    for (const cb of sorted) {
      const cx = cb.xywh[0] + cb.xywh[2] / 2;
      let grp = null;
      for (const g of cols) {
        if (Math.abs(cx - g.cx) <= 75) { grp = g; break; }
      }
      if (!grp) {
        grp = { cx, items: [] };
        cols.push(grp);
      }
      grp.items.push(cb);
      grp.cx = grp.items.reduce((s, it) => s + it.xywh[0] + it.xywh[2] / 2, 0) / grp.items.length;
    }
    return cols.map(g => {
      const xs = g.items.flatMap(it => [it.xywh[0], it.xywh[0] + it.xywh[2]]);
      const ys = g.items.flatMap(it => [it.xywh[1], it.xywh[1] + it.xywh[3]]);
      return {
        xywh: [Math.min(...xs), Math.min(...ys), Math.max(...xs) - Math.min(...xs), Math.max(...ys) - Math.min(...ys)],
        sample: g.items[0],
      };
    });
  }

  function computeCropRect(spec, W, H) {
    const scope = effectiveScope(spec);
    const clamp = (x, y, w, h) => {
      const x0 = Math.max(0, Math.min(W - 20, Math.round(x)));
      const y0 = Math.max(0, Math.min(H - 20, Math.round(y)));
      const x1 = Math.max(x0 + 20, Math.min(W, Math.round(x + w)));
      const y1 = Math.max(y0 + 20, Math.min(H, Math.round(y + h)));
      return [x0, y0, x1 - x0, y1 - y0];
    };
    if (scope === 'full') return [0, 0, W, H];
    if (scope === 'viewport' && spec.viewport_rect) {
      const [vx, vy, vw, vh] = spec.viewport_rect;
      return clamp(vx, vy, vw, vh);
    }
    if (hasHitBoxes(spec)) {
      const [rx, ry, rw, rh] = spec.hit.region_xywh;
      if (scope === 'tight') return clamp(rx - 56, ry - 56, rw + 112, rh + 112);
      const padX = Math.max(160, Math.min(280, Math.round(rw * 0.45)));
      const padY = 130;
      return clamp(rx - padX, ry - padY, rw + padX * 2, rh + padY * 2);
    }
    return [0, 0, W, H];
  }

  function drawRoundedRect(ctx, x, y, w, h, r) {
    const rr = Math.min(r, w / 2, h / 2);
    ctx.beginPath();
    ctx.moveTo(x + rr, y);
    ctx.lineTo(x + w - rr, y);
    ctx.quadraticCurveTo(x + w, y, x + w, y + rr);
    ctx.lineTo(x + w, y + h - rr);
    ctx.quadraticCurveTo(x + w, y + h, x + w - rr, y + h);
    ctx.lineTo(x + rr, y + h);
    ctx.quadraticCurveTo(x, y + h, x, y + h - rr);
    ctx.lineTo(x, y + rr);
    ctx.quadraticCurveTo(x, y, x + rr, y);
    ctx.closePath();
  }

  function fitCaptionText(ctx, text, maxW, startPx, minPx, fontFamily) {
    let px = startPx;
    while (px > minPx) {
      ctx.font = `500 ${px}px ${fontFamily}`;
      if (ctx.measureText(text).width <= maxW) return px;
      px -= 1;
    }
    ctx.font = `500 ${minPx}px ${fontFamily}`;
    return minPx;
  }

  function renderCanvas() {
    if (!dlg || !curSpec || !curImg) return;
    const canvas = dlg.querySelector('#hcCanvas');
    const dimEl = dlg.querySelector('#hcDim');
    const msgEl = dlg.querySelector('#hcMsg');
    const ctx = canvas.getContext('2d');
    const t = T[curLang];

    const cw = curSpec.canvas_w || curImg.naturalWidth;
    const ch = curSpec.canvas_h || curImg.naturalHeight;
    const sx = curImg.naturalWidth / Math.max(1, cw);
    const sy = curImg.naturalHeight / Math.max(1, ch);

    const [cx, cy, cropW, cropH] = computeCropRect(curSpec, cw, ch);
    const capH = state.caption ? Math.max(54, Math.min(92, Math.round(Math.max(cropW, 600) * 0.068))) : 0;

    // 适当保证窄切片也有清晰题签可读宽度（原图居中留宣纸边）
    const minOutW = state.caption ? 520 : cropW;
    const outW = Math.max(cropW, minOutW);
    const imgOffsetX = Math.round((outW - cropW) / 2);
    const outH = cropH + capH;

    canvas.width = outW;
    canvas.height = outH;

    ctx.fillStyle = '#f8f4ec';
    ctx.fillRect(0, 0, outW, outH);

    ctx.drawImage(
      curImg,
      cx * sx, cy * sy, cropW * sx, cropH * sy,
      imgOffsetX, 0, cropW, cropH
    );

    const hasHit = hasHitBoxes(curSpec);
    const effStyle = hasHit ? state.boxStyle : 'none';
    if (effStyle !== 'none') {
      const hit = curSpec.hit;
      const lw = Math.max(2, Math.min(5, Math.round(Math.max(cropW, cropH) / 420)));
      ctx.save();
      ctx.lineWidth = lw;
      if (effStyle === 'char') {
        (hit.char_boxes || []).forEach(cb => {
          if (hit.hit_type === 'proximity' && cb.p === 0) return;
          const [bx, by, bw, bh] = cb.xywh;
          const pal = boxPalette(hit, cb);
          ctx.setLineDash(pal.dash.map(v => Math.max(3, Math.round(v * lw / 2.2))));
          ctx.strokeStyle = pal.stroke;
          ctx.strokeRect(imgOffsetX + (bx - cx), by - cy, bw, bh);
        });
      } else if (effStyle === 'wash') {
        (hit.char_boxes || []).forEach(cb => {
          if (hit.hit_type === 'proximity' && cb.p === 0) return;
          const [bx, by, bw, bh] = cb.xywh;
          const pal = boxPalette(hit, cb);
          ctx.fillStyle = pal.fill;
          ctx.fillRect(imgOffsetX + (bx - cx), by - cy, bw, bh);
          ctx.setLineDash(pal.dash.map(v => Math.max(3, Math.round(v * lw / 2.2))));
          ctx.strokeStyle = pal.stroke;
          ctx.lineWidth = Math.max(1.5, lw * 0.72);
          ctx.strokeRect(imgOffsetX + (bx - cx), by - cy, bw, bh);
        });
      } else if (effStyle === 'region') {
        const cols = groupBoxesByColumn(hit);
        const pad = Math.max(4, Math.round(lw * 2));
        cols.forEach(col => {
          const [bx, by, bw, bh] = col.xywh;
          const pal = boxPalette(hit, col.sample);
          ctx.setLineDash(pal.dash.map(v => Math.max(3, Math.round(v * lw / 2.2))));
          ctx.strokeStyle = pal.stroke;
          drawRoundedRect(ctx, imgOffsetX + (bx - cx) - pad, (by - cy) - pad, bw + pad * 2, bh + pad * 2, 4);
          ctx.stroke();
        });
      }
      ctx.restore();
    }

    if (state.caption) {
      const y0 = cropH;
      ctx.fillStyle = '#f8f4ec';
      ctx.fillRect(0, y0, outW, capH);
      ctx.strokeStyle = 'rgba(42, 35, 29, 0.22)';
      ctx.lineWidth = Math.max(1, Math.round(capH / 54));
      ctx.beginPath();
      ctx.moveTo(0, y0 + 0.5);
      ctx.lineTo(outW, y0 + 0.5);
      ctx.stroke();

      // 左侧朱砂竖印线
      const barW = Math.max(4, Math.round(capH * 0.08));
      ctx.fillStyle = '#a83228';
      ctx.fillRect(0, y0, barW, capH);

      const padX = Math.max(16, Math.round(capH * 0.34));
      const keyText = curSpec.cite_key || `${curSpec.material_id || curSpec.ed_id}-p${String(curSpec.page_no).padStart(4, '0')}`;
      const tags = [];
      if (curSpec.chapter) tags.push(t.ch(curSpec.chapter));
      tags.push(t.pg(curSpec.page_no));
      if (curSpec.hit && curSpec.hit.hit_type === 'aligned') {
        tags.push(curSpec.hit.align_precision === 'range' ? t.range : t.aligned);
      } else if (curSpec.hit && typeof curSpec.hit.score === 'number' && curSpec.hit.score < 0.8 && curSpec.hit.hit_type !== 'proximity') {
        tags.push(t.approx);
      }
      const leftText = curLang === 'en'
        ? `${curSpec.short_name} · ${tags.join(' · ')}`
        : curLang === 'ja'
        ? `『${curSpec.short_name}』 · ${tags.join(' · ')}`
        : `《${curSpec.short_name}》 · ${tags.join(' · ')}`;

      const serifFont = '"Source Han Serif SC", "Songti SC", "Hiragino Mincho ProN", serif';
      const monoFont = '"SF Mono", ui-monospace, Menlo, monospace';
      const keyPx = Math.max(13, Math.round(capH * 0.30));
      ctx.font = `600 ${keyPx}px ${monoFont}`;
      const keyW = ctx.measureText(keyText).width;

      const leftMaxW = Math.max(120, outW - padX * 2 - keyW - 22);
      const startLeftPx = Math.max(14, Math.round(capH * 0.34));
      const leftPx = fitCaptionText(ctx, leftText, leftMaxW, startLeftPx, 11, serifFont);

      ctx.textBaseline = 'middle';
      ctx.fillStyle = '#1f1a16';
      ctx.font = `600 ${leftPx}px ${serifFont}`;
      ctx.textAlign = 'left';
      ctx.fillText(leftText, padX, y0 + capH / 2);

      ctx.fillStyle = '#7a6c5d';
      ctx.font = `600 ${keyPx}px ${monoFont}`;
      ctx.textAlign = 'right';
      ctx.fillText(keyText, outW - padX, y0 + capH / 2);
    }

    msgEl.hidden = true;
    dimEl.textContent = `${outW} × ${outH} px`;
    setActionsEnabled(true);
  }

  function setActionsEnabled(ok) {
    if (!dlg) return;
    dlg.querySelector('#hcCopyImg').disabled = !ok;
    dlg.querySelector('#hcDownload').disabled = !ok;
  }

  function buildSingleQuote(spec) {
    const t = T[curLang];
    const parts = [];
    if (spec.chapter) parts.push(t.ch(spec.chapter));
    parts.push(t.pg(spec.page_no));
    const key = spec.cite_key || `${spec.material_id || spec.ed_id}-p${String(spec.page_no).padStart(4, '0')}`;
    const isEn = curLang === 'en';
    const txt = spec.hit && spec.hit.matched_text
      ? (isEn ? `: "${spec.hit.matched_text}"` : `：「${spec.hit.matched_text}」`)
      : '';
    const note = spec.hit && spec.hit.hit_type === 'aligned'
      ? (isEn ? ` (${spec.hit.align_precision === 'range' ? t.range : t.aligned})` : `（${spec.hit.align_precision === 'range' ? t.range : t.aligned}）`)
      : '';
    return isEn
      ? `${spec.short_name}, ${parts.join(', ')} (${key})${note}${txt}`
      : `${spec.short_name} ${parts.join(' ')}（${key}）${note}${txt}`;
  }

  function flashBtn(btn, doneText, origText) {
    btn.textContent = doneText;
    setTimeout(() => { btn.textContent = origText; }, 1600);
  }

  function copyQuote() {
    if (!curSpec) return;
    const t = T[curLang];
    const btn = dlg.querySelector('#hcCopyQuote');
    const txt = buildSingleQuote(curSpec);
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(txt).then(() => flashBtn(btn, t.copiedQuote, t.copyQuote)).catch(() => {
        dlg.querySelector('#hcNote').textContent = txt;
      });
    } else {
      dlg.querySelector('#hcNote').textContent = txt;
    }
  }

  function downloadPng() {
    if (!curSpec || !curImg) return;
    const t = T[curLang];
    const canvas = dlg.querySelector('#hcCanvas');
    try {
      const url = canvas.toDataURL('image/png');
      const a = document.createElement('a');
      const key = curSpec.cite_key || `${curSpec.material_id || curSpec.ed_id}-p${String(curSpec.page_no).padStart(4, '0')}`;
      a.download = `${key}_${curSpec.ed_id}_p${String(curSpec.page_no).padStart(4, '0')}.png`;
      a.href = url;
      a.click();
    } catch (e) {
      dlg.querySelector('#hcNote').textContent = t.tainted;
    }
  }

  function copyImage() {
    if (!curSpec || !curImg) return;
    const t = T[curLang];
    const btn = dlg.querySelector('#hcCopyImg');
    const noteEl = dlg.querySelector('#hcNote');
    const canvas = dlg.querySelector('#hcCanvas');
    if (!navigator.clipboard || !window.ClipboardItem) {
      noteEl.textContent = t.copyImgFail;
      return;
    }
    try {
      canvas.toBlob(blob => {
        if (!blob) { noteEl.textContent = t.copyImgFail; return; }
        navigator.clipboard.write([new ClipboardItem({ 'image/png': blob })])
          .then(() => flashBtn(btn, t.copiedImg, t.copyImg))
          .catch(() => { noteEl.textContent = t.copyImgFail; });
      }, 'image/png');
    } catch (e) {
      noteEl.textContent = t.tainted;
    }
  }

  function open(spec, lang) {
    curSpec = spec;
    curLang = T[lang] ? lang : 'zh';
    curImg = null;
    ensureDialog();
    syncControls();
    const msgEl = dlg.querySelector('#hcMsg');
    const dimEl = dlg.querySelector('#hcDim');
    const canvas = dlg.querySelector('#hcCanvas');
    const ctx = canvas.getContext('2d');
    canvas.width = 400; canvas.height = 200;
    ctx.clearRect(0, 0, canvas.width, canvas.height);
    dimEl.textContent = '';
    msgEl.textContent = T[curLang].loading;
    msgEl.hidden = false;
    setActionsEnabled(false);
    if (!dlg.open) dlg.showModal();

    const mySeq = ++loadSeq;
    const img = new Image();
    img.crossOrigin = 'anonymous';
    img.onload = () => {
      if (mySeq !== loadSeq) return;
      curImg = img;
      renderCanvas();
    };
    img.onerror = () => {
      if (mySeq !== loadSeq) return;
      msgEl.textContent = T[curLang].loadFail;
      msgEl.hidden = false;
    };
    const rawUrl = spec.img_url || '';
    img.src = /^https?:\/\//i.test(rawUrl)
      ? rawUrl + (rawUrl.includes('?') ? '&' : '?') + 'cors=1'
      : rawUrl;
  }

  window.HLMClip = { open };
})();
