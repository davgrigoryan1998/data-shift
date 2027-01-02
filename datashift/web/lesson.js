/* Pictures to play with, for the lessons. 1.4: what an app reads and what a report reads, a server that stops in the middle of a payment,
   and a copy that has to find the changes. 4.1: what a query reads and costs, and the same work on more machines.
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

  window.Lessons = { rows, crash, copying, bill, machines };
})();
