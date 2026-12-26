// Both entry points resolve image releases against the same static registry.
window.HLMPid = (() => {
  const data = new URL('data/', document.currentScript.src);
  const pending = new Map();

  function read(name) {
    if (!pending.has(name)) {
      pending.set(name, fetch(new URL(name, data), { cache: 'no-cache' })
        .then(r => r.ok ? r.json() : Promise.reject(new Error(String(r.status))))
        .catch(() => { pending.delete(name); return null; }));
    }
    return pending.get(name);
  }

  function release(ed, ver) {
    const v = ed?.versions?.[ver];
    if (!/^V\d+$/.test(ver) || v?.version !== ver ||
        !Number.isSafeInteger(v.first_page) || !Number.isSafeInteger(v.last_page) ||
        (v.excluded_pages != null && !Array.isArray(v.excluded_pages)) ||
        !['active', 'archived'].includes(v.status) ||
        v.pid_prefix !== `DHL-${ed.pub_id}-${ver}` ||
        typeof v.image_template !== 'string' || !v.image_template.includes('{pno4}')) return null;
    return v;
  }

  function current(registry, ed) {
    const rec = registry?.editions?.[ed.ed_id];
    const v = release(rec, rec?.default_version);
    return v?.status === 'active' && rec.ed_id === ed.ed_id && rec.pub_id === ed.pub_id ? v : null;
  }

  function url(v, page) {
    if (!v || !Number.isSafeInteger(page) || page < 1 ||
        !(v.first_page <= page && page <= v.last_page) ||
        v.excluded_pages?.includes(page)) return null;
    return v.image_template.replace('{pno4}', String(page).padStart(4, '0'));
  }

  // No inference from the latest release. Old records without a filename are V01 only.
  async function pages(ed, v) {
    const file = v.inventory_file || (v.version === 'V01' ? 'image_inventory.json' : '');
    if (!/^[\w.-]+\.json$/.test(file)) return null;
    const inventory = await read(file);
    const entry = inventory?.editions?.[ed.ed_id];
    if (inventory?.version !== v.version || entry?.version !== v.version ||
        entry.pid_prefix !== v.pid_prefix || entry.pub_id !== ed.pub_id ||
        !Array.isArray(entry.pages) || entry.pages.length !== v.page_count) return null;
    const rows = new Map();
    for (const row of entry.pages) {
      if (!Array.isArray(row) || !url(v, row[0]) || rows.has(row[0]) ||
          !row.slice(1, 4).every(x => Number.isSafeInteger(x) && x > 0) ||
          !/^[a-f0-9]{64}$/i.test(row[4])) return null;
      rows.set(row[0], row);
    }
    return rows;
  }

  // Verify the actual bytes before showing a cited image, even for same-size replacements.
  async function verifiedImage(v, row) {
    if (!row) return null;
    const src = url(v, row[0]);
    if (!src) return null;
    try {
      const response = await fetch(src);
      if (!response.ok) return null;
      const bytes = await response.arrayBuffer();
      if (bytes.byteLength !== row[3]) return null;
      const digest = new Uint8Array(await crypto.subtle.digest('SHA-256', bytes));
      const hex = Array.from(digest, b => b.toString(16).padStart(2, '0')).join('');
      if (hex !== row[4].toLowerCase()) return null;
      return URL.createObjectURL(new Blob([bytes], { type: 'image/jpeg' }));
    } catch {
      return null;
    }
  }

  function validBox(box, row) {
    if (!box) return true;
    const [x, y, w, h] = box;
    return box.every(Number.isSafeInteger) && x >= 0 && y >= 0 &&
      w > 0 && h > 0 && x + w <= row[1] && y + h <= row[2];
  }

  return { registry: () => read('pid_registry.json'), release, current, url, pages, verifiedImage, validBox };
})();
