(() => {
  const NAMES = ['sea', 'island', 'stars', 'lighthouse', 'tower', 'gallery', 'lantern', 'roof', 'beam'];
  const spot = (H) => { let s = null; const b = H.obj('beam'); if (b) b.traverse((o) => { if (o.isSpotLight && !s) s = o; }); return s; };
  const some = (H, name, flag) => { let r = false; const o = H.obj(name); if (o) o.traverse((m) => { if (m.isMesh && m[flag]) r = true; }); return r; };
  const sea = (H) => {   // a fingerprint of everything that can make the sea move: vertices, shader uniforms, texture offsets
    const o = H.obj('sea'), out = []; if (!o) return '';
    o.traverse((m) => {
      const g = m.geometry;
      if (g && g.attributes && g.attributes.position) { const a = g.attributes.position.array; let s = 0; for (let i = 0; i < a.length; i += 7) s += a[i] * ((i % 13) + 1); out.push(s.toFixed(3)); }
      for (const x of [].concat(m.material || [])) {
        for (const src of [x, ...Object.values(x.userData || {})]) for (const u of Object.values((src && src.uniforms) || {})) if (u && typeof u.value === 'number') out.push(u.value.toFixed(3));
        for (const k of ['map', 'normalMap', 'bumpMap']) if (x[k] && x[k].offset) out.push(x[k].offset.x.toFixed(4), x[k].offset.y.toFixed(4));
      }
    });
    return out.join(',');
  };
  return {
    snap: (H) => ({ t: performance.now(), beam: H.mat('beam'), aim: spot(H) ? H.aim(spot(H)) : null, sea: sea(H) }),
    checks: [
      { name: 'globals', test: (H) => !!(window.scene && window.scene.isScene && window.camera && window.camera.isCamera && window.renderer && window.renderer.domElement.isConnected && H.box(window.renderer.domElement).w >= innerWidth - 4) },
      { name: 'names', test: (H) => { const miss = NAMES.filter((n) => !H.obj(n)); return !miss.length || 'missing: ' + miss.join(' '); } },
      { name: 'stacked', test: (H) => {
        const p = ['tower', 'gallery', 'lantern', 'roof'], b = p.map((n) => H.wbox(n));
        return p.every((n) => H.under(n, 'lighthouse')) && b.every((v, i) => v && (!i || v.center[1] > b[i - 1].center[1])) && b[2].min[1] >= b[0].max[1] - 0.1 * b[0].size[1] && b[3].max[1] >= b[2].max[1];
      } },
      { name: 'tower_shape', test: (H) => { const t = H.wbox('tower'), k = t.size[1] / Math.max(t.size[0], t.size[2]); return k >= 2.95 || `${k.toFixed(1)} times as tall as wide`; } },
      { name: 'on_the_island', test: (H) => { const t = H.wbox('tower'), i = H.wbox('island'); return t.min[1] >= -0.02 * t.size[1] && i.max[1] > 0 && H.inside(t.center, i) && t.min[1] <= i.max[1] + 0.05 * t.size[1]; } },
      { name: 'sea_level', test: (H) => { const s = H.wbox('sea'), i = H.wbox('island'), t = H.wbox('tower'); return Math.abs(s.max[1]) <= 0.08 * t.size[1] && s.size[0] >= 3 * i.size[0] && s.size[2] >= 3 * i.size[2]; } },
      { name: 'beam_turns', test: (H, A, B) => {
        const s = H.spin(A.beam, B.beam), period = 360 / (s.angle / ((B.t - A.t) / 1000));
        return (Math.abs(s.axis[1]) >= 0.97 && period >= 4.8 && period <= 7.5) || `one turn in ${period.toFixed(1)} s, axis y ${s.axis[1].toFixed(2)}`;
      } },
      { name: 'beam_at_lantern', test: (H) => { const l = H.wbox('lantern'); return !!spot(H) && H.dist(H.wpos('beam'), l.center) <= Math.max(...l.size); } },
      { name: 'light_sweeps', test: (H, A, B) => (!!A.aim && !!B.aim && H.angle(A.aim, B.aim) >= 60) || 'the spot light does not turn with the beam' },
      { name: 'sea_moves', test: (H, A, B) => A.sea !== '' && A.sea !== B.sea },
      { name: 'shadows', test: (H) => { const s = spot(H); return !!(window.renderer.shadowMap.enabled && s && s.castShadow && some(H, 'island', 'receiveShadow') && some(H, 'lighthouse', 'castShadow')); } },
      { name: 'night_sky', test: (H, A, B, P, IMG) => {
        let n = 0; H.obj('stars').traverse((o) => { n += o.isPoints ? o.geometry.attributes.position.count : o.isInstancedMesh ? o.count : o.isMesh ? 1 : 0; });
        return (IMG.top < 0.22 && n >= 100) || `sky brightness ${IMG.top.toFixed(2)}, ${n} stars`;
      } },
      { name: 'moonlight', test: (H) => { let n = 0; window.scene.traverse((o) => { if (o.isLight && !o.isSpotLight && o.visible && o.intensity > 0) n++; }); return n >= 1; } },
      { name: 'framed', test: (H) => {
        const b = H.wbox('lighthouse'), top = H.ndc([b.center[0], b.max[1], b.center[2]]), foot = H.ndc([b.center[0], b.min[1], b.center[2]]), on = (p) => p.every((v) => Math.abs(v) <= 1);
        return (on(top) && on(foot) && (top[1] - foot[1]) / 2 >= 0.32) || `fills ${(((top[1] - foot[1]) / 2) * 100).toFixed(0)}% of the height`;
      } },
      { name: 'orbit', pre: (H) => H.mat(window.camera), do: [{ drag: [640, 400, 820, 460] }, { wait: 300 }], test: (H, A, B, P) => H.moved(P, H.mat(window.camera), 1e-3) },
    ],
  };
})()
