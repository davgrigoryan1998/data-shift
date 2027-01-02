/* Makes the guides easier to use: colours and a label on every code block, callouts for "You should see" and "Your turn",
   and numbered steps you can tick. It works on the finished HTML from md.js and never changes a word of the text,
   so the Copy button always copies exactly what the guide says. */
(function () {
  "use strict";

  // ------------------------------------------------------------ colours in code
  const words = (s) => "\\b(?:" + s.trim().split(/\s+/).join("|") + ")\\b";
  const SQL_WORDS = words(`SELECT FROM WHERE GROUP BY ORDER HAVING LIMIT OFFSET JOIN LEFT RIGHT FULL INNER OUTER CROSS LATERAL ON USING AS AND
    OR NOT IN IS NULL LIKE ILIKE BETWEEN EXISTS CASE WHEN THEN ELSE END DISTINCT UNION ALL EXCEPT INTERSECT WITH RECURSIVE INSERT INTO VALUES
    UPDATE SET DELETE MERGE MATCHED DO NOTHING CONFLICT CREATE REPLACE TABLE VIEW SCHEMA DATABASE INDEX IF DROP ALTER ADD COLUMN CONSTRAINT
    PRIMARY KEY FOREIGN REFERENCES UNIQUE CHECK DEFAULT GRANT REVOKE USAGE ROLE USER LOGIN PASSWORD PRIVILEGES TABLES TO RETURNING OVER PARTITION
    ROWS RANGE UNBOUNDED PRECEDING FOLLOWING CURRENT ROW INTERVAL FILTER ASC DESC NULLS FIRST LAST TRUE FALSE EXPLAIN ANALYZE BEGIN COMMIT
    ROLLBACK COPY FORMAT PARQUET HEADER CAST DATE TIMESTAMP TIME ZONE AT ATTACH DETACH INSTALL LOAD DESCRIBE SHOW QUALIFY TRUNCATE CASCADE
    MATERIALIZED TEMP DAY DAYS MONTH HOUR MINUTE MINUTES FOR EACH EXECUTE OWNER ANY SOME GENERATED ALWAYS IDENTITY`) +
    "|" + words(`select from where group by order having limit join left inner cross on using as and or not in is null like between case when then
    else end distinct union all with over partition filter asc desc`);   // dbt models are in small letters. Not "day" or "date": those are columns
  const PY_WORDS = words(`False None True and as assert async await break class continue def del elif else except finally for from global if
    import in is lambda nonlocal not or pass raise return try while with yield`);
  // Every part has exactly one group. Its letter is the CSS class: c comment, s text, n number, k keyword, f function, v name.
  const make = (flags, parts) => ({ re: new RegExp(parts.map((p) => "(" + p[1] + ")").join("|"), "g" + flags), cls: parts.map((p) => p[0]) });
  const DQ = '"(?:\\\\.|[^"\\\\\\n])*"', SQ = "'(?:\\\\.|[^'\\\\\\n])*'", NUM = "\\b\\d[\\d_]*(?:\\.\\d+)?\\b";
  const LANG = {
    sql: make("", [["c", "--[^\\n]*|/\\*[\\s\\S]*?\\*/"], ["s", "'(?:[^']|'')*'"], ["v", "\\{\\{|\\}\\}|\\{%-?|-?%\\}"], ["n", NUM], ["k", SQL_WORDS],
      ["v", words("integer bigint text timestamptz timestamp numeric decimal boolean date varchar double smallint")], ["f", "\\b[a-z_][a-z0-9_]*(?=\\()"]]),
    python: make("m", [["c", "#[^\\n]*"], ["s", "[rbfRBF]{0,2}(?:'''[\\s\\S]*?'''|\"\"\"[\\s\\S]*?\"\"\"|" + DQ + "|" + SQ + ")"], ["v", "^\\s*@[\\w.]+"],
      ["k", PY_WORDS], ["n", NUM], ["f", "\\b[A-Za-z_]\\w*(?=\\()"]]),
    yaml: make("m", [["c", "(?:^|[ \\t])#[^\\n]*"], ["v", "^[ \\t]*(?:- )?[\\w./-]+(?=:(?:\\s|$))"], ["s", DQ + "|" + SQ], ["k", "\\b(?:true|false|null)\\b"], ["n", NUM]]),
    dockerfile: make("m", [["c", "^\\s*#[^\\n]*"], ["k", "^\\s*(?:FROM|RUN|COPY|ADD|USER|ENV|ARG|WORKDIR|CMD|ENTRYPOINT|EXPOSE)\\b"], ["s", DQ + "|" + SQ], ["f", "\\s--?[A-Za-z][\\w-]*"]]),
    json: make("", [["v", '"(?:\\\\.|[^"\\\\])*"(?=\\s*:)'], ["s", '"(?:\\\\.|[^"\\\\])*"'], ["k", "\\b(?:true|false|null)\\b"], ["n", "-?" + NUM]]),
    terminal: make("m", [["c", "(?:^|\\s)#[^\\n]*"], ["s", DQ + "|" + SQ], ["f", "^[^\\s]+"], ["k", "\\s--?[A-Za-z][\\w-]*"]]),
  };

  function paint(code, lang) {
    const rule = LANG[lang];
    if (!rule) return;
    const text = code.textContent;
    const out = document.createDocumentFragment();
    let at = 0;
    for (const m of text.matchAll(rule.re)) {
      const s = document.createElement("span");
      s.className = "tk-" + rule.cls[m.slice(1).findIndex((g) => g !== undefined)];
      s.textContent = m[0];
      out.append(text.slice(at, m.index), s);
      at = m.index + m[0].length;
    }
    out.append(text.slice(at));
    code.replaceChildren(out);
  }

  // ------------------------------------------------------------ what is this block?
  const COMMAND = /^(?:#|\.\\|\.[a-z]+\b|(?:python|pip|dbt|docker|git|duckdb|cd|code|wsl|start|mkdir|type|exit|airflow|copy|winget|psql|curl)\s|(?:exit|duckdb|cd|code)$|[A-Z][a-z]+-[A-Z]\w+)/;
  const NAMES = { sql: "SQL", python: "Python", yaml: "YAML", dockerfile: "Dockerfile", json: "JSON" };
  function kindOf(lang, text, before) {
    if (lang === "bash") return text.startsWith("#!") ? { lang: "terminal", name: "Bash script", icon: "file" }      // a file, and everything else is typed on the Linux server
      : { lang: "terminal", name: "On the server", icon: "terminal", cls: "is-terminal" };
    if (lang) return { lang, name: NAMES[lang] || lang, icon: lang === "sql" ? "database" : "file" };
    const lines = text.split("\n").map((l) => l.trim()).filter(Boolean);
    if (lines.length && lines.every((l) => COMMAND.test(l))) {
      const duck = lines.every((l) => /^\.[a-z]/.test(l));   // .read and .quit are for the DuckDB prompt
      return { lang: "terminal", name: duck ? "DuckDB prompt" : "Terminal", icon: "terminal", cls: "is-terminal" };
    }
    if (/You should see/.test(before) || /^\|/.test(lines[0] || "")) return { name: "Output", icon: "eye", cls: "is-output" };
    if (/^\s*[{[]/.test(text)) return { lang: "json", name: "JSON", icon: "file" };
    if (lines.every((l) => /^[A-Z_]+=/.test(l))) return { name: ".env", icon: "file" };
    if (lines.length > 1 && /^\w+(,\w+)+$/.test(lines[0])) return { name: "CSV", icon: "file" };   // a first line with column names
    if (/^[\d*,/-]+( [\d*,/-]+){4}$/.test(lines[0] || "")) return { name: "Schedule", icon: "clock" };
    if (/^\d{4}-\d\d-\d\d \d\d:\d\d/.test(lines[0] || "")) return { name: "Log", icon: "file" };
    if (/^[^\s:]*\/[^\s:]*(\s{2,}.*)?$/.test(lines[0] || "")) return { name: "Folders", icon: "folder" };   // one path, and maybe a note next to it
    return { name: "Text", icon: "file" };
  }

  async function copy(code) {
    try { await navigator.clipboard.writeText(code.textContent); return true; } catch (e) { /* try the older way below */ }
    const range = document.createRange();
    range.selectNodeContents(code);
    const sel = getSelection();
    sel.removeAllRanges();
    sel.addRange(range);
    let ok = false;
    try { ok = document.execCommand("copy"); } catch (e) { ok = false; }
    if (ok) sel.removeAllRanges();
    return ok;
  }

  // An error message from Python: a 1 at the line that says what's wrong, a 2 at the line that says where. Its text stays the same.
  function traceback(code) {
    const lines = code.textContent.split("\n");
    const where = lines.findLastIndex((l) => /^\s*File "/.test(l)), what = lines.findLastIndex((l) => l.trim());
    code.replaceChildren(...lines.flatMap((l, i) => {
      const cls = i === what ? "tb-what" : i === where ? "tb-where" : null;
      return [cls ? el("span", cls, l) : l, "\n"];
    }).slice(0, -1));
  }

  function el(tag, cls, ...kids) {
    const e = document.createElement(tag);
    if (cls) e.className = cls;
    e.append(...kids.filter((k) => k != null));
    return e;
  }

  // ------------------------------------------------------------ ```timeline: the versions of one row, and which of them each event belongs to
  //   axis 2026-01-01 2026-12-31
  //   bets 2026-01-24 2026-02-27          the dots, and what they're called
  //   view The dates from dbt             a button. After it, its bars: name, first day (or "start"), last day (or "now")
  //   Malta 2026-04-20 2026-10-03
  //   wrong Three bets belong to no version.      or "note", if this view shows how it should be
  const DAY = new Intl.DateTimeFormat("en-GB", { day: "numeric", month: "short", timeZone: "UTC" });
  const MONTH = new Intl.DateTimeFormat("en-GB", { month: "short", timeZone: "UTC" });
  function timeline(src) {
    const ms = (s) => Date.parse(s + "T00:00:00Z");
    const views = [];
    let from = 0, to = 1, dots = [], what = "";
    src.trim().split("\n").forEach((line) => {
      const [word, ...rest] = line.trim().split(" ");
      if (word === "axis") [from, to] = rest.map(ms);
      else if (word === "bets") { what = word; dots = rest.map(ms); }
      else if (word === "view") views.push({ name: rest.join(" "), bars: [], note: "", bad: false });
      else if (word === "note" || word === "wrong") Object.assign(views.at(-1), { note: rest.join(" "), bad: word === "wrong" });
      else views.at(-1).bars.push({ name: word, a: rest[0] === "start" ? -Infinity : ms(rest[0]), b: rest[1] === "now" ? Infinity : ms(rest[1]) });
    });
    const at = (t) => Math.max(0, Math.min(100, (t - from) / (to - from) * 100));
    // The last view has everything, so it decides the colours. A name keeps its colour in every view.
    const names = [...new Set([...views].reverse().flatMap((v) => v.bars.map((b) => b.name)))];
    const bars = names.map((n, i) => el("div", "tl-bar tl-c" + (i % 3), el("b", null, n), el("span", "tl-from")));
    const pins = dots.map((t) => { const d = el("i", "tl-dot"); d.style.left = at(t) + "%"; return d; });
    const note = el("p", "tl-note"), read = el("p", "sr");
    function show(i) {
      const v = views[i];
      names.forEach((n, k) => {
        const b = v.bars.find((x) => x.name === n), box = bars[k];
        box.classList.toggle("off", !b);
        if (!b) return;
        box.style.left = at(b.a) + "%";
        box.style.width = at(b.b) - at(b.a) + "%";
        box.lastChild.textContent = isFinite(b.a) ? DAY.format(b.a) : "";
      });
      dots.forEach((t, n) => {
        const k = names.findIndex((name) => v.bars.some((b) => b.name === name && t >= b.a && t < b.b));
        pins[n].className = "tl-dot " + (k < 0 ? "lost" : "tl-c" + (k % 3));
      });
      verdict(note, v);
      read.textContent = v.bars.map((b) => b.name + ": " + (isFinite(b.a) ? "from " + DAY.format(b.a) : "from the start") + (isFinite(b.b) ? " to " + DAY.format(b.b) : " until now")).join(". ") + ".";
    }

    const axis = el("div", "tl-axis");
    for (const d = new Date(from); d <= to; d.setUTCMonth(d.getUTCMonth() + 3)) {
      const tick = el("span", null, MONTH.format(d));
      tick.style.left = at(+d) + "%";
      axis.append(tick);
    }
    const plot = el("div", "tl-plot", el("span", "tl-name", what[0].toUpperCase() + what.slice(1)), el("div", "tl-dots", ...pins), el("div", "tl-bars", ...bars), axis);
    plot.setAttribute("aria-hidden", "true");
    const say = el("div", null, read, note);
    say.setAttribute("aria-live", "polite");
    return el("div", "tl", choose(views, show), plot, say);
  }

  // A picture with the player's own data looks again whenever the player comes back to the page. again(): it's in a new page now.
  function live(box, look) {
    const back = () => { if (box.isConnected) look(); else removeEventListener("focus", back); };
    box.again = () => { addEventListener("focus", back); look(); };
    box.again();
  }

  // The buttons above a picture with several views, and the sentence below it: this is the problem, or this is how it should be.
  function choose(views, show) {
    const tabs = views.map((v, i) => {
      const b = el("button", "lc-tab", v.name);
      b.type = "button";
      b.addEventListener("click", () => press(i));
      return b;
    });
    const press = (i) => { tabs.forEach((b, n) => b.setAttribute("aria-pressed", String(n === i))); show(i); };
    const pick = el("div", "lc-tabs", ...tabs);
    pick.setAttribute("role", "group");
    pick.setAttribute("aria-label", views.length + " ways to see it");
    press(0);
    return pick;
  }
  function verdict(note, v) {
    note.classList.toggle("bad", v.bad);
    note.replaceChildren(ICON(v.bad ? "x" : "check"), el("span", null, ...v.note.split("`").map((part, i) => i % 2 ? el("code", null, part) : part)));
  }

  // ------------------------------------------------------------ ```pages: which pages of a table a query reads, with an index and without one
  //   table bets 1056                     its name, and how many pages it has: one square for each
  //   tree 1 – 40 | *41 – 80 | 81 – 120   one level of the index, from the top. The * marks where the search goes
  //   view With your index                a button. After it: "scan" (every page), or "take 5" (these come through the index)
  //   note Three pages of the index …     or "wrong", like in a timeline
  function pages(src) {
    const views = [], tree = [], COLUMNS = matchMedia("(max-width: 640px)").matches ? 44 : 66;
    let name = "", count = 0;
    src.trim().split("\n").forEach((line) => {
      const [word, ...rest] = line.trim().split(" "), text = rest.join(" ");
      if (word === "table") { name = rest[0]; count = +rest[1]; }
      else if (word === "tree") tree.push(text.split(" | "));
      else if (word === "view") views.push({ name: text, take: 0, note: "", bad: false });
      else if (word === "take") views.at(-1).take = +text;
      else if (word === "note" || word === "wrong") Object.assign(views.at(-1), { note: text, bad: word === "wrong" });
    });
    const square = (n) => "M" + (n % COLUMNS + 0.1) + " " + (Math.floor(n / COLUMNS) + 0.1) + "h.8v.8h-.8z";
    const rows = Math.ceil(count / COLUMNS), some = (n) => Array.from({ length: n }, (_, i) => Math.floor(count * ((i + 0.6) * 0.618 % 1)));
    const map = el("div", "pg-map");
    const levels = tree.map((cells) => el("div", "pg-level", ...cells.map((c) => el("span", c[0] === "*" ? "on" : "", ...c.replace("*", "").split(" · ").map((x) => el("i", "", x))))));
    const index = el("div", "pg-index", el("span", "tl-name", "The index, sorted by player and time"), ...levels);
    const sum = el("strong", "pg-sum"), note = el("p", "tl-note");
    const plot = el("div", "pg-plot", index, el("span", "tl-name", "The table " + name + ": every square is one page"), map);
    plot.setAttribute("aria-hidden", "true");

    function show(i) {
      const v = views[i], all = Array.from({ length: count }, (_, n) => n), hit = v.take ? some(v.take) : all;
      index.classList.toggle("off", !v.take);
      map.innerHTML = '<svg viewBox="0 0 ' + COLUMNS + " " + rows + '"><path class="pg-all" d="' + all.map(square).join("") + '"/>'
        + (v.take ? hit.map((n) => '<rect class="pg-one" x="' + (n % COLUMNS - 0.35) + '" y="' + (Math.floor(n / COLUMNS) - 0.35) + '" width="1.7" height="1.7" rx=".3"/>').join("")
          : '<path class="pg-read" d="' + hit.map(square).join("") + '"/>') + "</svg>";
      sum.textContent = (v.take ? v.take + tree.length : count).toLocaleString("en-US") + " pages read";
      verdict(note, v);
    }
    const say = el("div", "pg-say", sum, note);
    say.setAttribute("aria-live", "polite");
    return el("div", "tl pg", choose(views, show), plot, say);
  }

  // ------------------------------------------------------------ ```pipe: small commands in a row, and the lines that come out of each one
  //   run grep " ERROR "                  a command. After it, one "out" for each line that comes out
  //   out 2026-12-24 18:00:12 ERROR wallet …
  //   note Only the lines with …          what it does
  //   without the first sort              the same row of commands with a mistake. It has "wrong" and no "note"
  // Every word that the last command still knows (wallet, login, games) has one colour in all views.
  function pipe(src) {
    const views = [];
    src.trim().split("\n").forEach((line) => {
      const [word, ...rest] = line.trim().split(" "), text = rest.join(" ");
      if (word === "run" || word === "without") views.push({ name: word === "run" ? text : "Without " + text, lines: [], note: "", bad: word === "without" });
      else if (word === "out") views.at(-1).lines.push(text);
      else views.at(-1).note = text;
    });
    const steps = views.filter((v) => !v.bad), known = steps.at(-1).lines.map((x) => x.split(" ").at(-1));
    const list = el("ol", "pp-lines"), sum = el("p", "pp-sum"), note = el("p", "tl-note");
    let last = 0;
    const row = (line) => el("li", null, ...line.split(/( )/).map((word) => {
      const k = known.indexOf(word);
      return k < 0 ? word : el("b", "pp-c" + (k % 3), word);
    }));
    let tabs = [];
    function show(i) {
      const v = views[i], more = i < last ? 0 : 1;
      last = i;
      tabs.forEach((b, n) => b.classList.toggle("past", n < i && !v.bad));
      list.replaceChildren(...v.lines.map((line, n) => { const li = row(line); if (more) li.style.animationDelay = n * 35 + "ms"; return li; }));
      list.classList.toggle("bad", v.bad);
      sum.textContent = v.lines.length + (v.lines.length === 1 ? " line comes out" : " lines come out");
      verdict(note, v);
    }
    const pick = choose(views, show);
    tabs = [...pick.children];
    pick.classList.add("pp-row");
    tabs.forEach((b, n) => { if (views[n].bad) b.classList.add("pp-wrong"); });
    const say = el("div", "pp-say", sum, list, note);
    say.setAttribute("aria-live", "polite");
    return el("div", "tl pp", pick, say);
  }

  // ------------------------------------------------------------ ```memory: how much memory a script needs while it runs
  //   limit 512                           MB, the memory of the server
  //   view A list of all events           a button. After it, its line: seconds,MB seconds,MB …
  //   line 0,0 0.5,150 1.8,512
  //   note Each event goes …              or "wrong", like in a timeline
  // Next to the examples, the page shows the player's own runs. app.js says how to ask the game for them.
  const CLOCK = new Intl.DateTimeFormat("en-GB", { hour: "2-digit", minute: "2-digit" });
  function memory(src) {
    const views = [];
    let limit = 0;
    src.trim().split("\n").forEach((line) => {
      const [word, ...rest] = line.trim().split(" "), text = rest.join(" ");
      if (word === "limit") limit = +text;
      else if (word === "view") views.push({ name: text, points: [], note: "", bad: false });
      else if (word === "line") views.at(-1).points = rest.map((p) => p.split(",").map(Number));
      else if (word === "note" || word === "wrong") Object.assign(views.at(-1), { note: text, bad: word === "wrong" });
    });
    const TOP = limit * 1.16, plot = el("div", "mm-plot"), sum = el("strong", "pg-sum"), note = el("p", "tl-note");
    plot.setAttribute("aria-hidden", "true");
    function show(i, all) {
      const v = all[i], [end, last] = v.points.at(-1), most = v.peak || Math.max(...v.points.map((p) => p[1]));
      const wide = [1, 2, 3, 5, 10, 20, 30, 60, 120, 300, 600].find((s) => s >= Math.max(end, 4.5) * 1.04) || Math.ceil(end * 1.05);
      const at = ([t, mb]) => (t / wide * 100).toFixed(2) + " " + ((1 - mb / TOP) * 100).toFixed(2);
      const path = "M" + v.points.map(at).join("L");
      const killed = v.killed || most >= limit;
      plot.classList.toggle("bad", killed);
      plot.innerHTML = '<svg viewBox="0 0 100 100" preserveAspectRatio="none"><path class="mm-area" d="' + path + "L" + (end / wide * 100).toFixed(2) + ' 100L0 100z"/><path class="mm-line" d="' + path + '"/></svg>';
      const full = el("span", "mm-limit", el("span", "mm-long", "The server has "), limit + " MB"), dot = el("i", "mm-end"), x = [];
      full.style.bottom = limit / TOP * 100 + "%";
      full.style.textAlign = end / wide > 0.5 ? "left" : "right";       // the end of the line needs the other side
      dot.style.left = end / wide * 100 + "%";
      dot.style.bottom = last / TOP * 100 + "%";
      const step = wide <= 5 ? 1 : wide / 5;
      for (let s = 0; s <= wide; s += step) { const m = el("span", "mm-x", s + " s"); m.style.left = s / wide * 100 + "%"; x.push(m); }
      if (killed) dot.append(ICON("x"));
      plot.append(full, dot, ...x);
      sum.textContent = killed ? "Killed at " + limit + " MB" : Math.round(most) + " MB at most";
      verdict(note, v);
    }
    const say = el("div", "pg-say", sum, note);
    say.setAttribute("aria-live", "polite");
    const box = el("div", "tl mm", choose(views, (i) => show(i, views)), el("span", "tl-name", "The memory of your script, second by second"), plot, say);

    // One of the player's own runs, as a view
    const own = (r) => ({ name: "Your run, " + CLOCK.format(r.at * 1000) + ": " + (r.killed ? "killed" : r.ok ? Math.round(r.peak) + " MB" : "error"), mine: r.at, points: r.points.length > 1 ? r.points : [[0, 0], [r.seconds, r.peak]], peak: r.peak, killed: r.killed, bad: !r.ok,
      note: r.killed ? "The server stopped your script after " + r.seconds.toFixed(1) + " s. It wanted more memory than there is."
        : r.ok ? "Your script was ready after " + r.seconds.toFixed(1) + " s, and " + (r.peak < limit / 8 ? "the memory stayed almost empty." : "it needed " + Math.round(r.peak / limit * 100) + "% of the memory.")
          : "Your script stopped after " + r.seconds.toFixed(1) + " s with an error or an exit code that isn't 0. The memory wasn't the reason." });
    box.follow = (load) => {
      let newest = 0, open = false;         // open: the page has already asked once
      const look = async () => {
        let runs;
        try { runs = (await load()).runs.slice(-3); } catch (e) { return; }      // without them, the examples are still there
        const last = runs.length ? runs.at(-1).at : 0, first = !open;
        open = true;
        if (last <= newest) return;
        const all = [...views, ...runs.map(own)], pick = choose(all, (i) => show(i, all));
        newest = last;
        [...pick.children].forEach((b, i) => { if (all[i].mine) b.classList.add("mm-own"); });
        box.firstChild.replaceWith(pick);
        if (!first) pick.lastChild.click();         // a new run, while the page was open
      };
      live(box, look);
    };
    return box;
  }

  // ------------------------------------------------------------ tables as boxes, with a line from every foreign key to its primary key (5.N and 1.5)
  const erParts = (s) => s.split(/(?<=_)/).flatMap((part, i) => i ? [document.createElement("wbr"), part] : [part]);      // a narrow box breaks a name after its _
  const erMono = (s) => el("span", "er-mono", ...erParts(s));
  // A guide gives every <ul> dots and a margin, so these lists are made of <div>s.
  const erItem = (cls, ...kids) => { const e = el("div", cls, ...kids); e.setAttribute("role", "listitem"); return e; };
  const erList = (cls, ...kids) => { const e = el("div", cls, ...kids); e.setAttribute("role", "list"); return e; };
  function erBox(name, t) {
    if (!t) return el("div", "er-box er-none", el("strong", null, ...erParts(name)), el("small", null, "not there yet"));
    const rows = t.columns.map((c) => {
      const row = erItem("er-col" + (c.copy ? " er-copy" : ""), c.key ? ICON("key", "er-key") : c.to ? ICON("arrow") : el("i"), erMono(c.name), c.copy ? el("small", null, "a copy") : null);
      row.dataset.column = c.name;
      if (c.key || c.to) row.title = [c.key && "primary key", c.to && "points to " + c.to].filter(Boolean).join(", ");
      return row;
    });
    return el("div", "er-box er-" + name + (t.app ? " er-app" : ""), el("strong", null, ...erParts(name)), el("small", null, NUMBER.format(t.rows) + (t.rows === 1 ? " row" : " rows") + (t.app ? ", from the app" : "")), erList("er-cols", ...rows));
  }
  // places: the names of the boxes, in the order of the grid. lines: the ones that were there the last time, so only new ones are drawn slowly
  function erMap(places, tables, lines) {
    const by = Object.fromEntries(tables.map((t) => [t.name, t]));
    const boxes = Object.fromEntries(places.map((n) => [n, erBox(n, by[n])]));
    const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg"), wrap = el("div", "er-map", ...places.map((n) => boxes[n]), svg);
    svg.setAttribute("aria-hidden", "true");
    const links = tables.flatMap((t) => t.columns.filter((c) => c.to && boxes[c.to] && c.to !== t.name).map((c) => ({ from: t.name, column: c.name, to: c.to })));
    function draw() {
      const area = wrap.getBoundingClientRect();
      if (!area.width) return;
      const at = (e) => { const r = e.getBoundingClientRect(); return { l: r.left - area.left, r: r.right - area.left, t: r.top - area.top, b: r.bottom - area.top, x: (r.left + r.right) / 2 - area.left, y: (r.top + r.bottom) / 2 - area.top }; };
      svg.setAttribute("viewBox", "0 0 " + area.width + " " + area.height);
      svg.replaceChildren(...links.flatMap((link) => {
        const a = at(boxes[link.from]), b = at(boxes[link.to]), row = at(boxes[link.from].querySelector('[data-column="' + link.column + '"]'));
        const head = boxes[link.to].querySelector(".er-col"), goal = head ? at(head) : b;
        let d, foot, bar;
        if (b.l >= a.r || b.r <= a.l) {                     // side by side, or across
          const way = b.l >= a.r ? 1 : -1, x1 = way > 0 ? a.r : a.l, x2 = way > 0 ? b.l : b.r, m = (x1 + x2) / 2;
          d = "M" + x1 + " " + row.y + "C" + m + " " + row.y + " " + m + " " + goal.y + " " + x2 + " " + goal.y;
          foot = [-5, 0, 5].map((n) => "M" + x1 + " " + (row.y + n) + "L" + (x1 + way * 9) + " " + row.y).join("");
          bar = "M" + (x2 - way * 7) + " " + (goal.y - 5) + "v10";
        } else {                                            // one above the other
          const way = b.t >= a.b ? 1 : -1, y1 = way > 0 ? a.b : a.t, y2 = way > 0 ? b.t : b.b, x = (Math.max(a.l, b.l) + Math.min(a.r, b.r)) / 2;
          d = "M" + x + " " + y1 + "L" + x + " " + y2;
          foot = [-5, 0, 5].map((n) => "M" + (x + n) + " " + y1 + "L" + x + " " + (y1 + way * 9)).join("");
          bar = "M" + (x - 5) + " " + (y2 - way * 7) + "h10";
        }
        const id = link.from + "." + link.column, fresh = !lines.has(id);
        return [[d, "er-line" + (fresh ? " er-fresh" : "")], [foot + bar, "er-end"]].map(([way, cls]) => {
          const path = document.createElementNS("http://www.w3.org/2000/svg", "path");
          path.setAttribute("d", way);
          path.setAttribute("class", cls);
          path.setAttribute("pathLength", "1");
          return path;
        });
      }));
      setTimeout(() => links.forEach((link) => lines.add(link.from + "." + link.column)), 900);
    }
    new ResizeObserver(draw).observe(wrap);
    return [wrap, links.length ? el("p", "small muted er-legend", "A line goes from a foreign key to its primary key. The end with three small lines means \"many\", and the end with one line across means \"one\".") : null];
  }

  // ------------------------------------------------------------ ```mydata: what's in the player's own database (1.3: "players", 1.5: "bets"), and one row of it, chosen by chance
  function myData(which) {
    const box = el("div", "tl db db-" + which, el("p", "muted small", "The game looks into your database …")), lines = new Set();
    const text = (s) => s.split("`").map((part, i) => i % 2 ? el("code", null, part) : part);
    const problem = (s) => { const note = el("p", "tl-note bad"); note.append(ICON("x"), el("span", null, ...text(s))); return note; };
    const name = (...kids) => el("p", "tl-name", ...kids);

    // One row. In a bet, the two numbers that point somewhere have the colour of the table that they point to.
    const cards = el("div", "db-cards"), say = el("div", "db-says"), next = el("button", "btn", which === "bets" ? "Take another bet" : "Show another player");
    say.setAttribute("aria-live", "polite");
    next.type = "button";
    const TABLE = { player: "players", bet: "bets", game: "games" };
    function card(kind, fields) {
      return el("div", "db-card er-" + TABLE[kind], el("strong", null, kind === "bet" ? "One bet" : kind === "game" ? "Its game" : which === "bets" ? "Its player" : "One player"), erList("db-fields", ...fields.map(([column, value]) => {
        const to = which === "bets" && column === "player_id" ? " db-link er-players" : which === "bets" && column === "game_id" ? " db-link er-games" : "";
        return erItem("db-field" + to, erMono(column), el("b", null, value));
      })));
    }
    async function take() {
      next.disabled = true;
      let row;
      try { row = await box.one(); } catch (e) { row = { error: e.message }; }
      next.disabled = false;
      if (row.error) { cards.replaceChildren(); say.replaceChildren(problem(row.error)); return; }
      cards.replaceChildren(...["player", "bet", "game"].filter((k) => row[k]).map((k) => card(k, row[k])));
      say.replaceChildren(...text(row.says));
    }
    next.addEventListener("click", take);

    const bars = (rows) => {
      const most = Math.max(...rows.map((r) => r.n));
      return erList("db-bars", ...rows.map((r) => {
        const bar = el("i");
        bar.style.width = r.n / most * 100 + "%";
        return erItem("db-bar", el("span", null, r.name), el("span", "db-track", bar), el("b", null, NUMBER.format(r.n)));
      }));
    };
    function months(rows) {
      const most = Math.max(...rows.map((r) => r.n)), when = (m) => new Date(m + "-01T12:00:00").toLocaleDateString("en-GB", { month: "short", year: "numeric" });
      const plot = el("div", "db-months", ...rows.map((r) => { const bar = el("i"); bar.style.height = Math.max(2, r.n / most * 100) + "%"; bar.title = when(r.name) + ": " + r.n; return bar; }));
      plot.setAttribute("role", "img");
      plot.setAttribute("aria-label", "Sign-ups in " + rows.length + " months, between " + Math.min(...rows.map((r) => r.n)) + " and " + most + " in a month");
      return [plot, el("div", "db-ends", el("span", null, when(rows[0].name)), el("span", null, when(rows[rows.length - 1].name)))];
    }
    const euro = (n) => (n < 0 ? "−€" : "€") + Math.abs(n).toFixed(2);
    function kept(rows) {
      return erList("db-kept", ...rows.map((r) => {
        const bar = el("i", r.pct < 0 ? "db-minus" : null), wide = Math.min(50, Math.abs(r.pct));      // the middle of the track is zero, and its ends are 50 euros
        bar.style.width = wide + "%";
        bar.style.left = (r.pct < 0 ? 50 - wide : 50) + "%";
        return erItem("db-bar", el("span", null, "after " + NUMBER.format(r.bets) + " bets"), el("span", "db-track db-zero", bar), el("b", null, euro(r.pct)));
      }));
    }
    const pictures = {
      players: (p) => [name(el("code", null, "players"), " has " + NUMBER.format(p.rows) + (p.rows === 1 ? " row. " : " rows. ") + p.says.split("`")[0], ...text(p.says).slice(1)),
        el("div", "db-two", el("div", null, name("How many are from each country"), bars(p.countries)), el("div", null, name("How they found Playline"), bars(p.channels))),
        el("div", null, name("How many signed up in each month"), ...months(p.months))],
      bets: (p) => {
        const [map, legend] = erMap(["players", "bets", "games", "transactions"], p.tables, lines);
        map.classList.add("db-map");
        return [name("Your four tables"), map, legend];
      },
    };
    const below = { bets: (p) => p.kept.length ? [el("div", null, name("What Playline keeps of every €100 that players bet"), kept(p.kept))] : [] };

    let last = "";
    box.follow = (load) => live(box, async () => {
      let p;
      try { p = await load(); } catch (e) { p = { error: e.message }; }
      const now = JSON.stringify(p);
      if (now === last) return;
      last = now;
      if (p.error) { box.replaceChildren(problem(p.error), el("p", "muted small", "The picture looks again whenever you come back to this page.")); return; }
      box.replaceChildren(...pictures[which](p).filter(Boolean), el("div", "db-one", cards, say, next), ...(below[which] ? below[which](p) : []));
      take();
    });
    return box;
  }

  // ------------------------------------------------------------ ```tables: the player's own tables with their keys, and the accidents that they refuse
  // The six boxes always have the same places, so every line only goes to a neighbour. On a phone, there are two of them side by side.
  const PLACES = ["managers", "campaigns", "campaign_games", "players", "bonuses", "games"];
  function tables() {
    const wait = el("p", "muted small", "The game reads your tables …"), box = el("div", "tl er", wait);
    const text = (s) => s.split("`").map((part, i) => i % 2 ? el("code", null, part) : part);
    const safe = new Set();             // accidents that were impossible the last time, so only the new ones jump
    const lines = new Set();
    let last = "", seen = false;

    function sheet(p) {
      const chips = p.sheet.map((c) => {
        const chip = erItem("er-chip" + (c.home ? " er-" + c.home : ""), erMono(c.name), el("small", null, c.home ? "→ " + c.home : NUMBER.format(c.values) + " different"));
        chip.title = c.home ? "It lives in the table " + c.home + " now" : "Only the sheet has it: " + NUMBER.format(c.values) + " different values in " + NUMBER.format(p.rows) + " rows";
        return chip;
      });
      const left = p.sheet.filter((c) => !c.home).length;
      return [el("p", "tl-name", el("code", null, "promo.sheet"), " has " + NUMBER.format(p.rows) + " rows. " + (left ? left + " of its " + p.sheet.length + " columns still need a place." : "Every column has its place now.")), erList("er-chips", ...chips)];
    }
    function accidents(p) {
      const done = p.accidents.filter((a) => a.state === "safe").length;
      const tiles = p.accidents.map((a) => {
        const ok = a.state === "safe", fresh = ok && seen && !safe.has(a.id);
        return erItem("er-acc er-" + a.state + (fresh ? " er-new" : ""), ICON(ok ? "shield" : "x"), el("div", null, el("strong", null, a.title), el("small", null, ...text(a.why))));
      });
      safe.clear();
      p.accidents.forEach((a) => { if (a.state === "safe") safe.add(a.id); });
      const say = el("p", "pg-sum", done === p.accidents.length ? "None of the eight accidents can happen" : done ? done + " of 8 accidents are impossible now" : "All eight accidents can happen");
      return [say, erList("er-accs", ...tiles), ...p.strict.map((s) => { const note = el("p", "tl-note bad"); note.append(ICON("x"), el("span", null, "Too strict: ", ...text(s))); return note; })];
    }

    box.follow = (load) => {
      const look = async () => {
        let p;
        try { p = await load(); } catch (e) { p = { error: e.message }; }
        const now = JSON.stringify(p);
        if (now === last) return;
        last = now;
        if (p.error) {
          const note = el("p", "tl-note bad");
          note.append(ICON("x"), el("span", null, ...text(p.error)));
          box.replaceChildren(note, el("p", "muted small", "The map looks again whenever you come back to this page."));
          return;
        }
        const live = el("div", "er-live", ...accidents(p));
        live.setAttribute("aria-live", "polite");
        box.replaceChildren(...sheet(p), ...erMap(PLACES, p.tables, lines).filter(Boolean), live);
        seen = true;
      };
      live(box, look);
    };
    return box;
  }

  // ------------------------------------------------------------ ```players: two reports, compared player by player. One square for each
  //   assistant                           only the report from step 2, or "own": the player's file, too. app.js says how to ask for them
  // A square keeps its place when a new version of the player's file comes, so you can see it turn green.
  const KINDS = { ".": ["same", "the same", "the same in both reports"], c: ["changed", "other numbers", "other numbers in the new report"], m: ["missing", "missing", "missing in the new report"], x: ["extra", "only in the new one", "only in the new report"] };
  const NUMBER = new Intl.NumberFormat("en-GB");
  function players(src) {
    const mine = src.trim() === "own", map = el("div", "sq-map"), who = el("p", "sq-who muted small"), keys = el("div", "sq-keys"), sum = el("strong", "pg-sum"), note = el("p", "tl-note");
    const TIP = "Point at a square, or tap it, to see which player it is.";
    map.setAttribute("aria-hidden", "true");
    const wide = matchMedia("(max-width: 640px)").matches ? 37 : 62;
    let ids = [], now = new Map(), views = [];
    function draw(all) {                    // every player who is in one of the versions
      ids = [...new Set(all.flatMap((v) => v.players || []))].sort((a, b) => a - b);
      const high = Math.ceil(ids.length / wide);
      map.innerHTML = '<svg viewBox="0 0 ' + wide + " " + high + '">' + ids.map((id, i) => '<rect x="' + (i % wide + 0.1) + '" y="' + (Math.floor(i / wide) + 0.1) + '" width="0.8" height="0.8" rx="0.16" style="transition-delay:' + (i % wide) * 7 + 'ms"/>').join("") + "</svg>";
    }
    function show(v) {
      now = new Map((v.players || []).map((id, i) => [id, v.marks[i]]));
      const n = { ".": 0, c: 0, m: 0, x: 0 };
      [...map.querySelectorAll("rect")].forEach((r, i) => {
        const mark = now.get(ids[i]);
        if (mark) n[mark] += 1;
        r.setAttribute("class", v.error ? "sq-none" : "sq-" + (mark ? KINDS[mark][0] : "none"));
      });
      who.textContent = TIP;
      map.classList.toggle("off", !!v.error);
      keys.hidden = who.hidden = !!v.error;
      if (v.error) {
        sum.textContent = "Your file doesn't make a report yet";
        verdict(note, { bad: true, note: v.error });
        return;
      }
      keys.replaceChildren(...Object.entries(KINDS).map(([mark, [cls, name]]) => el("span", "sq-key", el("i", "sq-" + cls), name + ": " + NUMBER.format(n[mark]))));
      const wrong = n.c + n.m + n.x;
      sum.textContent = wrong ? NUMBER.format(wrong) + (wrong === 1 ? " player is different" : " players are different") : "No player is different";
      verdict(note, { bad: wrong > 3, note: wrong > 3 ? "The two reports don't agree yet." : wrong ? "Look at " + (wrong === 1 ? "this one" : "each of them") + " very closely. Which report is right?" : "But does every number follow the rules from step 1?" });
    }
    map.addEventListener("pointerover", point);
    map.addEventListener("click", point);
    function point(e) {
      const i = [...map.querySelectorAll("rect")].indexOf(e.target), mark = now.get(ids[i]);
      if (i >= 0) who.textContent = "Player " + ids[i] + ": " + (mark ? KINDS[mark][2] : "in none of the reports");
    }
    const say = el("div", "pg-say", sum, note);
    say.setAttribute("aria-live", "polite");
    const wait = el("p", "muted small", "The game compares the reports …"), box = el("div", "tl sq", wait);

    box.follow = (load) => {
      let own = [], newest = 0;
      const look = async () => {
        let got;
        try { got = await load(); } catch (e) { if (!views.length) wait.textContent = e.message; return; }
        if (!mine) got.own = null;
        const at = got.own ? got.own.at : 1, first = !views.length;
        if (at === newest) return;
        newest = at;
        const same = (v) => (v.marks || v.error) === (got.own.marks || got.own.error);
        if (got.own && !(first && same(got.assistant)) && !(own.length && same(own.at(-1)))) own = [...own.filter((v) => !v.error), got.own].slice(-3);
        const left = (v) => v.error ? "error" : NUMBER.format([...v.marks].filter((m) => m !== ".").length) + " different";
        views = [{ ...got.assistant, name: "The assistant's version" }, ...own.map((v) => ({ ...v, name: "Your file, " + CLOCK.format(v.at * 1000) + ": " + left(v) }))];
        draw(views);
        const pick = choose(views, (i) => show(views[i]));
        [...pick.children].forEach((b, i) => { if (i) b.classList.add("mm-own"); });
        const one = "very square is one player";
        box.replaceChildren(...(own.length ? [pick, el("span", "tl-name", "E" + one)] : [el("span", "tl-name", "The assistant's version: e" + one)]), map, who, keys, say);
        if (own.length) {               // first the version before, so you see what has changed
          pick.lastChild.previousSibling.click();
          setTimeout(() => pick.lastChild.click(), 250);
        }
      };
      live(box, look);
    };
    return box;
  }

  // ------------------------------------------------------------ ```visits: one evening of five players. One line for each event, and around them the
  // visits that the player's own files make of these events. app.js says how to ask for them
  const HOURS = [0, 60, 120, 180, 240, 300, 360], TILL = 390;       // minutes after 18:00
  function appVisits() {
    const wait = el("p", "muted small", "The game reads your files …"), box = el("div", "tl vi", wait);
    const place = (minute) => Math.min(100, minute / TILL * 100) + "%";
    const clock = (minute) => String((18 + Math.floor(minute / 60)) % 24).padStart(2, "0") + ":" + String(minute % 60).padStart(2, "0");
    let last = "";
    function lane(p, mine) {
      const at = p.steps.map((s) => s[0]), right = [];
      at.forEach((m, i) => { if (i && m - at[i - 1] <= 30) right.at(-1)[1] = m; else right.push([m, m]); });
      const same = mine && JSON.stringify(mine) === JSON.stringify(right), track = el("div", "vi-track");
      (mine || []).forEach(([a, b], i) => {
        const v = el("span", "vi-visit" + (same ? "" : " vi-wrong"));
        v.style.left = "calc(" + place(a) + " - var(--air))";
        v.style.width = "calc(" + place(b - a) + " + 2 * var(--air) + 2px)";
        v.style.animationDelay = i * 120 + "ms";
        v.title = "Visit " + (i + 1) + ": " + clock(a) + " to " + clock(b);
        track.append(v);
      });
      p.steps.forEach(([m, name], i) => {
        const line = el("i", "vi-event" + (name.startsWith("deposit") ? " vi-pay" : ""));
        line.style.left = place(m);
        line.title = clock(m) + " " + name;
        track.append(line);
        const pause = i ? m - at[i - 1] : 0;
        if (pause >= 30 && pause < 40) {              // the two that are easy to get wrong
          const note = el("small", "vi-pause", pause + " min");
          note.style.left = place(m - pause / 2);
          track.append(note);
        }
      });
      const n = mine ? mine.length : 0;
      const says = !mine ? el("span", "vi-n") : el("span", "vi-n" + (same ? "" : " bad"), ICON(same ? "check" : "x"), n ? n + (n === 1 ? " visit" : " visits") : "nothing");
      const row = el("div", "vi-lane", el("strong", null, String(p.player)), track, says);
      row.setAttribute("role", "listitem");
      return { row, same };
    }
    box.follow = (load) => live(box, async () => {
      let got;
      try { got = await load(); } catch (e) { if (!last) wait.textContent = e.message; return; }
      const mark = JSON.stringify([got.visits, got.error]);
      if (mark === last) return;
      last = mark;
      const lanes = got.evening.map((p) => lane(p, got.visits && got.visits[p.player])), wrong = lanes.filter((l) => !l.same).length;
      const list = el("div", "vi-lanes", ...lanes.map((l) => l.row)), axis = el("div", "vi-axis");
      list.setAttribute("role", "list");
      HOURS.forEach((m, i) => { const h = el("span", i % 2 ? "vi-odd" : null, clock(m)); h.style.left = place(m); axis.append(h); });
      const sum = el("strong", "pg-sum"), note = el("p", "tl-note"), say = el("div", "pg-say", sum, note);
      say.setAttribute("aria-live", "polite");
      if (got.error && !got.visits) {
        sum.textContent = "Your file doesn't run yet";
        verdict(note, { bad: true, note: (got.error.file ? "`" + got.error.file + "`: " : "") + got.error.text });
      } else if (!got.visits) {
        sum.textContent = "How many visits do you see?";
        note.className = "muted small";
        note.append("As soon as ", el("code", null, "sql/4.F_visits.sql"), " runs, your visits appear here.");
      } else {
        sum.textContent = wrong ? wrong + (wrong === 1 ? " player isn't right yet" : " of 5 players aren't right yet") : "All five players are right";
        const lost = got.evening.filter((p) => !got.visits[p.player].length).map((p) => p.player);
        verdict(note, lost.length ? { bad: true, note: "Your files don't have player " + lost.join(" and player ") + ". Does every event have its player, in both versions of the app?" }
          : wrong ? { bad: true, note: "Look at the pauses. A visit is over after more than 30 minutes without an event, and every player has visits of their own." }
          : { bad: false, note: "A pause of 30 minutes is still the same visit, 31 are too long, and midnight doesn't matter." });
      }
      const keys = el("div", "vi-keys", el("span", null, el("i", "vi-event"), "an event"), el("span", null, el("i", "vi-event vi-pay"), "an event of a deposit"), got.visits && el("span", null, el("i", "vi-visit"), "a visit in your file"));
      box.replaceChildren(el("p", "tl-name", "Saturday, 12 December. Every line is one event of a player."), el("div", "vi-plot", list, axis), keys, say);
    });
    return box;
  }

  // ------------------------------------------------------------ ```parts: the player's table and its months (3.P). "map" shows them, and "ask" also has questions: which months does Postgres open for them?
  function parts(n, mode) {
    const box = el("div", "tl pt pt-" + n, el("p", "muted small", "The game looks into your database …"));
    const text = (s) => s.split("`").map((part, i) => i % 2 ? el("code", null, part) : part);
    const size = (b) => b >= 1e6 ? (b / 1048576).toFixed(b < 1e7 ? 1 : 0) + " MB" : Math.round(b / 1024) + " kB";
    const rows = (k) => NUMBER.format(k) + (k === 1 ? " row" : " rows");
    const month = (m, long) => new Date(m + "-01T12:00:00Z").toLocaleDateString("en-GB", { month: long ? "long" : "short", timeZone: "UTC" });
    const few = (k) => k < 1000 ? String(k) : Math.round(k / 1000) + "k";
    let last = "", pressed = 0;

    function draw(p) {
      const out = [];
      if (p.old) {
        out.push(el("div", "pt-old", el("span", null, el("code", null, "log.page_views"), " · in one piece"), el("b", null, rows(p.old.rows) + ", " + size(p.old.bytes))));
      }
      if (p.new) {
        const all = p.parts.reduce((s, x) => s + x.bytes, 0), sum = p.parts.reduce((s, x) => s + x.rows, 0), most = Math.max(1, ...p.parts.map((x) => x.rows));
        const cols = p.parts.map((x) => {
          const bar = el("i"), what = x.default ? "rest" : x.month ? month(x.month) : "?";
          bar.style.height = Math.max(3, x.rows / most * 100) + "%";
          const col = el("li", "pt-col" + (x.month ? "" : " pt-odd"), el("span", "pt-n", few(x.rows)), el("span", "pt-track", bar), el("span", "pt-month", what));
          col.title = "log." + x.name + ": " + rows(x.rows) + ", " + size(x.bytes);
          col.month = x;
          return col;
        });
        const next = p.next ? el("li", "pt-col pt-next", el("span", "pt-n", "none"), el("span", "pt-track"), el("span", "pt-month", month(p.next))) : null;
        const plot = el("ol", "pt-cols", ...cols, next);
        out.push(el("div", "pt-new", el("div", "pt-head", el("span", null, el("code", null, "log.views"), " · " + p.parts.length + (p.parts.length === 1 ? " part" : " parts")), el("b", null, rows(sum) + ", " + size(all))),
          p.parts.length ? plot : el("p", "muted small", "The table has no part yet, so it can't keep a row.")));
        if (mode === "ask" && p.asks.length) {
          const code = el("pre", "pt-sql"), count = el("strong", "pg-sum"), say = el("p", "tl-note"), told = el("div", "pg-say", count, say);
          told.setAttribute("aria-live", "polite");
          const pick = choose(p.asks.map((a) => ({ name: a.label })), (i) => {
            const a = p.asks[i], open = cols.filter((c) => a.opens.includes(c.month.name));
            pressed = i;
            cols.forEach((c) => { c.classList.toggle("pt-read", open.includes(c)); c.classList.toggle("pt-shut", !open.includes(c)); });
            code.textContent = a.query;
            count.textContent = "Opens " + open.length + " of " + cols.length + ", and reads " + size(open.reduce((s, c) => s + c.month.table, 0));
            verdict(say, { bad: open.length === cols.length && cols.length > 1, note: a.says });
          });
          if (pressed) pick.children[pressed].click();
          out.splice(out.length - 1, 0, pick, code);
          out.push(told);
        } else if (p.next) {
          out.push(el("p", "muted small", "There's no part for " + month(p.next, true) + " yet. A row from " + month(p.next, true) + " couldn't be saved."));
        }
      } else if (!p.note) out.push(el("p", "muted small", "There's no table log.views yet."));
      if (p.note) { const bad = el("p", "tl-note bad"); bad.append(ICON("x"), el("span", null, ...text(p.note))); out.push(bad); }
      return out;
    }

    box.follow = (load) => live(box, async () => {
      let p;
      try { p = await load(); } catch (e) { p = { error: e.message }; }
      const now = JSON.stringify(p);
      if (now === last) return;
      last = now;
      if (p.error) { const bad = el("p", "tl-note bad"); bad.append(ICON("x"), el("span", null, ...text(p.error))); box.replaceChildren(bad, el("p", "muted small", "The picture looks again whenever you come back to this page.")); return; }
      box.replaceChildren(...draw(p));
    });
    return box;
  }

  // ------------------------------------------------------------ ```rules: the code inside the player's database (3.F).
  // "watch": the way of an UPDATE through the triggers, and the log behind them. "report": what the stored report says, next to the real deposits
  function rules(n, mode) {
    const box = el("div", "tl ru ru-" + n, el("p", "muted small", "The game looks into your database …"));
    const text = (s) => s.split("`").map((part, i) => i % 2 ? el("code", null, part) : part);
    const euros = (x) => "€" + x.toLocaleString("en-US", { minimumFractionDigits: x % 1 ? 2 : 0, maximumFractionDigits: x % 1 ? 2 : 0 });
    const day = (d) => new Date(d + "T12:00:00Z").toLocaleDateString("en-GB", { day: "numeric", month: "short", timeZone: "UTC" });
    const told = (title, bad, note) => {
      const say = el("p", "tl-note"), out = el("div", "pg-say", el("strong", "pg-sum", title), say);
      out.setAttribute("aria-live", "polite");
      verdict(say, { bad, note });
      return out;
    };
    let last = "";

    function stop(icon, label, names, small, kind) {
      return el("li", "ru-stop" + (kind ? " ru-" + kind : ""), el("span", "ru-label", ICON(icon), label), ...names.map((t) => el("code", t.on === false ? "ru-off" : null, t.name)), el("small", null, small));
    }

    function watch(p) {
      const before = p.triggers.filter((t) => t.before), after = p.triggers.filter((t) => !t.before), log = p.log, off = p.triggers.find((t) => !t.on);
      const way = el("ol", "ru-way",
        stop("pencil", "a change", [{ name: "UPDATE" }], "from the app, a script or DBeaver"),
        before.length ? stop("shield", "before", before, "can still say no", "code") : stop("shield", "before", [], "nobody asks any questions", "none"),
        stop("table", "the table", [{ name: "care.limits" }], "the new row is saved"),
        after.length ? stop("file", "after", after, "writes it down", "code") : stop("file", "after", [], "nobody writes it down", "none"));
      const lines = log && log.last.map((r) => el("li", null, el("span", null, "player " + r.player), el("b", null, euros(r.old), el("span", "ru-to", " → "), euros(r.new)), el("span", "muted", "by " + r.who)));
      const out = [way];
      if (log) out.push(el("div", "ru-log", el("p", "ru-head", el("code", null, "care.limit_changes"), " · " + NUMBER.format(log.count) + (log.count === 1 ? " line" : " lines") + (log.count > log.last.length ? ", the newest " + log.last.length : "")),
        lines.length ? el("ul", "ru-lines", ...lines) : el("p", "muted small", "No line yet. Change a limit, and come back.")));
      out.push(off ? told("A trigger is switched off", true, "`" + off.name + "` doesn't run. `ALTER TABLE care.limits ENABLE TRIGGER " + off.name + ";` switches it on.")
        : !after.length && !before.length ? told("No trace", true, "Everybody with a password can change a limit, and nobody will know.")
          : !before.length ? told("Every change leaves a trace now", false, "You can see afterwards who did it. Nobody is stopped yet: that needs a trigger before the table, in step 3.")
            : !after.length ? told("There's a rule, but no log", true, "The trigger with `AFTER UPDATE` is missing.")
              : told("Everybody has to pass here", false, "It doesn't matter where the change comes from. The rule is checked first, and then the log gets its line."));
      return out;
    }

    function report(p) {
      const r = p.report, out = [], late = r.days.filter((d) => d.now !== (d.kept || 0));
      const head = el("li", "ru-row ru-first", el("span", null, "day"), el("span", null, "deposits now"), el("span", null, "the report"), el("span"));
      const rows = r.days.map((d) => {
        const ok = d.now === (d.kept || 0);
        const row = el("li", "ru-row" + (ok ? "" : " bad"), el("span", null, day(d.day)), el("b", null, euros(d.now)), el("b", null, d.kept === null ? "nothing" : euros(d.kept)), ICON(ok ? "check" : "x"));
        return row;
      });
      out.push(el("ul", "ru-days", head, ...rows));
      out.push(!r.kind ? told("There's no report yet", true, "`care.limit_report` isn't there.")
        : r.note ? told("The report has no numbers", true, r.note)
          : r.kind !== "m" ? told("This one isn't stored", true, "`care.limit_report` is " + (r.kind === "v" ? "a normal view: it runs the whole query again each time." : "a table: nobody can refresh it.") + " Drop it, and write `CREATE MATERIALIZED VIEW`.")
            : late.length ? told("The report is older than the deposits", true, "It still says what was true when it was made. `REFRESH` brings it up to date.")
              : r.unique ? told("Both say the same", false, "And with the unique index, people can go on reading during a `REFRESH … CONCURRENTLY`.")
                : told("Both say the same", false, "Until the next deposit arrives."));
      return out;
    }

    box.follow = (load) => live(box, async () => {
      let p;
      try { p = await load(); } catch (e) { p = { error: e.message }; }
      const now = JSON.stringify(p);
      if (now === last) return;
      last = now;
      if (p.error) { const bad = el("p", "tl-note bad"); bad.append(ICON("x"), el("span", null, ...text(p.error))); box.replaceChildren(bad, el("p", "muted small", "The picture looks again whenever you come back to this page.")); return; }
      box.replaceChildren(...(mode === "report" ? report(p) : watch(p)));
    });
    return box;
  }

  // ------------------------------------------------------------ ```lineage: who reads what in the player's dbt project (8.L), from the app's tables to the people.
  // "map": what the last dbt build did, and a click on a table shows what stands before and behind it. "ask": what happens if Sam changes a column
  function lineage(n, mode) {
    const box = el("div", "tl ln ln-" + n + (mode === "ask" ? " ln-ask" : ""), el("p", "muted small", mode === "ask" ? "The game builds your models in memory, once for every column. That takes some seconds …" : "The game reads dbt's map …"));
    const text = (s) => s.split("`").map((part, i) => i % 2 ? el("code", null, part) : part);
    const list = (all) => all.length < 2 ? all.join("") : all.slice(0, -1).join(", ") + " and " + all.at(-1);
    const NS = "http://www.w3.org/2000/svg";
    let last = "";

    // The tables in layers, from left to right (on a phone from top to bottom), and lines between them. press(name): only then the boxes are buttons
    function map(p, press) {
      const boxes = {}, who = {};
      for (const [name, t] of Object.entries(p.tables)) {
        const b = boxes[name] = el(press ? "button" : "div", "ln-box ln-" + t.kind, erMono(name), el("small"));
        if (press) { b.type = "button"; b.addEventListener("click", () => press(name)); }
      }
      for (const x of p.people) {
        const face = el("span", x.face ? "face" : "ln-noface");
        if (x.face) face.innerHTML = ART.face(x.face); else face.append(ICON("help"));
        who[x.id] = el("div", "ln-who", face, el("strong", null, x.owner), el("small", null, ...erParts(x.label)), el("span", "ln-feel"));
      }
      const people = p.people.length ? p.people.map((x) => who[x.id]) : [el("div", "ln-who ln-nobody", el("span", "ln-noface", ICON("help")), el("small", null, "Who reads these tables? dbt doesn't know."))];
      // "→dim_players" isn't a table. It keeps a place free for a line that goes on to a later layer
      const lanes = {}, layerOf = {};
      const layers = p.layers.map((names, i) => el("div", "ln-layer", ...names.map((t) => {
        layerOf[t] = i;
        if (boxes[t]) return boxes[t];
        const lane = el("span", "ln-lane");
        (lanes[t.slice(1)] ||= []).push([i, lane]);
        return lane;
      })));
      const svg = document.createElementNS(NS, "svg"), wrap = el("div", "ln-map", svg, ...layers, el("div", "ln-layer ln-people", ...people));
      svg.setAttribute("aria-hidden", "true");
      const links = [...Object.entries(p.tables).map(([to, t]) => [to, t.reads, boxes[to], layerOf[to]]), ...p.people.map((x) => [x.id, x.reads, who[x.id], p.layers.length])]
        .flatMap(([to, reads, b, end]) => reads.filter((r) => boxes[r]).map((from) => ({ from, to, a: boxes[from], b, line: document.createElementNS(NS, "path"), way: (lanes[from] || []).filter(([i]) => i < end).map(([, lane]) => lane) })));
      svg.append(...links.map((l) => l.line));
      function draw() {
        const area = wrap.getBoundingClientRect(), down = getComputedStyle(wrap).flexDirection === "column";
        if (!area.width) return;
        svg.setAttribute("viewBox", "0 0 " + area.width + " " + area.height);
        const spot = (node) => { const r = node.getBoundingClientRect(), x = (r.left + r.right) / 2 - area.left, y = (r.top + r.bottom) / 2 - area.top; return down ? { in: [x, r.top - area.top], out: [x, r.bottom - area.top] } : { in: [r.left - area.left, y], out: [r.right - area.left, y] }; };
        for (const l of links) {
          const way = [spot(l.a), ...(down ? [] : l.way.map(spot)), spot(l.b)];
          l.line.setAttribute("d", "M" + way[0].out.join(" ") + way.slice(1).map((next, i) => {
            const [x1, y1] = way[i].out, [x2, y2] = next.in, m = down ? (y1 + y2) / 2 : (x1 + x2) / 2;
            return "C" + (down ? [x1, m, x2, m] : [m, y1, m, y2]).concat(x2, y2).join(" ") + (i < way.length - 2 ? "L" + next.out.join(" ") : "");
          }).join(""));
        }
      }
      const eyes = new ResizeObserver(draw);
      for (const b of [wrap, ...Object.values(boxes), ...Object.values(who)]) eyes.observe(b);          // a box gets a second line, and its neighbours move
      const FEEL = { fine: ["check", "all fine"], old: ["clock", "old numbers"], other: ["x", "other values"] };
      return {
        el: wrap,
        // r.states: {table: error, skipped, other or good}, r.columns: which ones are different, r.guards: here a test said no, r.people: fine, old or other
        paint(r) {
          for (const [name, b] of Object.entries(boxes)) {
            const s = r.states[name] || "", cols = r.columns && r.columns[name], guard = r.guards.includes(name);
            b.dataset.state = s;
            b.lastChild.replaceChildren(...(s === "error" ? ["can't be built"] : s === "skipped" ? ["left out, old rows"] : cols ? [el(r.how === "gone" ? "s" : "span", null, ...erParts(cols.join(", ")))] : []));
            b.classList.toggle("ln-from", !!cols && !s);
            b.classList.toggle("ln-guard", guard);
            if (guard) b.lastChild.append(el("span", "ln-shield", ICON("shield"), "a test says no"));
          }
          for (const x of p.people) {
            const s = r.people[x.id], [icon, says] = FEEL[s];
            who[x.id].dataset.state = s;
            who[x.id].lastChild.replaceChildren(ICON(icon), says);
          }
          for (const l of links) {
            const a = r.states[l.from] || (r.columns && r.columns[l.from] ? "from" : ""), b = l.b.dataset.state;
            l.line.setAttribute("class", "ln-line" + (["error", "skipped", "old"].includes(b) && a && a !== "good" ? " ln-cut" : b === "other" && a && a !== "good" ? " ln-wet" : ""));
          }
        },
        // Only these are bright. null: all of them
        light(names) {
          for (const [name, b] of Object.entries({ ...boxes, ...who })) b.classList.toggle("ln-dim", !!names && !names.has(name));
          for (const l of links) l.line.classList.toggle("ln-off", !!names && !(names.has(l.from) && names.has(l.to)));
        },
        boxes,
      };
    }

    // ---- the map, with the last build
    function build(p) {
      const reads = Object.fromEntries([...Object.entries(p.tables).map(([k, t]) => [k, t.reads]), ...p.people.map((x) => [x.id, x.reads])]);
      const follow = (name, next) => { const out = new Set(), todo = [name]; while (todo.length) for (const x of next(todo.shift())) if (!out.has(x)) { out.add(x); todo.push(x); } return out; };
      const tip = el("p", "ln-tip"), hello = "Click a table, and you see what stands before and behind it.";
      let at = "";
      tip.setAttribute("aria-live", "polite");
      const m = map(p, (name) => {
        at = at === name ? "" : name;
        for (const [k, b] of Object.entries(m.boxes)) b.setAttribute("aria-pressed", String(k === at));
        if (!at) { m.light(null); tip.textContent = hello; return; }
        const front = follow(name, (x) => reads[x] || []), back = follow(name, (x) => Object.keys(reads).filter((k) => reads[k].includes(x)));
        const tables = [...back].filter((x) => p.tables[x]), owners = [...new Set(p.people.filter((x) => back.has(x.id)).map((x) => x.owner))];
        m.light(new Set([name, ...front, ...back]));
        tip.replaceChildren("Behind ", el("code", null, name), ": " + (tables.length ? tables.length + (tables.length === 1 ? " table" : " tables") : "no table") + (owners.length ? ", and " + list(owners) : p.people.length ? ", and nobody at the end" : "") + ". ",
          front.size ? "Before it: " + front.size + (front.size === 1 ? " table." : " tables.") : "It comes from the app.");
      });
      const b = p.build, head = el("p", "tl-name"), sum = el("strong", "pg-sum"), note = el("p", "tl-note"), say = el("div", "pg-say", sum, note);
      tip.textContent = hello;
      say.setAttribute("aria-live", "polite");
      if (b) {
        head.append("Your last ", el("code", null, "dbt build"), ", " + CLOCK.format(b.at * 1000) + ", target ", el("code", null, b.target));
        m.paint(b);
        sum.textContent = b.says.title;
        verdict(note, { bad: b.says.bad, note: b.says.text });
      } else {
        head.append("Your tables, from left to right");
        m.paint({ states: {}, guards: [], people: Object.fromEntries(p.people.map((x) => [x.id, "fine"])) });
      }
      const lost = p.people.filter((x) => !x.reads.length);
      const odd = lost.length ? el("p", "tl-note bad", ICON("x"), el("span", null, ...text("dbt doesn't know what " + list(lost.map((x) => "`" + x.id + "`")) + (lost.length === 1 ? " reads" : " read") + ". Under `depends_on:`, every table needs its `ref('…')`."))) : null;
      return [el("div", "ln-head", head, tip), m.el, b ? say : null, odd].filter(Boolean);
    }

    // ---- one column that changes
    const KIND = { silent: ["silent", "x"], caught: ["a test says no", "shield"], loud: ["tables stop", "x"], nobody: ["nobody notices", "check"] };
    function ask(p) {
      const m = map(p), sum = el("strong", "pg-sum"), note = el("p", "tl-note"), say = el("div", "pg-say", sum, note);
      say.setAttribute("aria-live", "polite");
      const result = (r, how) => { m.paint({ ...r, how }); sum.textContent = r.says.title; verdict(note, { bad: r.says.bad, note: r.says.text }); };
      const all = p.apps.flatMap((a) => a.columns.map((c) => ({ ...c, table: a.name })));
      const chips = all.map((c) => { const b = el("button", "ln-chip", el("i"), c.name); b.type = "button"; b.addEventListener("click", () => { at = c; any(); }); return b; });
      const keys = el("div", "ln-keys");
      const silent = all.filter((c) => c.other && c.other.says.kind === "silent");
      let how = "other", at = silent.find((c) => c.name === "payout") || silent[0] || all[0];
      function any() {
        const count = {};
        all.forEach((c, i) => {
          const kind = c[how] ? c[how].says.kind : "nobody";
          count[kind] = (count[kind] || 0) + 1;
          chips[i].dataset.kind = kind;
          chips[i].setAttribute("aria-pressed", String(c === at));
        });
        keys.replaceChildren(...Object.keys(KIND).filter((k) => count[k]).map((k) => { const s = el("span", "ln-key", el("i"), KIND[k][0] + ": ", el("b", null, String(count[k]))); s.dataset.kind = k; return s; }));
        result(at[how] || { states: {}, columns: {}, guards: [], people: Object.fromEntries(p.people.map((x) => [x.id, "fine"])), says: { title: "Nothing to try", bad: false, text: "The game has no other values for this type of column." } }, how);
      }
      const panel = el("div", "ln-any");
      panel.hidden = true;                // choose() presses its first button at once, so this has to be here before it
      panel.append(choose([{ name: "It gets other values" }, { name: "It's gone, or has a new name" }], (i) => { how = i ? "gone" : "other"; if (!panel.hidden) any(); }),
        el("div", "ln-apps", ...p.apps.map((a) => { const card = el("div", "ln-app", el("strong", null, a.name), el("div", "ln-chips", ...chips.filter((_, i) => all[i].table === a.name))); card.style.setProperty("--n", a.columns.length); return card; })), keys);
      const pick = choose([...p.sam.map((s) => ({ name: s.label })), { name: "Any column" }], (i) => { panel.hidden = i < p.sam.length; if (panel.hidden) result(p.sam[i], p.sam[i].how); else any(); });
      return [pick, panel, say, m.el];
    }

    box.follow = (load) => live(box, async () => {
      let p;
      try { p = await load(); } catch (e) { p = { error: e.message }; }
      const now = JSON.stringify(p);
      if (now === last) return;
      last = now;
      if (p.error) { box.replaceChildren(el("p", "tl-note bad", ICON("x"), el("span", null, ...text(p.error))), el("p", "muted small", "The picture looks again whenever you come back to this page.")); return; }
      box.replaceChildren(...(mode === "ask" ? ask(p) : build(p)));
    });
    return box;
  }

  // ------------------------------------------------------------ ```locks: every window that works in the player's database, and who waits for whom.
  // The guide has this picture several times. Only the ones on the screen ask, about once in a second, because things change while the player types elsewhere.
  function locks(n) {
    const wait = el("p", "muted small", "The game looks into your database …"), box = el("div", "tl lk lk-" + n, wait);
    const list = el("ol", "lk-list"), people = el("div", "lk-people"), sum = el("strong", "pg-sum"), note = el("p", "tl-note"), say = el("div", "pg-say", sum, note);
    say.setAttribute("aria-live", "polite");
    let said = "", drawn = "", money = {}, timer = 0, busy = false;
    const euros = (x) => "€" + x.toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
    const words = (text) => text.split("`").map((part, i) => i % 2 ? el("code", null, part) : part);
    const long = (s) => s < 60 ? s + " s" : Math.floor(s / 60) + " min " + s % 60 + " s";

    function card(s, all) {
      const names = s.waits.map((pid) => (all.find((o) => o.pid === pid) || {}).name).filter(Boolean), held = all.filter((o) => o.waits.includes(s.pid)).length;
      const kind = names.length ? "wait" : s.state.includes("aborted") ? "broken" : s.state.startsWith("idle in") ? "open" : s.state === "active" ? "busy" : "idle";
      const text = { wait: "waits for " + names.join(" and "), broken: "broken transaction", open: "open transaction", busy: "is working", idle: "nothing open" }[kind];
      const clock = el("span", "lk-clock", kind === "idle" ? "" : long(s.seconds));
      const row = el("li", "lk-win lk-" + kind, el("div", "lk-head", ICON("terminal"), el("strong", null, s.name), el("span", "lk-state", text), clock),
        s.query ? el("code", "lk-query", s.query) : null,
        s.holds.length || s.wants || held ? el("div", "lk-chips", ...s.holds.map((h) => el("span", "lk-chip", ...words(h))), s.wants ? el("span", "lk-chip lk-wants", ...words(s.wants)) : null,
          held ? el("span", "lk-chip lk-guilty", "holds " + held + " up") : null) : null);
      row.style.setProperty("--deep", Math.min(s.depth, 3));
      if (s.depth) row.classList.add("lk-under");
      row.clock = clock;
      return row;
    }

    box.follow = (load) => {
      const look = async () => {
        if (busy) return;
        busy = true;
        let got;
        try { got = await load(); } catch (e) { got = { error: e.message }; } finally { busy = false; }
        if (got.error) {
          if (said !== got.error) { said = got.error; drawn = ""; wait.textContent = got.error; box.replaceChildren(wait); }
          return;
        }
        if (!list.isConnected || wait.isConnected) box.replaceChildren(el("div", "lk-top", el("p", "tl-name", "Your database at this moment"), people), list, say);
        const mark = JSON.stringify(got.sessions.map((s) => ({ ...s, seconds: 0 })));
        if (mark !== drawn) { drawn = mark; list.replaceChildren(...got.sessions.map((s) => card(s, got.sessions))); }
        else got.sessions.forEach((s, i) => { if (list.children[i].clock.textContent) list.children[i].clock.textContent = long(s.seconds); });
        const now = Object.fromEntries(got.wallets.map((w) => [w.owner, w.balance]));
        if (JSON.stringify(now) !== JSON.stringify(money) || !people.children.length) {
          people.replaceChildren(...got.wallets.map((w) => el("span", "lk-purse" + (w.owner in money && money[w.owner] !== w.balance ? " lk-new" : ""), el("small", null, w.owner[0].toUpperCase() + w.owner.slice(1)), el("b", null, euros(w.balance)))));
          people.title = "What everybody sees. Changes in an open transaction aren't here yet.";
          money = now;
        }
        if (said !== got.says.title + got.says.text) {
          said = got.says.title + got.says.text;
          sum.textContent = got.says.title;
          verdict(note, { bad: got.says.bad, note: got.says.text });
        }
      };
      const seen = () => { const r = box.getBoundingClientRect(); return r.bottom > 0 && r.top < innerHeight; };
      live(box, () => {
        clearInterval(timer);
        timer = setInterval(() => { if (!box.isConnected) clearInterval(timer); else if (document.visibilityState === "visible" && seen()) look(); }, 1200);
        look();
      });
    };
    return box;
  }

  // ------------------------------------------------------------ ```streaks: the days on which five players played, and under them the streaks that the
  // player's own files find. A streak of seven days brings a bonus
  function streaks() {
    const wait = el("p", "muted small", "The game reads your files …"), box = el("div", "tl st", wait);
    const NAMES = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
    const list = (all) => all.length < 2 ? all.join("") : all.slice(0, -1).join(", ") + " and " + all.at(-1);
    let last = "";
    function lane(p, mine, own, days, say) {
      const row = el("div", "st-row"), plays = new Set(p.real), has = mine && new Set(mine);
      const lost = has ? p.real.filter((d) => !has.has(d)) : [], more = has ? mine.filter((d) => !plays.has(d)) : [];
      days.forEach((_, i) => {
        const cell = el("i", "st-day" + (plays.has(i) ? " st-on" : "") + (lost.includes(i) ? " st-lost" : more.includes(i) ? " st-more" : ""));
        cell.style.gridColumn = i + 1;
        cell.title = say(i) + ": " + (plays.has(i) ? "played" : "no bet") + (lost.includes(i) ? ", but not in your file" : more.includes(i) ? ", but there's a day in your file" : "");
        row.append(cell);
      });
      const right = p.streaks.map((s) => s.join()), same = own ? JSON.stringify(own) === JSON.stringify(p.streaks) : !lost.length && !more.length;
      (own || []).filter(([a, b]) => b >= 0 && a < days.length && b >= a).slice(0, 23).forEach(([a, b, n], i) => {
        const bar = el("span", "st-run" + (n >= 7 ? " st-prize" : "") + (right.includes([a, b, n].join()) ? "" : " st-wrong"), String(n));
        bar.style.gridColumn = Math.max(a, 0) + 1 + " / " + (Math.min(b, days.length - 1) + 2);
        bar.style.animationDelay = i * 110 + "ms";
        bar.title = say(Math.max(a, 0)) + " to " + say(Math.min(b, days.length - 1)) + ": " + n + (n === 1 ? " day" : " days");
        row.append(bar);
      });
      const best = own && own.length ? Math.max(...own.map((s) => s[2])) : 0;
      const says = !has ? el("span", "vi-n") : el("span", "vi-n" + (same ? "" : " bad"), ICON(same ? "check" : "x"), !own ? (same ? "right" : lost.length + more.length + " wrong") : best >= 7 ? "bonus" : "no bonus");
      const out = el("div", "st-lane", el("span", "st-who", el("strong", null, String(p.player)), el("small", null, p.country)), row, says);
      out.setAttribute("role", "listitem");
      return { row: out, same, lost: lost.length, more: more.length, player: p.player };
    }
    box.follow = (load) => live(box, async () => {
      let got;
      try { got = await load(); } catch (e) { if (!last) wait.textContent = e.message; return; }
      const mark = JSON.stringify([got.mine, got.streaks, got.error]);
      if (mark === last) return;
      last = mark;
      const say = (i) => { const [, m, d] = got.days[i].split("-"); return +d + " " + NAMES[m - 1]; };
      const lanes = got.players.map((p) => lane(p, got.mine && got.mine[p.player], got.streaks && got.streaks[p.player], got.days, say));
      const all = el("div", "st-lanes" + (got.streaks ? " st-runs" : ""), ...lanes.map((l) => l.row)), axis = el("div", "st-axis"), row = el("div", "st-row");
      all.setAttribute("role", "list");
      for (let i = 0; i < got.days.length; i += 7) { const s = el("span", null, say(i)); s.style.gridColumn = i + 1; row.append(s); }
      const back = el("span", "st-back", "clocks go back"), at = got.days.indexOf("2026-10-25");
      back.style.gridColumn = at + 1;
      row.append(back);
      axis.append(row);
      const wrong = lanes.filter((l) => !l.same), off = lanes.filter((l) => l.lost || l.more);
      const sum = el("strong", "pg-sum"), note = el("p", "tl-note"), words = el("div", "pg-say", sum, note);
      words.setAttribute("aria-live", "polite");
      const soon = (file, what) => { note.className = "muted small"; note.append("As soon as ", el("code", null, file), " runs, " + what); };
      if (got.error) {
        sum.textContent = "Your file doesn't run yet";
        verdict(note, { bad: true, note: (got.error.file ? "`" + got.error.file + "`: " : "") + got.error.text });
      } else if (!got.mine) {
        sum.textContent = "Who has played seven days in a row?";
        soon("sql/4.S_days.sql", "you see here which days it finds.");
      } else if (off.length) {
        sum.textContent = "Not every day is right yet";
        const who = "player" + (off.length > 1 ? "s " : " ") + list(off.map((l) => l.player));
        verdict(note, { bad: true, note: "Your days are different for " + who + ". " + (off.every((l) => l.player === 2077 || l.player === 2188) ? "They played late in the evening, after the clocks had gone back." : "They played after midnight, and somewhere else it was still the day before.") });
      } else if (!got.streaks) {
        sum.textContent = "Every day is right";
        soon("sql/4.S_streaks.sql", "your streaks appear under the squares.");
      } else {
        sum.textContent = wrong.length ? (wrong.length === 5 ? "The streaks aren't right yet" : "Not every streak is right yet") : "All streaks are right";
        verdict(note, wrong.length === 5 ? { bad: true, note: "All days of a streak need the same `island`. Do the numbers start again for every player (`PARTITION BY player_id`), and do you take them away from the day?" }
          : wrong.length ? { bad: true, note: "Look at " + (wrong.length > 1 ? "players " : "player ") + list(wrong.map((l) => l.player)) + ". A streak should be exactly as long as its row of filled squares." }
          : { bad: false, note: "Four of these five players get a bonus. For the old job, player 2041 never had more than two days in a row." });
      }
      const keys = el("div", "vi-keys", el("span", null, el("i", "st-day st-on"), "a day with a bet"), lanes.some((l) => l.lost) ? el("span", null, el("i", "st-day st-on st-lost"), "not in your file") : null,
        lanes.some((l) => l.more) ? el("span", null, el("i", "st-day st-more"), "only in your file") : null, got.streaks && el("span", null, el("i", "st-run st-prize"), "seven days or more"));
      box.replaceChildren(el("p", "tl-name", "Five players, on their own calendar"), el("div", "st-plot", all, axis), keys, words);
    });
    return box;
  }

  // ------------------------------------------------------------ ```forget: what every copy still says about one player. What the script has deleted becomes a black bar
  function forget(who) {
    const wait = el("p", "muted small", "The game looks into the copies …"), box = el("div", "tl fg fg-" + who, wait);
    const LOOK = { app: "database", raw: "building", mart: "trophy", lake: "waves", tickets: "ticket", newsletter: "file", ad_partner: "file" };
    let last = "", before = {};
    const word = ([text, kind]) => {
      if (kind !== "gone") return el("span", kind ? "fg-" + kind : null, text);
      const bar = el("span", "fg-bar");
      bar.style.setProperty("--n", Math.max(3, Math.min(text.length, 30)));
      bar.setAttribute("role", "img");
      bar.setAttribute("aria-label", "deleted");
      return bar;
    };
    function card(p, name) {
      const clean = !p.error && !p.left, fresh = clean && before[p.id] > 0;
      const state = el("span", "fg-state", ...(p.error ? [ICON("x"), "can't be read"] : clean ? [ICON("check"), "clean"] : [ICON("eye"), "knows " + name]));
      const head = el("div", "fg-head", ICON(LOOK[p.id]), el("span", "fg-name", el("small", null, p.where), el("b", null, p.what)), state);
      const lines = (p.lines || []).map((line) => el("p", p.id === "tickets" ? "fg-line fg-text" : "fg-line", ...line.map(word)));
      return el("div", "fg-card " + (p.error ? "fg-broken" : clean ? "fg-clean" : "fg-knows") + (fresh ? " fg-fresh" : "") + " fg-at-" + p.id, head, ...lines);
    }
    box.follow = (load) => live(box, async () => {
      let got;
      try { got = await load(); } catch (e) { if (!last) wait.textContent = e.message; return; }
      if (got.busy) setTimeout(() => { if (box.isConnected) box.dispatchEvent(new Event("look")); }, 1700);       // the script is writing just now
      if (got.ready && !got.people) return;
      const p = got.ready && got.people[who], on = p && got.listed.includes(+who), mark = JSON.stringify([p, on]);
      if (mark === last) return;
      last = mark;
      if (!p) { box.replaceChildren(el("p", "muted small", "As soon as the copies from step 1 are there, you see here what they say.")); return; }
      const sum = el("strong", "pg-sum", p.title), note = el("p", "tl-note"), words = el("div", "pg-say", sum, note);
      words.setAttribute("aria-live", "polite");
      if (p.bad === null) { note.className = "muted small"; note.append(...p.note.split("`").map((part, i) => i % 2 ? el("code", null, part) : part)); } else verdict(note, { bad: p.bad, note: p.note });
      const [app, ...copies] = p.places.map((x) => card(x, p.name));
      const backup = el("div", "fg-card fg-backup", el("div", "fg-head", ICON("lock"), el("span", "fg-name", el("small", null, "Backup"), el("b", null, "app_2026-12-01.duckdb")),
        el("span", "fg-state", ...(on ? [ICON("shield"), "on your list"] : ["stays as it is"]))));
      box.replaceChildren(el("p", "tl-name", "What each place says about " + p.name + ", player " + who), app, el("div", "fg-copies", ...copies, backup), words);
      before = Object.fromEntries(p.places.map((x) => [x.id, x.left]));
    });
    box.addEventListener("look", () => box.again());
    return box;
  }

  // ------------------------------------------------------------ ```invites: who invited whom, with the levels and circles of the player's files ("tree"),
  // and who shares a device, coloured by the player's groups ("groups")
  function invites(kind) {
    const wait = el("p", "muted small", "The game reads your files …"), box = el("div", "tl iv iv-" + kind, wait);
    const TREE = { 2201: [150, 26], 2202: [92, 80], 2203: [212, 80], 2204: [46, 136], 2205: [132, 136], 2206: [212, 136], 2207: [46, 192], 2208: [46, 248] };
    const ROUND = { 2301: [66, 42], 2302: [158, 42], 2303: [112, 118], 2304: [222, 104], 2305: [222, 184], 2310: [66, 204] };
    const DEVICE = {
      2401: [36, 62], 2402: [90, 26], 2403: [126, 134], 2404: [208, 74], 2405: [300, 34], 2406: [302, 112], 2407: [236, 172], 2408: [140, 206],
      2501: [212, 246], 2502: [274, 262], 2503: [284, 322], 2504: [132, 300], 2505: [214, 366], 2601: [46, 306],
      "dev-1c40": [88, 84], "dev-2e91": [168, 106], "dev-77d3": [262, 70], "dev-90fa": [276, 154], "dev-c6b8": [190, 196], "dev-a312": [212, 308], "dev-5ba7": [104, 246],
    };
    const NS = "http://www.w3.org/2000/svg", R = 18;
    const draw = (name, attrs, ...inside) => { const n = document.createElementNS(NS, name); Object.entries(attrs).forEach(([k, v]) => n.setAttribute(k, v)); n.append(...inside); return n; };
    const list = (all) => all.length < 2 ? all.join("") : all.slice(0, -1).join(", ") + " and " + all.at(-1);
    const plot = (w, h, title, ...inside) => draw("svg", { viewBox: "0 0 " + w + " " + h, role: "img", "aria-label": title }, ...inside);
    // A line from one circle to the next one, with its point at the edge
    function arrow([x1, y1], [x2, y2], cls) {
      const far = Math.hypot(x2 - x1, y2 - y1), ux = (x2 - x1) / far, uy = (y2 - y1) / far, x = x2 - ux * (R + 3), y = y2 - uy * (R + 3);
      return draw("path", { class: "iv-line " + cls, d: "M" + (x1 + ux * R) + " " + (y1 + uy * R) + "L" + x + " " + y + "M" + (x - ux * 7 - uy * 5) + " " + (y - uy * 7 + ux * 5) + "L" + x + " " + y + "L" + (x - ux * 7 + uy * 5) + " " + (y - uy * 7 - ux * 5) });
    }
    function node([x, y], inside, name, cls, tip) {
      const g = draw("g", { class: "iv-node " + cls }, draw("circle", { cx: x, cy: y, r: R }), draw("text", { x, y: y + 5 }, inside));
      if (name) g.append(name === "2301" ? draw("text", { class: "iv-id iv-left", x: x - R - 5, y: y + 4 }, name) : draw("text", { class: "iv-id", x: x + R + 5, y: y + 4 }, name));
      g.append(draw("title", {}, tip));
      return g;
    }
    const soon = (note, file, what) => { note.className = "muted small"; note.append("As soon as ", el("code", null, file), " runs, " + what); };

    function trees(got, sum, note) {
      const tree = got.tree.mine, circles = got.circles.mine, right = got.right;
      const level = (p) => tree && (tree[p] || []).join("/"), bad = [], astray = [], known = tree || circles;
      const parts = [TREE, ROUND].map((places) => {
        const lines = [], nodes = [];
        Object.keys(places).forEach((p) => {
          const by = got.by[p], inTree = places === TREE, wrong = tree && level(p) !== (inTree ? String(right.tree[p]) : "");
          const mine = circles && circles[p] && circles[p].length > 0, should = p in right.circles, off = circles && (mine !== should || (mine && circles[p].join() !== String(right.circles[p])));
          if (wrong) bad.push(p);
          if (off) astray.push(p);
          const same = mine && circles[by] && circles[by].length > 0;
          if (by && String(by) !== p) lines.push(arrow(places[by], places[p], same ? "iv-round" : ""));
          else if (by) lines.push(draw("path", { class: "iv-line" + (mine ? " iv-round" : ""), d: "M" + (places[p][0] - 8) + " " + (places[p][1] - 17) + "c-16 -34 32 -34 17 -4m-7.5 -4l7 5l5.5 -7" }));
          nodes.push(node(places[p], tree ? level(p) || "–" : "?", p, (wrong || off ? "iv-bad " : "") + (mine ? "iv-in" : tree && level(p) ? "iv-has" : ""),
            "Player " + p + (by ? ", invited by " + (String(by) === p ? "themself" : by) : ", came without a code") + (tree ? level(p) ? ", level " + level(p) : ", not in your tree" : "") + (mine ? ", in a circle" : "")));
        });
        const own = places === TREE;
        return el("figure", null, plot(280, own ? 272 : 240, own ? "Eight players in a tree, from 2201 down to 2208" : "Six players who aren't in a tree: three in a circle, two below them, and one who has invited themself", ...lines, ...nodes),
          el("figcaption", null, own ? "The tree of 2201" : "Players without a tree"));
      });
      const error = got.tree.error ? got.tree : got.circles.error ? got.circles : null;
      if (error) {
        sum.textContent = "Your file doesn't run yet";
        verdict(note, { bad: true, note: (error.file ? "`" + error.file + "`: " : "") + error.error });
      } else if (!known) {
        sum.textContent = "Who is on which level?";
        soon(note, got.tree.file, "the levels appear in the circles.");
      } else if (bad.length) {
        sum.textContent = "Not every level is right yet";
        verdict(note, { bad: true, note: "Look at " + (bad.length > 1 ? "players " : "player ") + list(bad) + ". The level says how many steps somebody is below the top. The six players on the right can't have one." });
      } else if (!circles) {
        sum.textContent = "The tree is right";
        soon(note, got.circles.file, "you see here who is in a circle. The six players on the right have no level, because no top is above them.");
      } else if (astray.length) {
        sum.textContent = "The circles aren't right yet";
        const more = astray.filter((p) => !(p in right.circles));
        verdict(note, { bad: true, note: more.length ? (more.length > 1 ? "Players " : "Player ") + list(more) + (more.length > 1 ? " don't" : " doesn't") + " come back to themselves, so they aren't part of a circle."
          : (astray.length > 1 ? "Players " : "Player ") + list(astray) + (astray.length > 1 ? " are" : " is") + " in a circle, but your view doesn't say it like that. `circle` should be the smallest number in it." });
      } else {
        sum.textContent = "Two circles found";
        verdict(note, { bad: false, note: "2301, 2302 and 2303 have invited each other, and 2310 has used their own code. 2304 and 2305 aren't in a circle. They only hang below one." });
      }
      return el("div", "iv-pair", ...parts);
    }

    function devices(got, sum, note) {
      const mine = got.groups.mine, right = got.right.groups, people = Object.keys(DEVICE).filter((p) => p in right);
      const of = (p) => mine && mine[p].length ? mine[p].join("/") : p;
      const sizes = {}, colour = {};
      people.forEach((p) => { sizes[of(p)] = (sizes[of(p)] || 0) + 1; });
      Object.keys(sizes).filter((g) => sizes[g] > 1).forEach((g, i) => { colour[g] = i % 6 + 1; });
      const cls = (p) => mine && colour[of(p)] ? "iv-g" + colour[of(p)] : "";
      const together = (them) => !mine || new Set(them.map(of)).size === 1;
      const lines = Object.entries(got.devices).flatMap(([d, them]) => them.map((p) => {
        const [x1, y1] = DEVICE[d], [x2, y2] = DEVICE[p];
        return draw("path", { class: "iv-line " + (together(them) ? cls(p) : "iv-cut"), d: "M" + x1 + " " + y1 + "L" + x2 + " " + y2 });
      }));
      const phones = Object.entries(got.devices).map(([d, them]) => {
        const [x, y] = DEVICE[d], big = d === got.tablet || them.length > 4;
        const [w, h] = big ? [26, 20] : [13, 21];
        const g = draw("g", { class: "iv-dev " + (together(them) ? cls(them[0]) : "iv-cut") }, draw("rect", { x: x - w / 2, y: y - h / 2, width: w, height: h, rx: 4 }), draw("title", {}, d + ", used by " + list(them) + (d === got.tablet ? " and 48 others" : "")));
        if (d === got.tablet) g.append(draw("text", { class: "iv-id iv-left", x: x - 19, y: y + 4 }, "tablet in a bar"));
        return g;
      });
      const nodes = people.map((p) => node(DEVICE[p], p, "", cls(p) + (mine && !cls(p) ? " iv-alone" : ""), "Player " + p + (mine ? cls(p) ? ", in group " + of(p) : ", alone" : "")));
      const same = (a, b) => people.every((p) => people.every((q) => (a(p) === a(q)) === (b(p) === b(q))));
      if (got.groups.error) {
        sum.textContent = "Your file doesn't run yet";
        verdict(note, { bad: true, note: "`" + got.groups.file + "`: " + got.groups.error });
      } else if (!mine) {
        sum.textContent = "Who belongs together?";
        soon(note, got.groups.file, "every group gets its own colour.");
      } else if (Object.keys(sizes).length === 1) {
        sum.textContent = "They're all in one group";
        verdict(note, { bad: true, note: "The tablet in the bar connects two groups that have nothing to do with each other. Leave out devices with more than 10 players." });
      } else if (same(of, (p) => String(right[p]))) {
        sum.textContent = "Two groups, and a guest of the bar";
        verdict(note, { bad: false, note: "Eight accounts on five phones, and five players on one tablet at home. The tablet in the bar doesn't connect anybody any more." });
      } else {
        sum.textContent = "The groups aren't right yet";
        verdict(note, { bad: true, note: "Players who are connected by the phones should have the same colour, also over several steps." });
      }
      return el("div", "iv-one", plot(334, 392, "Fourteen players and the seven devices that they share", ...lines, ...phones, ...nodes));
    }

    box.follow = (load) => live(box, async () => {
      let got;
      try { got = await load(); } catch (e) { if (!last) wait.textContent = e.message; return; }
      const mark = JSON.stringify(got);
      if (mark === last) return;
      last = mark;
      const sum = el("strong", "pg-sum"), note = el("p", "tl-note"), words = el("div", "pg-say", sum, note);
      words.setAttribute("aria-live", "polite");
      const groups = kind === "groups", picture = (groups ? devices : trees)(got, sum, note);
      const key = (cls, text) => el("span", null, el("i", "iv-key " + cls), text);
      box.replaceChildren(el("p", "tl-name", groups ? "Who shares a device with whom?" : "An arrow goes from a player to the friend who was invited"), picture,
        el("div", "vi-keys", ...(groups ? [key("", "a player"), key("iv-phone", "a phone or a tablet")] : [key("iv-has", "the level in your tree"), key("iv-in", "in a circle")])), words);
    });
    let last = "";
    return box;
  }

  // ------------------------------------------------------------ ```abtest: "balance": the two halves of a test on a pair of scales, in the first report and in the
  // player's files. "shuffle": the player's results, dealt again 1,000 times. "peek": 20 tests in which both halves got the same page
  const PAGE = { A: "the old page", B: "the new page" };
  const total = (cells) => Object.values(cells).reduce((a, b) => a + b, 0);
  const points = (x) => (x < 0 ? "−" : "+") + Math.abs(x).toFixed(1);
  const still = () => document.hidden || matchMedia("(prefers-reduced-motion: reduce)").matches;
  const svg = (w, h, inside, cls) => { const p = el("div", cls); p.innerHTML = '<svg viewBox="0 0 ' + w + " " + h + '" aria-hidden="true">' + inside + "</svg>"; return p; };

  function abBalance() {
    const wait = el("p", "muted small", "The game reads your files …"), box = el("div", "tl ab ab-balance", wait);
    let last = "", tilt = 0;
    function scales(a, b, odd) {
      const to = Math.max(-13, Math.min(13, (b - a) / Math.sqrt(a + b || 1) * 1.5)), from = tilt, x = 128;
      tilt = to;
      const pan = (at, v, n) => '<g class="ab-pan" data-at="' + at + '"><path class="ab-rope" d="M0 0L-38 62M0 0L38 62"/><path class="ab-dish ab-' + v + '" d="M-46 62H46A46 24 0 0 1 -46 62Z"/><text class="ab-big" y="53">' + NUMBER.format(n) + '</text><text class="ab-small" y="108">' + v + " · " + PAGE[v] + "</text></g>";
      const pic = svg(420, 172, '<path class="ab-post" d="M210 34V158M172 160H248"/><g class="ab-beam"><path d="M' + (210 - x) + " 34H" + (210 + x) + '"/></g>' + pan(-x, "A", a) + pan(x, "B", b) + '<circle class="ab-hub" cx="210" cy="34" r="7"/>', "ab-scales" + (odd ? " ab-odd" : ""));
      const set = (deg) => {
        const r = deg * Math.PI / 180;
        pic.querySelector(".ab-beam").setAttribute("transform", "rotate(" + deg + " 210 34)");
        pic.querySelectorAll(".ab-pan").forEach((g) => { const at = +g.dataset.at; g.setAttribute("transform", "translate(" + (210 + at * Math.cos(r)) + " " + (34 + at * Math.sin(r)) + ")"); });
      };
      set(from);
      if (from === to || still()) set(to);
      else {
        const begin = performance.now();
        const go = (now) => { const t = Math.min(1, Math.max(0, now - begin) / 1100), swing = 1 - Math.exp(-4.2 * t) * Math.cos(9 * t); set(t < 1 ? from + (to - from) * swing : to); if (t < 1) requestAnimationFrame(go); };
        requestAnimationFrame(go);
        setTimeout(() => set(to), 1300);                // also when the page went into the background
      }
      return pic;
    }
    box.follow = (load) => live(box, async () => {
      let got;
      try { got = await load(); } catch (e) { if (!last) wait.textContent = e.message; return; }
      const mark = JSON.stringify(got);
      if (mark === last) return;
      last = mark;
      const back = got.wrong ? null : got.back, now = got.groups || got.seen, a = total(now.A), b = total(now.B), off = Math.abs(a - b) / Math.sqrt(a + b || 1), odd = off > 3;
      const most = Math.max(...got.systems.flatMap((s) => ["A", "B"].flatMap((v) => [now[v][s], got.seen[v][s]])));
      const rows = got.systems.map((s) => {
        const half = (v) => {
          const n = now[v][s], other = now[v === "A" ? "B" : "A"][s], bar = el("span", "ab-bar ab-" + v), came = back && back[v][s];
          bar.style.width = n / most * 100 + "%";
          if (came != null && n) { const f = el("i"); f.style.width = came / n * 100 + "%"; bar.append(f); }
          const cell = el("span", "ab-half ab-to-" + v, bar);
          if (other - n > 0.2 * other) { const hole = el("span", "ab-hole"); hole.style.width = (other - n) / most * 100 + "%"; cell.append(hole); }
          return cell;
        };
        const says = (v) => el("b", null, back && now[v][s] ? Math.round(back[v][s] / now[v][s] * 100) + "%" : NUMBER.format(now[v][s]));
        const row = el("div", "ab-row", says("A"), half("A"), el("span", "ab-system", s), half("B"), says("B"));
        row.setAttribute("role", "listitem");
        return row;
      });
      const list = el("div", "ab-rows", ...rows);
      list.setAttribute("role", "list");
      const rate = (v) => back ? total(back[v]) / Math.max(1, total(now[v])) * 100 : got.first[v];
      const gap = rate("B") - rate("A"), known = !got.groups || back;
      const rates = el("div", "ab-rates" + (known ? "" : " ab-wait"), ...["A", "B"].map((v) => el("div", "ab-rate ab-" + v, el("small", null, v + " came back"), el("strong", null, known ? rate(v).toFixed(1) + "%" : "?"))),
        el("div", "ab-gap" + (known && gap < 0 ? " bad" : ""), el("small", null, "Difference"), el("strong", null, known ? points(gap) + " points" : "?")));
      const sum = el("strong", "pg-sum"), note = el("p", "tl-note"), words = el("div", "pg-say", sum, note);
      words.setAttribute("aria-live", "polite");
      const soon = (file, what) => { note.className = "muted small"; note.append("As soon as ", el("code", null, file), " runs, " + what); };
      if (got.error) {
        sum.textContent = "Your file doesn't run yet";
        verdict(note, { bad: true, note: (got.error.file ? "`" + got.error.file + "`: " : "") + got.error.text });
      } else if (!got.groups) {
        sum.textContent = "Surprise: " + off.toFixed(1) + ". Somebody is missing";
        soon("sql/4.A_groups.sql", "you see your own groups here.");
      } else if (got.wrong) {
        sum.textContent = got.back ? "The results aren't right yet" : "The groups aren't right yet";
        verdict(note, { bad: true, note: got.wrong });
      } else if (!got.back) {
        sum.textContent = "Surprise: " + off.toFixed(1) + ". That's a normal coin";
        soon("sql/4.A_results.sql", "you see here who came back.");
      } else {
        sum.textContent = "The new page is worse, not better";
        verdict(note, { bad: false, note: "Look at the old phones: " + Math.round(got.back.A[got.old] / now.A[got.old] * 100) + "% came back with the old page, and " + Math.round(got.back.B[got.old] / now.B[got.old] * 100) + "% with the white one. In the first report, nearly all of them were missing." });
      }
      const keys = el("div", "vi-keys", rows.some((r) => r.querySelector(".ab-hole")) ? el("span", null, el("i", "ab-hole"), "missing, compared with the other half") : null, back ? el("span", null, el("i", "ab-key"), "came back within a week") : null);
      box.replaceChildren(el("p", "tl-name", got.groups ? "Your groups, from the list of the server" : "The groups of the first report, from the list of the app"), scales(a, b, odd), list, keys, rates, words);
    });
    return box;
  }

  const WORLDS = 1000;
  function abShuffle() {
    const wait = el("p", "muted small", "The game reads your files …"), box = el("div", "tl ab ab-shuffle", wait);
    let last = "", run = 0;
    const W = 640, H = 210, STEP = 0.25;
    function table(cells, wide, press) {
      const [na, ba, nb, bb] = cells, n = na + nb, cards = new Uint8Array(n).fill(1, 0, ba + bb), real = 100 * (bb / nb - ba / na), size = Math.abs(real) - 1e-9;
      const bins = Math.round(wide * 2 / STEP), piles = new Array(bins).fill(0), x = (v) => (v + wide) / (2 * wide) * W, bw = W / bins;
      let done = 0, big = 0, top = 12;
      const bars = piles.map((_, i) => '<rect x="' + (i * bw + 1) + '" width="' + (bw - 2) + '" y="' + H + '" height="0" rx="2"/>').join("");
      const line = (v, cls) => '<path class="' + cls + '" d="M' + x(v) + " 14V" + H + '"/>';
      const ticks = [-4, -2, 0, 2, 4].map((v) => '<text x="' + x(v) + '" y="' + (H + 20) + '">' + (v ? points(v).replace(".0", "") : "0") + "</text>").join("");
      const plot = svg(W, H + 26, '<g class="ab-bars">' + bars + "</g>" + line(-real, "ab-mirror") + line(real, "ab-real") + '<path class="ab-floor" d="M0 ' + H + "H" + W + '"/>' + ticks, "ab-plot");
      const tag = el("span", "ab-tag", "the real difference: " + points(real));
      tag.style.left = "clamp(92px, " + x(real) / W * 100 + "%, 100% - 92px)";
      plot.prepend(tag);
      const count = el("strong", "pg-sum"), note = el("p", "tl-note"), say = el("div", "pg-say", count, note), rects = [...plot.querySelectorAll("rect")];
      say.setAttribute("aria-live", "off");
      const one = () => {                                    // deal the cards for A. The rest is B
        let hits = 0;
        for (let i = 0; i < na; i++) { const j = i + Math.floor(Math.random() * (n - i)), c = cards[j]; cards[j] = cards[i]; cards[i] = c; hits += c; }
        const d = 100 * ((ba + bb - hits) / nb - hits / na), at = Math.max(0, Math.min(bins - 1, Math.floor((d + wide) / STEP)));
        piles[at]++; done++;
        if (Math.abs(d) >= size) big++;
        return d;
      };
      const draw = (d) => {
        top = Math.max(top, ...piles);
        rects.forEach((r, i) => { const h = piles[i] / top * (H - 24), mid = Math.abs((i + 0.5) * STEP - wide); r.setAttribute("y", H - h); r.setAttribute("height", h); r.classList.toggle("ab-far", mid >= size); });
        count.textContent = done ? NUMBER.format(big) + " of " + NUMBER.format(done) + (done === 1 ? " shuffle" : " shuffles") : "Nothing dealt yet";
        note.className = "tl-note";
        if (!done) { note.className = "muted small"; note.textContent = "Deal once, and look where the difference lands. Then deal 1,000 times."; }
        else if (done < WORLDS) { note.className = "muted small"; note.textContent = d != null ? "This time, chance made a difference of " + points(d) + " points." : "… are at least as big as the real difference."; }
        else verdict(note, big < done * 0.05 ? { bad: false, note: "are at least as big as the real difference. Chance rarely does that, so it's probably real." } : { bad: true, note: "are at least as big as the real difference. Chance does that all the time, so it's no news." });
      };
      const many = () => {
        const mine = ++run, begin = performance.now();
        piles.fill(0); done = big = 0; top = 12;
        const go = () => {
          if (mine !== run) return;
          const t = still() ? 1 : Math.min(1, (performance.now() - begin) / 5000), n = Math.max(1, Math.ceil(WORLDS * t * t) - done);      // slowly at first, so you can follow it
          for (let i = 0; i < n && done < WORLDS; i++) one();
          draw();
          if (done < WORLDS) (document.hidden ? setTimeout : requestAnimationFrame)(go);
        };
        go();
      };
      const button = (text, act) => { const b = el("button", "btn", text); b.type = "button"; b.addEventListener("click", act); return b; };
      draw();
      if (press) many();
      return [plot, el("div", "ab-deal", button("Deal once", () => { run++; if (done >= WORLDS) { piles.fill(0); done = big = 0; top = 12; } draw(one()); }), button("Deal 1,000 times", many)), say];
    }
    box.follow = (load) => live(box, async () => {
      let got;
      try { got = await load(); } catch (e) { if (!last) wait.textContent = e.message; return; }
      const ready = got.groups && got.back && !got.wrong && !got.error, mark = JSON.stringify(ready ? [got.groups, got.back] : 0);
      if (mark === last) return;
      last = mark;
      run++;
      if (!ready) { box.replaceChildren(el("p", "tl-name", "1,000 worlds in which the page makes no difference"), el("p", "muted small", "The game needs your results for this. As soon as ", el("code", null, "sql/4.A_results.sql"), " is right, you can deal the cards here.")); return; }
      const cells = (keep) => { const sum = (of) => got.systems.filter(keep).reduce((n, s) => n + of[s], 0); return [sum(got.groups.A), sum(got.back.A), sum(got.groups.B), sum(got.back.B)]; };
      const views = [{ name: "Everybody", cells: cells(() => true) }, { name: "Without old phones", cells: cells((s) => s !== got.old) }], place = el("div", "ab-table");
      let shown = false;
      box.replaceChildren(el("p", "tl-name", "1,000 worlds in which the page makes no difference"), choose(views, (i) => { run++; place.replaceChildren(...table(views[i].cells, 5, shown)); shown = true; }), place);
    });
    return box;
  }

  const LOOKS = 14, TESTS = 20;
  function abPeek() {
    const W = 640, H = 220, TOP = 3.2, y = (v) => H / 2 - Math.max(-TOP, Math.min(TOP, v)) / TOP * (H / 2 - 6), x = (d) => 8 + (d - 1) / (LOOKS - 1) * (W - 16);
    const plot = el("div", "ab-plot ab-lines"), sum = el("strong", "pg-sum"), note = el("p", "tl-note"), say = el("div", "pg-say", sum, note), name = el("p", "tl-name", "20 tests, and in all of them, both halves got the same page");
    say.setAttribute("aria-live", "polite");
    let seed = 14, now = 0, tests = [];
    const chance = () => { seed = seed * 48271 % 2147483647; return seed / 2147483647; };
    const normal = () => { let n = -6; for (let i = 0; i < 12; i++) n += chance(); return n; };
    const make = () => { tests = Array.from({ length: TESTS }, () => { let s = 0; return Array.from({ length: LOOKS }, (_, d) => (s += normal()) / Math.sqrt(d + 1)); }); };
    const first = (t) => now ? t.findIndex((v) => Math.abs(v) > 1.96) : Math.abs(t.at(-1)) > 1.96 ? LOOKS - 1 : -1;
    function draw() {
      const won = tests.map(first), n = won.filter((d) => d >= 0).length;
      const path = (t, to) => t.slice(0, to).map((v, d) => (d ? "L" : "M") + x(d + 1).toFixed(1) + " " + y(v).toFixed(1)).join("");
      const lines = tests.map((t, i) => won[i] < 0 ? '<path class="ab-line" d="' + path(t) + '"/>' : "").join("") + tests.map((t, i) => won[i] < 0 ? "" :
        '<path class="ab-line ab-after" d="' + path(t) + '"/><path class="ab-line ab-won" d="' + path(t, won[i] + 1) + '"/><circle class="ab-stop" cx="' + x(won[i] + 1) + '" cy="' + y(t[won[i]]) + '" r="6"/>').join("");
      const days = [1, 4, 7, 10, 14].map((d) => '<text x="' + x(d) + '" y="' + (H + 20) + '" text-anchor="' + (d === 1 ? "start" : d === LOOKS ? "end" : "middle") + '">day ' + d + "</text>").join("");
      plot.replaceChildren(...svg(W, H + 26, '<rect class="ab-band" x="0" width="' + W + '" y="' + y(1.96) + '" height="' + (y(-1.96) - y(1.96)) + '"/>' + lines + days, "").childNodes);
      sum.textContent = n === 0 ? "No false winner this time" : n + (n === 1 ? " false winner" : " false winners") + " in 20 tests";
      verdict(note, now ? { bad: n > 2, note: "Whoever looks every day, and stops at the first dot, finds a winner far too often. There isn't one in any of these tests." }
        : { bad: false, note: "One look at the end. About 1 of 20 tests is outside of the band by chance, and that's what you've agreed to." });
    }
    make();
    const again = el("button", "btn", "20 new tests");
    again.type = "button";
    again.addEventListener("click", () => { seed = 1 + Math.floor(Math.random() * 1e9); make(); draw(); });
    const pick = choose([{ name: "Look at the end" }, { name: "Look every day" }], (i) => { now = i; draw(); });
    return el("div", "tl ab ab-peek", name, pick, plot, el("div", "ab-deal", again), say);
  }
  const AB = { balance: abBalance, shuffle: abShuffle, peek: abPeek };

  // ------------------------------------------------------------ ```revenue: "waterfall": what's taken away from the GGR, for one country and month, out of the
  // player's files. "games": how far every game is from its promise, and how far a healthy one can be
  const MONTH_NAMES = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"];
  const euros = (x) => (Math.round(x) < 0 ? "−" : "") + "€" + NUMBER.format(Math.abs(Math.round(x)));

  function revenueWaterfall() {
    const wait = el("p", "muted small", "The game reads your files …"), box = el("div", "tl rv rv-waterfall", wait);
    const STEPS = ["GGR", "Bonuses", "Fees", "Tax", "NGR"], W = 640, H = 230, WIDE = W / 5;
    let last = "", got = null, at = null;               // at: [country, number of the month], or null for everything
    const add = (rows) => rows.reduce((sum, r) => sum.map((n, i) => n == null || r[i] == null ? null : n + r[i]));
    function plot(v) {
      const known = v.filter((n) => n != null), bars = [];
      let level = v[0] || 0;
      bars.push([0, level]);
      for (let i = 1; i < 4; i++) { if (v[i] == null) { bars.push(null); continue; } bars.push([level, level - v[i]]); level -= v[i]; }
      bars.push(v[4] == null ? null : [0, v[4]]);
      const ends = bars.flatMap((b) => b || []), high = Math.max(0, ...ends), low = Math.min(0, ...ends), scale = (H - (low < 0 ? 62 : 38)) / (high - low || 1), y = (n) => 34 + (high - n) * scale;
      const parts = bars.map((b, i) => {
        const x = i * WIDE + 16, w = WIDE - 32, name = '<text class="rv-step" x="' + (x + w / 2) + '" y="' + (H + 18) + '">' + STEPS[i] + "</text>";
        if (!b) return '<rect class="rv-open" x="' + x + '" y="' + (y(0) - 44) + '" width="' + w + '" height="44" rx="6"/><text class="rv-num" x="' + (x + w / 2) + '" y="' + (y(0) - 15) + '">?</text>' + name;
        const top = y(Math.max(...b)), tall = Math.max(3, Math.abs(b[0] - b[1]) * scale), kind = i === 0 ? "gross" : i === 4 ? (b[1] < 0 ? "loss" : "net") : "cost";
        const next = bars[i + 1] && i < 4 ? '<path class="rv-link" d="M' + (x + w) + " " + y(b[1]) + "H" + (x + WIDE) + '"/>' : "";
        const text = i > 0 && i < 4 ? euros(-v[i]) : euros(v[i]), under = b[1] < 0 && i !== 4 || b[1] < 0 && b[0] <= 0;
        return next + '<rect class="rv-' + kind + '" x="' + x + '" y="' + top + '" width="' + w + '" height="' + tall + '" rx="4"/><text class="rv-num" x="' + (x + w / 2) + '" y="' + (under ? top + tall + 19 : top - 8) + '">' + text + "</text>" + name;
      });
      const p = svg(W, H + 26, '<path class="rv-zero" d="M0 ' + y(0) + "H" + W + '"/>' + parts.join(""), "rv-plot");
      p.setAttribute("role", "img");
      p.setAttribute("aria-label", STEPS.map((s, i) => s + " " + (v[i] == null ? "not known yet" : euros(i > 0 && i < 4 ? -v[i] : v[i]))).join(", "));
      return known.length ? p : el("p", "rv-none", "Your view has no row for this country and month.");
    }
    function draw() {
      const m = got.money, names = Object.keys(m.cells), months = got.months.map((d) => MONTH_NAMES[+d.split("-")[1] - 1]), last_ = m.stage === 2 ? 4 : 0;
      const every = names.flatMap((c) => m.cells[c]).filter(Boolean), empty = [null, null, null, null, null];
      const v = at ? m.cells[at[0]][at[1]] || empty : every.length ? add(every) : empty;
      const pick = (to, text, cls, label) => {
        const b = el("button", "rv-cell" + cls + (JSON.stringify(to) === JSON.stringify(at) ? " on" : ""), text);
        b.type = "button"; b.setAttribute("aria-label", label); b.setAttribute("aria-pressed", JSON.stringify(to) === JSON.stringify(at));
        b.addEventListener("click", () => { at = to; draw(); const again = box.querySelector(".rv-cell.on"); if (again) again.focus(); });
        return b;
      };
      const grid = el("div", "rv-grid", pick(null, "All", "", "All countries, all three months"), ...months.map((n) => el("span", "rv-head", el("b", null, n.slice(0, 3)), n.slice(3))));
      names.forEach((c) => grid.append(el("span", "rv-land", c), ...months.map((n, i) => {
        const r = m.cells[c][i], x = r && r[last_];
        return pick([c, i], x == null ? "–" : euros(x), x == null ? " rv-gone" : x < 0 ? " rv-minus" : "", c + ", " + n + ": " + (x == null ? "no row" : euros(x)));
      })));
      const sum = el("strong", "pg-sum"), note = el("p", "tl-note"), words = el("div", "pg-say", sum, note);
      words.setAttribute("aria-live", "polite");
      const soon = (file, what) => { note.className = "muted small"; note.append("As soon as ", el("code", null, file), " runs, " + what); };
      if (m.error) { sum.textContent = "Your file doesn't run yet"; verdict(note, { bad: true, note: m.bad }); }
      else if (m.bad) { sum.textContent = m.stage === 2 ? "The net revenue isn't right yet" : "The costs aren't right yet"; verdict(note, { bad: true, note: m.bad }); }
      else if (!m.stage) { sum.textContent = "This is only the GGR"; soon("sql/4.N_money.sql", "you see here what the bonuses and the fees cost."); }
      else if (m.stage === 1) { sum.textContent = "The bonuses and the fees are right"; soon("sql/4.N_ngr.sql", "the tax and the NGR come, too."); }
      else {
        const all = add(every);
        sum.textContent = "NGR: " + euros(all[4]) + " of " + euros(all[0]);
        verdict(note, { bad: false, note: "From every euro of GGR, " + Math.round(100 * all[4] / all[0]) + " cents are left. Choose Malta in November: without that month, it would be a lot more." });
      }
      box.replaceChildren(el("p", "tl-name", at ? at[0] + ", " + months[at[1]] : "All countries, all three months"), plot(v), el("p", "rv-what", (m.stage === 2 ? "NGR" : "GGR") + " of each month. Choose one:"), grid, words);
    }
    box.follow = (load) => live(box, async () => {
      let now;
      try { now = await load(); } catch (e) { if (!last) wait.textContent = e.message; return; }
      const mark = JSON.stringify(now.money);
      if (mark === last) return;
      last = mark; got = now;
      draw();
    });
    return box;
  }

  function revenueGames() {
    const wait = el("p", "muted small", "The game reads your files …"), box = el("div", "tl rv rv-games", wait);
    const W = 640, H = 270, TOP = 26, MOST = 24500, x = (n) => Math.sqrt(Math.min(n, MOST) / MOST) * W, y = (d) => H / 2 - Math.max(-TOP, Math.min(TOP, d)) / TOP * (H / 2 - 10);
    let last = "";
    box.follow = (load) => live(box, async () => {
      let got;
      try { got = await load(); } catch (e) { if (!last) wait.textContent = e.message; return; }
      const mark = JSON.stringify(got.rtp);
      if (mark === last) return;
      last = mark;
      const r = got.rtp, wide = (n) => got.band / Math.sqrt(n), edge = [];
      for (let i = 0; i <= 80; i++) edge.push(Math.max(1, MOST * (i / 80) ** 2));
      const line = (sign) => edge.map((n) => x(n).toFixed(1) + " " + y(sign * wide(n)).toFixed(1));
      const all = (r.games || []).map(([name, rounds, rtp, promised]) => ({ name, rounds, rtp, promised, off: rtp - promised, out: Math.abs(rtp - promised) > wide(rounds) })).sort((a, b) => a.rounds - b.rounds);
      const far = [...all].sort((a, b) => Math.abs(b.off) - Math.abs(a.off)).slice(0, 2);
      const near = all.filter((g) => g.off <= 2);         // their names stand under and over them, by turns
      const dots = all.map((g) => {
        const cx = x(g.rounds), cy = y(g.off), up = near.indexOf(g) % 2 !== 0, side = cx > W - 60 ? "end" : cx < 50 ? "start" : "middle";
        return '<g class="rv-dot' + (g.out ? " rv-out" : "") + (far.includes(g) ? " rv-far" : "") + '"><title>' + g.name + ": " + g.rtp + "%, promised " + g.promised + "%</title><circle cx=\"" + cx + '" cy="' + cy + '" r="' + (g.out ? 8 : 6) + '"/><text x="' + (side === "end" ? W : cx) + '" y="' + (up ? cy - 13 : cy + 23) + '" text-anchor="' + side + '">' + g.name + "</text></g>";
      }).join("");
      const ticks = [500, 2500, 5000, 10000, 20000].map((n) => '<text class="rv-tick" x="' + x(n) + '" y="' + (H + 20) + '">' + NUMBER.format(n) + "</text>").join("");
      const heights = [20, 10, -10, -20].map((d) => '<path class="rv-line" d="M0 ' + y(d) + "H" + W + '"/><text class="rv-tick rv-right" x="' + W + '" y="' + (y(d) - 5) + '">' + (d < 0 ? "−" : "+") + Math.abs(d) + "<tspan> points</tspan></text>").join("");
      const plot = svg(W, H + 26, '<path class="rv-band" d="M' + line(1).join("L") + "L" + line(-1).reverse().join("L") + 'Z"/>' + heights + '<path class="rv-zero" d="M0 ' + y(0) + "H" + W + '"/>' + ticks + dots, "rv-plot");
      const list = el("div", "rv-list", ...all.sort((a, b) => b.rtp - a.rtp).map((g) => {
        const row = el("div", "rv-game" + (g.out ? " rv-out" : ""), el("strong", null, g.name), el("span", null, NUMBER.format(g.rounds) + " rounds"), el("b", null, g.rtp.toFixed(1) + "%"), el("small", null, "promised " + g.promised.toFixed(1) + "%"));
        row.setAttribute("role", "listitem");
        return row;
      }));
      list.setAttribute("role", "list");
      const sum = el("strong", "pg-sum"), note = el("p", "tl-note"), words = el("div", "pg-say", sum, note), out = all.filter((g) => g.out);
      words.setAttribute("aria-live", "polite");
      if (r.error) { sum.textContent = "Your file doesn't run yet"; verdict(note, { bad: true, note: r.bad }); }
      else if (r.bad) { sum.textContent = "The RTP isn't right yet"; verdict(note, { bad: true, note: r.bad }); }
      else if (!r.games) { sum.textContent = "Here come your games"; note.className = "muted small"; note.append("As soon as ", el("code", null, "sql/4.N_rtp.sql"), " runs, every game is a dot in this picture."); }
      else {
        sum.textContent = out.length === 1 ? "Only " + out[0].name + " is outside" : out.length + " games are outside";
        verdict(note, { bad: false, note: far[0].name + " is " + Math.abs(far[0].off).toFixed(1) + " points from its promise, but with " + NUMBER.format(far[0].rounds) + " rounds, chance can do that. For " + out.map((g) => g.name).join(" and ") + ", it can't." });
      }
      const keys = el("div", "vi-keys", el("span", null, el("i", "rv-key"), "where a healthy game can be"), all.length ? el("span", null, el("i", "rv-key-dot"), "one of your games") : null);
      box.replaceChildren(...[el("p", "tl-name", "How far is each game from its promise?"), plot, el("p", "rv-axis", "rounds →"), keys, all.length ? list : null, words].filter(Boolean));
    });
    return box;
  }
  const RV = { waterfall: revenueWaterfall, games: revenueGames };

  // ------------------------------------------------------------ ```funnel: how many visits reach each step of a deposit, in both versions of the app
  const DOORS = ["Opened the page", "Chose a way to pay", "Pressed the button", "The money is here"];
  function funnel() {
    const wait = el("p", "muted small", "The game reads your files …"), box = el("div", "tl fu", wait), HIGH = 34, GAP = 30;
    let last = "", before = {};
    function one(row, ghost) {
      const [version, visits, ...n] = row, top = Math.max(n[0], 1), wide = n.map((x) => Math.min(100, x / top * 100));
      const old = before[version] || wide.map(() => 0);
      const loss = n.slice(1).map((x, i) => n[i] ? 1 - x / n[i] : 0), worst = Math.max(...loss);
      const shape = (w) => w.map((x, i) => {
        const y = i * (HIGH + GAP), next = w[i + 1];
        const cls = next != null && (loss[i] === worst && worst > 0.2 || loss[i] < 0) ? "fu-bad" : "";
        return '<rect x="' + (50 - x / 2) + '" y="' + y + '" width="' + Math.max(x, 0.6) + '" height="' + HIGH + '"/>' + (next == null ? "" :
          '<path class="' + cls + '" d="M' + (50 - x / 2) + " " + (y + HIGH) + "H" + (50 + x / 2) + "L" + (50 + next / 2) + " " + (y + HIGH + GAP) + "H" + (50 - next / 2) + 'Z"/>');
      }).join("");
      const high = 4 * HIGH + 3 * GAP, plot = el("div", "fu-plot");
      plot.innerHTML = '<svg viewBox="0 0 100 ' + high + '" preserveAspectRatio="none" aria-hidden="true">' + shape(wide) + "</svg>";
      if (!ghost && old.join() !== wide.join()) plot.classList.add("fu-new");
      before[version] = wide;
      const cells = DOORS.flatMap((door, i) => {
        const out = [el("span", "fu-door", door), el("b", "fu-n", ghost ? "" : NUMBER.format(n[i]))];
        if (i < 3 && !ghost) {
          const bad = loss[i] === worst && worst > 0.2 || loss[i] < 0;
          out.push(el("span", "fu-loss" + (bad ? " bad" : ""), loss[i] < 0 ? NUMBER.format(n[i + 1] - n[i]) + " more?" : Math.round(loss[i] * 100) + "% leave"));
        }
        return out.map((c) => { c.style.gridRow = c.classList.contains("fu-loss") ? i * 2 + 2 : i * 2 + 1; return c; });
      });
      const fig = el("div", "fu-one" + (ghost ? " fu-ghost" : ""), el("p", "fu-head", el("strong", null, "Version " + version), ghost ? null : el("span", null, NUMBER.format(visits) + " visits")), el("div", "fu-grid", plot, ...cells));
      return fig;
    }
    box.follow = (load) => live(box, async () => {
      let got;
      try { got = await load(); } catch (e) { if (!last) wait.textContent = e.message; return; }
      const mark = JSON.stringify([got.funnel, got.error]);
      if (mark === last) return;
      last = mark;
      const rows = got.funnel || [], fine = rows.length && rows.every((r) => r.slice(1).every((n) => typeof n === "number"));
      const sum = el("strong", "pg-sum"), note = el("p", "tl-note"), say = el("div", "pg-say", sum, note);
      say.setAttribute("aria-live", "polite");
      if (got.error && !fine) {
        sum.textContent = "Your file doesn't run yet";
        verdict(note, { bad: true, note: (got.error.file ? "`" + got.error.file + "`: " : "") + got.error.text });
      } else if (!fine) {
        sum.textContent = rows.length ? "There's an empty number in your funnel" : "Your funnel comes here";
        note.className = "muted small";
        note.append(rows.length ? "Every row needs a version and five numbers." : el("span", null, "As soon as ", el("code", null, "sql/4.F_funnel.sql"), " runs, this picture shows your own numbers."));
      } else {
        const more = rows.some((r) => r.slice(3).some((n, i) => n > r[i + 2])), none = rows.find((r) => r[2] && !r[5]);
        sum.textContent = more ? "A step is bigger than the one before it" : none ? "In version " + none[0] + ", nobody gets to the end" : "Both versions, step by step";
        verdict(note, more ? { bad: true, note: "Nobody can choose a way to pay without opening the page. Do you count visits, or taps?" } : none ? { bad: true, note: "Is that true? A 0 can also mean that nobody has written it down." }
          : { bad: false, note: "Compare the same step in both versions. Where is the difference big?" });
      }
      box.replaceChildren(el("p", "tl-name", "Visits that reach each step of a deposit"), el("div", "fu-both", ...(fine ? rows : [["4.9", 0, 100, 86, 78, 72], ["5.0", 0, 100, 86, 78, 72]]).map((r) => one(r, !fine))), say);
    });
    return box;
  }

  // ------------------------------------------------------------ ```copies: three scripts that are nearly the same, every line as a stripe
  // [[{text, kind}, …], …]: one row for each line, one cell for each script. The kinds are in studios.py
  const SCRIPTS = ["blue_kettle.py", "paper_lantern.py", "tiny_comet.py"];
  const STRIPES = { same: "the same in all three", other: "the same job in other words", fix: "the repaired bug", hole: "nobody has repaired it here" };
  function copies(src) {
    const rows = JSON.parse(src), map = el("div", "cp-map"), say = el("div", "cp-say");
    const wide = Math.max(...rows.flat().map((c) => c.text.length));
    let now = -1;
    const lines = rows.map((row, i) => {
      const b = el("button", "cp-row", ...row.map((c) => {
        const cell = el("span", "cp-cell"), indent = c.text.length - c.text.trimStart().length;
        if (c.kind !== "gap" && (c.text || c.kind === "hole")) {
          const bar = el("i", "cp-bar cp-" + c.kind), full = c.kind === "hole" ? row.find((x) => x.text).text : c.text, from = full.length - full.trimStart().length;
          bar.style.marginLeft = (c.kind === "hole" ? from : indent) / wide * 100 + "%";
          bar.style.width = (full.length - from) / wide * 100 + "%";
          cell.append(bar);
        }
        return cell;
      }));
      b.type = "button";
      b.setAttribute("aria-label", "Line " + (i + 1));
      b.addEventListener("click", () => show(i));
      b.addEventListener("pointerenter", (e) => { if (e.pointerType === "mouse") show(i); });
      b.addEventListener("keydown", (e) => {
        const to = i + ({ ArrowDown: 1, ArrowUp: -1 }[e.key] || 0);
        if (to === i || !rows[to]) return;
        e.preventDefault();
        show(to);
        lines[to].focus();
      });
      return b;
    });
    function show(i) {
      if (i === now) return;
      now = i;
      lines.forEach((b, n) => { b.classList.toggle("on", n === i); b.tabIndex = n === i ? 0 : -1; });
      say.replaceChildren(...rows[i].map((c, n) => {
        const code = el("code", null, c.text.trim() || (c.kind === "hole" ? "This line is missing" : "An empty line"));
        if (c.text.trim()) paint(code, "python");
        return el("p", "cp-line cp-is-" + c.kind, el("span", null, SCRIPTS[n]), code);
      }));
    }
    show(rows.findIndex((r) => r.some((c) => c.kind === "fix")));
    say.setAttribute("aria-live", "polite");
    map.append(...lines);
    const keys = el("div", "cp-keys", ...Object.entries(STRIPES).map(([k, text]) => el("span", null, el("i", "cp-bar cp-" + k), text)));
    return el("div", "tl cp", el("div", "cp-head", ...SCRIPTS.map((n) => el("span", null, n.replace(".py", "")))), map, keys, say);
  }

  // ------------------------------------------------------------ ```team: the commits in the repository that the player shares with Sam
  const PEOPLE = { you: "You", sam: "Sam", lena: "Lena" }, ROW = 54, LANE = 24;
  function team() {
    const wait = el("p", "muted small", "The game reads your repository …"), box = el("div", "tl gt", wait);
    let last = "";
    const lines = (d, cls) => { const p = document.createElementNS("http://www.w3.org/2000/svg", "path"); p.setAttribute("d", d); p.setAttribute("class", cls); return p; };

    // Every line of commits gets a lane. A commit stands where its first child waits for it, and a merge opens a second lane.
    function graph(got, top) {
      const waits = [], at = [], edges = [];
      got.commits.forEach((c, row) => {
        let lane = waits.indexOf(c.id);
        if (lane < 0) { lane = waits.indexOf(null); if (lane < 0) lane = waits.length; }
        at.push(lane);
        edges.filter((e) => e.to === c.id && e.end == null).forEach((e) => { e.end = row; e.goal = lane; });
        waits.forEach((id, i) => { if (id === c.id) waits[i] = null; });
        waits[lane] = null;
        c.parents.forEach((p, n) => {
          let to = waits.indexOf(p);
          if (!n && to > lane) { waits[to] = null; waits[lane] = p; to = lane; }        // the line of the first parent stays on the left
          if (to < 0) { to = n ? waits.indexOf(null) : lane; if (to < 0) to = waits.length; waits[to] = p; }
          edges.push({ to: p, start: row, from: lane, lane: to });
        });
      });
      const width = (Math.max(0, ...at, ...edges.map((e) => e.lane)) + 1) * LANE, height = (got.commits.length + top) * ROW;
      const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg"), x = (lane) => lane * LANE + LANE / 2, y = (row) => (row + top) * ROW + ROW / 2;
      svg.setAttribute("width", width); svg.setAttribute("height", height); svg.setAttribute("aria-hidden", "true");
      const bend = (a, y1, b, y2) => a === b ? "V" + y2 : "C" + x(a) + " " + (y1 + ROW * 0.55) + " " + x(b) + " " + (y1 + ROW * 0.45) + " " + x(b) + " " + y2;
      edges.forEach((e) => {
        const y1 = y(e.start), end = e.end == null ? height : y(e.end), goal = e.goal == null ? e.lane : e.goal;
        let d = "M" + x(e.from) + " " + y1 + bend(e.from, y1, e.lane, Math.min(end, y1 + ROW));
        if (end > y1 + ROW) d += "V" + (end - ROW > y1 + ROW || goal === e.lane ? Math.max(y1 + ROW, goal === e.lane ? end : end - ROW) : y1 + ROW);
        if (goal !== e.lane && end > y1 + ROW) d += bend(e.lane, end - ROW, goal, end);
        else if (goal !== e.lane) d = "M" + x(e.from) + " " + y1 + bend(e.from, y1, goal, end);
        svg.append(lines(d, "gt-line"));
      });
      const dot = (cx, cy, cls) => { const c = document.createElementNS("http://www.w3.org/2000/svg", "circle"); c.setAttribute("cx", cx); c.setAttribute("cy", cy); c.setAttribute("r", 7); c.setAttribute("class", cls); svg.append(c); };
      got.commits.forEach((c, row) => dot(x(at[row]), y(row), "gt-dot gt-" + c.who));
      return { svg, width };
    }

    const row = (c, cls, small, ...right) => { const r = el("li", "gt-row" + cls, el("div", "gt-text", el("strong", null, c.title), el("small", null, PEOPLE[c.who], ...small)), right.length ? el("div", "gt-refs", ...right) : null); r.style.height = ROW + "px"; return r; };

    function says(got) {
      const lost = got.rules.filter((r) => !r.there), whose = (r) => r.who === "sam" ? "Sam's" : "Your";
      if (got.gone) return ["Sam's commit is gone", true, "The shared repository doesn't have it anymore. That's what `git push --force` does."];
      if (got.open) return ["The merge waits for you", true, got.open === 1 ? "One place in `revenue.sql` still has marks. What did you both want there?" : got.open + " places in `revenue.sql` still have marks. What did you both want there?"];
      if (got.joined && lost.length) return ["Something is lost", true, whose(lost[0]) + " part isn't in `revenue.sql`: " + lost[0].what + "."];
      if (got.merging) return ["Both changes are in the file", false, "Run the report. If the numbers are right: `git add queries/revenue.sql`, and `git commit --no-edit`."];
      if (got.unknown.length) return ["There's news", false, "Somebody has pushed, and your copy doesn't know it yet. `git fetch` brings it, and `git pull` also merges it."];
      if (got.ahead && got.behind) return ["Two lines", false, "Both of you started from the same commit. `git merge origin/main` brings the lines together."];
      if (got.behind) return ["The others are ahead", false, "`git merge origin/main` brings their commits into your `main`."];
      if (got.ahead) return ["Only you have the newest commit", false, "`git push` sends it to the others."];
      return ["Everybody has the same", false, "`main` and `origin/main` are at the same commit."];
    }

    box.follow = (load) => live(box, async () => {
      let got;
      try { got = await load(); } catch (e) { if (!last) wait.textContent = e.message; return; }
      const mark = JSON.stringify(got);
      if (mark === last) return;
      last = mark;
      const name = el("p", "tl-name", "Your repository now, with the newest commit at the top"), sum = el("strong", "pg-sum"), note = el("p", "tl-note"), say = el("div", "pg-say", sum, note);
      say.setAttribute("aria-live", "polite");
      if (!got.there) {
        sum.textContent = "Your commits come here";
        note.className = "muted small";
        note.append("As soon as the folder ", el("code", null, "night-report"), " is there (step 1), you see it here.");
        box.replaceChildren(name, say);
        return;
      }
      const [title, bad, text] = says(got);
      sum.textContent = title;
      verdict(note, { bad, note: text });
      const g = graph(got, got.unknown.length), list = el("ol", "gt-rows",
        ...got.unknown.map((c) => row(c, " gt-ghost", [], el("span", "gt-ref gt-far", "only in the shared one"))),
        ...got.commits.map((c) => row(c, "", [" · ", el("code", null, c.id)], ...c.refs.map((r) => el("span", "gt-ref" + (r.startsWith("origin/") ? " gt-far" : ""), r)))));
      got.unknown.forEach((c, i) => { const o = document.createElementNS("http://www.w3.org/2000/svg", "circle"); o.setAttribute("cx", LANE / 2); o.setAttribute("cy", i * ROW + ROW / 2); o.setAttribute("r", 7); o.setAttribute("class", "gt-dot gt-not"); g.svg.append(o); });
      const want = got.joined && got.rules.length ? el("div", "gt-want", el("p", "tl-name", "What you both wanted from revenue.sql"), el("div", "gt-rules", ...got.rules.map((r) => {
        const cls = got.open ? "" : r.there ? " gt-there" : " gt-lost";           // with marks in the file, nothing is decided yet
        return el("span", "gt-rule" + cls, got.open ? null : ICON(r.there ? "check" : "x"), el("span", null, el("b", null, r.who === "sam" ? "Sam: " : "You: "), r.what));
      }))) : null;
      box.replaceChildren(name, el("div", "gt-graph", g.svg, list), ...(want ? [want] : []), say);
    });
    return box;
  }

  // ------------------------------------------------------------ ```family: the classes in the player's own file, and where Python finds each method
  const KIDS = { BlueKettle: 4, PaperLantern: 5, TinyComet: 5, OwlAndOak: 6 };          // and the step that they belong to
  function family() {
    const wait = el("p", "muted small", "The game reads your file …"), box = el("div", "tl fa", wait), calm = matchMedia("(prefers-reduced-motion: reduce)");
    let last = "", timers = [];

    // The way that Python takes for kid.method(): [the class where it is now, the method, what it says about it]
    function route(all, kid, method) {
      const own = all[kid].methods.includes(method), parent = all.Studio, inParent = parent && all[kid].parent === "Studio" && parent.methods.includes(method), way = [];
      if (own) way.push([kid, method, "`" + kid + "` has its own `" + method + "`, so Python takes this one."]);
      else way.push([kid, method, "`" + kid + "` has no `" + method + "` of its own. Python asks the parent."]);
      const up = own && all[kid].asks_parent.includes(method);
      if (!own && !inParent) return [...way, ["Studio", method, "`Studio` doesn't have it, either. That's an `AttributeError`."]];
      if (own && !up) return way;
      way.push(["Studio", method, up ? "`super()` in there asks the parent, too. `self` is still the `" + kid + "`." :
        method === "rounds" ? "`Studio` has one, but it only raises an error. `" + kid + "` still needs its own." : "`Studio` has one. In there, `self` is the `" + kid + "`."]);
      const next = method !== "rounds" && inParent && (parent.calls[method] || []).find((c) => c === "rounds");
      if (next) way.push([kid, next, all[kid].methods.includes(next) ? "`self.rounds()` starts at `" + kid + "` again. It has its own, so that's the file that Python reads."
        : "`self.rounds()` starts at `" + kid + "` again. But it has no `rounds` yet."]);
      return way;
    }

    function chip(all, name, method, press) {
      const own = all[name].methods.includes(method), text = method + "()";
      const b = el(press ? "button" : "span", "fa-m" + (own ? "" : " fa-from"), own ? text : el("span", null, text), own ? null : el("small", null, all[name].parent === "Studio" ? "from Studio" : "not there"));
      b.dataset.at = name + "." + method;
      if (press) { b.type = "button"; b.addEventListener("click", press); }
      return b;
    }

    box.follow = (load) => live(box, async () => {
      let got;
      try { got = await load(); } catch (e) { if (!last) wait.textContent = e.message; return; }
      const mark = JSON.stringify(got);
      if (mark === last) return;
      last = mark;
      timers.forEach(clearTimeout);
      const all = got.classes, kids = Object.keys(KIDS), there = kids.filter((k) => all[k]);
      const sum = el("strong", "pg-sum"), way = el("ol", "fa-way"), note = el("p", "tl-note"), say = el("div", "pg-say", sum, note, way);
      say.setAttribute("aria-live", "polite");

      const walk = (kid, method) => {
        const steps = route(all, kid, method);
        timers.forEach(clearTimeout);
        way.replaceChildren();
        note.hidden = true;
        sum.textContent = "Where is the " + method + "() of " + kid + "?";
        timers = steps.map(([at, m, text], i) => setTimeout(() => {
          box.querySelectorAll(".fa-on").forEach((x) => x.classList.remove("fa-on"));
          box.querySelectorAll('[data-at="' + at + "." + m + '"], [data-class="' + at + '"]').forEach((x) => x.classList.add("fa-on"));
          way.append(el("li", null, ...text.split("`").map((part, n) => n % 2 ? el("code", null, part) : part)));
        }, calm.matches ? 0 : i * 1100));
      };

      const card = (name, cls, ...inside) => { const c = el("div", "fa-card " + cls, ...inside); c.dataset.class = name; return c; };
      const none = (name, step, cls) => card(name, cls + " fa-none", el("strong", null, name), el("small", null, "comes in step " + step));
      const round = all.Round ? card("Round", "fa-round", el("strong", null, "Round"), all.Round.data ? el("small", null, "@dataclass") : null,
        el("dl", null, ...all.Round.fields.slice(0, 8).flatMap(([k, t]) => [el("dt", null, k), el("dd", null, t)]))) : none("Round", 2, "fa-round");
      const parent = all.Studio ? card("Studio", "fa-parent", el("strong", null, "Studio"), el("small", null, "the parent"),
        el("div", "fa-ms", ...all.Studio.methods.filter((m) => m !== "__init__").map((m) => chip(all, "Studio", m)))) : none("Studio", 4, "fa-parent");
      const row = kids.map((k) => {
        const c = all[k];
        if (!c) return none(k, KIDS[k], "fa-kid");
        const share = +c.values.share, orphan = c.parent !== "Studio";
        return card(k, "fa-kid" + (orphan ? " fa-orphan" : ""), el("strong", null, k), el("small", null, orphan ? "not a child of Studio" : share ? "gets " + +(share * 100).toFixed(1) + "%" : "has no share yet"),
          el("div", "fa-ms", ...["rounds", "fee"].map((m) => chip(all, k, m, () => walk(k, m)))));
      });

      const copied = there.find((k) => k !== "OwlAndOak" && all[k].methods.includes("fee")), orphan = there.find((k) => all[k].parent !== "Studio");
      const silent = there.find((k) => !all[k].methods.includes("rounds")), kin = there.filter((k) => all[k].parent === "Studio").length;
      sum.textContent = got.error ? "Your file isn't Python yet" : !all.Studio && !all.Round ? "Your family comes here" : kin === 4 && !copied && !silent ? "The family is complete" : kin ? kin + " of 4 children" : "No child yet";
      if (got.error) verdict(note, { bad: true, note: got.error });
      else if (orphan) verdict(note, { bad: true, note: "`" + orphan + "` can't use anything from `Studio`. Write `class " + orphan + "(Studio):`." });
      else if (copied) verdict(note, { bad: true, note: "`" + copied + "` has a copy of `fee`. Now there are two places to repair again." });
      else if (silent) verdict(note, { bad: true, note: "`" + silent + "` has no `rounds` yet, so it can't read its file." });
      else if (there.length) verdict(note, { bad: false, note: "Press a method of a child to see where Python finds it." });
      else {
        note.className = "muted small";
        note.append("The game reads ", el("code", null, "pipelines/studio_fees.py"), ", and draws your classes here.");
      }
      box.replaceChildren(el("p", "tl-name", "The classes in your file"),
        el("div", "fa-tree", el("div", "fa-top", parent, round), el("div", "fa-kids", ...row)), say);
    });
    return box;
  }

  // ------------------------------------------------------------ ```frames: the rows and the money in every table of a pandas script, line after line
  //   priya or own: whose script it is
  function scriptTables(who) {
    const wait = el("p", "muted small", "The game runs the script on a copy of your files. The first time, this takes a few seconds …"), box = el("div", "tl fr fr-" + who, wait);
    const mine = who === "own", euros = (x) => "€" + x.toLocaleString("en-GB", { minimumFractionDigits: 2, maximumFractionDigits: 2 }), count = (n) => NUMBER.format(n) + (n === 1 ? " row" : " rows");
    const marked = (text) => text.split("`").map((part, n) => n % 2 ? el("code", null, part) : part);
    let last = "", chosen = null;

    // A few rows of one table. New columns have a colour, and so do the empty places.
    function sheet(s) {
      const head = el("tr", null, ...s.columns.map((c) => el("th", s.new.includes(c) ? "new" : "", c)));
      const rows = s.head.map((r) => el("tr", null, ...r.map((v, i) => el("td", (v === null ? "fr-nan" : "") + (s.new.includes(s.columns[i]) ? " new" : ""), v === null ? "NaN" : v))));
      if (s.rows > 5) rows.splice(3, 0, el("tr", "fr-gap", ...s.columns.map((_, i) => el("td", null, i ? "" : "… " + count(s.rows - 4)))));
      const table = el("table", null, el("thead", null, head), el("tbody", null, ...rows)), pane = el("div", "fr-table", table);
      pane.tabIndex = 0;
      pane.setAttribute("role", "region");
      pane.setAttribute("aria-label", "The table " + s.name + " after line " + s.line);
      return pane;
    }

    box.follow = (load) => live(box, async () => {
      let all;
      try { all = await load(); } catch (e) { if (!last) wait.textContent = e.message; return; }
      const got = all.missing ? null : all[who], mark = JSON.stringify([all.missing, got]);
      if (mark === last) return;
      last = mark;
      const name = el("p", "tl-name", mine ? "Your script, line by line" : "Priya's script, line by line");
      const say = (cls, ...text) => box.replaceChildren(name, el("p", cls, ...text));
      if (all.missing) return say("muted small", ...marked(all.missing));
      if (!got) return say("muted small", "As soon as there's a file ", el("code", null, "pipelines/goodwill.py"), ", you see here what every line of it does.");
      if (!got.steps.length && got.why) { const p = el("p", "tl-note"); verdict(p, { bad: true, note: got.why }); return box.replaceChildren(name, p); }
      if (!got.steps.length) return say("muted small", "Your script runs, but it doesn't make a table yet.");

      const total = all.total, most = total * 1.3, list = el("ol", "fr-steps"), below = el("div", "fr-below"), note = el("p", "tl-note");
      list.style.setProperty("--line", 100 / 1.3 + "%");
      const words = el("div", "pg-say", note);
      words.setAttribute("aria-live", "polite");
      const buttons = got.steps.map((s, i) => {
        const more = s.before ? s.rows - s.before.rows : 0, over = typeof s.money === "number" && s.money > most;
        const bar = el("i", "fr-bar" + (over ? " fr-over" : ""));
        bar.style.width = typeof s.money === "number" ? Math.min(100, Math.max(0, s.money / most * 100)) + "%" : "0";
        bar.style.transitionDelay = i * 90 + "ms";
        const track = el("span", "fr-track" + (s.money === null ? " fr-none" : s.money === "text" ? " fr-text" : ""), bar);
        const money = el("span", "fr-money", s.money === null ? "no money in this table" : s.money === "text" ? "the amounts are still text" : euros(s.money));
        const b = el("button", "fr-step" + (s.bad ? " bad" : ""), el("span", "fr-n", ICON(s.bad ? "x" : "check"), el("span", null, String(s.line))),
          el("span", "fr-code", el("code", null, s.code), el("small", null, el("b", null, s.name), " · " + count(s.rows), more && !(s.rows < 40 && s.before.rows > 100) ? el("em", null, (more > 0 ? "+" : "−") + NUMBER.format(Math.abs(more))) : null)),
          el("span", "fr-sum", money, track));
        b.type = "button";
        b.setAttribute("aria-label", "Line " + s.line + (s.bad ? ", a problem" : "") + ": " + s.name + ", " + count(s.rows) + ", " + money.textContent);
        b.addEventListener("click", () => { chosen = s.line + s.name; press(i); });
        list.append(el("li", null, b));
        return b;
      });
      const press = (i) => {
        const s = got.steps[i];
        buttons.forEach((b, n) => b.setAttribute("aria-pressed", String(n === i)));
        verdict(note, { bad: s.bad, note: s.say });
        below.replaceChildren(el("p", "fr-title", el("b", null, s.name), " after line " + s.line), sheet(s));
      };
      const parts = [name, el("p", "fr-legend muted small", el("i", "fr-mark"), "Support's total: " + euros(total)), list, words, below];
      if (got.end !== "done") {
        const stop = el("p", "tl-note");
        verdict(stop, { bad: true, note: got.own_stop ? "Then your own check stops the script. That's its job, so look for the first red line above." : got.why });
        parts.splice(3, 0, stop);
      }
      box.replaceChildren(...parts);
      const again = got.steps.findIndex((s) => s.line + s.name === chosen), bad = got.steps.findIndex((s) => s.bad);
      press(again >= 0 ? again : bad >= 0 ? bad : got.steps.length - 1);
    });
    return box;
  }

  // ------------------------------------------------------------ ```blueprint: the player's server as a building plan, and what the next `terraform apply` would do with each part
  function blueprint() {
    const wait = el("p", "muted small", "The game asks Terraform for a plan …"), box = el("div", "tl bp", wait);
    const LOOK = { server: "building", disk: "waves", database: "table", person: "users", right: "key", other: "box" };
    const KIND = { server: "The server", disk: "The disk", database: "The database", person: "The user", right: "The right", other: "A resource" };
    const DO = { same: "is built", new: "would be built", change: "would be changed", replace: "would be deleted and built again", delete: "would be deleted", lost: "would be lost" };
    const ticks = (text) => text.split("`").map((part, i) => i % 2 ? el("code", null, part) : part);
    let last = "", chosen = "";

    box.follow = (load) => live(box, async () => {
      let got;
      try { got = await load(); } catch (e) { if (!last) wait.textContent = e.message; return; }
      const mark = JSON.stringify(got);
      if (mark === last) return;
      last = mark;
      const name = el("p", "tl-name", "The plan of your server");
      if (got.missing) return box.replaceChildren(name, el("p", "muted small", ...ticks(got.missing)));
      if (got.error) {
        const e = got.error, note = el("p", "tl-note"), more = el("p", "bp-fix", ...ticks(e.fix));
        verdict(note, { bad: !e.guard, note: e.guard ? "Your guard works. " + e.what : e.what || e.said });
        return box.replaceChildren(name, el("p", "bp-said", el("code", null, "Error: " + e.said), e.where ? el("span", "muted small", ...ticks(e.where)) : null), note, more);
      }
      const buttons = new Map(), sum = el("strong", "pg-sum"), note = el("p", "tl-note"), list = el("ul", "bp-changes"), say = el("div", "pg-say", sum, note, list);
      say.setAttribute("aria-live", "polite");
      const press = (p) => {
        chosen = p ? p.id : "";
        buttons.forEach((b, id) => b.setAttribute("aria-pressed", String(id === chosen)));
        sum.textContent = p ? KIND[p.kind] + (p.kind === "right" ? "" : " " + p.name) : got.says.title;
        verdict(note, p ? { bad: p.bad, note: p.say } : { bad: got.says.bad, note: got.says.text });
        const same = p ? p.do === "same" : got.parts.every((x) => x.do === "same");
        note.classList.toggle("bp-soon", !note.classList.contains("bad") && !same);           // nothing has happened yet, so there's no green tick
        if (note.classList.contains("bp-soon")) note.firstChild.replaceWith(ICON("arrow"));
        list.replaceChildren(...(p && p.do !== "new" ? p.changes : []).map((c) => el("li", null, el("code", null, c.name), el("span", null, c.was), ICON("arrow"), el("b", null, c.will))));
      };
      const part = (p, ...inside) => {
        const b = el("button", "bp-part bp-" + p.do + (p.bad ? " bp-bad" : ""), ICON(LOOK[p.kind]), el("span", "bp-text", el("small", null, KIND[p.kind]), p.kind === "right" ? null : el("strong", null, p.name), ...inside),
          el("span", "bp-do", p.do === "same" ? ICON("check") : null, p.guard ? ICON("shield") : null, DO[p.do]));
        b.type = "button";
        b.addEventListener("click", () => press(chosen === p.id ? null : p));
        if (p.guard) b.title = "It has a guard: Terraform refuses to delete it";
        buttons.set(p.id, b);
        return b;
      };
      const of = (kind) => got.parts.filter((p) => p.kind === kind), ghost = (kind, text) => el("span", "bp-ghost", ICON(LOOK[kind]), text);
      const right = (p) => {
        const all = [...new Set([...p.more.file, ...p.more.real])];
        return part(p, el("span", "bp-rights", ...all.map((r) => el("em", !p.more.file.includes(r) ? "bp-less" : p.do !== "new" && !p.more.real.includes(r) ? "bp-more" : "", r))));
      };
      const servers = of("server"), bases = of("database"), house = el("div", "bp-house" + (servers.length && servers.every((p) => p.do === "new") ? " bp-dashed" : servers.some((p) => p.bad) ? " bp-lost" : ""),
        ...(servers.length ? servers.map((p) => part(p, p.more.port ? el("span", "bp-port", "port " + p.more.port) : null)) : [ghost("server", "no server in your file yet")]),
        ...(bases.length ? bases.map((p) => part(p)) : [ghost("database", "the database comes in step 4")]));
      const people = el("div", "bp-people", ...(of("person").length ? of("person").map((p) => part(p)) : [ghost("person", "Priya comes in step 4")]), ...of("right").map(right), ...of("other").map((p) => part(p)));
      const ground = el("div", "bp-ground", ...(of("disk").length ? of("disk").map((p) => part(p)) : [ghost("disk", "no disk in your file yet")]));
      const paper = el("div", "bp-paper" + (of("right").length ? " bp-open" : ""), people, el("span", "bp-way"), house, el("span", "bp-pipe"), ground);
      box.replaceChildren(name, paper, say);
      const again = got.parts.find((p) => p.id === chosen);
      press(again && !got.says.bad ? again : null);
    });
    return box;
  }

  // ------------------------------------------------------------ dress a rendered guide
  const CALLOUTS = [
    { cls: "see", icon: "eye", test: (p) => /^You should see/.test(p.textContent) && p.firstElementChild && p.firstElementChild.tagName === "EM" },
    { cls: "turn", icon: "pencil", test: (p) => /^Your turn/.test(p.textContent) && p.firstElementChild && p.firstElementChild.tagName === "STRONG" },
    { cls: "read", icon: "lesson", test: (p) => /^How to read it/.test(p.textContent) && p.firstElementChild && p.firstElementChild.tagName === "STRONG" },
  ];

  // "Run it. You should see …": the result gets a paragraph of its own, so it gets its box, too
  function apart(p) {
    const see = [...p.children].find((e) => e.tagName === "EM" && /^You should see/.test(e.textContent));
    if (!see) return;
    let before = "";
    for (let n = p.firstChild; n !== see; n = n.nextSibling) before += n.textContent;
    if (!/[.!?…]\)?\s*$/.test(before)) return;      // in the middle of a sentence, or right at the start
    const rest = el("p");
    while (see.nextSibling) rest.append(see.nextSibling);
    rest.prepend(see);
    p.after(rest);
  }

  function dress(root) {
    [...root.children].forEach((p) => { if (p.tagName === "P") apart(p); });
    root.querySelectorAll('pre.code[data-lang="timeline"]').forEach((pre) => pre.replaceWith(timeline(pre.textContent)));
    root.querySelectorAll('pre.code[data-lang="pages"]').forEach((pre) => pre.replaceWith(pages(pre.textContent)));
    root.querySelectorAll('pre.code[data-lang="pipe"]').forEach((pre) => pre.replaceWith(pipe(pre.textContent)));
    root.querySelectorAll('pre.code[data-lang="memory"]').forEach((pre) => pre.replaceWith(memory(pre.textContent)));
    root.querySelectorAll('pre.code[data-lang="mydata"]').forEach((pre) => pre.replaceWith(myData(pre.textContent.trim())));
    root.querySelectorAll('pre.code[data-lang="lesson"]').forEach((pre) => pre.replaceWith(Lessons[pre.textContent.trim()]()));
    root.querySelectorAll('pre.code[data-lang="tables"]').forEach((pre) => pre.replaceWith(tables()));
    root.querySelectorAll('pre.code[data-lang="players"]').forEach((pre) => pre.replaceWith(players(pre.textContent)));
    root.querySelectorAll('pre.code[data-lang="visits"]').forEach((pre) => pre.replaceWith(appVisits()));
    root.querySelectorAll('pre.code[data-lang="parts"]').forEach((pre, n) => pre.replaceWith(parts(n, pre.textContent.trim())));
    root.querySelectorAll('pre.code[data-lang="rules"]').forEach((pre, n) => pre.replaceWith(rules(n, pre.textContent.trim())));
    root.querySelectorAll('pre.code[data-lang="lineage"]').forEach((pre, n) => pre.replaceWith(lineage(n, pre.textContent.trim())));
    root.querySelectorAll('pre.code[data-lang="locks"]').forEach((pre, n) => pre.replaceWith(locks(n)));
    root.querySelectorAll('pre.code[data-lang="streaks"]').forEach((pre) => pre.replaceWith(streaks()));
    root.querySelectorAll('pre.code[data-lang="forget"]').forEach((pre) => pre.replaceWith(forget(pre.textContent.trim())));
    root.querySelectorAll('pre.code[data-lang="invites"]').forEach((pre) => pre.replaceWith(invites(pre.textContent.trim())));
    root.querySelectorAll('pre.code[data-lang="copies"]').forEach((pre) => pre.replaceWith(copies(pre.textContent)));
    root.querySelectorAll('pre.code[data-lang="team"]').forEach((pre) => pre.replaceWith(team()));
    root.querySelectorAll('pre.code[data-lang="family"]').forEach((pre) => pre.replaceWith(family()));
    root.querySelectorAll('pre.code[data-lang="blueprint"]').forEach((pre) => pre.replaceWith(blueprint()));
    root.querySelectorAll('pre.code[data-lang="frames"]').forEach((pre) => pre.replaceWith(scriptTables(pre.textContent.trim())));
    root.querySelectorAll('pre.code[data-lang="funnel"]').forEach((pre) => pre.replaceWith(funnel()));
    root.querySelectorAll('pre.code[data-lang="abtest"]').forEach((pre) => pre.replaceWith(AB[pre.textContent.trim()]()));
    root.querySelectorAll('pre.code[data-lang="revenue"]').forEach((pre) => pre.replaceWith(RV[pre.textContent.trim()]()));
    root.querySelectorAll("pre.code").forEach((pre) => {
      const code = pre.querySelector("code");
      const before = pre.previousElementSibling ? pre.previousElementSibling.textContent : "";
      const kind = kindOf(pre.dataset.lang, code.textContent, before);
      paint(code, kind.lang);
      if (/^Traceback /.test(code.textContent)) traceback(code);
      const bar = el("div", "code-bar", el("span", "code-name", ICON(kind.icon), kind.name));
      if (kind.cls !== "is-output") {   // every block that you type or paste has a Copy button
        const btn = el("button", "copy-btn", "Copy");
        btn.type = "button";
        btn.setAttribute("aria-label", "Copy this code");
        btn.addEventListener("click", async () => {
          const ok = await copy(code);
          btn.textContent = ok ? "Copied ✓" : "Selected: press Ctrl+C";
          btn.classList.toggle("ok", ok);
          setTimeout(() => { btn.textContent = "Copy"; btn.classList.remove("ok"); }, 1800);
        });
        bar.append(btn);
      }
      const typed = kind.cls === "is-terminal" || /^(sql|python)$/.test(pre.dataset.lang || "");   // the next thing to do, and not a result
      const box = el("div", "code-box" + (kind.cls ? " " + kind.cls : "") + (typed ? " to-type" : "") + ("watch" in pre.dataset ? " can-watch" : ""));
      pre.replaceWith(box);
      box.append(bar, pre);
    });

    [...root.children].forEach((p) => {
      if (p.tagName !== "P") return;
      const kind = CALLOUTS.find((c) => c.test(p));
      if (!kind) return;
      const body = el("div", "callout-body");
      const next = p.nextElementSibling;
      p.replaceWith(el("div", "callout " + kind.cls, ICON(kind.icon), body));
      body.append(p);
      // "You should see something like this:" belongs together with the block or the list after it
      if (/:$/.test(p.textContent.trim()) && next && next.matches(".code-box, ul, ol, .table-wrap") && !(kind.cls === "see" && next.matches(".to-type"))) body.append(next);
    });
    return root;
  }

  // ------------------------------------------------------------ steps and sections
  // Puts everything between two headings into one section. "Step 3. Describe the table" becomes a numbered step.
  // Returns [{n, title, node}]: n is null for a section that isn't a step.
  function sections(root) {
    const out = [];
    let box = null;
    [...root.children].forEach((node) => {
      if (node.tagName === "H3") {
        const step = node.textContent.match(/^Step (\d+)\.\s*/);
        box = el("section", step ? "gstep" : "gsec");
        node.replaceWith(box);
        if (step) {   // "Step 3. " moves into the badge, the rest of the heading keeps its formatting
          const first = node.firstChild;
          first.textContent = first.textContent.replace(/^Step \d+\.\s*/, "");
          node.prepend(el("span", "sr", "Step " + step[1] + ". "));
        }
        out.push({ n: step ? +step[1] : null, title: node.textContent.replace(/^Step \d+\.\s*/, ""), node: box });
        box.append(node);
      } else if (box) box.append(node);
    });
    return out;
  }

  window.GUIDE = { dress, sections, paint };
})();
