Design and build a one-page sales dashboard for Harbor Goods, a made-up homeware shop, for the year 2026. Draw the charts by hand in inline SVG: no chart library.

Embed this data in the page and compute every figure from it in code. Do not type totals in by hand.

```js
const months = ['Jan','Feb','Mar','Apr','May','Jun','Jul','Aug','Sep','Oct','Nov','Dec'];
const revenue = [84200, 79100, 91500, 98300, 104800, 112400, 109900, 121700, 118200, 126500, 139800, 151300];
const orders = [1204, 1130, 1298, 1377, 1466, 1552, 1519, 1663, 1608, 1719, 1885, 2031];
const channels = { Organic: 512300, Paid: 398700, Email: 247900, Referral: 178800 };
const products = [
  { name: 'Harbor Lamp', units: 1840, revenue: 257600 }, { name: 'Drift Chair', units: 620, revenue: 198400 },
  { name: 'Kelp Rug', units: 1310, revenue: 170300 }, { name: 'Tide Clock', units: 2250, revenue: 157500 },
  { name: 'Shoal Shelf', units: 480, revenue: 139200 },
];
```

Contract:
- A `<select id="range">` with the options `all` (full year), `h1` (January to June) and `h2` (July to December). It filters the four figures and the revenue chart. Channels and products always show the full year.
- Four figures side by side: `#kpi-revenue` (total revenue, written like `$1,337,700`), `#kpi-orders` (like `18,452`), `#kpi-aov` (revenue per order, like `$72.50`) and `#kpi-best` (the month with the most revenue, by its full name).
- `<svg id="chart-revenue">`: a line or area chart of monthly revenue with one `<circle class="point" data-month="1…12" data-value="…">` per month shown, month labels on the x axis, at least three labelled ticks on the y axis, and gridlines. Axis labels do not overlap. Hovering a point shows `#tooltip` with the month and its revenue (like `$151,300`).
- `<svg id="chart-channels">`: a bar chart with one `<rect class="bar" data-channel="…" data-value="…">` per channel, largest first, each bar's length proportional to its value, each with a label and its value.
- `<table id="table-products">` with the columns Product, Units, Revenue and Share (the product's share of the five products' revenue, as a percentage with one decimal), sorted by revenue, largest first. A click on a `<th>` sorts by that column: a number column largest first, the Product column A to Z; a second click on the same header reverses the order. Numbers are right-aligned.
- At 390 px wide nothing scrolls sideways (the table may scroll inside its own box) and the figures wrap.

Make it look like a product people pay for: a clear hierarchy, an aligned grid, a restrained palette, tabular numerals, text at WCAG AA contrast.
