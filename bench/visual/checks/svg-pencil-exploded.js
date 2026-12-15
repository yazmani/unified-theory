(() => {
  const NAMES = ['eraser', 'ferrule', 'barrel', 'collar', 'tip'];
  // A part's box is the box of its shapes: a label or leader kept inside the group does not count.
  const part = (H, n) => { const g = H.q(`#art g.part[data-part="${n}"]`); return g ? H.union(H.shapes(g).filter((e) => !e.matches('.leader')).map((e) => H.box(e))) : null; };
  const label = (H, n) => H.box(`#art text.label[data-part="${n}"]`);
  const all = (H, f) => NAMES.map((n) => f(H, n));
  return {
    checks: [
      { name: 'parts', test: (H) => { const got = H.qa('#art g.part').map((e) => e.dataset.part); return (got.length === 5 && NAMES.every((n) => got.includes(n) && part(H, n))) || 'parts: ' + got.join(' '); } },
      { name: 'order', test: (H) => { const x = all(H, part).map((b) => b.cx); return x.every((v, i) => !i || v > x[i - 1]); } },
      { name: 'gaps', test: (H) => { const b = all(H, part), g = b.slice(1).map((v, i) => Math.round(v.x - b[i].r)); return g.every((v) => v >= 6) || 'gaps: ' + g.join(' '); } },
      { name: 'one_axis', test: (H) => { const y = all(H, part).map((b) => b.cy); return Math.max(...y) - Math.min(...y) <= 12; } },
      { name: 'labels', test: (H) => { const k = H.box('#art').w / 1280; return NAMES.every((n) => { const e = H.qa(`#art text.label[data-part="${n}"]`); return e.length === 1 && !!H.box(e[0]) && H.text(e[0]).length >= 3 && H.px(e[0]) * k >= 13.5; }); } },
      { name: 'labels_clear', test: (H) => {
        const l = all(H, label), p = all(H, part), a = H.pairs(l, H.hit), b = l.reduce((s, x) => s + p.filter((y) => H.hit(x, y)).length, 0);
        return (!a && !b) || `${a} labels overlap, ${b} cover a part`;
      } },
      { name: 'leaders', test: (H) => {
        const bad = NAMES.filter((n) => {
          const e = H.qa(`#art line.leader[data-part="${n}"]`); if (e.length !== 1) return true;
          const [a, b] = H.ends(e[0]), p = part(H, n), l = label(H, n), ok = (s, t) => H.near(s, p, 3) && H.near(t, l, 30) && !H.near(t, p, 0);
          return !(ok(a, b) || ok(b, a)) || Math.hypot(a[0] - b[0], a[1] - b[1]) < 20;
        });
        return !bad.length || 'leaders that do not join part and label: ' + bad.join(' ');
      } },
      { name: 'title', test: (H) => { const t = H.q('#art text#title'), b = H.box(t); return !!b && /anatomy of a pencil/i.test(H.text(t)) && b.b <= Math.min(...all(H, part).map((v) => v.y)) && H.px(t) > Math.max(...H.qa('#art text.label').map((e) => H.px(e))); } },
      { name: 'proportions', test: (H) => {
        const b = Object.fromEntries(NAMES.map((n) => [n, part(H, n)]));
        return NAMES.every((n) => n === 'barrel' || b.barrel.w >= 2.5 * b[n].w) && NAMES.every((n) => b.tip.w * b.tip.h <= b[n].w * b[n].h) && b.tip.h <= 0.7 * b.barrel.h && b.collar.h <= 1.1 * b.barrel.h;
      } },
      { name: 'collar_tapers', test: (H) => {   // near the top edge there is wood toward the barrel and none toward the tip
        const b = part(H, 'collar'), on = (x) => document.elementsFromPoint(x, b.y + 0.2 * b.h).some((e) => e.closest('g.part[data-part="collar"]') && !e.matches('.leader,.label'));
        return on(b.x + 0.25 * b.w) && !on(b.r - 0.1 * b.w);
      } },
      { name: 'in_view', test: (H) => [...all(H, part), ...all(H, label), H.box('#title')].every((b) => b && b.x >= 0 && b.y >= 0 && b.r <= innerWidth && b.b <= innerHeight) },
      { name: 'rich', test: (H) => { const n = H.shapes().length, p = H.paints(); return (n >= 20 && p >= 6) || `${n} shapes, ${p} paints`; } },
    ],
  };
})()
