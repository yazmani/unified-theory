(() => {
  const frame = (H, t) => { window.shader.setTime(t); return H.pix('#gl'); };
  const apart = (a, b) => Math.hypot(a[0] - b[0], a[1] - b[1], a[2] - b[2]);
  return {
    checks: [
      { name: 'canvas', test: (H) => { const c = H.q('canvas#gl'), b = H.box(c); return !!b && b.w >= innerWidth - 4 && b.h >= innerHeight - 4 && c.width >= 1280 && c.height >= 800; } },
      { name: 'program', test: (H) => { const g = H.glsl('#gl'); return (!!g && g.fragment.length >= 800) || 'no linked shader program on #gl'; } },
      { name: 'uniforms', test: (H) => { const g = H.glsl('#gl'), miss = ['u_time', 'u_resolution', 'u_mouse'].filter((n) => !g.names.includes(n)); return !miss.length || 'not used by the shader: ' + miss.join(' '); } },
      { name: 'octaves', test: (H) => {   // a loop, or one wave or noise function called three times or more
        const f = H.glsl('#gl').fragment, own = [...f.matchAll(/\b(?:float|vec[234]|void)\s+(\w+)\s*\(/g)].map((m) => m[1]).filter((n) => n !== 'main');
        return /\bfor\s*\(/.test(f) || own.some((n) => (f.match(new RegExp('\\b' + n + '\\s*\\(', 'g')) || []).length >= 4);
      } },
      { name: 'deterministic', test: (H) => { const a = frame(H, 3).hash, b = frame(H, 9).hash, c = frame(H, 3).hash; return (a === c && a !== b) || (a !== c ? 'the same time gives two images' : 'time does not change the image'); } },
      { name: 'horizon', test: (H) => { const p = frame(H, 3), d = apart(p.mean(0, 12), p.mean(28, 40)); return d >= 25 || 'sky and water look alike'; } },
      { name: 'sky_grades', test: (H) => { const p = frame(H, 3), top = p.mean(0, 4), low = p.mean(12, 18), d = top[2] - top[0] - (low[2] - low[0]); return (top[2] > top[0] && d >= 20) || 'the sky is not blue overhead and warmer at the horizon'; } },
      { name: 'sun_and_glitter', test: (H) => {
        const p = frame(H, 3); let sky = 0, sea = 0;
        for (let r = 0; r < p.h; r++) for (const v of p.row(r)) if (v[0] > v[2] + 40 && v[3] > 0.45) { if (r < p.h / 2) sky++; else sea++; }
        return (sky >= 4 && sea >= 2) || `warm bright samples: ${sky} in the sky, ${sea} on the water`;
      } },
      { name: 'mouse_turns', test: (H) => { H.mouse(200, 400); const a = frame(H, 3); H.mouse(1080, 400); const b = frame(H, 3); return b.far(a) >= 2 || 'the mouse changes nothing'; } },
      { name: 'smooth', test: (H) => { frame(H, 0); const t = performance.now(); for (let i = 1; i <= 6; i++) frame(H, i * 0.37); const ms = (performance.now() - t) / 6; window.shader.resume(); return ms <= 33.4 || `${ms.toFixed(0)} ms a frame`; } },
    ],
  };
})()
