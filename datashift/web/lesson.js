/* Pictures to play with, for the lessons. 1.4: what an app reads and what a report reads, a server that stops in the middle of a payment,
   and a copy that has to find the changes. 4.1: what a query reads and costs, and the same work on more machines.
   5.1: who runs first, and three ways to save a model. 6.1: one night with Airflow.
   7.1: four signals for bad data, and a week with wrong numbers. 8.1: four answers to one question, and two numbers that can't be added up.
   Everything in them is made up, so they need neither the server nor the player's database. */
(function () {
  "use strict";

  const el = (tag, cls, ...kids) => {
    const e = document.createElement(tag);
    if (cls) e.className = cls;
    e.append(...kids.filter((k) => k != null));
    return e;
  };
  const words = (s) => s.split("`").map((w, i) => i % 2 ? el("code", null, w) : w);
  const button = (cls, label, onclick) => {
    const b = el("button", cls, label);
    b.type = "button";
    b.addEventListener("click", onclick);
    return b;
  };
  // The sentence under a picture. `bad` is true for a problem, false when everything is right, and null when there's nothing to judge yet
  function teller() {
    const sum = el("strong", "pg-sum"), note = el("p"), box = el("div", "pg-say", sum, note);
    box.setAttribute("aria-live", "polite");
    box.tell = (title, text, bad = null) => {
      sum.textContent = title;
      note.className = bad === null ? "ad-plain" : "tl-note" + (bad ? " bad" : "");
      note.replaceChildren(...(bad === null ? words(text) : [ICON(bad ? "x" : "check"), el("span", null, ...words(text))]));
    };
    return box;
  }
  const press = (tabs, on) => tabs.forEach((t, i) => t.setAttribute("aria-pressed", String(i === on)));

  // ------------------------------------------------------------ one row, or all of them
  const ROWS = 240;
  function rows() {
    const map = el("div", "ad-rows"), say = teller();
    map.setAttribute("aria-hidden", "true");
    for (let i = 0; i < ROWS; i++) {
      const square = el("i");
      square.style.setProperty("--n", i);
      map.append(square);
    }
    const mine = 101;
    const JOBS = [
      { name: "Show one bet", does: () => map.children[mine].classList.add("ad-read"),
        say: ["1 row read", "A player opens the app and looks at their bet. The database goes straight to this row, and doesn't touch the others."] },
      { name: "The bet is won", does: () => map.children[mine].classList.add("ad-write"),
        say: ["1 row changed", "The match is over, and the app writes `won` into this row. Thousands of players can do things like this at the same moment, because everyone needs only a row or two."] },
      { name: "Place a new bet", does: () => map.append(el("i", "ad-write ad-extra")),
        say: ["1 row added", "One more row at the end. The other rows don't matter for it."] },
      { name: "Revenue per country", does: () => [...map.children].forEach((s) => s.classList.add("ad-scan")),
        say: ["All " + ROWS + " rows read", "Maya's report needs every bet. Here that's " + ROWS + " squares, in your own table it will be 100,000, and in a big company it's billions. While the database reads them, it has less time for the players."] },
    ];
    const tabs = JOBS.map((job, n) => button("lc-tab" + (n === 3 ? " ad-report" : ""), job.name, () => {
      press(tabs, n);
      map.querySelectorAll(".ad-extra").forEach((s) => s.remove());
      [...map.children].forEach((s) => { s.className = ""; });
      void map.offsetWidth;             // so the colours start again when the same button is pressed twice
      job.does();
      say.tell(...job.say);
    }));
    press(tabs, -1);
    say.tell("Nothing is read yet", "Press the four buttons, one after the other.");
    return el("div", "tl ad", el("p", "tl-name", "Every square is one row in the table of bets"), map, el("div", "lc-tabs", ...tabs), say);
  }

  // ------------------------------------------------------------ the server stops between two lines
  const LINES = ["UPDATE wallets SET balance = balance - 50 WHERE player = 'anna';", "INSERT INTO payments VALUES ('anna', 50);"];
  const calm = () => matchMedia("(prefers-reduced-motion: reduce)").matches;
  function crash() {
    const say = teller(), code = el("div", "ad-lines"), wallet = el("b"), paid = el("b");
    const box = (name, value, icon) => el("div", "ad-box", ICON(icon), el("span", null, name), value);
    const first = box("Anna's wallet", wallet, "coins"), second = box("Payment to her bank", paid, "building");
    let safe = false, turn = 0;
    const set = (money, payment) => {
      wallet.textContent = "€" + money;
      paid.textContent = payment ? "€50" : "nothing yet";
      first.classList.toggle("ad-changed", money !== 80);
      second.classList.toggle("ad-changed", payment);
    };
    const list = () => (safe ? ["BEGIN;", ...LINES, "COMMIT;"] : LINES);
    function fresh() {
      turn++;                           // an older run that still waits stops here
      code.replaceChildren(...list().map((line) => {
        const row = el("div", "ad-line", el("code", null, line), el("small"));
        row.setAttribute("role", "listitem");
        return row;
      }));
      set(80, false);
      [first, second].forEach((b) => b.classList.remove("ad-lost"));
    }
    const mark = (i, cls, text) => { const row = code.children[i]; row.className = "ad-line " + cls; row.lastChild.textContent = text; };
    async function run(plug) {
      fresh();
      const me = turn, n = list().length, stop = safe ? 2 : 1;
      say.tell("It runs …", "Line by line, from top to bottom.");
      for (let i = 0; i < n; i++) {
        if (!calm()) await new Promise((done) => setTimeout(done, 650));
        if (me !== turn) return;
        if (plug && i === stop) {
          for (let k = i; k < n; k++) mark(k, "ad-never", "never ran");
          if (safe) { mark(1, "ad-undone", "taken back"); set(80, false); }
          else first.classList.add("ad-lost");
          if (safe) say.tell("Nothing is lost", "The server starts again and finds a `BEGIN` without a `COMMIT`. So it takes the first line back. Anna still has her €80, and she can try again.", false);
          else say.tell("€50 has disappeared", "It has left Anna's wallet, and no payment was written. When the server is back, it can't know that something is missing. Somebody finds out when Anna writes to Support.", true);
          return;
        }
        mark(i, "ad-done", "done");
        if (list()[i] === LINES[0]) set(30, false);
        if (list()[i] === LINES[1]) set(30, true);
      }
      if (safe) say.tell("Both lines are saved", "`COMMIT` makes them final, together. Now pull the plug.", false);
      else say.tell("Both lines are saved", "It works, like on most days. Now pull the plug.", false);
    }
    code.setAttribute("role", "list");
    const start = () => { fresh(); say.tell("Anna takes €50 out of her wallet", "For this, the app writes two lines: one into `wallets` and one into `payments`."); };
    const tabs = ["Without a transaction", "With a transaction"].map((name, i) => button("lc-tab", name, () => { safe = i === 1; press(tabs, i); start(); }));
    press(tabs, 0);
    start();
    return el("div", "tl ad", el("div", "lc-tabs", ...tabs), code, el("div", "ad-two", first, second),
      el("div", "ad-go", button("btn", "Run it", () => run(false)), button("btn ad-plug", "Run it, and pull the plug", () => run(true))), say);
  }

  // ------------------------------------------------------------ a copy that looks for the changes
  // The picture remembers only what happened. So another way to look for changes can play the same day again.
  const START = [[1, "won", 540, 630], [2, "open", 570, 570], [3, "open", 615, 615], [4, "lost", 600, 690]];      // bet, status, placed_at and updated_at in minutes
  const clock = (min) => String(Math.floor(min / 60)).padStart(2, "0") + ":" + String(min % 60).padStart(2, "0");
  const WAYS = [
    { name: "placed_at", code: true, asks: (t) => "Which rows have a `placed_at` after " + t + "?", finds: (b, t) => b.placed > t },
    { name: "updated_at", code: true, asks: (t) => "Which rows have an `updated_at` after " + t + "?", finds: (b, t) => b.updated > t },
    { name: "the change log", asks: (t) => "What has the database written into its log since " + t + "?", finds: (b, t) => b.touched > t },
  ];
  const RESULTS = ["won", "lost", "lost", "won", "lost"];

  function play(events, way) {
    const app = START.map(([id, status, placed, updated]) => ({ id, status, placed, updated, touched: updated }));
    const copy = app.map((b) => ({ ...b }));
    let now = 720, last = 720, ended = 0, told = null;
    for (const what of events) {
      now += 30;
      if (what === "bet") {
        const b = { id: app.length + 1, status: "open", placed: now, updated: now, touched: now };
        app.push(b);
        told = ["Bet " + b.id + " is new", "One more row, with the same time in `placed_at` and `updated_at`."];
      } else if (what === "end") {
        const b = app.find((x) => x.status === "open");
        Object.assign(b, { status: RESULTS[ended++], updated: now, touched: now });
        told = ["Bet " + b.id + " is " + b.status, "The app writes over the row, so the old word `open` is gone. It also sets `updated_at`. But `placed_at` stays the same."];
      } else if (what === "fix") {
        Object.assign(app[0], { status: "cancelled", touched: now });
        told = ["Sam repairs bet 1 by hand", "This match was stopped, so the bet is `cancelled` and not `won`. Sam is in a hurry, and forgets to set `updated_at`."];
      } else {
        const found = app.filter((b) => WAYS[way].finds(b, last));
        found.forEach((b) => { const i = copy.findIndex((c) => c.id === b.id); if (i < 0) copy.push({ ...b }); else copy[i] = { ...b }; });
        const asks = WAYS[way].asks(clock(last));
        last = now;
        const wrong = app.filter((b) => (copy.find((c) => c.id === b.id) || {}).status !== b.status);
        const got = found.length ? " You get " + found.length + (found.length === 1 ? " row." : " rows.") : " You get nothing.";
        told = wrong.length
          ? [wrong.length === 1 ? "Your copy is wrong, and nobody tells you" : "Your copy has " + wrong.length + " wrong rows, and nobody tells you",
            asks + got + " " + wrong.map((b) => "Bet " + b.id + " is `" + b.status + "` in the app, but still `" + copy.find((c) => c.id === b.id).status + "` in your copy.").join(" "), true]
          : ["Your copy is right", asks + got + " Now every row is the same as in the app.", false];
      }
    }
    return { app, copy, last, now, told };
  }

  function copying() {
    const say = teller(), left = el("div", "ad-side"), right = el("div", "ad-side");
    let events = [], way = 0;
    const MOVES = [["bet", "A player bets"], ["end", "A match ends"], ["fix", "Sam repairs a bet"], ["copy", "Copy the changes"]];
    const moves = MOVES.map(([what, name]) => button("btn" + (what === "copy" ? " primary" : ""), name, () => { events.push(what); draw(); }));
    const again = button("btn ad-again", "Start again", () => { events = []; draw(); });
    const tabs = WAYS.map((w, i) => button("lc-tab", w.code ? el("code", null, w.name) : w.name, () => { way = i; draw(); }));
    const table = (name, hint, list, mark) => [el("p", "tl-name", name, el("small", null, hint)), el("table", "ad-table",
      el("thead", null, el("tr", null, ...["bet_id", "status", "placed_at", "updated_at"].map((c) => el("th", null, c)))),
      el("tbody", null, ...list.map((b) => el("tr", mark(b), el("td", null, String(b.id)), el("td", null, el("b", "ad-" + b.status, b.status)), el("td", null, clock(b.placed)), el("td", null, clock(b.updated))))))];
    function draw() {
      const s = play(events, way), fresh = events[events.length - 1];
      const twin = (b) => s.copy.find((c) => c.id === b.id);
      const wrong = (b) => b.touched <= s.last && twin(b).status !== b.status;           // the copy has looked since then, and hasn't seen it
      left.replaceChildren(...table("The database of the app", "now " + clock(s.now), s.app, (b) => b.touched > s.last || fresh !== "copy" && b.touched === s.now ? "ad-new" : ""));
      right.replaceChildren(...table("Your copy", "from " + clock(s.last), s.copy, (c) => (wrong(s.app.find((b) => b.id === c.id)) ? "ad-wrong" : "")));
      press(tabs, way);
      const many = (what) => events.filter((e) => e === what).length;
      moves[0].disabled = many("bet") === 3;
      moves[1].disabled = !s.app.some((b) => b.status === "open");
      moves[2].disabled = many("fix") === 1;
      moves[3].disabled = !fresh || fresh === "copy";
      again.disabled = !fresh;
      if (s.told) say.tell(...s.told);
      else say.tell("It's 12:00, and both sides are the same", "Your script has just copied everything. Now let something happen in the app, and then copy the changes.");
    }
    draw();
    return el("div", "tl ad ad-copy", el("div", "ad-ways", el("p", "tl-name", "How does your script look for changes?"), el("div", "lc-tabs", ...tabs)),
      el("div", "ad-two", left, right), el("div", "ad-go", ...moves, again), say);
  }

  // ------------------------------------------------------------ 4.1: what a query reads, and what that costs
  // The table is a made-up one of 2 TB. Every column is as wide as its part of the data, so the coloured area is what you pay for.
  const SIZES = { bet_id: 240, player_id: 200, game_id: 90, stake: 180, payout: 130, status: 40, placed_at: 360, settled_at: 380, updated_at: 380 };      // GB
  const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
  const PRICE = 5 / 1000;               // dollars for a GB
  const dollars = (n) => "$" + (n < 100 ? n.toFixed(2) : Math.round(n).toLocaleString("en-GB"));
  const pair = (name, value, note) => el("div", "ad-fact", el("span", null, name), el("b", null, value), note ? el("small", null, note) : null);

  function bill() {
    const names = Object.keys(SIZES), say = teller(), sql = el("code"), facts = el("div", "ad-facts"), map = el("div", "ad-scans");
    map.style.gridTemplateColumns = "34px " + names.map((n) => "minmax(13px, " + SIZES[n] + "fr)").join(" ");
    map.setAttribute("aria-hidden", "true");
    map.append(el("span"), ...names.map((n) => el("span", "ad-col", n)));
    const cells = MONTHS.map((month) => {
      map.append(el("span", "ad-month", month));
      return names.map((name) => { const cell = el("i"); cell.title = name + ", " + month; map.append(cell); return [name, cell]; });
    });
    const at = { table: 0, columns: 0, rows: 0 };
    const CHOICES = [
      ["table", "The table", ["one big table", "one part for each month", "a mart with one row per day"]],
      ["columns", "The columns", ["all of them", "only two"]],
      ["rows", "The rows", ["all of them", "LIMIT 10", "only December"]],
    ];
    const groups = CHOICES.map(([key, name, options]) => {
      const tabs = options.map((o, i) => button("lc-tab", o, () => { at[key] = i; draw(); }));
      return { key, tabs, box: el("div", "ad-choice", el("span", null, name), el("div", "lc-tabs", ...tabs)) };
    });
    function draw() {
      const mart = at.table === 2, parts = at.table === 1, december = at.rows === 2;
      const read = mart ? [] : at.columns ? ["stake", "placed_at"] : names, months = parts && december ? 1 : 12;
      const gb = read.reduce((sum, n) => sum + SIZES[n], 0) * months / 12, cost = gb * PRICE;
      groups.forEach((g) => { press(g.tabs, mart && g.key !== "table" ? -1 : at[g.key]); if (g.key !== "table") g.tabs.forEach((t) => { t.disabled = mart; }); });
      cells.forEach((row, i) => row.forEach(([name, cell]) => { cell.className = read.includes(name) && i >= 12 - months ? "on" : ""; }));
      map.classList.toggle("ad-parts", parts);
      map.classList.toggle("ad-asleep", mart);
      sql.textContent = mart ? "SELECT day, stakes\nFROM marts.stakes_per_day\nWHERE day >= '2026-12-01';"
        : "SELECT " + (at.columns ? "placed_at, stake" : "*") + "\nFROM bets" + (december ? "\nWHERE placed_at >= '2026-12-01'" : "") + (at.rows === 1 ? "\nLIMIT 10" : "") + ";";
      facts.replaceChildren(pair("It reads", mart ? "a few KB" : Math.round(gb).toLocaleString("en-GB") + " GB"), pair("It costs", mart ? "almost $0" : dollars(cost)),
        pair("50 people, 20 days", mart ? "almost $0" : dollars(cost * 1000), "once a day each"));
      if (mart) say.tell("The big table sleeps", "Somebody has added up the stakes of each day once, after the last load. Now 50 people read a few hundred small rows, and never touch the 2 TB.", false);
      else if (parts && december && at.columns) say.tell("45 GB, and not 2,000", "Two columns of one month. The database needs nothing else for the question, and so you pay for nothing else.", false);
      else {
        const why = [];
        if (at.rows === 1) why.push("`LIMIT 10` doesn't help: it only says how many rows you get back. The database has read everything before.");
        if (december) why.push(parts ? "Only one of the twelve parts is open." : "You get only December. But in one big table, the database doesn't know where December is, so it looks at all twelve months.");
        if (parts && !december) why.push("The parts don't help yet, because your query wants every month.");
        why.push(at.columns ? "It leaves seven columns alone, because every column is stored on its own." : "You pay for all nine columns, and most of them you don't need.");
        say.tell(gb === 2000 ? "It reads everything" : "It reads " + Math.round(gb / 20) + "% of the table", why.join(" "));
      }
    }
    draw();
    return el("div", "tl ad ad-bill", ...groups.map((g) => g.box), el("pre", "ad-sql", sql), facts, map, say);
  }

  // ------------------------------------------------------------ 4.1: the same work on more machines
  const WORK = 16, HOUR = 3;            // pieces of one minute each, and dollars for one machine and one hour
  function machines() {
    const say = teller(), lanes = el("div", "ad-lanes"), facts = el("div", "ad-facts"), COUNTS = [1, 2, 4, 8];
    lanes.setAttribute("aria-hidden", "true");
    let n = 0, stays = false;
    const many = COUNTS.map((c, i) => button("lc-tab", String(c), () => { n = i; draw(); }));
    const after = ["they stop", "they stay on"].map((name, i) => button("lc-tab", name, () => { stays = i === 1; draw(); }));
    function draw() {
      const m = COUNTS[n], minutes = WORK / m, cost = WORK / 60 * HOUR, day = m * 24 * HOUR;
      press(many, n);
      press(after, stays ? 1 : 0);
      lanes.replaceChildren(...Array.from({ length: m }, () => {
        const lane = el("div", "ad-lane", ...Array.from({ length: minutes }, () => el("i")), stays && minutes < WORK ? el("span") : null);
        if (stays && minutes < WORK) lane.lastChild.style.gridColumn = "span " + (WORK - minutes);
        return lane;
      }));
      facts.replaceChildren(pair("Maya waits", minutes + " minutes"), pair("The work costs", dollars(cost)), pair("The whole day costs", dollars(stays ? day : cost)));
      const name = m === 1 ? "One machine" : m + " machines";
      if (stays) say.tell(name + " with nothing to do", "The work was done after " + minutes + " minutes. Nobody has stopped " + (m === 1 ? "the machine" : "the machines") + ", so you pay for the other 23 hours and " + (60 - minutes) + " minutes, too.", true);
      else if (m === 1) say.tell("It works, but slowly", "The query has 16 pieces of work, and one machine does one after the other. Now give it more machines.");
      else say.tell("The same price, but " + (m === 2 ? "twice" : m + " times") + " as fast", m + " machines cost " + (m === 2 ? "twice" : m + " times") + " as much for each minute. But they need only " + minutes + " minutes and not 16, so the bill is the same.", false);
    }
    draw();
    return el("div", "tl ad", el("div", "ad-choice", el("span", null, "Machines"), el("div", "lc-tabs", ...many)), el("div", "ad-choice", el("span", null, "After the query"), el("div", "lc-tabs", ...after)), lanes,
      el("div", "db-ends", el("span", null, "start"), el("span", null, "16 minutes")), facts, say);
  }

  // ------------------------------------------------------------ boxes that depend on each other (5.1 and 6.1)
  const wait = (ms) => calm() ? Promise.resolve() : new Promise((done) => setTimeout(done, ms));
  // `rows` are the names from top to bottom. A link only goes from one row to the next. `chosen` gets the name of a box that somebody has pressed
  function graph(rows, links, chosen) {
    const box = el("div", "ad-graph"), nodes = {}, lines = [], GAP = 30;
    const x = (row, name) => (row.indexOf(name) + 0.5) / row.length * 100;
    rows.forEach((row, i) => {
      if (i) {
        const gap = el("div", "ad-gap"), here = links.filter(([a, b]) => rows[i - 1].includes(a) && row.includes(b));
        gap.innerHTML = '<svg viewBox="0 0 100 ' + GAP + '" preserveAspectRatio="none" aria-hidden="true">' + here.map(([a, b]) => {
          const from = x(rows[i - 1], a), to = x(row, b);
          return '<path d="M' + from + " 0C" + from + " " + GAP / 2 + " " + to + " " + GAP / 2 + " " + to + " " + GAP + '"/>';
        }).join("") + "</svg>";
        gap.querySelectorAll("path").forEach((path, n) => lines.push([here[n], path]));
        box.append(gap);
      }
      box.append(el("div", "ad-row", ...row.map((name) => {
        const node = chosen ? button("ad-node", el("code", null, name), () => chosen(name)) : el("div", "ad-node", el("code", null, name));
        node.append(el("small"));
        return nodes[name] = node;
      })));
      box.lastChild.style.gridTemplateColumns = "repeat(" + row.length + ", minmax(0, 1fr))";
    });
    const reach = (name, from, to) => {         // everything before a box, or everything after it
      const found = new Set(), look = (n) => links.forEach((l) => { if (l[from] === n && !found.has(l[to])) { found.add(l[to]); look(l[to]); } });
      look(name);
      return found;
    };
    box.before = (name) => reach(name, 1, 0);
    box.after = (name) => reach(name, 0, 1);
    box.set = (name, state, text) => { nodes[name].dataset.state = state; nodes[name].lastChild.textContent = text; };
    box.light = (names) => {
      Object.entries(nodes).forEach(([name, node]) => node.classList.toggle("ad-lit", names.has(name)));
      lines.forEach(([[a, b], path]) => path.classList.toggle("ad-lit", names.has(a) && names.has(b)));
    };
    return box;
  }

  // ------------------------------------------------------------ 5.1: who runs first?
  const RAW = ["raw.players", "raw.bets", "raw.games"], STAGING = ["stg_players", "stg_bets", "stg_games"], MARTS = ["dim_players", "fct_bets", "dim_games"], REPORTS = ["ggr_per_country", "ggr_per_game"];
  const REFS = [...RAW.map((r, i) => [r, STAGING[i]]), ...STAGING.map((s, i) => [s, MARTS[i]]),
    ["dim_players", "ggr_per_country"], ["fct_bets", "ggr_per_country"], ["fct_bets", "ggr_per_game"], ["dim_games", "ggr_per_game"]];
  function models() {
    const say = teller(), all = [...STAGING, ...MARTS, ...REPORTS];
    let there = new Set(), turn = 0;
    const parents = (name) => REFS.filter(([, b]) => b === name).map(([a]) => a);
    const g = graph([RAW, STAGING, MARTS, REPORTS], REFS, (name) => {
      const before = g.before(name), after = g.after(name);
      g.light(new Set([name, ...before, ...after]));
      const mine = parents(name).map((p) => RAW.includes(p) ? "{{ source('raw', '" + p.slice(4) + "') }}" : "{{ ref('" + p + "') }}");
      say.tell(name, RAW.includes(name) ? "This table comes from the app. When something is wrong in it, " + after.size + " models get it, too."
        : "Its file says " + mine.map((m) => "`" + m + "`").join(" and ") + ". That's all that dbt needs to know. " + (after.size ? "When this model is wrong, " + after.size + (after.size === 1 ? " other is" : " others are") + " wrong, too." : "Nothing comes after it: people read it."));
    });
    const calmDown = () => { turn++; g.light(new Set()); RAW.forEach((r) => g.set(r, "raw", "from the app")); all.forEach((n) => g.set(n, "", "")); return turn; };
    async function byName() {
      const me = calmDown();
      let failed = 0;
      say.tell("The files run from A to Z …", "`dim_games` comes first, because D comes early in the alphabet.");
      for (const name of [...all].sort()) {
        g.set(name, "run", "runs");
        await wait(420);
        if (me !== turn) return;
        const missing = parents(name).find((p) => !RAW.includes(p) && !there.has(p));
        if (missing) { failed++; g.set(name, "bad", "no " + missing); } else { there.add(name); g.set(name, "ok", "done"); }
      }
      if (failed) say.tell(failed + " of " + all.length + " files have failed", "They wanted to read tables that nobody had made yet. Press the same button again.", true);
      else say.tell("This time, nothing fails. But is it right?", "Every file writes a table. The marts come before the staging files, so they have read the `stg_` tables of the run before: old data. No error tells you.", true);
    }
    async function build(bad) {
      const me = calmDown(), skip = bad ? g.after("stg_bets") : new Set();
      say.tell("dbt reads every `ref()` first …", "Then it knows who has to wait for whom.");
      await wait(500);
      for (const row of [STAGING, MARTS, REPORTS]) {
        if (me !== turn) return;
        row.forEach((n) => { if (!skip.has(n)) g.set(n, "run", "runs"); });
        await wait(750);
        if (me !== turn) return;
        row.forEach((n) => { if (skip.has(n)) g.set(n, "skip", "skipped"); else if (bad && n === "stg_bets") g.set(n, "bad", "test failed"); else { there.add(n); g.set(n, "ok", "done"); } });
      }
      if (bad) say.tell("dbt stops in the right place", "A test has found a bet with a status that nobody knows. So dbt leaves out the " + skip.size + " models that come after `stg_bets`. The reports show the numbers of yesterday: old, but right.", false);
      else say.tell("Everything is there, after one run", "First staging, then the marts, then the reports. What doesn't depend on each other runs at the same time.", false);
    }
    calmDown();
    say.tell("Eight models, and nobody has written down the order", "Press a button. Or press a box, to see what comes before it and after it.");
    return el("div", "tl ad", g, el("div", "ad-go", button("btn", "Run the files from A to Z", byName), button("btn primary", "dbt build", () => build(false)), button("btn", "dbt build, with a bad row in stg_bets", () => build(true))), say);
  }

  // ------------------------------------------------------------ 5.1: three ways to save a model
  function saved() {
    const say = teller(), cards = el("div", "ad-three");
    const KINDS = [["view", "saves only the query"], ["table", "saves the result"], ["incremental", "adds what's new"]];
    let events = [];
    const num = (n) => n.toLocaleString("en-GB");
    function count() {
      let bets = 1000, built = 1000, shown = [null, null, null], runs = 0, opens = 0;
      const dbt = [0, 0, 0], people = [0, 0, 0];
      for (const what of events) {
        if (what === "bets") bets += 100;
        else if (what === "dbt") { runs++; dbt[1] += bets; dbt[2] += bets - built; built = bets; }
        else { opens++; people[0] += bets; people[1] += 30; people[2] += 30; shown = [bets, built, built]; }
      }
      return { bets, built, shown, dbt, people, runs, opens };
    }
    function draw() {
      const c = count(), last = events[events.length - 1], most = Math.max(1000, ...KINDS.map((_, i) => c.dbt[i] + c.people[i]));
      cards.replaceChildren(...KINDS.map(([name, does], i) => {
        const bar = el("span", "ad-stack", el("i", "ad-by-dbt"), el("i", "ad-by-people"));
        bar.children[0].style.width = c.dbt[i] / most * 100 + "%";
        bar.children[1].style.width = c.people[i] / most * 100 + "%";
        const old = c.shown[i] !== null && c.shown[i] < c.bets;
        return el("div", "ad-kind", el("strong", null, name), el("small", null, does), bar,
          el("p", null, el("i", "ad-by-dbt"), "dbt has read ", el("b", null, num(c.dbt[i]))), el("p", null, el("i", "ad-by-people"), "people have read ", el("b", null, num(c.people[i]))),
          el("p", "ad-seen" + (old ? " ad-old" : ""), c.shown[i] === null ? "nobody has looked yet" : "the dashboard showed " + num(c.shown[i]) + " bets"));
      }));
      again.disabled = !last;
      moves[1].disabled = last === "dbt";
      if (!last) say.tell("1,000 bets, and everything is fresh", "All three models give the same answer: the stakes of each day, for the last 30 days. Watch who has to read how many rows.");
      else if (last === "bets") say.tell("100 new bets have come in", "There are " + num(c.bets) + " now. Which of the three knows about them?");
      else if (last === "dbt") say.tell("dbt has worked", "The view has nothing to do. The table reads all " + num(c.bets) + " bets again. The incremental model reads only what's new since the last run.");
      else if (c.built < c.bets) say.tell("Two dashboards are old", "The view has read all " + num(c.bets) + " bets, and it's right. The other two show what they saved in the last run of dbt.", true);
      else say.tell("All three are right", "But the view has read " + num(c.bets) + " bets for it, and the others only 30 finished rows. It does that again for every person who opens the dashboard.", false);
    }
    const MOVES = [["bets", "100 new bets"], ["dbt", "Run dbt"], ["open", "Open the dashboard"]];
    const moves = MOVES.map(([what, name]) => button("btn", name, () => { events.push(what); draw(); })), again = button("btn ad-again", "Start again", () => { events = []; draw(); });
    draw();
    return el("div", "tl ad ad-saved", cards, el("div", "ad-go", ...moves, again), say);
  }

  // ------------------------------------------------------------ 6.1: one night with Airflow
  const LOADS = ["ingest_bets", "ingest_dims"];
  function night() {
    const say = teller(), log = el("div", "ad-log"), g = graph([LOADS, ["dbt_build"], ["reconcile"]], [["ingest_bets", "dbt_build"], ["ingest_dims", "dbt_build"], ["dbt_build", "reconcile"]]);
    const TROUBLE = ["nothing", "the database restarts", "a bug in a dbt model"];
    let trouble = 0, retries = 0, turn = 0, tries = {}, done = new Set(), failed = null, minute = 0, morning = false;
    const time = () => (morning ? "08:15" : "03:0" + minute);
    const write = (text, cls) => { log.append(el("p", cls || null, el("b", null, time()), ...words(text))); };
    const clear = button("btn primary", "", repair);
    // the database is away for a minute, and a bug stays until the morning, when somebody repairs it
    const broken = (name) => !morning && (trouble === 1 && name === "ingest_bets" && minute < 1 || trouble === 2 && name === "dbt_build");
    async function task(name, me) {
      for (let n = 0; n <= retries; n++) {
        tries[name] = (tries[name] || 0) + 1;
        g.set(name, "run", "attempt " + tries[name]);
        await wait(750);
        if (me !== turn) return false;
        if (!broken(name)) { done.add(name); g.set(name, "ok", tries[name] > 1 ? "done, attempt " + tries[name] : "done"); write("`" + name + "` is done."); return true; }
        if (n < retries) {
          g.set(name, "wait", "tries again in 1 min");
          write("`" + name + "` has failed. Airflow waits for a minute.", "ad-warn");
          await wait(1100);
          if (me !== turn) return false;
          minute++;
        }
      }
      g.set(name, "bad", "failed");
      write("`" + name + "` has failed for good. Airflow writes to the team.", "ad-bad");
      failed = name;
      return false;
    }
    async function go() {
      const me = ++turn;
      failed = null;
      clear.hidden = true;
      say.tell("The run of 03:00 works …", "Every task waits until the tasks before it are done.");
      const first = [];
      for (const name of LOADS) if (!done.has(name)) first.push(task(name, me));
      await Promise.all(first);
      if (me !== turn) return;
      for (const name of ["dbt_build", "reconcile"]) {
        if (!failed && !done.has(name)) await task(name, me);
        if (me !== turn) return;
        if (failed && failed !== name && !done.has(name)) g.set(name, "skip", "never started");
      }
      const many = Object.values(tries).some((n) => n > 1);
      if (!failed) {
        if (morning) say.tell("The same run is finished", "Airflow has started only the tasks that were missing. The run still belongs to 03:00, so it works on the same period as it would have at night.", false);
        else if (many) say.tell("Nobody had to get up", "The database was back after a minute, and the second attempt has worked. In the morning, all is green.", false);
        else say.tell("All green", "The two loads have run side by side, and `dbt_build` has waited for both.", false);
        return;
      }
      clear.textContent = trouble === 2 ? "Repair the model, and clear the task" : "Clear the task in the morning";
      clear.hidden = false;
      if (trouble === 1) say.tell("One minute without the database, and the reports are old", "With a retry, nobody would have noticed it. Now somebody has to look at it in the morning. The good news: the tasks after it never started, so no report is half done.", true);
      else say.tell("A bug doesn't go away", retries ? "Three attempts, and three times the same error. Retries help when something is broken for a moment. This needs a person." : "This needs a person. Would retries help? Try it.", true);
    }
    function repair() {
      morning = true;
      log.append(el("p", "ad-gone", "… in the morning"));
      go();
    }
    function fresh() {
      turn++; tries = {}; done = new Set(); failed = null; minute = 0; morning = false; clear.hidden = true;
      [...LOADS, "dbt_build", "reconcile"].forEach((n) => g.set(n, "", "waits"));
      log.replaceChildren();
      press(a, trouble);
      press(b, retries ? 1 : 0);
    }
    const start = () => { fresh(); say.tell("It's 03:00, and everybody sleeps", "Choose what goes wrong, and start the run."); };
    const a = TROUBLE.map((t, i) => button("lc-tab", t, () => { trouble = i; start(); })), b = ["no retries", "2 retries"].map((t, i) => button("lc-tab", t, () => { retries = i * 2; start(); }));
    start();
    return el("div", "tl ad ad-has-night", el("div", "ad-choice", el("span", null, "What goes wrong?"), el("div", "lc-tabs", ...a)), el("div", "ad-choice", el("span", null, "For each task"), el("div", "lc-tabs", ...b)),
      el("div", "ad-night", g, log), el("div", "ad-go", button("btn", "Start the run", () => { fresh(); go(); }), clear), say);
  }

  // ------------------------------------------------------------ 7.1: four signals, and what each of them sees
  const number = (n) => n.toLocaleString("en-GB"), euros = (n) => (n < 0 ? "-€" : "€") + number(Math.abs(n));
  const choice = (name, tabs) => el("div", "ad-choice", el("span", null, name), el("div", "lc-tabs", ...tabs));
  function signals() {
    const say = teller(), cards = el("div", "ad-signals");
    const COUNTS = [980, 1010, 950, 1040, 1190, 1260, 1020], STAKES = [9.8, 10.1, 9.9, 10.3, 10.6, 10.4, 10];
    const last = (list, ...end) => [...list.slice(0, 7 - end.length), ...end];
    const CASES = [
      { name: "nothing", say: ["Four green signals", "It's Monday, 8:00. The last load was half an hour ago, and Sunday looks like the days before it.", false] },
      { name: "the load stopped on Saturday", old: 41, counts: last(COUNTS, 610, 0), stakes: last(STAKES, 10.4, null),
        say: ["Freshness is broken, and completeness, too", "Nothing has arrived for 41 hours. A part of Saturday is missing, and all of Sunday.", true] },
      { name: "half of Sunday is missing", counts: last(COUNTS, 510),
        say: ["Completeness is broken", "The last load was half an hour ago, so freshness is green. Only the number of rows shows that something is missing.", true] },
      { name: "Sunday is there twice", counts: last(COUNTS, 2040),
        say: ["Uniqueness is broken", "Twice as many bets as on a normal Sunday. The average stake is the same as before, because every bet is there twice.", true] },
      { name: "cents instead of euros", stakes: last(STAKES, 1000),
        say: ["Accuracy is broken", "No rule forbids a stake of €1,000, so every row on its own looks fine. But an average that jumps from €10 to €1,000 can't be true.", true] },
      { name: "a column has a new name", schema: "stake is now amount", stakes: last(STAKES, null),
        say: ["Completeness is broken, because the schema has changed", "The app calls the column `amount` now. All the bets have arrived, but your `stake` is empty for Sunday.", true] },
      { name: "one bet was settled before it was placed",
        say: ["Validity is broken, and all four signals are green", "One bad row among 1,020 changes no count and no average. For this, you need a rule for every row: a test.", true] },
    ];
    const bars = (list, most) => el("div", "ad-week", ...list.map((v, i) => { const bar = el("i", v === null || v === 0 ? "ad-none" : null); bar.style.height = Math.max(3, (v || 0) / most * 100) + "%"; return bar; }));
    const card = (name, value, note, bad, extra) => el("div", "ad-signal" + (bad ? " ad-red" : ""), el("span", null, ICON(bad ? "x" : "check"), name), el("b", null, value), extra || null, el("small", null, note));
    const tabs = CASES.map((c, n) => button("lc-tab", c.name, () => show(n)));
    function show(n) {
      const c = CASES[n], counts = c.counts || COUNTS, stakes = c.stakes || STAKES, bets = counts[6], stake = stakes[6];
      press(tabs, n);
      const weeks = [bars(counts, Math.max(...counts)), bars(stakes, Math.max(...stakes))];
      weeks.forEach((w) => w.setAttribute("aria-hidden", "true"));
      cards.replaceChildren(
        card("Freshness", c.old ? c.old + " hours" : "30 minutes", "since the last load. Limit: 2 hours", !!c.old),
        card("Volume", number(bets) + " bets", "on Sunday. Normal: about 1,000", bets < 800 || bets > 1300, weeks[0]),
        card("Schema", c.schema ? "1 change" : "no change", c.schema || "9 columns, like yesterday", !!c.schema),
        card("Distribution", stake === null ? "no value" : euros(stake), "average stake on Sunday. Normal: about €10", stake === null || stake > 20, weeks[1]));
      say.tell(...c.say);
    }
    show(0);
    return el("div", "tl ad ad-has-signals", choice("What goes wrong?", tabs), cards, say);
  }

  // ------------------------------------------------------------ 7.1: how long the numbers are wrong
  function downtime() {
    const say = teller(), facts = el("div", "ad-facts"), line = el("div", "ad-down"), DAYS = ["Mon", "Tue", "Wed", "Thu", "Fri"], START = 3;
    line.setAttribute("aria-hidden", "true");
    const at = [0, 0];
    const who = ["Finance, on Friday at 9:00", "a check, after one hour"].map((t, i) => button("lc-tab", t, () => { at[0] = i; draw(); }));
    const then = ["everybody waits for somebody", "one person leads"].map((t, i) => button("lc-tab", t, () => { at[1] = i; draw(); }));
    const clock = (h) => DAYS[Math.floor(h / 24)] + " " + h % 24 + ":00", hours = (h) => h + (h === 1 ? " hour" : " hours");
    function draw() {
      const detect = at[0] ? 1 : 4 * 24 + 9 - START, fix = at[1] ? 2 : 10, end = START + detect + fix;
      const broken = DAYS.filter((_, d) => d * 24 + 7 >= START && d * 24 + 7 < end).length;
      press(who, at[0]);
      press(then, at[1]);
      const red = el("i", "ad-detect"), gold = el("i", "ad-fix");
      red.style.left = START / 1.2 + "%"; red.style.width = detect / 1.2 + "%";
      gold.style.left = (START + detect) / 1.2 + "%"; gold.style.width = fix / 1.2 + "%";
      line.replaceChildren(...DAYS.map((d) => el("span", null, d)), red, gold);
      facts.replaceChildren(pair("Time to detect", hours(detect)), pair("Time to fix", hours(fix)), pair("Data downtime", hours(detect + fix), "until " + clock(end)));
      if (!broken) say.tell("Finance never notices it", "The numbers are right again at 6:00, and the promise says 7:00. So the SLA is kept, although something was broken.", false);
      else if (at[0]) say.tell("Found quickly, but repaired slowly", "The alert was there at 4:00. Then nobody knew whose job it was. At 7:00, the numbers are still wrong, so the SLA is broken on one morning.", true);
      else say.tell("Wrong numbers on " + broken + " mornings", (at[1] ? "The repair was quick. But who repairs something that nobody has noticed?" : "Nobody has noticed it for more than four days, and then nobody knew whose job it was.") + " Finance has worked with these numbers all week.", true);
    }
    draw();
    return el("div", "tl ad", choice("Who finds it?", who), choice("And then?", then), line, el("div", "ad-key", el("span", null, el("i", "ad-detect"), "nobody knows"), el("span", null, el("i", "ad-fix"), "somebody repairs it")), facts, say);
  }

  // ------------------------------------------------------------ 8.1: one question, four answers
  const MONDAY = [["1", "Mon", "Mon", "lost", 20], ["2", "Mon", "Tue", "won", -35], ["3", "Sun", "Mon", "lost", 50], ["4", "Mon", "Mon", "cancelled", 30], ["5", "Mon", "Mon", "won", -15]];
  function definition() {
    const say = teller(), table = el("table", "ad-table"), facts = el("div", "ad-facts ad-one"), seen = new Set(), at = [0, 0];
    const day = ["when it was placed", "when it was settled"].map((t, i) => button("lc-tab", t, () => { at[0] = i; draw(); }));
    const gone = ["count them", "leave them out"].map((t, i) => button("lc-tab", t, () => { at[1] = i; draw(); }));
    function draw() {
      const counts = (b) => b[1 + at[0]] === "Mon" && !(at[1] && b[3] === "cancelled"), ggr = MONDAY.filter(counts).reduce((sum, b) => sum + b[4], 0);
      press(day, at[0]);
      press(gone, at[1]);
      seen.add(ggr);
      table.replaceChildren(el("thead", null, el("tr", null, ...["bet", "placed", "settled", "status", "ggr"].map((h) => el("th", null, h)))),
        el("tbody", null, ...MONDAY.map((b) => el("tr", counts(b) ? "ad-new" : "ad-out", ...b.map((v, i) => el("td", i === 3 ? "ad-" + v : null, i === 4 ? euros(v) : v))))));
      facts.replaceChildren(pair("GGR of Monday", euros(ggr), MONDAY.filter(counts).length + " of " + MONDAY.length + " bets count"));
      const rule = at[1] ? "Both days are fair definitions, as long as everybody uses the same one." : "A cancelled bet isn't revenue, because the player gets the stake back. But a dashboard doesn't tell you that it counts them.";
      if (seen.size === 4) say.tell("Four dashboards, four different numbers", "-€30, €0, €55 and €85, for the same day and from the same five bets. " + rule, true);
      else say.tell("Monday's GGR is " + euros(ggr), rule + " Change something, and look at the number.");
    }
    draw();
    return el("div", "tl ad", choice("A bet belongs to the day", day), choice("Cancelled bets", gone), el("div", "ad-side", table), facts, say);
  }

  // ------------------------------------------------------------ 8.1: different players can't be added up
  function people() {
    const say = teller(), grid = el("div", "ad-who"), facts = el("div", "ad-facts ad-pair"), DAYS = ["Mon", "Tue", "Wed"];
    const PLAYERS = [["anna", [1, 1, 1]], ["ben", [1, 0, 0]], ["carla", [0, 1, 1]], ["deniz", [0, 0, 0]]];
    const sums = DAYS.map(() => el("b"));
    grid.append(el("span"), ...DAYS.map((d) => el("span", "ad-head", d)));
    PLAYERS.forEach(([name, played]) => {
      grid.append(el("code", null, name), ...DAYS.map((d, i) => {
        const cell = button("ad-day", "", () => { played[i] = 1 - played[i]; show(); draw(); });
        const show = () => { cell.replaceChildren(...(played[i] ? [ICON("check")] : [])); cell.setAttribute("aria-pressed", String(!!played[i])); };
        cell.setAttribute("aria-label", name + " plays on " + d);
        show();
        return cell;
      }));
    });
    grid.append(el("span", null, "players"), ...sums);
    function draw() {
      const perDay = DAYS.map((_, i) => PLAYERS.filter(([, p]) => p[i]).length), sum = perDay.reduce((a, b) => a + b, 0), real = PLAYERS.filter(([, p]) => p.includes(1)).length;
      sums.forEach((s, i) => { s.textContent = perDay[i]; });
      facts.replaceChildren(pair("The three days added up", String(sum), perDay.join(" + ")), pair("Different players", String(real), "COUNT(DISTINCT player_id)"));
      if (sum === real) say.tell(sum ? "The same number, but only by luck" : "Nobody has played", sum ? "Nobody has played on two days. Let one of them come back on another day." : "Press a few squares.");
      else say.tell("The sum counts " + sum + ", but there are only " + real, "Whoever plays on two days is in two of the daily numbers. And from " + perDay.join(", ") + " alone, nobody can work out the right answer. You need the bets for it.", true);
    }
    draw();
    return el("div", "tl ad", grid, facts, say);
  }

  // ------------------------------------------------------------ 8.1: the average of two percentages
  function margins() {
    const say = teller(), facts = el("div", "ad-facts ad-pair"), days = el("div", "ad-lines"), TUESDAY = [1000, 3000, 19000];
    let n = 1;
    const tabs = TUESDAY.map((t, i) => button("lc-tab", euros(t), () => { n = i; draw(); }));
    function draw() {
      const both = [["Monday", 1000, 12], ["Tuesday", TUESDAY[n], 4]], ggr = ([, t, m]) => t * m / 100;
      const turnover = both[0][1] + both[1][1], sum = ggr(both[0]) + ggr(both[1]), real = Math.round(sum / turnover * 1000) / 10;
      press(tabs, n);
      days.replaceChildren(...both.map((d) => {
        const bar = el("span", "ad-stack", el("i", "ad-by-dbt"));
        bar.firstChild.style.width = d[1] / 19000 * 100 + "%";
        return el("div", "ad-line", el("strong", null, d[0]), el("small", null, "turnover " + euros(d[1]) + ", GGR " + euros(ggr(d)) + ", margin " + d[2] + "%"), bar);
      }));
      facts.replaceChildren(pair("Average of 12% and 4%", "8%"), pair("GGR ÷ turnover", real + "%", euros(sum) + " ÷ " + euros(turnover)));
      if (n === 0) say.tell("Here, both ways give 8%", "But only because both days are equally big. Let more people play on Tuesday.");
      else say.tell("The margin of both days is " + real + "%, not 8%", "The average gives both days the same weight. But most of the money was played on Tuesday, so Tuesday's 4% counts for more.", true);
    }
    draw();
    return el("div", "tl ad", choice("Turnover on Tuesday", tabs), days, facts, say);
  }

  window.Lessons = { rows, crash, copying, bill, machines, models, saved, night, signals, downtime, definition, people, margins };
})();
