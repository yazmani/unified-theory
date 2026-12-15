(() => {
  const sim = () => window.sim;
  const now = () => sim().bodies.map((b) => ({ ...b }));
  const num = (v) => typeof v === 'number' && isFinite(v);
  const sun = (b) => b.find((x) => x.parent == null);
  const planets = (b) => { const s = sun(b); return b.filter((x) => x.parent === s.name).map((x) => ({ ...x, a: Math.hypot(x.x - s.x, x.y - s.y) })).sort((p, q) => p.a - q.a); };
  const moon = (b) => { const p = planets(b)[2]; return [b.find((x) => x.parent === p.name), p]; };
  const swept = (H, seconds) => { const a = now(); sim().step(seconds); return H.orbits(a, now()); };   // per planet, nearest first: radius a, angle w
  return {
    snap: () => { try { return { t: performance.now(), bodies: now() }; } catch (e) { return null; } },
    checks: [
      { name: 'api', test: () => { const s = sim(); return !!s && Array.isArray(s.bodies) && s.bodies.every((b) => typeof b.name === 'string' && b.name && ['x', 'y', 'r'].every((k) => num(b[k])) && 'parent' in b) && num(s.speed) && typeof s.paused === 'boolean' && typeof s.step === 'function'; } },
      { name: 'bodies', test: (H) => {
        const b = now(), s = sun(b), p = planets(b), c = H.box('canvas#stage');
        return (b.length === 8 && p.length === 6 && !!moon(b)[0] && new Set(b.map((x) => x.name)).size === 8 && Math.abs(s.x - innerWidth / 2) <= 6 && Math.abs(s.y - innerHeight / 2) <= 6 && !!c && c.w >= innerWidth - 4) || `${b.length} bodies, ${p.length} planets`;
      } },
      { name: 'real_time', test: (H, A, B) => {   // the outermost planet, so that two seconds are well under half a turn
        const o = H.orbits(A.bodies, B.bodies), p = o[o.length - 1], want = ((2 * Math.PI) / 4) * ((B.t - A.t) / 1000) * (o[0].a / p.a) ** 1.5;
        return Math.abs(p.w / want - 1) <= 0.2 || `the outer planet moves at ${(p.w / want).toFixed(2)} of the speed asked`;
      } },
      { name: 'colours', test: (H, A, B, P, IMG) => IMG.hues >= 4 || `${IMG.hues} hues on screen` },
      { name: 'circular', test: (H) => { sim().speed = 1; const a = now(); for (let i = 0; i < 8; i++) { sim().step(0.37); if (!H.orbits(a, now()).every((p) => Math.abs(p.d1 - p.d0) <= 0.015 * p.d0)) return 'an orbit is not a circle'; } return true; } },
      { name: 'kepler', test: (H) => {
        sim().speed = 1; const k = swept(H, 0.4).map((p) => p.w * p.a ** 1.5), mean = k.reduce((s, v) => s + v, 0) / k.length, off = Math.max(...k.map((v) => Math.abs(v / mean - 1)));
        return (k.length === 6 && off <= 0.05) || `period / radius^1.5 varies by ${(off * 100).toFixed(0)}%`;
      } },
      { name: 'inner_period', test: (H) => { sim().speed = 1; const period = (2 * Math.PI) / (swept(H, 0.4)[0].w / 0.4); return Math.abs(period - 4) <= 0.2 || `the inner planet takes ${period.toFixed(2)} s`; } },
      { name: 'counter_clockwise', test: () => {   // screen y points down, so counter-clockwise is a negative cross product
        sim().speed = 1; const a = now(), s = sun(a); sim().step(0.2); const b = now();
        return planets(a).every((p) => { const q = b.find((x) => x.name === p.name); return (p.x - s.x) * (q.y - s.y) - (p.y - s.y) * (q.x - s.x) < 0; });
      } },
      { name: 'moon', test: () => {
        sim().speed = 1; const a = now(), [m0, p0] = moon(a), ps = planets(a); sim().step(0.15); const b = now(), [m1, p1] = moon(b);
        const d0 = Math.hypot(m0.x - p0.x, m0.y - p0.y), d1 = Math.hypot(m1.x - p1.x, m1.y - p1.y), turn = Math.atan2(m1.y - p1.y, m1.x - p1.x) - Math.atan2(m0.y - p0.y, m0.x - p0.x);
        return (Math.abs(d1 - d0) <= 0.04 * d0 && d0 >= p0.r + m0.r && Math.abs(Math.sin(turn)) > 0.01 && d0 < Math.min(ps[3].a - ps[2].a, ps[2].a - ps[1].a) && m0.r < p0.r) || 'the moon does not circle planet 3';
      } },
      { name: 'fits', test: () => { const b = now(), p = planets(b), s = sun(b); return p.every((x) => x.a + x.r <= innerHeight / 2) && p[0].a > s.r + p[0].r && p.every((x, i) => !i || x.a - p[i - 1].a >= x.r + p[i - 1].r + 2); } },
      { name: 'sizes', test: () => { const b = now(), p = planets(b); return new Set(p.map((x) => Math.round(x.r * 2))).size >= 4 && sun(b).r > Math.max(...p.map((x) => x.r)); } },
      { name: 'speed', test: (H) => { sim().speed = 1; const w1 = swept(H, 0.2)[0].w; sim().speed = 3; const w3 = swept(H, 0.2)[0].w; sim().speed = 1; return Math.abs(w3 / w1 - 3) <= 0.15 || `speed 3 turns ${(w3 / w1).toFixed(2)} times as fast`; } },
      { name: 'slider', test: async (H) => {
        const e = H.q('input#speed[type="range"]'); if (!e) return 'no range input #speed';
        e.value = 5; e.dispatchEvent(new Event('input', { bubbles: true })); e.dispatchEvent(new Event('change', { bubbles: true }));
        if (Math.abs(sim().speed - 5) > 1e-6) return 'the slider does not set sim.speed';
        sim().speed = 2; await H.sleep(200); const ok = Math.abs(+e.value - 2) < 1e-6; sim().speed = 1;
        return ok || 'sim.speed does not move the slider';
      } },
      { name: 'pause_button', test: async (H) => {
        const b = H.q('button#pause'); if (!b || H.text(b) !== 'Pause') return 'no button reading Pause';
        b.click(); await H.sleep(120); if (sim().paused !== true || H.text(b) !== 'Play') return 'a click does not pause';
        const a = JSON.stringify(now()); await H.sleep(300); if (JSON.stringify(now()) !== a) return 'still moving while paused';
        sim().step(0.2); if (JSON.stringify(now()) === a) return 'step does nothing while paused';
        b.click(); await H.sleep(120); return (sim().paused === false && H.text(b) === 'Pause') || 'a second click does not resume';
      } },
    ],
  };
})()
