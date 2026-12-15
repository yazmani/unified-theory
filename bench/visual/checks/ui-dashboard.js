(() => {
  const REVENUE = [84200, 79100, 91500, 98300, 104800, 112400, 109900, 121700, 118200, 126500, 139800, 151300];
  const CHANNELS = { Organic: 512300, Paid: 398700, Email: 247900, Referral: 178800 };
  const MONTH = /^(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)/;
  const figures = (H) => ['revenue', 'orders', 'aov', 'best'].map((k) => H.text('#kpi-' + k));
  const has = (H, want) => { const got = figures(H); return want.every((w, i) => got[i].includes(w)) || 'shows ' + got.join(' | ').slice(0, 110); };
  const pick = async (H, v) => { const s = H.q('select#range'); s.value = v; s.dispatchEvent(new Event('input', { bubbles: true })); s.dispatchEvent(new Event('change', { bubbles: true })); await H.sleep(250); };
  const points = (H) => H.qa('#chart-revenue circle.point').filter((c) => H.box(c)).map((c) => ({ m: +c.dataset.month, v: +c.dataset.value, b: H.box(c) })).sort((a, b) => a.m - b.m);
  const months = (H, from, to) => { const p = points(H); return p.length === to - from + 1 && p.every((q, i) => q.m === from + i && q.v === REVENUE[q.m - 1]); };
  const rows = (H) => H.qa('#table-products tbody tr').map((r) => H.text(r));
  const head = (H, name) => H.qa('#table-products th').find((e) => H.text(e).toLowerCase().startsWith(name));
  const sort = async (H, name) => { head(H, name).click(); await H.sleep(200); return rows(H)[0] || ''; };
  return {
    snap: (H) => { const l = H.lowContrast(); return { low: !l.length || `${l.length} texts below AA: ${l.slice(0, 3).join(', ')}` }; },
    checks: [
      { name: 'figures', test: (H) => has(H, ['$1,337,700', '18,452', '$72.50', 'December']) },
      { name: 'figures_in_a_row', test: (H) => { const b = ['revenue', 'orders', 'aov', 'best'].map((k) => H.box('#kpi-' + k)); return b.every((v, i) => v && Math.abs(v.y - b[0].y) <= 6 && (!i || v.x > b[i - 1].x)); } },
      { name: 'computed', test: async () => !/1,337,700|1337700|18,452|18452|72\.50|570,?300|767,?400/.test(await (await fetch(location.href)).text()) || 'totals are typed into the page' },
      { name: 'points', test: (H) => months(H, 1, 12) || `${points(H).length} points with the right month and value` },
      { name: 'line_to_scale', test: (H) => {
        const p = points(H), lo = p.reduce((a, b) => (b.v < a.v ? b : a)), hi = p.reduce((a, b) => (b.v > a.v ? b : a)), k = (lo.b.cy - hi.b.cy) / (hi.v - lo.v);
        const off = Math.max(...p.map((q) => Math.abs(q.b.cy - (lo.b.cy - k * (q.v - lo.v)))));
        return (k > 0 && off <= 2 && p.every((q, i) => !i || q.b.cx > p[i - 1].b.cx + 5) && H.qa('#chart-revenue path, #chart-revenue polyline').length >= 1 && H.box('#chart-revenue').w >= 400) || `points are up to ${off.toFixed(0)} px off a linear scale`;
      } },
      { name: 'axes', test: (H) => {
        const t = H.qa('#chart-revenue text').filter((e) => H.box(e) && H.text(e)), x = t.filter((e) => MONTH.test(H.text(e))), y = t.filter((e) => /^\$?\s?\d[\d,.]*\s?[kKmM]?$/.test(H.text(e)));
        const clash = H.pairs(t.map((e) => H.box(e)), H.hit);
        return (x.length >= 6 && y.length >= 3 && !clash && H.qa('#chart-revenue line, #chart-revenue path').length >= 4) || `${x.length} month labels, ${y.length} ticks, ${clash} labels overlap`;
      } },
      { name: 'tooltip', do: [{ hover: '#chart-revenue circle.point[data-month="12"]' }, { wait: 350 }], test: (H) => { const t = H.q('#tooltip'); return (H.shown(t) && /Dec/.test(H.text(t)) && H.text(t).includes('151,300')) || 'no tooltip with December and $151,300'; } },
      { name: 'bars', test: (H) => {
        const b = H.qa('#chart-channels rect.bar').map((e) => ({ n: e.dataset.channel, v: +e.dataset.value, b: H.box(e) }));
        if (b.length !== 4 || !b.every((x) => x.b && CHANNELS[x.n] === x.v)) return `${b.length} bars with the right channel and value`;
        const spread = (k) => Math.max(...b.map((x) => x.b[k])) - Math.min(...b.map((x) => x.b[k])), flat = spread('w') > spread('h');   // flat: horizontal bars
        const rate = b.map((x) => (flat ? x.b.w : x.b.h) / x.v), sorted = [...b].sort((p, q) => (flat ? p.b.y - q.b.y : p.b.x - q.b.x));
        const text = H.text('#chart-channels');
        return (Math.max(...rate) / Math.min(...rate) <= 1.03 && sorted.every((x, i) => !i || x.v < sorted[i - 1].v) && Object.keys(CHANNELS).every((n) => text.includes(n)) && (text.match(/\d{3}/g) || []).length >= 4) || 'bars are not to scale, not largest first, or not labelled';
      } },
      { name: 'table', test: (H) => {
        const r = rows(H), want = [['Harbor Lamp', '27.9'], ['Drift Chair', '21.5'], ['Kelp Rug', '18.5'], ['Tide Clock', '17.1'], ['Shoal Shelf', '15.1']];
        return (r.length === 5 && want.every(([n, s], i) => r[i].startsWith(n) && r[i].includes(s)) && ['product', 'units', 'revenue', 'share'].every((n) => head(H, n))) || 'rows: ' + r.map((x) => x.slice(0, 12)).join(' / ');
      } },
      { name: 'numbers_right', test: (H) => H.qa('#table-products tbody tr').flatMap((r) => [...r.children].slice(1)).every((c) => ['right', 'end'].includes(getComputedStyle(c).textAlign)) },
      { name: 'contrast', test: (H, A) => A.low },
      { name: 'sort_units', test: async (H) => { const a = await sort(H, 'units'), b = await sort(H, 'units'); return (a.startsWith('Tide Clock') && b.startsWith('Shoal Shelf')) || `first rows: ${a.slice(0, 12)}, then ${b.slice(0, 12)}`; } },
      { name: 'sort_product', test: async (H) => { const a = await sort(H, 'product'), b = await sort(H, 'product'); return (a.startsWith('Drift Chair') && b.startsWith('Tide Clock')) || `first rows: ${a.slice(0, 12)}, then ${b.slice(0, 12)}`; } },
      { name: 'first_half', test: async (H) => { await pick(H, 'h1'); const ok = has(H, ['$570,300', '8,027', '$71.05', 'June']), pts = months(H, 1, 6); await pick(H, 'all'); return ok !== true ? ok : pts || 'the chart does not show January to June'; } },
      { name: 'second_half', test: async (H) => { await pick(H, 'h2'); const ok = has(H, ['$767,400', '10,425', '$73.61', 'December']), pts = months(H, 7, 12); await pick(H, 'all'); return ok !== true ? ok : pts || 'the chart does not show July to December'; } },
      { name: 'mobile', do: [{ viewport: [390, 844] }, { wait: 400 }], test: (H) => {
        const w = document.documentElement.scrollWidth, b = ['revenue', 'orders', 'aov', 'best'].map((k) => H.box('#kpi-' + k));
        return (w <= 392 && b.every((v) => v && v.r <= 392) && b.some((v) => v.y > b[0].y + 6)) || `the page is ${w} px wide at 390, or the figures do not wrap`;
      } },
    ],
  };
})()
