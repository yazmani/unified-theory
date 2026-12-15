(() => {
  const NAMES = ['desk', 'mug', 'book', 'lamp', 'base', 'lower-arm', 'upper-arm', 'head', 'lamp-light'];
  const UP = [0, 1, 0];
  const some = (H, name, flag) => { let r = false; const o = H.obj(name); if (o) o.traverse((m) => { if (m.isMesh && m[flag]) r = true; }); return r; };
  const pose = (H, s, e, t) => {   // set a pose and read the chain: matrices, joint positions, where the light points
    window.lamp.pose(s, e, t);
    return { base: H.mat('base'), lower: H.mat('lower-arm'), upper: H.mat('upper-arm'), head: H.mat('head'),
      shoulder: H.wpos('lower-arm'), elbow: H.wpos('upper-arm'), wrist: H.wpos('head'), aim: H.aim('lamp-light') };
  };
  const same = (H, a, b) => !H.moved(a, b, 1e-4);
  const lit = (H) => { const l = H.obj('lamp-light'); return l.visible && l.intensity > 0; };
  return {
    checks: [
      { name: 'globals', test: (H) => !!(window.scene && window.scene.isScene && window.camera && window.camera.isCamera && window.renderer && window.renderer.domElement.isConnected && window.lamp && typeof window.lamp.pose === 'function') },
      { name: 'names', test: (H) => { const miss = NAMES.filter((n) => !H.obj(n)); return !miss.length || 'missing: ' + miss.join(' '); } },
      { name: 'chain', test: (H) => H.under('base', 'lamp') && H.under('lower-arm', 'lamp') && H.under('upper-arm', 'lower-arm') && H.under('head', 'upper-arm') && H.under('lamp-light', 'head') && !!H.obj('lamp-light').isSpotLight },
      { name: 'lights_the_desk', test: (H) => {   // read before any check poses the lamp
        const d = H.aim('lamp-light'), p = H.wpos('lamp-light'), desk = H.wbox('desk');
        if (!d || d[1] > -0.2) return 'the light does not point down';
        const k = -p[1] / d[1];
        return (window.lamp.on === true && lit(H) && H.inside([p[0] + k * d[0], 0, p[2] + k * d[2]], desk) && H.inside(H.wbox('head').center, desk)) || 'the light misses the desk';
      } },
      { name: 'framed', test: (H) => { const b = H.wbox('lamp'); return [0, 1, 2, 3, 4, 5, 6, 7].every((i) => H.ndc([i & 1 ? b.max[0] : b.min[0], i & 2 ? b.max[1] : b.min[1], i & 4 ? b.max[2] : b.min[2]]).every((v) => Math.abs(v) <= 1)); } },
      { name: 'pool_of_light', test: (H, A, B, P, IMG) => IMG.warm >= 0.01 || `${(IMG.warm * 100).toFixed(1)}% of the picture is warm and bright` },
      { name: 'mood', test: (H, A, B, P, IMG) => { const c = H.obj('lamp-light').color; return (IMG.mean < 0.5 && c.r > c.b * 1.1) || `brightness ${IMG.mean.toFixed(2)}`; } },
      { name: 'on_the_desk', test: (H) => {
        const d = H.wbox('desk'), D = Math.max(d.size[0], d.size[2]);
        const bad = [['mug'], ['book'], ['base', 'lower-arm']].filter(([n, skip]) => { const b = H.wbox(n, skip); return !(Math.abs(b.min[1]) <= 0.03 * D && H.inside(b.center, d)); }).map((v) => v[0]);
        return (Math.abs(d.max[1]) <= 0.01 * D && !bad.length) || `desk top at y = ${d.max[1].toFixed(2)}; off the desk: ${bad.join(' ') || 'nothing'}`;
      } },
      { name: 'shadows', test: (H) => !!(window.renderer.shadowMap.enabled && H.obj('lamp-light').castShadow && some(H, 'mug', 'castShadow') && some(H, 'book', 'castShadow') && some(H, 'desk', 'receiveShadow')) },
      { name: 'toggle', test: (H) => {
        if (!(window.lamp.on === true && lit(H))) return 'not on at the start';
        if (!(window.lamp.toggle() === false && window.lamp.on === false && !lit(H))) return 'toggle does not switch it off';
        return (window.lamp.toggle() === true && window.lamp.on === true && lit(H)) || 'toggle does not switch it back on';
      } },
      { name: 'click_on_head', pre: () => window.lamp.on,
        do: [{ click: (H) => { const p = H.ndc(H.wbox('head').center); return [((p[0] + 1) / 2) * innerWidth, ((1 - p[1]) / 2) * innerHeight]; } }, { wait: 250 }],
        test: (H, A, B, P) => window.lamp.on === !P },
      { name: 'orbit', pre: (H) => H.mat(window.camera), do: [{ drag: [200, 200, 380, 260] }, { wait: 300 }], test: (H, A, B, P) => H.moved(P, H.mat(window.camera), 1e-3) },
      { name: 'stands_straight', test: (H) => {
        pose(H, 0, 0, 0);
        const lo = H.wbox('lower-arm', 'upper-arm'), up = H.wbox('upper-arm', 'head'), hd = H.wbox('head'), slim = (b) => b.size[1] >= 3.2 * Math.max(b.size[0], b.size[2]);
        if (!slim(lo) || !slim(up)) return `arms ${(lo.size[1] / Math.max(lo.size[0], lo.size[2])).toFixed(1)} and ${(up.size[1] / Math.max(up.size[0], up.size[2])).toFixed(1)} times as long as thick when upright`;
        return (up.center[1] > lo.center[1] && hd.center[1] > up.center[1] && Math.hypot(lo.center[0] - up.center[0], lo.center[2] - up.center[2]) <= 0.08 * (up.max[1] - lo.min[1])) || 'pose(0, 0, 0) is not upright';
      } },
      { name: 'joints_at_the_ends', test: (H) => {
        const p = pose(H, 0, 0, 0), lo = H.wbox('lower-arm', 'upper-arm'), up = H.wbox('upper-arm', 'head');
        return Math.abs(p.shoulder[1] - lo.min[1]) <= 0.2 * lo.size[1] && Math.abs(p.elbow[1] - lo.max[1]) <= 0.2 * lo.size[1] && Math.abs(p.wrist[1] - up.max[1]) <= 0.2 * up.size[1];
      } },
      { name: 'shoulder', test: (H) => {
        const a = pose(H, 0, 0, 0), b = pose(H, 30, 0, 0), lean = H.angle(H.sub(b.elbow, b.shoulder), UP), bend = H.angle(H.sub(b.elbow, b.shoulder), H.sub(b.wrist, b.elbow));
        return (same(H, a.base, b.base) && H.dist(a.shoulder, b.shoulder) < 1e-4 && Math.abs(lean - 30) <= 3 && bend <= 3 && H.moved(a.head, b.head)) || `lower arm leans ${lean.toFixed(0)}°, elbow bends ${bend.toFixed(0)}°`;
      } },
      { name: 'elbow', test: (H) => {
        const a = pose(H, 30, 0, 0), b = pose(H, 30, 50, 0), bend = H.angle(H.sub(b.elbow, b.shoulder), H.sub(b.wrist, b.elbow));
        return (same(H, a.lower, b.lower) && H.dist(a.elbow, b.elbow) < 1e-4 && Math.abs(bend - 50) <= 3) || `elbow bends ${bend.toFixed(0)}°`;
      } },
      { name: 'tilt', test: (H) => {
        const a = pose(H, 30, 50, 0), b = pose(H, 30, 50, 40), turn = H.spin(a.head, b.head).angle;
        return (same(H, a.lower, b.lower) && same(H, a.upper, b.upper) && H.dist(a.wrist, b.wrist) < 1e-4 && Math.abs(turn - 40) <= 3) || `head turns ${turn.toFixed(0)}°`;
      } },
      { name: 'one_plane', test: (H) => {
        const a = pose(H, 30, 50, 0), b = pose(H, 30, 50, 40), n = H.unit(H.cross(H.sub(a.elbow, a.shoulder), H.sub(a.wrist, a.elbow))), ax = H.spin(a.head, b.head).axis;
        const c = pose(H, -30, 0, 0), d = pose(H, 30, 0, 0), l = H.sub(c.elbow, c.shoulder), r = H.sub(d.elbow, d.shoulder);
        return Math.abs(n[1]) <= 0.05 && Math.abs(n[0] * ax[0] + n[1] * ax[1] + n[2] * ax[2]) >= 0.98 && l[0] * r[0] + l[2] * r[2] < 0;
      } },
      { name: 'light_follows_head', test: (H) => { const a = pose(H, 30, 50, 0), b = pose(H, 30, 50, 40), turn = a.aim && b.aim ? H.angle(a.aim, b.aim) : 0; return Math.abs(turn - 40) <= 6 || `the light turns ${turn.toFixed(0)}° when the head tilts 40°`; } },
    ],
  };
})()
