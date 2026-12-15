(() => {
  const st = () => window.game.state();
  const num = (v) => typeof v === 'number' && isFinite(v);
  const x = () => st().player.x;
  const ahead = (lane) => { const p = st().player; return st().obstacles.filter((o) => o.lane === lane).map((o) => ({ ...o, d: Math.abs(o.z - p.z), side: Math.sign(o.z - p.z) })).sort((a, b) => b.d - a.d); };   // farthest first
  const frames = async (ms, f) => { for (const t0 = performance.now(); performance.now() - t0 < ms;) { f(performance.now() - t0); await new Promise(requestAnimationFrame); } };
  return {
    snap: () => { try { const s = st(); return { score: s.score, over: s.over, lane: s.lane }; } catch (e) { return null; } },
    checks: [
      { name: 'globals', test: (H) => !!(window.scene && window.scene.isScene && window.camera && window.camera.isCamera && window.renderer && window.renderer.domElement.isConnected && H.obj('player')) },
      { name: 'api', test: () => { const s = st(); return num(s.score) && typeof s.over === 'boolean' && [-1, 0, 1].includes(s.lane) && ['x', 'y', 'z'].every((k) => num(s.player[k])) && Array.isArray(s.obstacles) && typeof window.game.spawn === 'function'; } },
      { name: 'starts_at_once', test: (H, A, B) => (!!A && !!B && A.over === false && B.over === false && A.lane === 0 && B.score > A.score) || 'not running in the middle lane 4 seconds after the load' },
      { name: 'score_shown', test: (H) => { const n = H.num(H.text('#score')), s = st().score; return (H.shown(H.q('#score')) && Math.abs(n - s) <= 0.1 * s + 3) || `#score reads ${n}, the score is ${Math.round(s)}`; } },
      { name: 'scene', test: (H) => { const t = H.three(); return (!!window.scene.fog && window.renderer.shadowMap.enabled && t.shadowLights >= 1 && t.casters >= 1 && t.receivers >= 1) || 'fog, a shadow light, a caster and a receiver are not all there'; } },
      { name: 'obstacles_come', test: async (H) => {
        const n = st().obstacles.length; window.game.spawn(1); const a = ahead(1)[0];
        if (!a || st().obstacles.length !== n + 1 || Math.abs(a.x - 2) > 0.3 || a.d < 10) return 'spawn(1) adds no obstacle far ahead in the right lane';
        const c = H.wpos(window.camera), p = st().player; await H.sleep(500); const b = ahead(1)[0];
        if (!b || b.d > a.d - 1) return 'the obstacle does not come closer';
        return (H.named('obstacle').length >= 1 && Math.sign(c[2] - p.z) === -a.side && c[1] >= p.y + 1) || 'the camera is not behind and above the runner';
      } },
      { name: 'lanes', fresh: true, test: async (H) => {
        const at = (lane) => st().lane === lane && Math.abs(x() - 2 * lane) <= 0.15, go = async (k) => { H.key(k); await H.sleep(450); };
        await go('ArrowLeft'); if (!at(-1)) return `left arrow: lane ${st().lane}, x ${x().toFixed(2)}`;
        await go('ArrowLeft'); if (!at(-1)) return 'the runner leaves the track on the left';
        await go('ArrowRight'); await go('ArrowRight'); if (!at(1)) return `two right arrows: lane ${st().lane}, x ${x().toFixed(2)}`;
        await go('ArrowRight'); return (at(1) && Math.abs(H.wpos('player')[0] - 2) <= 0.3) || 'the runner leaves the track on the right, or the player object does not follow';
      } },
      { name: 'a_and_d', fresh: true, test: async (H) => { H.key('a'); await H.sleep(450); const l = st().lane; H.key('d'); await H.sleep(450); H.key('d'); await H.sleep(450); return (l === -1 && st().lane === 1) || `A then D, D: lanes ${l}, ${st().lane}`; } },
      { name: 'slides', fresh: true, test: async (H) => {
        let mid = false, there = null; H.key('ArrowRight');
        await frames(500, (t) => { const v = x(); if (v > 0.15 && v < 1.85) mid = true; if (v >= 1.9 && there === null) there = t; });
        return (mid && there !== null && there >= 60 && there <= 320) || (there === null ? 'never reaches the lane' : `reaches the lane in ${there.toFixed(0)} ms${mid ? '' : ' in one jump'}`);
      } },
      { name: 'jump', fresh: true, test: async (H) => {
        const y0 = st().player.y; let peak = y0, up = false, down = null; H.key(' ');
        await frames(1300, (t) => { const y = st().player.y; peak = Math.max(peak, y); if (y > y0 + 0.1) up = true; if (up && y <= y0 + 0.02 && down === null) down = t; });
        return (peak - y0 >= 1.15 && down !== null && down <= 1050) || `rises ${(peak - y0).toFixed(2)}, lands after ${down === null ? 'more than 1300' : down.toFixed(0)} ms`;
      } },
      { name: 'jump_clears', fresh: true, settle: 0.3, ms: 20000, test: async (H) => {   // learn how long a jump lasts, then time one so that its top meets the obstacle
        const y0 = st().player.y; let up = false, air = null; H.key(' ');
        for (const t0 = performance.now(); performance.now() - t0 < 1400 && air === null;) { const y = st().player.y; if (y > y0 + 0.1) up = true; if (up && y <= y0 + 0.02) air = performance.now() - t0; await new Promise(requestAnimationFrame); }
        if (air === null) return 'a jump does not land within 1.4 s';
        window.game.spawn(0); const a = ahead(0)[0]; if (!a) return 'spawn(0) adds nothing';
        let jumped = null, speed = 0, last = null;   // the world speeds up, so the speed is measured all the way in
        for (const t0 = performance.now(); performance.now() - t0 < 12000 && !st().over;) {
          const o = ahead(0).filter((v) => v.side === a.side).pop(), t = performance.now(); if (!o) break;
          if (last && t - last.t >= 150) { speed = ((last.d - o.d) / (t - last.t)) * 1000; last = { t, d: o.d }; }
          last = last || { t, d: o.d };
          if (speed > 0 && o.d / speed <= air / 2000) { H.key(' '); jumped = `${o.d.toFixed(1)} away at ${speed.toFixed(1)} a second, airtime ${air.toFixed(0)} ms`; break; }
          await new Promise(requestAnimationFrame);
        }
        await H.sleep(air + 150);   // long enough to land, too short for the obstacles behind it to arrive
        return (jumped !== null && st().over === false) || (jumped ? `a jump (${jumped}) over a low obstacle still ends the run` : 'the obstacle never arrived');
      } },
      { names: ['crash_ends_the_run', 'restart'], fresh: true, ms: 20000, test: async (H) => {
        const out = {}; window.game.spawn(0);
        await H.until(() => st().over, 10000); const score = st().score; await H.sleep(500);
        out.crash_ends_the_run = (st().over === true && st().score === score && H.shown(H.q('#gameover')) && /\d/.test(H.text('#gameover'))) || (st().over ? 'the score runs on, or #gameover is not shown with it' : 'running into an obstacle does not end the run');
        H.key('Enter'); await H.sleep(500);
        out.restart = (st().over === false && !H.shown(H.q('#gameover')) && st().score < score / 2 + 1) || 'Enter does not start a new run';
        return out;
      } },
    ],
  };
})()
