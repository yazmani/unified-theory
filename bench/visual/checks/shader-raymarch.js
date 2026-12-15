(() => {
  const frame = (H, t) => { window.shader.setTime(t); return H.pix('#gl'); };
  const apart = (a, b) => Math.hypot(a[0] - b[0], a[1] - b[1], a[2] - b[2]);
  return {
    checks: [
      { name: 'canvas', test: (H) => { const c = H.q('canvas#gl'), b = H.box(c); return !!b && b.w >= innerWidth - 4 && b.h >= innerHeight - 4 && c.width >= 1280 && c.height >= 800; } },
      { name: 'program', test: (H) => { const g = H.glsl('#gl'); return (!!g && g.fragment.length >= 1200) || 'no linked shader program on #gl'; } },
      { name: 'uniforms', test: (H) => { const g = H.glsl('#gl'), miss = ['u_time', 'u_resolution', 'u_mouse'].filter((n) => !g.names.includes(n)); return !miss.length || 'not used by the shader: ' + miss.join(' '); } },
      { name: 'ray_march', test: (H) => { const f = H.glsl('#gl').fragment; return /\bfor\s*\(/.test(f) && /float\s+\w+\s*\(\s*(?:in\s+)?vec3\s+\w+/.test(f); } },
      { name: 'smooth_min', test: (H) => /smin|smooth\w*(min|union)|\bmix\s*\([^;]*\)\s*-\s*[\w.]+\s*\*\s*[\w.]+\s*\*\s*\(\s*1\.0?\s*-\s*\w+\s*\)/i.test(H.glsl('#gl').fragment) },
      { name: 'deterministic', test: (H) => { const a = frame(H, 3).hash, b = frame(H, 9).hash, c = frame(H, 3).hash; return (a === c && a !== b) || (a !== c ? 'the same time gives two images' : 'time does not change the image'); } },
      { name: 'one_turn_in_20s', test: (H) => { const a = frame(H, 0), half = frame(H, 10).far(a), full = frame(H, 20).far(a); return (full <= 4 && half >= 5) || `difference from t = 0: ${half.toFixed(1)} at 10 s, ${full.toFixed(1)} at 20 s`; } },
      { name: 'checkered_floor', test: (H) => { const p = frame(H, 2); let rows = 0; for (let r = Math.floor(p.h * 0.6); r < p.h; r++) if (p.flips(r) >= 4) rows++; return rows >= 3 || `${rows} rows show a checker pattern`; } },
      { name: 'sky_gradient', test: (H) => {   // above the floor: no checker, and not one flat colour from the top down
        const p = frame(H, 2); let floor = 0; while (floor < p.h && p.flips(floor) < 4) floor++;
        return (floor >= 4 && apart(p.mean(0, 1), p.mean(floor - 2, floor - 1)) >= 3) || `${floor} rows of sky`;
      } },
      { name: 'three_colours', test: (H) => { const n = frame(H, 2).hues(); return n >= 3 || `${n} hues`; } },
      { name: 'shaded', test: (H, A, B, P, IMG) => IMG.colors >= 80 || `${IMG.colors} colours` },
      { name: 'mouse_lifts_camera', test: (H) => { H.mouse(640, 100); const a = frame(H, 2); H.mouse(640, 700); const b = frame(H, 2); return b.far(a) >= 2 || 'the mouse changes nothing'; } },
      { name: 'smooth', test: (H) => { frame(H, 0); const t = performance.now(); for (let i = 1; i <= 6; i++) frame(H, i * 0.37); const ms = (performance.now() - t) / 6; window.shader.resume(); return ms <= 33.4 || `${ms.toFixed(0)} ms a frame`; } },
    ],
  };
})()
