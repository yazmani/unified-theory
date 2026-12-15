// Loaded into every graded page as window.__H: the readers and probes that the checks in checks/*.js receive as H.
window.__H = (() => {
  const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
  const q = (s, r = document) => r.querySelector(s);
  const qa = (s, r = document) => [...r.querySelectorAll(s)];
  const shown = (e) => !!e && e.getClientRects().length > 0 && getComputedStyle(e).visibility !== 'hidden' && +getComputedStyle(e).opacity > 0.05;

  // Screen boxes
  const box = (s) => {
    const e = typeof s === 'string' ? q(s) : s;
    if (!e) return null;
    const b = e.getBoundingClientRect();
    return b.width > 0 || b.height > 0   // a straight line has a box with no width or no height
      ? { x: b.x, y: b.y, w: b.width, h: b.height, r: b.right, b: b.bottom, cx: b.x + b.width / 2, cy: b.y + b.height / 2 } : null;
  };
  const union = (boxes) => {
    const b = boxes.filter(Boolean); if (!b.length) return null;
    const x = Math.min(...b.map((v) => v.x)), y = Math.min(...b.map((v) => v.y)), r = Math.max(...b.map((v) => v.r)), bt = Math.max(...b.map((v) => v.b));
    return { x, y, w: r - x, h: bt - y, r, b: bt, cx: (x + r) / 2, cy: (y + bt) / 2 };
  };
  const hit = (a, b) => !!a && !!b && a.x < b.r - 1 && b.x < a.r - 1 && a.y < b.b - 1 && b.y < a.b - 1;
  const gap = (a, b) => Math.hypot(Math.max(0, a.x - b.r, b.x - a.r), Math.max(0, a.y - b.b, b.y - a.b));
  const near = (p, b, d) => !!b && Math.hypot(Math.max(0, b.x - p[0], p[0] - b.r), Math.max(0, b.y - p[1], p[1] - b.b)) <= d;
  const pairs = (xs, f) => { let n = 0; for (let i = 0; i < xs.length; i++) for (let j = i + 1; j < xs.length; j++) if (f(xs[i], xs[j])) n++; return n; };

  // SVG
  const shapes = (root = document) => qa('path,circle,ellipse,rect,polygon,polyline,line', root)
    .filter((e) => e.closest('svg') && !e.closest('defs,clipPath,mask,pattern,symbol,marker'));
  const ends = (e) => {   // the two end points of a line or path, in screen pixels
    const n = e.getTotalLength(), m = e.getScreenCTM();
    return [0, n].map((d) => { const p = e.getPointAtLength(d); return [m.a * p.x + m.c * p.y + m.e, m.b * p.x + m.d * p.y + m.f]; });
  };

  // Colour: any CSS colour to [r, g, b, a], relative luminance, contrast of an element's text against its background
  const cv = document.createElement('canvas'); cv.width = cv.height = 1;
  const cx = cv.getContext('2d', { willReadFrequently: true });
  const rgb = (c) => { cx.clearRect(0, 0, 1, 1); cx.fillStyle = '#000'; cx.fillStyle = c; cx.fillRect(0, 0, 1, 1); return [...cx.getImageData(0, 0, 1, 1).data]; };
  const lum = (c) => { const f = (x) => { x /= 255; return x <= 0.03928 ? x / 12.92 : ((x + 0.055) / 1.055) ** 2.4; }; const v = Array.isArray(c) ? c : rgb(c); return 0.2126 * f(v[0]) + 0.7152 * f(v[1]) + 0.0722 * f(v[2]); };
  const clear = (c) => !c || c === 'none' || rgb(c)[3] === 0;
  const paints = (root = document) => new Set(shapes(root).flatMap((e) => { const c = getComputedStyle(e); return [c.fill, c.stroke]; })
    .filter((c) => !clear(c))).size;
  const over = (top, base) => { const a = top[3] / 255; return [0, 1, 2].map((i) => top[i] * a + base[i] * (1 - a)).concat(255); };
  const bgs = (e) => {   // the colours that can be behind an element: one, or every stop of a gradient; null behind an image
    const layers = []; let bases = [[255, 255, 255, 255]];
    for (; e; e = e.parentElement) {
      const c = getComputedStyle(e), v = rgb(c.backgroundColor);
      if (c.backgroundImage !== 'none') {
        const stops = /gradient\(/.test(c.backgroundImage) && c.backgroundImage.match(/(?:rgba?|hsla?|oklch|oklab|lab|lch|color)\([^()]*\)/g);
        if (!stops) return null;
        bases = stops.map((x) => over(rgb(x), v[3] ? over(v, [255, 255, 255, 255]) : [255, 255, 255, 255])); break;
      }
      if (v[3] > 0) { layers.push(v); if (v[3] === 255) break; }
    }
    return bases.map((base) => layers.reduceRight((out, l) => over(l, out), base));
  };
  const bg = (e) => { const b = bgs(e); return b && b[0]; };
  const contrast = (e) => {   // the lowest contrast of an element's text against what can be behind it; null when that is an image
    const b = bgs(e); if (!b) return null;
    return Math.min(...b.map((c) => { const f = lum(over(rgb(getComputedStyle(e).color), c)), k = lum(c); return (Math.max(f, k) + 0.05) / (Math.min(f, k) + 0.05); }));
  };
  const texts = (root = document.body) => qa('*', root).filter((e) => shown(e) && !e.closest('svg,script,style,noscript,select,[aria-hidden="true"]')
    && [...e.childNodes].some((n) => n.nodeType === 3 && n.textContent.trim().length > 1));
  const lowContrast = (root) => texts(root).map((e) => {   // text below WCAG AA: 4.5, or 3 for large text
    const c = contrast(e), st = getComputedStyle(e), size = parseFloat(st.fontSize), big = size >= 24 || (size >= 18.66 && +st.fontWeight >= 700);
    return c !== null && c < (big ? 3 : 4.5) - 0.05 ? `${e.tagName.toLowerCase()}${e.id ? '#' + e.id : ''} at ${c.toFixed(1)}` : null;
  }).filter(Boolean);
  const pageLum = () => {   // luminance of the page background, 0 (black) to 1 (white)
    const e = document.elementFromPoint(6, innerHeight - 6) || document.body, b = bgs(e) || bgs(document.body);
    return b ? b.reduce((s, c) => s + lum(c), 0) / b.length : 1;
  };
  const px = (e, p = 'fontSize') => (e ? parseFloat(getComputedStyle(e)[p]) : 0);

  // three.js, read through window.scene (y up)
  const obj = (n) => (window.scene && window.scene.getObjectByName && window.scene.getObjectByName(n)) || null;
  const named = (n) => { const r = []; if (window.scene) window.scene.traverse((o) => { if (o.name === n) r.push(o); }); return r; };
  const of = (o) => (typeof o === 'string' ? obj(o) : o);
  const under = (a, b) => { a = of(a); b = of(b); if (!a || !b) return false; for (let p = a.parent; p; p = p.parent) if (p === b) return true; return false; };
  const wpos = (o) => { o = of(o); if (!o) return null; o.updateWorldMatrix(true, false); const e = o.matrixWorld.elements; return [e[12], e[13], e[14]]; };
  const mat = (o) => { o = of(o); if (!o) return null; o.updateWorldMatrix(true, false); return [...o.matrixWorld.elements]; };
  const moved = (a, b, eps = 1e-4) => !!a && !!b && a.some((v, i) => Math.abs(v - b[i]) > eps);
  const wbox = (o, skip) => {   // world-space bounding box of every mesh under an object, without the subtrees named `skip`
    o = of(o); if (!o) return null;
    o.updateWorldMatrix(true, true);
    const mn = [Infinity, Infinity, Infinity], mx = [-Infinity, -Infinity, -Infinity]; let n = 0;
    const walk = (m) => { if (skip && m.name === skip && m !== o) return; visit(m); m.children.forEach(walk); };
    const visit = (m) => {
      const g = m.geometry; if (!g || !g.attributes || !g.attributes.position) return;
      if (!g.boundingBox) g.computeBoundingBox();
      const b = g.boundingBox, e = m.matrixWorld.elements;
      for (const x of [b.min.x, b.max.x]) for (const y of [b.min.y, b.max.y]) for (const z of [b.min.z, b.max.z]) {
        const p = [e[0] * x + e[4] * y + e[8] * z + e[12], e[1] * x + e[5] * y + e[9] * z + e[13], e[2] * x + e[6] * y + e[10] * z + e[14]];
        for (let i = 0; i < 3; i++) { mn[i] = Math.min(mn[i], p[i]); mx[i] = Math.max(mx[i], p[i]); }
        n++;
      }
    };
    walk(o);
    return n ? { min: mn, max: mx, size: mx.map((v, i) => v - mn[i]), center: mx.map((v, i) => (v + mn[i]) / 2) } : null;
  };
  const three = () => {
    const r = { meshes: 0, triangles: 0, lights: 0, lamps: 0, shadowLights: 0, casters: 0, receivers: 0, materials: 0 }, mats = new Set();
    if (!window.scene || !window.scene.traverse) return r;
    window.scene.traverse((o) => {
      if (o.isLight) { r.lights++; if (o.isPointLight || o.isSpotLight) r.lamps++; if (o.castShadow) r.shadowLights++; }
      const g = o.geometry;
      if (o.isMesh && g && g.attributes && g.attributes.position) {
        r.meshes++; r.triangles += Math.round((g.index ? g.index.count : g.attributes.position.count) / 3) * (o.isInstancedMesh ? o.count : 1);
        if (o.castShadow) r.casters++; if (o.receiveShadow) r.receivers++;
        for (const m of [].concat(o.material || [])) mats.add(m.uuid);
      }
    });
    r.materials = mats.size;
    return r;
  };
  const ndc = (p) => {   // a world point in the camera's clip space: on screen when x, y and z are all within -1..1
    const c = window.camera; if (!c || !p) return null;
    c.updateMatrixWorld(); const v = c.matrixWorldInverse.elements, m = c.projectionMatrix.elements;
    const a = [v[0] * p[0] + v[4] * p[1] + v[8] * p[2] + v[12], v[1] * p[0] + v[5] * p[1] + v[9] * p[2] + v[13], v[2] * p[0] + v[6] * p[1] + v[10] * p[2] + v[14], 1];
    const w = m[3] * a[0] + m[7] * a[1] + m[11] * a[2] + m[15];
    return [0, 1, 2].map((i) => (m[i] * a[0] + m[4 + i] * a[1] + m[8 + i] * a[2] + m[12 + i]) / w);
  };
  const sub = (a, b) => a.map((v, i) => v - b[i]);
  const unit = (a) => { const n = Math.hypot(...a) || 1; return a.map((v) => v / n); };
  const cross = (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]];
  const angle = (a, b) => { a = unit(a); b = unit(b); return (Math.acos(Math.max(-1, Math.min(1, a[0] * b[0] + a[1] * b[1] + a[2] * b[2]))) * 180) / Math.PI; };
  const spin = (a, b) => {   // the rotation that takes world matrix a to world matrix b: its angle in degrees and its axis
    const rot = (m) => [0, 4, 8].map((c) => unit([m[c], m[c + 1], m[c + 2]])), A = rot(a), B = rot(b);
    const R = (i, j) => B[0][i] * A[0][j] + B[1][i] * A[1][j] + B[2][i] * A[2][j];
    const deg = (Math.acos(Math.max(-1, Math.min(1, (R(0, 0) + R(1, 1) + R(2, 2) - 1) / 2))) * 180) / Math.PI;
    return { angle: deg, axis: unit([R(2, 1) - R(1, 2), R(0, 2) - R(2, 0), R(1, 0) - R(0, 1)]) };
  };
  const aim = (l) => { l = of(l); return l && l.target ? unit(sub(wpos(l.target), wpos(l))) : null; };   // where a spot light points
  const inside = (p, b, pad = 0) => !!p && !!b && [0, 2].every((i) => p[i] >= b.min[i] - pad && p[i] <= b.max[i] + pad);   // above or below a box, seen from the top
  const dist = (a, b) => (a && b ? Math.hypot(...a.map((v, i) => v - b[i])) : NaN);

  // WebGL: the program a canvas is drawing with, and its fragment shader source
  const glsl = (sel = 'canvas') => {
    const c = q(sel); if (!c) return null;
    const gl = c.getContext('webgl2') || c.getContext('webgl'); if (!gl) return null;
    const p = gl.getParameter(gl.CURRENT_PROGRAM); if (!p || !gl.getProgramParameter(p, gl.LINK_STATUS)) return null;
    const f = (gl.getAttachedShaders(p) || []).find((s) => gl.getShaderParameter(s, gl.SHADER_TYPE) === gl.FRAGMENT_SHADER);
    const names = [...Array(gl.getProgramParameter(p, gl.ACTIVE_UNIFORMS)).keys()].map((i) => gl.getActiveUniform(p, i).name);
    return { names, fragment: f ? gl.getShaderSource(f) : '', width: c.width, height: c.height };
  };

  const hueCount = (d, min, sat = 0.25) => {   // distinct hues in RGBA data: peaks of the hue histogram at least 30° apart, each with `min` saturated pixels
    const bins = Array(36).fill(0);
    for (let i = 0; i < d.length; i += 4) {
      const mx = Math.max(d[i], d[i + 1], d[i + 2]), k = mx - Math.min(d[i], d[i + 1], d[i + 2]);
      if (mx > 80 && k / mx > sat) { const hh = mx === d[i] ? ((d[i + 1] - d[i + 2]) / k) % 6 : mx === d[i + 1] ? (d[i + 2] - d[i]) / k + 2 : (d[i] - d[i + 1]) / k + 4; bins[Math.floor(((hh * 60 + 360) % 360) / 10) % 36]++; }
    }
    const picked = [], near = (i, j) => Math.min(Math.abs(i - j), 36 - Math.abs(i - j));
    for (const [, i] of bins.map((v, i) => [bins[(i + 35) % 36] + v + bins[(i + 1) % 36], i]).filter(([v]) => v >= min).sort((x, y) => y[0] - x[0])) if (picked.every((j) => near(i, j) >= 3)) picked.push(i);
    return picked.length;
  };
  const pix = (sel = 'canvas', w = 64, h = 40) => {   // what a canvas shows now, scaled down: call it in the same task as the draw
    const c = document.createElement('canvas'); c.width = w; c.height = h;
    const x = c.getContext('2d', { willReadFrequently: true }); x.drawImage(q(sel), 0, 0, w, h);
    const d = x.getImageData(0, 0, w, h).data; let hash = 0;
    for (let i = 0; i < d.length; i++) hash = (hash * 31 + d[i]) | 0;
    const at = (col, row) => { const i = (row * w + col) * 4; return [d[i], d[i + 1], d[i + 2], (0.2126 * d[i] + 0.7152 * d[i + 1] + 0.0722 * d[i + 2]) / 255]; };
    const row = (r) => [...Array(w).keys()].map((col) => at(col, r));
    const mean = (r0, r1) => { const s = [0, 0, 0, 0]; let n = 0; for (let r = r0; r < r1; r++) for (const p of row(r)) { p.forEach((v, i) => { s[i] += v; }); n++; } return s.map((v) => v / n); };
    const flips = (r) => { const p = row(r).map((v) => v[3]), m = p.reduce((a, b) => a + b, 0) / w; let n = 0; for (let i = 1; i < w; i++) if ((p[i] - m) * (p[i - 1] - m) < 0 && Math.abs(p[i] - p[i - 1]) > 0.04) n++; return n; };
    const far = (o) => { let s = 0; for (let i = 0; i < d.length; i++) s += Math.abs(d[i] - o.d[i]); return s / d.length; };   // mean difference per channel, 0-255
    const hues = (share = 0.004) => hueCount(d, share * w * h);
    return { hash, d, w, h, at, row, mean, flips, far, hues };
  };
  const fps = (ms = 1000) => new Promise((done) => { let n = 0; const t0 = performance.now(); const f = (t) => { n++; if (t - t0 >= ms) done((n * 1000) / (t - t0)); else requestAnimationFrame(f); }; requestAnimationFrame(f); });

  // Input a page sees the same way as a real one, for checks that must act and read in the same breath
  const mouse = (x, y, types = ['pointermove', 'mousemove']) => {
    const t = document.elementFromPoint(x, y) || document.body;
    for (const n of types) t.dispatchEvent(new (n.startsWith('pointer') ? PointerEvent : MouseEvent)(n, { clientX: x, clientY: y, bubbles: true, cancelable: true, view: window }));
  };
  const key = (k) => {
    const code = k === ' ' ? 'Space' : k.length === 1 ? 'Key' + k.toUpperCase() : k, keyCode = { ArrowLeft: 37, ArrowUp: 38, ArrowRight: 39, ArrowDown: 40, ' ': 32, Enter: 13 }[k] || k.toUpperCase().charCodeAt(0);
    const t = document.activeElement || document.body;
    for (const n of ['keydown', 'keyup']) t.dispatchEvent(new KeyboardEvent(n, { key: k, code, keyCode, which: keyCode, bubbles: true, cancelable: true }));
  };
  const until = async (f, ms = 5000, every = 50) => { for (const t0 = performance.now(); performance.now() - t0 < ms;) { const v = f(); if (v) return v; await sleep(every); } return f(); };
  const num = (e) => { const t = (typeof e === 'string' ? e : e ? e.textContent : '').replace(/[^0-9.\-]/g, ''); return t ? parseFloat(t) : NaN; };
  const text = (s) => { const e = typeof s === 'string' ? q(s) : s; return e ? e.textContent.replace(/\s+/g, ' ').trim() : ''; };

  // Simulation states the tasks ask pages to expose as window.sim
  const inHex = (sim, slack = 0, whole = false) => {   // every ball centre (or whole ball) inside the hexagon with a corner along `angle`
    const h = sim.hexagon, ap = h.radius * Math.cos(Math.PI / 6);
    return sim.balls.every((b) => [0, 1, 2, 3, 4, 5].every((k) => {
      const t = h.angle + Math.PI / 6 + (k * Math.PI) / 3;
      return (b.x - h.cx) * Math.cos(t) + (b.y - h.cy) * Math.sin(t) <= ap + slack - (whole ? b.r : 0);
    }));
  };
  const copy = (bodies) => bodies.map((b) => ({ name: b.name, x: b.x, y: b.y, parent: b.parent == null ? null : b.parent }));
  const orbits = (prev, cur) => {   // bodies that orbit the sun: mean distance `a` and angle swept `w` between two states, nearest first
    const sun = cur.find((b) => b.parent == null), s0 = prev.find((b) => b.parent == null);
    if (!sun || !s0) return [];
    return cur.filter((b) => b.parent === sun.name).map((b) => {
      const p = prev.find((x) => x.name === b.name); if (!p) return null;
      const d0 = Math.hypot(p.x - s0.x, p.y - s0.y), d1 = Math.hypot(b.x - sun.x, b.y - sun.y);
      let w = Math.atan2(b.y - sun.y, b.x - sun.x) - Math.atan2(p.y - s0.y, p.x - s0.x);
      w = Math.abs(Math.atan2(Math.sin(w), Math.cos(w)));
      return { name: b.name, a: (d0 + d1) / 2, d0, d1, w };
    }).filter(Boolean).sort((x, y) => x.a - y.a);
  };

  const metrics = () => ({ nodes: qa('*').length, svg_shapes: shapes().length, paints: paints(), canvases: qa('canvas').length, ...(window.scene ? three() : {}) });
  return { q, qa, shown, box, union, hit, gap, near, pairs, shapes, ends, rgb, lum, paints, bg, contrast, texts, lowContrast, pageLum, px, obj, named, under, wpos, mat, moved, wbox, three,
    ndc, sub, unit, cross, angle, spin, aim, inside, dist, glsl, hueCount, pix, fps, mouse, key, until, num, text, inHex, copy, orbits, sleep, metrics };
})();
