(() => {
  const st = () => window.game.state();
  const num = (v) => typeof v === 'number' && isFinite(v);
  const far = () => (st().player.x < innerWidth / 2 ? innerWidth - 150 : 150);   // a column the boat is not in
  const newest = (x) => st().rocks.filter((r) => Math.abs(r.x - x) < 4).sort((a, b) => a.y - b.y)[0];
  return {
    snap: () => { try { const s = st(); return { score: s.score, lives: s.lives, over: s.over, rocks: s.rocks.length, y: s.player.y }; } catch (e) { return null; } },
    checks: [
      { name: 'api', test: () => { const s = st(); return num(s.score) && num(s.lives) && typeof s.over === 'boolean' && ['x', 'y', 'w', 'h'].every((k) => num(s.player[k])) && Array.isArray(s.rocks) && s.rocks.every((r) => ['x', 'y', 'r'].every((k) => num(r[k]))) && typeof window.game.spawn === 'function'; } },
      { name: 'starts_at_once', test: (H, A, B) => { const c = H.box('canvas#game'); return !!A && !!B && A.over === false && A.lives >= 2 && A.lives <= 3 && A.y > innerHeight * 0.7 && A.rocks + B.rocks > 0 && !!c && c.w >= innerWidth - 4 && c.h >= innerHeight - 4; } },
      { name: 'rocks_fall', test: async (H) => {
        const x = far(), n = st().rocks.length; window.game.spawn(x); const a = newest(x);
        if (!a || st().rocks.length !== n + 1) return 'spawn(x) adds no rock at x';
        const t = performance.now(); await H.sleep(600); const b = newest(x), v = b ? (b.y - a.y) / ((performance.now() - t) / 1000) : 0;
        return (v >= 150 && v <= 600) || `the rock falls at ${v.toFixed(0)} px/s`;
      } },
      { name: 'passed_rock_scores', ms: 12000, test: async (H) => {
        const x = far(), before = st().score; window.game.spawn(x);
        await H.until(() => !newest(x) || st().over, 8000); await H.sleep(100);
        return st().score >= before + 1 || 'a rock that left the bottom scored nothing';
      } },
      { name: 'steers', fresh: true, pre: () => st().player.x,
        do: [{ key: 'ArrowRight', ms: 400 }, { run: (H, P) => ({ x0: P, x1: st().player.x }) }, { key: 'ArrowLeft', ms: 800 }],
        test: (H, A, B, P) => { const right = P.x1 - P.x0, left = P.x1 - st().player.x; return (right >= 110 && right <= 330 && left >= 220 && left <= 660) || `400 ms right moves ${right.toFixed(0)} px, 800 ms left moves ${left.toFixed(0)} px`; } },
      { name: 'a_and_d', fresh: true, pre: () => st().player.x,
        do: [{ key: 'd', ms: 400 }, { run: (H, P) => ({ x0: P, x1: st().player.x }) }, { key: 'a', ms: 800 }],
        test: (H, A, B, P) => P.x1 - P.x0 >= 110 && P.x1 - st().player.x >= 220 },
      { name: 'stays_on_canvas', fresh: true, ms: 12000, do: [{ key: 'ArrowLeft', ms: 3200 }, { run: () => st().player }, { key: 'ArrowRight', ms: 3600 }],
        test: (H, A, B, P) => { const p = st().player; return (P.x - P.w / 2 >= -1 && P.x < 200 && p.x + p.w / 2 <= innerWidth + 1 && p.x > innerWidth - 200) || `left edge at ${Math.round(P.x - P.w / 2)}, right edge at ${Math.round(p.x + p.w / 2)}`; } },
      { names: ['hit_costs_a_life', 'shield_lasts_1_5s', 'game_over', 'restart'], fresh: true, ms: 45000, test: async (H) => {
        const out = {}, feed = setInterval(() => { try { if (!st().over) window.game.spawn(st().player.x); } catch (e) { /* the page's problem */ } }, 500);   // a rock on the boat every half second
        const lose = async (lives, ms) => { await H.until(() => st().lives < lives || st().over, ms, 20); return st().lives < lives ? performance.now() : null; };
        try {
          const t1 = await lose(3, 9000);
          out.hit_costs_a_life = (t1 !== null && st().lives === 2) || 'a rock on the boat costs no life';
          if (t1 === null) return out;
          const t2 = await lose(2, 7000), gap = t2 === null ? null : (t2 - t1) / 1000;
          out.shield_lasts_1_5s = (gap !== null && gap >= 1.35 && gap <= 2.4) || (gap === null ? 'never hit again' : `hit again after ${gap.toFixed(2)} s`);
          await H.until(() => st().over, 9000);
          clearInterval(feed);
          const a = JSON.stringify(st()); await H.sleep(600);
          out.game_over = (st().over === true && st().lives === 0 && JSON.stringify(st()) === a) || (st().over ? 'the game keeps moving after it is over' : 'not over with no life left');
          H.key('Enter'); await H.sleep(500); const s = st();
          out.restart = (s.over === false && s.lives === 3 && s.score === 0) || 'Enter does not start a new game';
        } finally { clearInterval(feed); }
        return out;
      } },
    ],
  };
})()
