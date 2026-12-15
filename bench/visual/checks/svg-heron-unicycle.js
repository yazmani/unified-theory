(() => {
  const HERON = ['body', 'neck', 'head', 'beak', 'eye', 'wing', 'leg-left', 'leg-right'].map((p) => 'heron-' + p);
  const CYCLE = ['wheel', 'seat', 'seat-post', 'pedal-left', 'pedal-right'];
  const far = (a, b) => Math.hypot(a.cx - b.cx, a.cy - b.cy);
  return {
    checks: [
      { name: 'parts', test: (H) => { const miss = ['art', 'heron', 'unicycle', 'ground', ...HERON, ...CYCLE].filter((i) => !H.box('#' + i)); return !miss.length || 'missing: ' + miss.join(' '); } },
      { name: 'grouped', test: (H) => HERON.every((i) => H.q('#heron #' + i)) && CYCLE.every((i) => H.q('#unicycle #' + i)) },
      { name: 'wheel', test: (H) => { const w = H.box('#wheel'); return H.q('#wheel').tagName === 'circle' && w.w >= 120 && Math.abs(w.w / w.h - 1) < 0.05; } },
      { name: 'spokes', test: (H) => {
        const w = H.box('#wheel'), R = w.w / 2;
        const good = H.qa('#unicycle line.spoke').filter((l) => { const d = H.ends(l).map((p) => Math.hypot(p[0] - w.cx, p[1] - w.cy)).sort((a, b) => a - b); return d[0] <= 0.3 * R && d[1] >= 0.75 * R && d[1] <= 1.1 * R; });
        return good.length >= 8 || `${good.length} spokes run from hub to rim`;
      } },
      { name: 'seat_over_wheel', test: (H) => { const w = H.box('#wheel'), s = H.box('#seat'), p = H.box('#seat-post'); return s.b <= w.y + 6 && Math.abs(s.cx - w.cx) <= 0.4 * w.w && H.gap(p, s) <= 4 && p.b >= w.y - 4; } },
      { name: 'sits_on_seat', test: (H) => { const b = H.box('#heron-body'), s = H.box('#seat'); return (b.cy < s.cy && H.gap(b, s) <= 12 && Math.abs(b.cx - s.cx) <= 0.6 * b.w) || `body is ${Math.round(H.gap(b, s))} px from the seat`; } },
      { name: 'legs_reach_pedals', test: (H) => ['left', 'right'].every((k) => { const leg = H.box('#heron-leg-' + k); return H.gap(leg, H.box('#pedal-' + k)) <= 8 && H.gap(leg, H.box('#heron-body')) <= 10 && leg.h >= 60; }) },
      { name: 'pedals_on_cranks', test: (H) => { const w = H.box('#wheel'), a = H.box('#pedal-left'), b = H.box('#pedal-right'); return far(a, w) <= 0.4 * w.w && far(b, w) <= 0.4 * w.w && far(a, b) >= 20; } },
      { name: 'neck_carries_head', test: (H) => { const body = H.box('#heron-body'), neck = H.box('#heron-neck'), head = H.box('#heron-head'); return head.cy < body.y && H.gap(neck, head) <= 6 && H.gap(neck, body) <= 6 && neck.h >= 60; } },
      { name: 'beak_and_eye', test: (H) => {
        const head = H.box('#heron-head'), beak = H.box('#heron-beak'), eye = H.box('#heron-eye');
        return H.gap(beak, head) <= 4 && (beak.x < head.x - 8 || beak.r > head.r + 8) && Math.max(beak.w, beak.h) >= 30 && eye.cx > head.x && eye.cx < head.r && eye.cy > head.y && eye.cy < head.b;
      } },
      { name: 'size', test: (H) => {
        const all = H.union([H.box('#heron'), H.box('#unicycle')]);
        return (H.box('#art').w >= innerWidth - 80 && all.h >= 400 && all.x >= -2 && all.y >= -2 && all.r <= innerWidth + 2 && all.b <= innerHeight + 2) || `${Math.round(all.h)} px tall`;
      } },
      { name: 'on_the_ground', test: (H) => { const w = H.box('#wheel'), g = H.box('#ground'); return w.b >= g.y - 14 && w.b <= g.b + 2; } },
      { name: 'rich', test: (H) => { const n = H.shapes().length, p = H.paints(), g = H.qa('linearGradient,radialGradient').length; return (n >= 40 && p >= 8 && g >= 2) || `${n} shapes, ${p} paints, ${g} gradients`; } },
    ],
  };
})()
