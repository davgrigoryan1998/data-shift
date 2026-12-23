/* A small bar chart, drawn by hand so the game needs no library.
   CHART.bars({ data: [{ label, tick, value, note }], fmt, axis, name }) returns an element.
   Bars above zero and below zero have their own colour. Hover, or use the arrow keys, to read one bar. */
(function () {
  "use strict";
  const NS = "http://www.w3.org/2000/svg";
  const svg = (tag, attrs, text) => {
    const e = document.createElementNS(NS, tag);
    for (const [k, v] of Object.entries(attrs || {})) e.setAttribute(k, v);
    if (text != null) e.textContent = text;
    return e;
  };
  const html = (tag, cls, text) => {
    const e = document.createElement(tag);
    if (cls) e.className = cls;
    if (text != null) e.textContent = text;
    return e;
  };

  // Round steps (1, 2 or 5 and zeros), so the axis shows numbers that people can read.
  function ticks(min, max, want) {
    const raw = (max - min) / want || 1;
    const pow = Math.pow(10, Math.floor(Math.log10(raw)));
    const step = [1, 2, 5, 10].map((k) => k * pow).find((s) => s >= raw);
    const out = [];
    for (let v = Math.floor(min / step) * step; v < max + step; v += step) out.push(Math.round(v * 1e6) / 1e6);
    return out;
  }

  // A bar with round corners at the end of the value, and square ones on the zero line.
  function bar(x, w, zero, y) {
    const up = y <= zero, r = Math.min(4, w / 2, Math.abs(zero - y)), s = up ? 1 : -1;
    return "M" + x + " " + zero + "V" + (y + s * r) + "Q" + x + " " + y + " " + (x + r) + " " + y + "H" + (x + w - r) +
      "Q" + (x + w) + " " + y + " " + (x + w) + " " + (y + s * r) + "V" + zero + "Z";
  }

  function bars(o) {
    const H = o.height || 168, TOP = 8, BOTTOM = 22, LEFT = 52;
    const values = o.data.map((d) => d.value);
    const scale = ticks(Math.min(0, ...values), Math.max(0, ...values), 3);
    const lo = scale[0], hi = scale[scale.length - 1];
    const y = (v) => TOP + (hi - v) / (hi - lo || 1) * (H - TOP - BOTTOM);

    const box = html("div", "chart");
    const plot = html("div", "chart-plot");
    const tip = html("div", "chart-tip");
    tip.hidden = true;
    const root = svg("svg", { height: H, role: "group", "aria-label": o.name + ". Use the left and right arrow keys to read the bars." });
    plot.append(root, tip);

    let current = o.data.length - 1;
    let hits = [], marks = [], width = 0;

    const show = (i) => {
      marks.forEach((m, k) => m.classList.toggle("hot", k === i));
      const d = o.data[i];
      tip.replaceChildren(html("strong", null, o.fmt(d.value)), html("span", null, d.label), ...(d.note ? [html("span", null, d.note)] : []));
      tip.hidden = false;
      const at = +hits[i].getAttribute("x") + hits[i].getAttribute("width") / 2;
      const half = tip.offsetWidth / 2;
      tip.style.left = Math.max(half, Math.min(width - half, at)) + "px";
      tip.style.top = Math.min(y(d.value), y(0)) - 8 + "px";
    };
    const hide = () => { tip.hidden = true; marks.forEach((m) => m.classList.remove("hot")); };

    function draw(w) {
      width = w;
      const n = o.data.length, band = (w - LEFT) / n, thick = Math.max(2, Math.min(24, band - 2));
      root.setAttribute("width", w);
      root.replaceChildren();
      for (const t of scale) {
        root.append(svg("line", { class: t === 0 ? "chart-zero" : "chart-grid", x1: LEFT, x2: w, y1: y(t), y2: y(t) }));
        root.append(svg("text", { class: "chart-label", x: LEFT - 8, y: y(t) + 4, "text-anchor": "end" }, o.axis(t)));
      }
      marks = o.data.map((d, i) => svg("path", { class: "chart-bar " + (d.value < 0 ? "neg" : "pos"), d: bar(LEFT + i * band + (band - thick) / 2, thick, y(0), y(d.value)) }));
      hits = o.data.map((d, i) => {
        const hit = svg("rect", { class: "chart-hit", x: LEFT + i * band, y: 0, width: band, height: H - BOTTOM + 4, tabindex: i === current ? 0 : -1,
          role: "img", "aria-label": d.label + ": " + o.fmt(d.value) + (d.note ? ", " + d.note : "") });
        hit.addEventListener("pointerenter", () => show(i));
        hit.addEventListener("focus", () => show(i));
        hit.addEventListener("blur", hide);
        hit.addEventListener("keydown", (e) => {
          const to = { ArrowRight: i + 1, ArrowLeft: i - 1, Home: 0, End: n - 1 }[e.key];
          if (to == null || !hits[to]) return;
          e.preventDefault();
          hits[current].setAttribute("tabindex", -1);
          current = to;
          hits[to].setAttribute("tabindex", 0);
          hits[to].focus();
        });
        return hit;
      });
      root.append(...marks);
      // Dates: the newest day, and every week before it. A small chart shows every second one.
      const every = band * 7 < 66 ? 14 : 7;
      o.data.forEach((d, i) => {
        if ((n - 1 - i) % every) return;
        const x = Math.min(LEFT + (i + 0.5) * band, w - 23);
        root.append(svg("text", { class: "chart-label", x, y: H - 5, "text-anchor": "middle" }, d.tick));
      });
      root.append(...hits);
    }
    plot.addEventListener("pointerleave", hide);
    new ResizeObserver(([e]) => { if (e.contentRect.width > 0 && Math.abs(e.contentRect.width - width) > 0.5) { hide(); draw(e.contentRect.width); } }).observe(plot);

    // The same numbers as a table, for screen readers and for everyone who prefers to read them.
    const table = html("table"), head = html("tr"), body = html("tbody");
    o.columns.forEach((c) => head.append(html("th", null, c)));
    [...o.data].reverse().forEach((d) => {
      const tr = html("tr");
      tr.append(html("td", null, d.label), html("td", null, o.fmt(d.value)), html("td", null, d.note || ""));
      body.append(tr);
    });
    const thead = html("thead");
    thead.append(head);
    table.append(thead, body);
    const wrap = html("div", "table-wrap");
    wrap.append(table);
    const more = html("details", "chart-table");
    more.append(html("summary", null, "Show as a table"), wrap);

    box.append(plot, more);
    return box;
  }

  window.CHART = { bars };
})();
