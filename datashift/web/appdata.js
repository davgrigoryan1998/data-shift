/* The three pictures of task 1.4: what an app reads and what a report reads, a server that stops in the middle of a payment,
   and a copy that has to find the changes. Everything in them is made up, so they need neither the server nor the player's database. */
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

  window.AppData = { rows, crash, copying, play };
})();
