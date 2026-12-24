/* "Watch it run" for SQL: the stage of the film. The buttons under it and the sentences are the ones from film.js.
   At the top are the parts of the query in the order in which the database works on them, with the number of rows that are left after each one.
   Under them, the rows themselves. The text of the query stays as it is: only the light on it moves. The steps come from watchsql.py. */
(function () {
  "use strict";

  const { el, text } = FILM;
  const plural = (n, word) => n + " " + word + (n === 1 ? "" : "s");

  // The light on the query. It doesn't touch the text, so you can still copy it. A browser that can't do this shows the query without it.
  const lights = typeof Highlight === "undefined" || !CSS.highlights ? null : { on: new Highlight(), rest: new Highlight() };
  if (lights) { CSS.highlights.set("film-on", lights.on); CSS.highlights.set("film-rest", lights.rest); }

  function rangeOf(code, from, to) {
    const range = document.createRange(), walk = document.createTreeWalker(code, NodeFilter.SHOW_TEXT);
    let at = 0, open = false;
    for (let node = walk.nextNode(); node; node = walk.nextNode()) {
      const end = at + node.length;
      if (!open && from <= end) { range.setStart(node, from - at); open = true; }
      if (open && to <= end) { range.setEnd(node, to - at); return range; }
      at = end;
    }
    range.setEnd(code, code.childNodes.length);
    return range;
  }

  // ------------------------------------------------------------ the rows
  const cellEl = (v) => (v === null ? el("span", "sf-null", "NULL") : v);
  const TEST = { true: ["check", "yes"], false: ["x", "no"], null: ["help", "unknown"] };
  const MARK = { off: ["x", "out"], lost: ["x", "no partner, out"], solo: ["", "no partner"] };

  function testEl(answer) {
    const [icon, word] = TEST[answer];
    return el("td", "sf-test " + word, ICON(icon), el("span", null, word));
  }

  function markEl(state, checked) {
    const [icon, word] = MARK[state] || (checked ? ["check", "stays"] : ["", ""]);
    return el("th", "sf-mark" + (state ? " " + state : ""), icon ? ICON(icon) : null, word ? el("span", null, word) : null);
  }

  // The names of the tables stand over their columns, as soon as there's more than one table.
  function tablesRow(cols, gutter, tests) {
    const groups = [];
    for (const c of cols) {
      const last = groups[groups.length - 1];
      if (last && last.name === c.table) last.n += 1; else groups.push({ name: c.table, n: 1 });
    }
    if (groups.length < 2 || !cols[0].table) return null;
    const row = el("tr", "sf-tables", gutter ? el("td", "sf-corner") : null, ...groups.map((g) => { const th = el("th", null, el("span", null, g.name)); th.colSpan = g.n; return th; }));
    if (tests.length) { const td = el("td"); td.colSpan = tests.length; row.append(td); }
    return row;
  }

  function headEl(c) {
    const th = el("th", (c.key ? "key" : "") + (c.new ? " new" : "") + (c.sort ? " sort" : ""), c.key ? ICON("key") : null, el("span", null, c.name), c.sort ? el("span", "sf-sort", c.sort === "desc" ? "▼" : "▲") : null);
    if (c.sort) th.setAttribute("aria-sort", c.sort === "desc" ? "descending" : "ascending");
    return th;
  }

  function tableEl(view, clause) {
    const { cols, rows } = view, tests = view.tests || [], piles = view.piles;
    const gutter = !piles && (rows.some((r) => r.s) || tests.length > 0);
    const checked = ["WHERE", "HAVING", "DISTINCT", "UNION", "LIMIT", "OFFSET", "QUALIFY"].includes(clause);
    const width = cols.length + tests.length + (gutter ? 1 : 0);
    const body = [];
    let pile = -1;
    for (const r of rows) {
      if (piles && r.p !== pile) {
        pile = r.p;
        const th = el("th", null, el("span", "sf-pile-name", piles[pile].name), el("span", "sf-pile-n", plural(piles[pile].n, "row")));
        th.colSpan = width;
        body.push(el("tr", "sf-pile", th));
      }
      const row = el("tr", (r.s || "in") + (piles ? " piled" : ""), gutter ? markEl(r.s, checked) : null,
        ...r.c.map((v, i) => el("td", (cols[i].new ? "new" : "") + (cols[i].key ? " key" : ""), cellEl(v))), ...tests.map((_, i) => testEl(r.m[i])));
      body.push(row);
    }
    if (!rows.length) { const td = el("td", "sf-none", "No rows"); td.colSpan = Math.max(width, 1); body.push(el("tr", null, td)); }
    if (view.more) { const td = el("td", "sf-none", "and " + plural(view.more, "more row")); td.colSpan = width; body.push(el("tr", null, td)); }
    const head = el("tr", null, gutter ? el("td", "sf-corner") : null, ...cols.map(headEl), ...tests.map((t) => el("th", "sf-q", el("code", null, t))));
    return el("table", "sf-table" + (checked ? " checked" : ""), el("thead", null, ...[tablesRow(cols, gutter, tests), head].filter(Boolean)), el("tbody", null, ...body));
  }

  // ------------------------------------------------------------ the stage
  window.SQLFILM = function (box, film, go) {
    const { steps, parts } = film, code = box.querySelector("pre code");

    // The parts of the query, in the order in which they run. A WITH block has its own name over its parts.
    const pills = steps.map((s, i) => {
      const b = el("button", "sf-pill", el("b", null, s.clause), el("small", null, plural(s.view.left, s.view.unit)));
      b.type = "button";
      b.addEventListener("click", () => go(i));
      return b;
    });
    const groups = parts.map((name, n) => el("div", "sf-part", parts.length > 1 ? el("p", "sf-part-name", name || "the query itself") : null, el("div", "sf-pills", ...pills.filter((_, i) => steps[i].part === n))));
    const strip = el("div", "sf-strip", ...groups);
    strip.setAttribute("role", "group");
    strip.setAttribute("aria-label", "The parts of the query, in the order in which they run");

    const stage = el("div", "sf-stage");
    stage.tabIndex = 0;
    stage.setAttribute("role", "region");
    stage.setAttribute("aria-label", "The rows after this step");
    const lines = (v) => Math.max(v.rows.length, 1) + (v.piles ? v.piles.length : 0) + (v.more ? 1 : 0);
    stage.style.setProperty("--lines", Math.max(...steps.map((s) => lines(s.view))));      // the same height for the whole film, so nothing jumps

    let marks = [];
    function light(s) {
      dark();
      if (!lights) return;
      const end = code.textContent.length;
      marks = [["on", s.from, s.to], ["rest", 0, s.from], ["rest", s.to, end]].filter(([, a, b]) => b > a).map(([name, a, b]) => [name, rangeOf(code, a, b)]);
      marks.forEach(([name, range]) => lights[name].add(range));
    }
    // Everything that this step is about should be on the screen. Only the boxes of the film scroll, never the page.
    function aim(i) {
      if (marks.length) {
        const pre = code.parentElement, at = marks[0][1].getBoundingClientRect(), frame = pre.getBoundingClientRect();
        if (at.top < frame.top || at.bottom > frame.bottom) pre.scrollTop += at.top - frame.top - 24;
        if (at.left < frame.left || at.left > frame.right - 80) pre.scrollLeft += at.left - frame.left - 24;
      }
      const a = pills[i].getBoundingClientRect(), b = strip.getBoundingClientRect();
      strip.scrollLeft += a.left - b.left - (b.width - a.width) / 2;
      const keys = stage.querySelectorAll("thead .key"), key = keys[keys.length - 1];
      if (key) stage.scrollLeft = Math.max(0, key.getBoundingClientRect().right - stage.getBoundingClientRect().right + 24);
    }
    function dark() { if (lights) marks.forEach(([name, range]) => lights[name].delete(range)); marks = []; }

    return {
      el: el("div", "sf", strip, stage),
      note: film.note ? text("p", "sf-note", film.note) : null,
      name: (i) => (parts.length > 1 ? (parts[steps[i].part] || "The query itself") + ", " : "") + steps[i].clause,
      show(i) {
        pills.forEach((p, n) => { p.classList.toggle("past", n < i); if (n === i) p.setAttribute("aria-current", "step"); else p.removeAttribute("aria-current"); });
        groups.forEach((g, n) => g.classList.toggle("on", n === steps[i].part));
        stage.replaceChildren(tableEl(steps[i].view, steps[i].clause));
        stage.scrollTop = stage.scrollLeft = 0;
        light(steps[i]);
        if (box.isConnected) aim(i); else requestAnimationFrame(() => { if (box.isConnected) aim(i); });      // a new page isn't on the screen yet
      },
      remove: dark,
    };
  };
})();
