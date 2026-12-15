(() => {
  const sim = () => window.sim;
  const xy = () => sim().balls.map((b) => ({ x: b.x, y: b.y }));
  const still = (a, b) => a.length === b.length && a.every((p, i) => Math.abs(p.x - b[i].x) < 0.01 && Math.abs(p.y - b[i].y) < 0.01);
  const turn = (a, b) => Math.abs(Math.atan2(Math.sin(b - a), Math.cos(b - a)));
  const num = (v) => typeof v === 'number' && isFinite(v);
  return {
    snap: () => (window.sim && sim().hexagon ? { t: performance.now(), angle: sim().hexagon.angle, n: sim().balls.length } : null),
    checks: [
      { name: 'api', test: () => { const s = sim(); return !!s && Array.isArray(s.balls) && s.balls.every((b) => ['x', 'y', 'vx', 'vy', 'r'].every((k) => num(b[k]))) && ['cx', 'cy', 'radius', 'angle'].every((k) => num(s.hexagon[k])) && typeof s.paused === 'boolean' && typeof s.step === 'function'; } },
      { name: 'setup', test: (H, A) => {
        const h = sim().hexagon, r = sim().balls.slice(0, 12).map((b) => b.r), c = H.box('canvas#stage');
        return (A.n === 12 && r.every((v) => v >= 10 && v <= 22) && new Set(r.map((v) => Math.round(v))).size >= 3 && Math.abs(h.cx - innerWidth / 2) <= 4 && Math.abs(h.cy - innerHeight / 2) <= 4
          && Math.abs(h.radius - 300) <= 3 && !!c && c.w >= innerWidth - 4 && c.h >= innerHeight - 4) || `${A.n} balls, hexagon ${Math.round(h.radius)} px at ${Math.round(h.cx)}, ${Math.round(h.cy)}`;
      } },
      { name: 'turns', test: (H, A, B) => { const period = (2 * Math.PI) / (turn(A.angle, B.angle) / ((B.t - A.t) / 1000)); return (period >= 9.6 && period <= 15) || `one turn in ${period.toFixed(1)} s`; } },
      { name: 'colours', test: (H, A, B, P, IMG) => IMG.hues >= 4 || `${IMG.hues} hues on screen` },
      { name: 'step', test: () => { const a = sim().hexagon.angle, p = xy(); sim().step(120); const d = turn(a, sim().hexagon.angle); return (Math.abs(d - Math.PI / 6) <= 0.02 && !still(p, xy())) || `step(120) turns the hexagon ${((d * 180) / Math.PI).toFixed(1)}°`; } },
      { name: 'stay_inside', ms: 40000, test: (H) => {
        for (let i = 1; i <= 20; i++) {
          sim().step(240);
          if (!sim().balls.every((b) => num(b.x) && num(b.y))) return 'a position is not a number';
          if (!H.inHex(sim(), 4, true)) return `a ball is through a wall after ${i * 2} s`;
        }
        return true;
      } },
      { name: 'no_overlap', test: (H) => {
        let worst = 0;
        for (let i = 0; i < 10; i++) { sim().step(120); H.pairs(sim().balls, (a, b) => { worst = Math.max(worst, (a.r + b.r - Math.hypot(a.x - b.x, a.y - b.y)) / Math.min(a.r, b.r)); }); }
        return worst <= 0.25 || `balls overlap by ${(worst * 100).toFixed(0)}% of a radius`;
      } },
      { name: 'gravity', test: () => {
        let y = 0;
        for (let i = 0; i < 12; i++) { sim().step(60); y += sim().balls.reduce((s, b) => s + b.y, 0) / sim().balls.length / 12; }
        return y > sim().hexagon.cy + 40 || `balls average ${Math.round(y - sim().hexagon.cy)} px below the centre`;
      } },
      { name: 'stable', test: () => { const p = xy(); sim().step(120); return !still(p, xy()) && sim().balls.every((b) => Math.hypot(b.vx, b.vy) < 3000); } },
      { name: 'pause', do: [{ press: 'Space' }, { wait: 200 }], test: async (H) => {
        if (sim().paused !== true) return 'the space bar does not pause';
        const p = xy(), a = sim().hexagon.angle; await H.sleep(400);
        if (!still(p, xy()) || sim().hexagon.angle !== a) return 'still moving while paused';
        sim().step(10); return !still(p, xy()) || 'step does nothing while paused';
      } },
      { name: 'resume', do: [{ press: 'Space' }, { wait: 150 }, { press: 'Space' }, { wait: 150 }], test: async (H) => { const p = xy(); await H.sleep(300); return sim().paused === false && !still(p, xy()); } },
      { name: 'click_adds_a_ball', do: [{ click: [640, 400] }, { wait: 100 }, { click: [60, 60] }, { wait: 100 }], test: () => sim().balls.length === 13 || `${sim().balls.length} balls after one click inside and one outside` },
    ],
  };
})()
