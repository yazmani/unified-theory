Design and build the landing page for Tidewatch, a made-up phone app: a pocket tide clock for sea kayakers and coastal walkers. It shows the next high and low tide, the safe window for a route, and works offline.

Contract:
- In this order: a `<header>` that stays at the top while the page scrolls, holding the name and a `<nav>` with links to `#features`, `#pricing` and `#faq`; `<section id="hero">`; `<section id="features">`; `<section id="pricing">`; `<section id="faq">`; a `<footer>`.
- The hero has the page's only `<h1>`, a short paragraph, a primary call to action `<a id="cta">` that reads exactly `Get early access`, and a picture drawn in inline SVG or CSS in `#hero-visual` (a tide curve, a tide clock: your choice). The call to action is visible without scrolling.
- A sign-up form `<form id="signup">` with `<input type="email" required>` and a submit button. A valid submit does not leave the page: it shows `#signup-done`, a confirmation that repeats the address typed. An empty or invalid address shows no confirmation.
- Features: exactly four `.feature` cards, each with an inline SVG icon, a heading and one sentence.
- Pricing: three `.plan` cards with `data-tier` set to `free`, `coast` and `crew`, priced $0, $4 and $9 a month in an element `.price`. The `coast` plan carries the attribute `data-featured` and stands out visually. Side by side at 1280 px.
- FAQ: four questions built with `<details>` and `<summary>`, closed at the start.
- Responsive: at 390 px wide nothing scrolls sideways, and the feature cards and the plans stack in one column.
- Dark mode through `prefers-color-scheme`: a light page in light mode, a dark page in dark mode.
- Accessible: body text at 16 px or larger, all text at WCAG AA contrast in both modes, a visible focus ring for keyboard users.

Give it a clear visual identity that suits the sea and the people who use it: your own palette, type scale and layout, not a generic template.
