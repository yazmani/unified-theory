(() => {
  const column = (H, sel, width) => { const b = H.qa(sel).map((e) => H.box(e)); return b.length > 0 && b.every((v, i) => v && v.r <= width + 2 && (!i || v.y >= b[i - 1].b - 1)); };
  const low = (H) => { const l = H.lowContrast(); return !l.length || `${l.length} texts below AA: ${l.slice(0, 3).join(', ')}`; };
  const ADDRESS = ['kelp', 'example.org'].join('@');   // a reserved test domain
  return {
    snap: (H) => ({ lum: H.pageLum(), low: low(H) }),
    checks: [
      { name: 'structure', test: (H) => {
        const b = ['header', 'section#hero', 'section#features', 'section#pricing', 'section#faq', 'footer'].map((s) => H.box(s));
        return b.every((v, i) => v && (!i || v.y >= b[i - 1].y - 1)) && ['#features', '#pricing', '#faq'].every((h) => H.q(`header nav a[href="${h}"]`));
      } },
      { name: 'hero', test: (H) => { const h = H.qa('h1'), p = H.q('#hero p'); return h.length === 1 && !!h[0].closest('#hero') && !!p && H.px(h[0]) >= 36 && H.px(h[0]) >= 2 * H.px(p); } },
      { name: 'call_to_action', test: (H) => {
        const a = H.q('#hero a#cta'), b = H.box(a); if (!b) return 'no a#cta in the hero';
        const c = getComputedStyle(a), filled = H.rgb(c.backgroundColor)[3] > 0 || c.backgroundImage !== 'none';
        return (H.text(a) === 'Get early access' && b.y >= 0 && b.b <= innerHeight && filled) || `"${H.text(a).slice(0, 30)}" at y ${Math.round(b.y)}`;
      } },
      { name: 'hero_visual', test: (H) => { const v = H.q('#hero-visual'), b = H.box(v); return !!b && b.w >= 200 && b.h >= 150 && b.y < innerHeight && !v.querySelector('img') && (H.shapes(v).length >= 5 || v.querySelectorAll('*').length >= 5); } },
      { name: 'features', test: (H) => { const f = H.qa('#features .feature'); return (f.length === 4 && f.every((e) => e.querySelector('svg') && e.querySelector('h2,h3,h4') && e.querySelector('p'))) || `${f.length} feature cards`; } },
      { name: 'plans', test: (H) => {
        const want = { free: '$0', coast: '$4', crew: '$9' }, b = [];
        if (H.qa('#pricing .plan').length !== 3) return `${H.qa('#pricing .plan').length} plans`;
        for (const [tier, price] of Object.entries(want)) {
          const e = H.q(`#pricing .plan[data-tier="${tier}"]`), p = e && e.querySelector('.price');
          if (!p || !H.text(p).includes(price)) return `plan ${tier} has no .price with ${price}`;
          b.push(H.box(e));
        }
        return b.every((v, i) => !i || v.x >= b[i - 1].r - 1) || 'the plans are not side by side';
      } },
      { name: 'featured_plan', test: (H) => {
        const c = H.q('.plan[data-tier="coast"]'), f = H.q('.plan[data-tier="free"]');
        if (!c.hasAttribute('data-featured') || H.qa('.plan[data-featured]').length !== 1) return 'data-featured is not on the coast plan alone';
        const a = getComputedStyle(c), b = getComputedStyle(f);
        return ['backgroundColor', 'backgroundImage', 'borderTopColor', 'borderTopWidth', 'boxShadow', 'transform', 'outlineStyle', 'color'].some((k) => a[k] !== b[k]) || 'the featured plan looks like the others';
      } },
      { name: 'faq', test: async (H) => {
        const d = H.qa('#faq details');
        if (d.length !== 4 || !d.every((e) => e.querySelector('summary')) || d.some((e) => e.open)) return `${d.length} questions, ${d.filter((e) => e.open).length} open`;
        d[1].querySelector('summary').click(); await H.sleep(150); return d[1].open === true;
      } },
      { name: 'body_text', test: (H) => { const p = H.qa('section p, section li, section summary').filter((e) => H.shown(e)), small = p.filter((e) => H.px(e) < 15.9); return (p.length > 0 && !small.length) || `${small.length} of ${p.length} texts below 16 px`; } },
      { name: 'contrast_light', test: (H, A) => A.low },
      { name: 'sticky_header', test: async (H) => {
        window.scrollTo({ top: 1400, behavior: 'instant' }); await H.sleep(250);
        const b = H.box('header'), ok = window.scrollY > 600 && !!b && b.y >= -1 && b.y <= 24;
        window.scrollTo({ top: 0, behavior: 'instant' }); return ok;
      } },
      { name: 'nav_jumps', do: [{ click: 'header nav a[href="#pricing"]' }, { wait: 900 }], test: (H) => { const y = H.box('#pricing').y; return (y >= -2 && y <= 240) || window.scrollY + innerHeight >= document.documentElement.scrollHeight - 2 || `#pricing is at y = ${Math.round(y)}`; } },
      { name: 'signup', do: [{ fill: ['#signup input[type="email"]', ADDRESS] }, { press: 'Enter' }, { wait: 400 }],
        test: (H) => { const d = H.q('#signup-done'); return (H.shown(d) && H.text(d).includes(ADDRESS) && !location.search) || 'no confirmation with the address'; } },
      { name: 'signup_rejects_bad', do: [{ fill: ['#signup input[type="email"]', 'not-an-address'] }, { press: 'Enter' }, { wait: 300 }],
        test: (H) => !H.shown(H.q('#signup-done')) && !!H.q('#signup input[type="email"][required]') && !!H.q('#signup button, #signup [type="submit"]') },
      { name: 'focus_ring', do: [{ press: 'Tab' }, { press: 'Tab' }, { wait: 150 }], test: () => {
        const e = document.activeElement, c = e && getComputedStyle(e);
        return (!!e && e !== document.body && ((c.outlineStyle !== 'none' && parseFloat(c.outlineWidth) >= 1) || c.boxShadow !== 'none')) || 'the focused element shows no ring';
      } },
      { name: 'mobile', do: [{ viewport: [390, 844] }, { wait: 400 }], test: (H) => {
        const w = document.documentElement.scrollWidth; if (w > 392) return `the page is ${w} px wide at 390`;
        return (column(H, '#features .feature', 390) && column(H, '#pricing .plan', 390) && H.box('h1').r <= 392 && H.shown(H.q('#cta'))) || 'the cards do not stack in one column';
      } },
      { name: 'dark_mode', do: [{ scheme: 'dark' }, { wait: 300 }], test: (H, A) => { const d = H.pageLum(); return (A.lum >= 0.4 && d <= 0.12) || `page brightness ${A.lum.toFixed(2)} in light mode, ${d.toFixed(2)} in dark mode`; } },
      { name: 'contrast_dark', do: [{ scheme: 'dark' }, { wait: 300 }], test: (H) => low(H) },
    ],
  };
})()
