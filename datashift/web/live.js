/* The interview practice: its first page, and live coding: one problem against the clock, or a whole technical screen with three problems.
   The design round and the conversation are in rounds.js.
   The working area looks like the shared editor of a real interview: a plain text field with colours, and no autocomplete.
   The clock runs on the server. What you type stays in this browser until you run it or hand it in. */
(function () {
  "use strict";

  window.LIVE = function (kit) {
    const { $, h, md, mdInline, api, chip, tile, medal, face, mark, pageHead, centerCard, nudgeEl, explainEl, reportEl, whyEl, promoEl, badgeEl, toast, confetti, plural, fmtDate, reload, render, sureBtn } = kit;

    // all: the list of problems. p: the open problem, with its clock or its solution. win: how the last one went. desk: where you write.
    // screen: the technical screen that's going on. end: how the last one went.
    const L = { all: null, stale: false, asking: "", p: null, win: null, desk: null, screen: null, end: null, filter: "all", finishing: false };
    const LEVELS = ["", "Warm-up", "Typical", "Hard"];
    const KIND = { sql: { name: "SQL", icon: "database", cls: "t-sql" }, python: { name: "Python", icon: "terminal", cls: "t-field" } };
    const clockText = (s) => Math.floor(s / 60) + ":" + String(Math.floor(s % 60)).padStart(2, "0");
    const first = (who) => who.person.split(" ")[0];
    const brandEl = (id) => h("span", { class: "lc-brand", "aria-hidden": "true", html: ART.brand(id) });
    const kindPill = (kind) => h("span", { class: "pill " + KIND[kind].cls }, ICON(KIND[kind].icon), KIND[kind].name);
    const backLink = (href, text) => h("a", { class: "back lc-back", href: href || "#/interview/coding" }, text || "← Live coding");
    const go = (path) => { if (location.hash === path) render(); else location.hash = path; };

    // What you type is safe in this browser, also when the page is loaded again.
    const draftKey = (id) => "pl-code-" + id;
    const draft = (id) => localStorage.getItem(draftKey(id));
    const keepDraft = (id, text) => localStorage.setItem(draftKey(id), text);
    const dropDraft = (id) => localStorage.removeItem(draftKey(id));

    // One request at a time for the same thing. After it, the page is drawn again.
    async function ask(key, path, then) {
      if (L.asking === key) return;
      L.asking = key;
      try { then(await api(path)); } catch (e) { L.asking = ""; toast(e.message, "bad"); if (key !== "all") go("#/interview/coding"); return; }
      L.asking = "";
      render();
    }
    const waiting = (text) => h("div", { class: "view" }, h("p", { class: "loading" }, text || "One moment…"));
    function loadAll() {
      ask("all", "/api/live", (all) => {
        L.all = all;
        L.stale = false;
        if (all.screen) openScreen(all.screen);
      });
    }

    // The list of problems, and "false" only the very first time. An old list is fine for the moment until the new one is there.
    function listed() {
      if (!L.all || L.stale) loadAll();
      return !!L.all;
    }

    // ------------------------------------------------------------ the clock
    // Practice counts up to the time of a good candidate, and goes on after it. A technical screen counts down, and then it's over.
    let ticker = null;
    const clock = { from: 0, limit: 0, down: false };
    function startClock(secondsGone, limit, down) {
      Object.assign(clock, { from: Date.now() - secondsGone * 1000, limit, down });
      clearInterval(ticker);
      ticker = setInterval(tick, 500);
      tick();
    }
    function stopClock() { clearInterval(ticker); ticker = null; }
    function tick() {
      const gone = Math.max(0, (Date.now() - clock.from) / 1000), left = clock.limit - gone;
      if (clock.down && left <= 0) { finishScreen(true); return; }
      const el = $("#lc-clock");
      if (!el) return;
      const late = !clock.down && left < 0, soon = clock.down && left < 120;
      el.classList.toggle("late", late || soon);
      $(".lc-time", el).textContent = clockText(clock.down ? Math.ceil(left) : gone);
      $(".lc-of", el).textContent = clock.down ? "left" : late ? "take your time, it still counts" : "of " + clockText(clock.limit);
      $(".bar > span", el).style.width = Math.max(0, Math.min(100, (clock.down ? left : gone) / clock.limit * 100)) + "%";
    }
    const clockEl = () => h("div", { class: "lc-clock", id: "lc-clock", role: "timer" }, ICON("clock"),
      h("span", { class: "lc-time" }), h("span", { class: "lc-of" }), h("span", { class: "bar" }, h("span")));

    // ------------------------------------------------------------ the editor
    // The text field lies on top of the same text in colours. The box around both of them scrolls.
    function editor(lang, text, keys) {
      const code = h("code"), lines = h("div", { class: "ed-lines", "aria-hidden": "true" });
      const area = h("textarea", { class: "ed-text", spellcheck: "false", autocomplete: "off", autocapitalize: "off", autocorrect: "off", wrap: "off",
        "aria-label": "Your " + KIND[lang].name + " code. Press Escape and then Tab to leave the editor." });
      const step = lang === "python" ? "    " : "  ";
      let leaving = false;
      function draw() {
        code.textContent = area.value + "\n";
        GUIDE.paint(code, lang);
        const n = area.value.split("\n").length;
        if (lines.childElementCount !== n) lines.replaceChildren(...Array.from({ length: n }, (_, i) => h("span", null, i + 1)));
      }
      // Through the browser's own command, so that Ctrl+Z still works.
      function put(from, to, what) {
        area.setSelectionRange(from, to);
        const ok = what ? document.execCommand("insertText", false, what) : from === to || document.execCommand("delete");
        if (!ok) { area.setRangeText(what, from, to, "end"); area.dispatchEvent(new Event("input")); }
      }
      function indent(back) {
        const from = area.selectionStart, to = area.selectionEnd, v = area.value;
        if (from === to && !back) { put(from, to, step); return; }
        const top = v.lastIndexOf("\n", from - 1) + 1;
        const old = v.slice(top, to).split("\n");
        const now = old.map((l) => back ? l.replace(new RegExp("^ {1," + step.length + "}"), "") : l ? step + l : l);
        const text = now.join("\n");
        if (text === old.join("\n")) return;
        put(top, to, text);
        if (from === to) { const at = Math.max(top, from - (old[0].length - now[0].length)); area.setSelectionRange(at, at); } else area.setSelectionRange(top, top + text.length);
      }
      area.addEventListener("input", () => { draw(); keys.change(area.value); });
      area.addEventListener("keydown", (e) => {
        if (e.key === "Escape") { leaving = true; return; }
        if (e.key === "Enter" && (e.ctrlKey || e.metaKey)) { e.preventDefault(); if (e.shiftKey) keys.submit(); else keys.run(); return; }
        if (e.key === "Tab" && !leaving && !e.ctrlKey && !e.altKey) { e.preventDefault(); indent(e.shiftKey); return; }
        if (e.key === "Enter" && !e.shiftKey && !e.isComposing) {
          e.preventDefault();
          const v = area.value, at = area.selectionStart, line = v.slice(v.lastIndexOf("\n", at - 1) + 1, at);
          put(at, area.selectionEnd, "\n" + line.match(/^ */)[0] + (lang === "python" && /:\s*$/.test(line) ? step : ""));
        }
        if (e.key !== "Shift") leaving = false;
      });
      area.value = text;
      draw();
      const el = h("div", { class: "ed" }, lines, h("div", { class: "ed-body" }, h("pre", { "aria-hidden": "true" }, code), area));
      el.addEventListener("pointerdown", (e) => { if (e.target === el || e.target === lines) { e.preventDefault(); area.focus(); } });
      return { el, area, value: () => area.value };
    }

    // ------------------------------------------------------------ a result
    const cell = (v) => v === null ? h("span", { class: "lc-null" }, "NULL") : v;
    function rowsEl(columns, rows, cls) {
      return h("div", { class: "table-wrap lc-table" + (cls ? " " + cls : ""), tabindex: "0" }, h("table", null,
        h("thead", null, h("tr", null, columns.map((c) => h("th", null, c.name || c, c.type ? h("span", { class: "lc-type" }, c.type.toLowerCase()) : null)))),
        h("tbody", null, rows.map((r) => h("tr", null, r.map((v) => h("td", null, cell(v))))))));
    }
    const plainBox = (text, cls) => h("pre", { class: "lc-plain" + (cls ? " " + cls : ""), tabindex: "0" }, text);
    function runEl(res) {
      const out = [];
      if (res.error) out.push(h("p", { class: "lc-label bad" }, ICON("x"), "That didn't work"), res.why ? whyEl(res.why, res.error) : plainBox(res.error.replace(/`/g, ""), "bad"));
      else if (res.columns) {
        const n = res.total;
        out.push(h("p", { class: "lc-label" }, ICON("eye"), n === 0 ? "No lines" : (n === 1 ? "1 line" : n + " lines") + (res.rows.length < n || n === "5000+" ? ", here are the first " + res.rows.length : "")),
          rowsEl(res.columns, res.rows));
      } else {
        for (const c of res.calls) {
          out.push(h("div", { class: "lc-call " + (c.ok ? "ok" : "bad") }, mark(c.ok), h("div", null, h("code", null, c.call),
            c.why ? whyEl(c.why) : c.error ? h("p", { class: "lc-gives" }, mdInline(c.error)) : h("p", { class: "lc-gives" }, "gives ", h("code", null, c.gives)),
            c.ok ? null : h("p", { class: "lc-gives" }, "should be ", h("code", null, c.want)))));
        }
      }
      if (res.printed) out.push(h("p", { class: "lc-label" }, ICON("eye"), "Printed by your code"), plainBox(res.printed));
      return out;
    }

    // ------------------------------------------------------------ the desk: the task on the left, your code on the right
    const say = (who, text) => h("div", { class: "msg" }, face(who.who), h("div", { class: "msg-body" },
      h("p", { class: "msg-head" }, h("strong", null, who.person), h("span", null, who.role + ", " + who.name)), h("div", { class: "msg-text" }, md(text))));
    const youSay = (text) => h("div", { class: "msg appear" }, face("you"), h("div", { class: "msg-body" }, h("p", { class: "msg-head" }, h("strong", null, "You")), h("div", { class: "msg-text" }, mdInline(text))));

    function tablesEl(tables) {
      const body = h("div", { class: "lc-tables-body" });
      const tabs = tables.map((t) => h("button", { type: "button", class: "lc-tab", onclick: () => open(t) }, ICON("table"), t.name));
      function open(t) {
        tabs.forEach((b, i) => b.setAttribute("aria-pressed", String(tables[i] === t)));
        body.replaceChildren(...[t.note ? h("p", { class: "small muted" }, mdInline(t.note)) : null, rowsEl(t.columns, t.rows, "lc-data")].filter(Boolean));
      }
      open(tables[0]);
      return h("section", { class: "card lc-tables" }, h("div", { class: "lc-tabs", role: "group", "aria-label": "Tables" }, tabs), body);
    }

    // What a sheet asks for, under the words of the interviewer.
    function wantsEl(sheet) {
      if (sheet.columns) return h("p", { class: "lc-wants" }, sheet.columns.length === 1 ? "The column of your result: " : "The columns of your result: ", sheet.columns.map((c, i) => [i ? ", " : "", h("code", null, c)]), ". The order of the lines doesn't matter.");
      return h("div", { class: "lc-wants" }, h("p", null, sheet.examples.length === 1 ? "For example:" : "Two examples:"),
        sheet.examples.map((x) => h("p", { class: "lc-example" }, h("code", null, x.call), h("span", null, "→"), h("code", null, x.gives))));
    }

    // The film of a query, or what's wrong with it. The text of the query is a copy: you can go on writing while it plays.
    const fence = (code, kind) => md("```" + kind + "\n" + code + "\n```");
    const filmEl = (code, res, state) => res.error ? runEl(res) : [FILM.open(fence(code.trim(), "sql"), res, state)];

    // `on.run` and `on.submit` get the code and give back what stands under the editor. With `on.watch`, there's a button for the film of a query.
    // Without `asks`, there's nobody to ask.
    function makeDesk(sheet, who, asks, on) {
      const out = h("div", { class: "lc-out", "aria-live": "polite" });
      const d = { sheet, out, busy: false };
      const talk = h("div", { class: "chat" }, say(who, sheet.text));
      const askBox = h("div", { class: "lc-ask" });
      let shown = asks.some((a) => a.asked);
      for (const a of asks) if (a.asked) talk.append(youSay(a.q), say(who, a.a));
      function drawAsks() {
        if (!asks.length) return;
        const open = asks.filter((a) => !a.asked);
        askBox.replaceChildren(...(!open.length ? [h("p", { class: "small muted" }, "You've asked everything that " + first(who) + " can answer.")]
          : !shown ? [h("p", { class: "small muted" }, "What isn't clear yet? Think of your own questions first."),
            h("button", { class: "btn small-btn", type: "button", onclick: () => { shown = true; drawAsks(); } }, ICON("chat"), "Ask " + first(who) + " something")]
            : open.map((a) => h("button", { class: "lc-q", type: "button", onclick: async (e) => {
              e.currentTarget.disabled = true;
              try {
                a.a = (await api("/api/live/problem/" + sheet.id + "/ask", { n: asks.indexOf(a) })).a;
                a.asked = true;
                talk.append(youSay(a.q), say(who, a.a));
              } catch (err) { toast(err.message, "bad"); }
              drawAsks();
            } }, ICON("chat"), mdInline(a.q)))));
      }
      drawAsks();

      const runBtn = h("button", { class: "btn", type: "button", title: "Ctrl + Enter", onclick: () => work("run") }, ICON("play"), "Run");
      const sendBtn = h("button", { class: "btn primary", type: "button", title: "Ctrl + Shift + Enter", onclick: () => work("submit") }, ICON("check"), "Hand in");
      const watchBtn = sheet.kind === "sql" && on.watch ? h("button", { class: "btn", type: "button", title: "See what every part of your query does to the rows", onclick: () => work("watch") }, ICON("eye"), "Watch it run") : null;
      const buttons = { run: runBtn, watch: watchBtn, submit: sendBtn };
      async function work(what) {
        if (d.busy) return;
        d.busy = true;
        const btn = buttons[what];
        for (const b of Object.values(buttons)) if (b) b.disabled = true;
        btn.classList.add("busy");
        try {
          const parts = await on[what](d.ed.value(), d);
          if (parts) out.replaceChildren(...parts);
        } catch (e) { toast(e.message, "bad"); }
        d.busy = false;
        for (const b of Object.values(buttons)) if (b) b.disabled = false;
        btn.classList.remove("busy");
      }
      d.ed = editor(sheet.kind, draft(sheet.id) ?? sheet.start, { run: () => work("run"), submit: () => work("submit"), change: (t) => keepDraft(sheet.id, t) });
      out.append(h("p", { class: "lc-empty" }, sheet.kind === "sql" ? "Run shows the result of your query on the tables that you see." + (watchBtn ? " Watch it run shows what every part of it does to the rows." : "") + " Hand in also tries it with data that you don't see."
        : "Run calls your function with the example. Hand in also tries other values."));
      d.root = h("div", { class: "lc-desk" },
        h("div", { class: "lc-left" }, h("section", { class: "card lc-talk" }, talk, wantsEl(sheet), asks.length ? askBox : null), sheet.tables ? tablesEl(sheet.tables) : null),
        h("div", { class: "lc-right" }, h("section", { class: "lc-pad" },
          h("div", { class: "lc-pad-bar" }, h("span", { class: "code-name" }, ICON(KIND[sheet.kind].icon), KIND[sheet.kind].name, h("span", { class: "lc-like" }, sheet.kind === "sql" ? "works like PostgreSQL" : "3, without extra packages")),
            h("span", { class: "lc-buttons" }, runBtn, watchBtn, sendBtn)),
          d.ed.el), out));
      return d;
    }

    // ------------------------------------------------------------ one problem
    function takeProblem(p) {
      L.p = p;
      L.desk = null;
      stopClock();
      if (!p.running) return;
      L.win = null;
      startClock(p.running.seconds, p.minutes * 60, false);
      const d = makeDesk(p.sheet, p.company, p.asks, {
        run: async (code) => runEl(await api("/api/live/problem/" + p.id + "/run", { code })),
        watch: async (code) => filmEl(code, await api("/api/live/problem/" + p.id + "/watch", { code: code.trim() })),
        submit: async (code) => {
          const res = await api("/api/live/problem/" + p.id + "/submit", { code });
          if (!res.solved) return [reportEl(res.report)];
          dropDraft(p.id);
          takeProblem(res.problem);
          L.win = res.solved;
          L.stale = true;
          await reload();
          scrollTo(0, 0);
          if (res.solved.counts) confetti(!!res.solved.rank_up);
          return null;
        },
      });
      L.desk = h("div", { class: "view lc-view" },
        h("header", { class: "lc-top" }, h("div", { class: "lc-title" }, backLink(), h("h1", null, p.title), h("div", { class: "lc-pills" }, kindPill(p.kind), h("span", { class: "badge" }, p.company.name), h("span", { class: "badge" }, LEVELS[p.level]))), clockEl()),
        d.root,
        h("footer", { class: "lc-foot" },
          sureBtn("eye", "Show the solution", "Give up and see it?", () => change("solution")),
          sureBtn("x", "Put it away", "Stop, and delete your code?", () => change("stop"))));
      tick();
    }
    async function change(what) {
      const id = L.p.id;
      try {
        if (what === "start") dropDraft(id);
        const p = await api("/api/live/problem/" + id + "/" + what, {});
        takeProblem(p);
        L.win = null;
        L.stale = true;
        if (what === "stop") { dropDraft(id); go("#/interview/coding"); return; }
        render();
        scrollTo(0, 0);
        if (what === "start") $(".ed-text").focus({ preventScroll: true });
        else await reload();
      } catch (e) { toast(e.message, "bad"); }
    }

    function stepsEl() {
      return h("ol", { class: "lc-steps" }, (L.all ? L.all.steps : []).map((s, i) => h("li", null, h("span", { class: "lc-no", "aria-hidden": "true" }, i + 1), h("div", null, h("strong", null, s.title), h("p", null, mdInline(s.text))))));
    }

    function problemView(id) {
      if (!listed()) return waiting();
      if (L.screen) return screenView(L.screen.company.id);
      if (!L.p || L.p.id !== id) { ask("p:" + id, "/api/live/problem/" + encodeURIComponent(id), (p) => { L.win = null; takeProblem(p); }); return waiting(); }
      if (L.desk) return L.desk;
      const p = L.p, who = p.company;
      const head = h("header", { class: "lc-top" }, h("div", { class: "lc-title" }, backLink(), h("h1", null, p.title),
        h("div", { class: "lc-pills" }, kindPill(p.kind), h("span", { class: "badge" }, who.name), h("span", { class: "badge" }, LEVELS[p.level]), h("span", { class: "badge" }, p.minutes + " minutes"),
          p.pattern ? h("span", { class: "badge b-done" }, p.pattern) : null)));
      if (p.debrief) return h("div", { class: "view" }, head, L.win ? winEl(p, L.win) : againEl(p), h("div", { class: "lc-after" }, taskEl(p), debriefEl(p)), afterActions());
      return h("div", { class: "view" }, head,
        h("section", { class: "card lc-lobby" }, h("div", { class: "chat" }, say(who, who.hello)),
          h("h2", null, "What good candidates do"), stepsEl(),
          h("div", { class: "row-actions" }, h("button", { class: "btn primary big", type: "button", onclick: () => change("start") }, ICON("play"), "Start the clock"),
            h("p", { class: "small muted" }, "You'll see the task when the clock starts. A good candidate needs about " + p.minutes + " minutes. If you need more, nothing bad happens."))));
    }

    const taskEl = (p) => h("details", { class: "card lc-task" }, h("summary", null, "Read the task again"), h("div", { class: "chat" }, say(p.company, p.sheet.text)), wantsEl(p.sheet), p.sheet.tables ? tablesEl(p.sheet.tables) : null);

    function winEl(p, w) {
      const again = w.due ? "You'll see it again " + fmtDate(w.due) + "." : "You know this one now. It doesn't come back by itself.";
      if (!w.counts) return centerCard(medal("eye", "calm"), h("h2", null, "It works, but you've just read it"), h("p", null, "Typing a solution a minute after reading it is good practice. It counts when you find it yourself. " + again));
      const card = centerCard(medal(w.in_time ? "trophy" : "check", w.in_time ? "" : "green"),
        h("h2", null, w.in_time ? "Solved in time" : "Solved"),
        h("p", { class: "lc-big" }, clockText(w.seconds), h("span", null, " of " + p.minutes + ":00")),
        h("p", null, (w.new_best ? "That's your new best time. " : "") + (w.in_time ? "" : "It took longer than in an interview, and that's normal at the beginning. The second time is always faster. ") + again),
        w.xp ? h("div", { class: "gains" }, h("span", { class: "gain xp" }, "+" + w.xp + " XP")) : null,
        w.rank_up ? promoEl(w.rank_up) : null, w.achievements.map(badgeEl));
      card.classList.add("lc-win");
      return card;
    }
    function againEl(p) {
      const text = p.solved ? (p.best ? "Your best time is " + clockText(p.best) + " of " + p.minutes + ":00." : "You solved it in a technical screen.") : "You've read the solution, but you haven't solved it yourself yet.";
      return h("section", { class: "card lc-again" }, tile(p.solved ? "check" : "eye", p.solved ? "t-green" : ""), h("div", null, h("h2", null, p.solved ? "You've solved this one" : "Now without looking"),
        h("p", { class: "muted" }, text + (p.due ? " It's on your list " + fmtDate(p.due) + "." : ""))), h("button", { class: "btn primary", type: "button", onclick: () => change("start") }, ICON("play"), p.solved ? "Solve it again" : "Try it"));
    }
    function afterActions() {
      const next = L.all && L.all.next && L.all.next.id !== L.p.id ? L.all.next : null;
      return h("div", { class: "row-actions" }, next ? h("a", { class: "btn primary", href: "#/interview/code/" + next.id }, "Next problem", ICON("arrow")) : null,
        L.win ? h("button", { class: "btn", type: "button", onclick: () => change("start") }, ICON("refresh"), "Solve it again") : null, h("a", { class: "btn", href: "#/interview/coding" }, "All problems"));
    }

    // After a problem: your answer next to ours, the idea, and what an interviewer asks next.
    function debriefEl(p) {
      const d = p.debrief, who = p.company;
      const answerEl = (title, code) => {      // the same film for both of them, so you can see where they part
        const root = fence(code.trim(), p.kind);
        if (p.kind === "sql") FILM.attach(root.querySelector(".code-box"), p.id + "/" + title, () => api("/api/live/problem/" + p.id + "/watch", { code: code.trim() }));
        return h("section", null, h("h2", null, title), root);
      };
      const answer = h("div", { class: "lc-then-a", hidden: true }, md(d.then.a));
      const show = h("button", { class: "btn small-btn", type: "button", onclick: () => { answer.hidden = false; show.remove(); } }, ICON("eye"), "Compare with a good answer");
      return [
        h("div", { class: "lc-answers" + (d.answer ? "" : " one") }, d.answer ? answerEl("Your answer", d.answer) : null, answerEl("One good answer", d.solution)),
        h("section", { class: "card" }, h("h2", { class: "card-title" }, "How to think about it"), md(d.why),
          h("p", { class: "small muted lc-learn" }, "This idea is called ", h("strong", null, d.pattern.charAt(0).toLowerCase() + d.pattern.slice(1)), ". ", d.task.done ? "You've learned it in task " : "The course teaches it in task ",
            d.task.done ? h("a", { href: "#/task/" + d.task.id }, d.task.id + " " + d.task.title) : h("strong", null, d.task.id + " " + d.task.title), ".")),
        h("section", { class: "card" }, h("h2", { class: "card-title" }, "And then they ask…"), h("div", { class: "chat" }, say(who, d.then.q)),
          h("div", { class: "lc-then" }, h("p", { class: "small muted" }, "Say your answer out loud, in two or three sentences."), show, answer)),
        h("section", { class: "card" }, h("h2", { class: "card-title" }, "Questions that are worth asking"),
          h("ul", { class: "lc-asked" }, d.asks.map((a) => h("li", { class: a.asked ? "ok" : "" }, mark(a.asked ? true : null), h("div", null, h("strong", null, mdInline(a.q)), h("p", { class: "muted" }, mdInline(a.a))))))),
      ];
    }

    // ------------------------------------------------------------ the technical screen
    function openScreen(s) {
      if (L.screen && L.screen.company.id === s.company.id && L.screen.desks.every((d, i) => d.sheet.id === s.problems[i].id)) return;
      L.desk = L.p = null;
      L.end = null;
      L.screen = { company: s.company, at: 0, sure: false, passed: s.problems.map((p) => p.passed) };
      L.screen.desks = s.problems.map((p, i) => makeDesk(p, s.company, p.asks, {
        run: async (code) => runEl(await api("/api/live/problem/" + p.id + "/run", { code })),
        submit: async (code) => {
          const res = await api("/api/live/screen/submit/" + p.id, { code });
          if (res.passed) L.screen.passed[i] = true;
          drawTabs();
          const name = first(s.company);
          if (res.passed) return [explainEl(h("strong", null, name + ": "), "That works, also with the special cases. " + (res.all_passed ? "That was the last one. You can finish the interview." : "Which one do you want to do next?"))];
          if (!res.special) return [reportEl(res.report)];
          return [reportEl(res.report), nudgeEl("search", h("strong", null, name + ": "), "It's right for the data on the screen. But what could be different in the real data?")];
        },
      }));
      const S = L.screen;
      S.tabs = h("div", { class: "lc-screen-tabs", role: "group", "aria-label": "Problems" });
      S.place = h("div");
      S.finish = h("button", { class: "btn", type: "button", onclick: () => {
        const open = S.passed.filter((x) => !x).length;
        if (open && !S.sure) { S.sure = true; drawTabs(); return; }
        finishScreen(false);
      } });
      S.root = h("div", { class: "view lc-view" },
        h("header", { class: "lc-top" }, h("div", { class: "lc-title" }, h("p", { class: "eyebrow" }, "Technical screen"), h("h1", null, brandEl(s.company.id), s.company.name)), clockEl()),
        h("div", { class: "lc-screen-bar" }, S.tabs, S.finish), S.place);
      drawTabs();
      startClock(s.seconds - s.left, s.seconds, true);
    }
    function drawTabs() {
      const S = L.screen;
      S.tabs.replaceChildren(...S.desks.map((d, i) => h("button", { type: "button", class: "lc-stab" + (S.passed[i] ? " ok" : ""), "aria-pressed": String(i === S.at), onclick: () => { S.at = i; S.sure = false; drawTabs(); } },
        S.passed[i] ? ICON("check") : h("span", { class: "lc-no" }, i + 1), h("span", null, h("strong", null, d.sheet.title), h("small", null, KIND[d.sheet.kind].name + " · about " + d.sheet.minutes + " min")))));
      if (S.place.firstChild !== S.desks[S.at].root) S.place.replaceChildren(S.desks[S.at].root);
      const open = S.passed.filter((x) => !x).length;
      S.finish.className = "btn" + (!open ? " primary" : S.sure ? " danger" : "");
      S.finish.replaceChildren(ICON("flag"), S.sure && open ? "Really? " + plural(open, "problem") + (open === 1 ? " is" : " are") + " still open" : "Finish the interview");
    }

    async function finishScreen(over) {
      const S = L.screen;
      if (!S || L.finishing) return;
      L.finishing = true;
      stopClock();
      S.root.inert = true;
      S.place.replaceChildren(h("p", { class: "loading" }, first(S.company) + " is reading your answers…"));
      if (over) toast("The time is over.");
      const answers = Object.fromEntries(S.desks.map((d) => [d.sheet.id, d.ed.value()]));
      try {
        const end = await api("/api/live/screen/finish", { answers });
        S.desks.forEach((d) => dropDraft(d.sheet.id));
        L.end = end;
        L.screen = null;
        L.all.screen = null;
        L.stale = true;
        await reload();
        go("#/interview/screen/" + end.company.id);
        scrollTo(0, 0);
        if (end.right >= 2) confetti(end.right === end.total);
      } catch (e) {
        L.screen = L.all = null;      // the server knows how things really are
        toast(e.message, "bad");
        go("#/interview/coding");
      }
      L.finishing = false;
    }

    async function startScreen(company) {
      try {
        const s = await api("/api/live/screen/start", { company });
        s.problems.forEach((p) => dropDraft(p.id));
        if (L.all) L.all.screen = s;
        openScreen(s);
        render();
        scrollTo(0, 0);
      } catch (e) { toast(e.message, "bad"); }
    }

    function screenView(company) {
      if (L.screen) {
        if (company !== L.screen.company.id) history.replaceState(null, "", "#/interview/screen/" + L.screen.company.id);
        return L.screen.root;
      }
      if (L.end && L.end.company.id === company) return endView(L.end);
      if (!listed()) return waiting();
      const who = L.all.companies.find((c) => c.id === company);
      if (!who) return codingView();
      const known = L.all.problems.filter((p) => p.company === company && (p.solved || p.seen)).length;
      return h("div", { class: "view" }, h("header", { class: "lc-top" }, h("div", { class: "lc-title" }, backLink(), h("h1", null, brandEl(who.id), "Technical screen at " + who.name))),
        h("section", { class: "card lc-lobby" }, h("div", { class: "chat" }, say(who, who.hello)),
          h("h2", null, "How it works"),
          h("ul", { class: "lc-rules" }, [["target", "Two problems in SQL and one in Python. You choose the order."], ["clock", "One clock for everything: 20 to 40 minutes. When it's over, what's in the editors counts."],
            ["search", first(who) + " tells you if your answer works for the data on the screen. If it fails in a special case, you only hear that there is one."], ["trophy", "Two of three, and you're through to the next round. Solutions come at the end."]]
            .map(([icon, text]) => h("li", null, tile(icon), h("span", null, text)))),
          known > 5 ? nudgeEl("bulb", "You know " + known + " of the 10 problems at " + who.name + " already. A company where you haven't practised yet is closer to the real thing.") : null,
          h("div", { class: "row-actions" }, h("button", { class: "btn primary big", type: "button", onclick: () => startScreen(who.id) }, ICON("play"), "Start the interview"),
            h("p", { class: "small muted" }, "Close your notes and other windows, like in a real one. And talk out loud, even when you're alone."))));
    }

    function endView(e) {
      const who = e.company, good = e.right >= 2;
      const badge = (r) => h("span", { class: "badge" + (r.passed ? " b-done" : "") }, r.passed ? "Solved" : "Not solved");
      return h("div", { class: "view" }, h("header", { class: "lc-top" }, h("div", { class: "lc-title" }, backLink(), h("h1", null, brandEl(who.id), "Your screen at " + who.name))),
        centerCard(medal(e.right === e.total ? "trophy" : good ? "check" : "book", e.right === e.total ? "" : good ? "green" : "calm"), h("h2", null, e.right + " of " + e.total + " solved"),
          h("p", { class: "muted" }, "in " + clockText(e.seconds) + " of " + clockText(e.limit)), h("div", { class: "chat lc-verdict" }, say(who, e.verdict)),
          e.xp || e.coffee ? h("div", { class: "gains" }, e.xp ? h("span", { class: "gain xp" }, "+" + e.xp + " XP") : null, e.coffee ? h("span", { class: "gain" }, ICON("coffee"), "+1 coffee") : null) : null,
          e.rank_up ? promoEl(e.rank_up) : null, e.achievements.map(badgeEl)),
        e.results.map((r) => h("details", { class: "card lc-result" + (r.passed ? " ok" : ""), open: !r.passed || null }, h("summary", null, mark(r.passed), h("span", null, h("strong", null, r.title), h("small", null, KIND[r.kind].name + " · " + r.pattern)), badge(r)),
          h("div", { class: "lc-after" }, taskEl({ ...r, company: who }), r.report ? h("section", null, h("h2", { class: "lc-h" }, "What was wrong"), reportEl(r.report)) : null, debriefEl({ ...r, company: who })))),
        h("div", { class: "row-actions" }, h("a", { class: "btn primary", href: "#/interview/coding" }, "Live coding", ICON("arrow"))));
    }

    // ------------------------------------------------------------ the list of problems
    const WHY = { due: "It's time to do this one again. Is it faster now?", ready: "You've learned everything that you need for it in the course.", new: "One of the easy ones. Everything is open, so just try it." };
    function statusEl(p) {
      if (p.in_time) return h("span", { class: "lc-status ok", title: "Solved in time" }, ICON("check"), p.best ? clockText(p.best) : "");
      if (p.solved) return h("span", { class: "lc-status slow", title: "Solved, but not in time yet" }, ICON("clock"), p.best ? clockText(p.best) : "");
      return p.seen ? h("span", { class: "lc-status", title: "You've read the solution" }, ICON("eye")) : null;
    }
    // Something with a clock that's still going on.
    function resumeCoding() {
      const running = L.all.current && L.all.problems.find((p) => p.id === L.all.current.id);
      if (L.screen) return resumeEl("Your technical screen at " + L.screen.company.name + " is still going on", "#/interview/screen/" + L.screen.company.id);
      return running ? resumeEl("The clock is running: " + running.title, "#/interview/code/" + running.id) : null;
    }
    function codingView() {
      if (!listed()) return waiting();
      const A = L.all, T = A.totals, name = (id) => A.companies.find((c) => c.id === id).name;
      const v = h("div", { class: "view" }, backLink("#/interview", "← Interview practice"), pageHead("interview", "Live coding", "In a technical interview, you solve small problems in a shared editor, while somebody watches and the clock is running. Here you can get used to that before it matters.",
        A.problems.length + " problems at 4 companies, and all of them are open"), resumeCoding());
      const next = A.next && A.problems.find((p) => p.id === A.next.id);
      v.append(next ? h("section", { class: "card lc-next" }, brandEl(next.company), h("div", { class: "lc-next-text" }, h("p", { class: "eyebrow" }, A.next.why === "due" ? "Due today" : "Next for you"), h("h2", null, next.title),
          h("div", { class: "lc-pills" }, kindPill(next.kind), h("span", { class: "badge" }, name(next.company)), h("span", { class: "badge" }, next.minutes + " minutes")), h("p", { class: "muted" }, WHY[A.next.why])),
          h("a", { class: "btn primary big", href: "#/interview/code/" + next.id }, "Open it", ICON("arrow")))
          : h("section", { class: "card lc-next" }, medal("trophy"), h("div", { class: "lc-next-text" }, h("h2", null, "You've solved all of them"), h("p", { class: "muted" }, "Each problem comes back when it's time to do it again."))));

      v.append(h("section", null, h("div", { class: "section-head" }, h("h2", { class: "section-title" }, "Technical screens"), h("p", { class: "muted small" }, "Three problems, one clock. Keep one company for later: a real screen is always new.")),
        h("div", { class: "lc-companies" }, A.companies.map((c) => {
          const mine = A.problems.filter((p) => p.company === c.id), best = Math.max(-1, ...A.screens.filter((x) => x.company === c.id).map((x) => x.right));
          return h("a", { class: "card lc-company", href: "#/interview/screen/" + c.id }, h("div", { class: "lc-company-top" }, brandEl(c.id), face(c.who)), h("h3", null, c.name), h("p", { class: "small muted" }, c.what),
            h("p", { class: "lc-company-foot small" }, best < 0 ? h("span", null, "Not tried yet") : h("span", { class: best >= 2 ? "lc-good" : "" }, ICON(best >= 2 ? "check" : "flag"), "Best: " + best + " of 3"), h("span", { class: "muted" }, mine.filter((p) => p.solved).length + " of 10 known")));
        }))));
      if (A.screens.length) v.append(h("section", { class: "card" }, h("h2", { class: "card-title" }, "Your last screens"), h("ul", { class: "lc-history" }, A.screens.map((x) => h("li", null, brandEl(x.company), h("strong", null, name(x.company)),
        h("span", { class: "wins", role: "img", "aria-label": x.right + " of " + x.total }, x.problems.map((p) => h("i", { class: p.passed ? "done" : "" }))), h("span", { class: "muted small" }, clockText(x.seconds) + " of " + clockText(x.limit)),
        h("span", { class: "muted small" }, new Date(x.date + "T12:00:00").toLocaleDateString("en-GB", { day: "numeric", month: "short" })))))));

      const list = h("div", { class: "lc-levels" });
      const filters = [["all", "All"], ["sql", "SQL"], ["python", "Python"]].map(([key, text]) => h("button", { type: "button", class: "lc-tab", onclick: () => { L.filter = key; drawList(); } }, text));
      function drawList() {
        filters.forEach((b, i) => b.setAttribute("aria-pressed", String(["all", "sql", "python"][i] === L.filter)));
        list.replaceChildren(...[1, 2, 3].map((level) => {
          const some = A.problems.filter((p) => p.level === level && (L.filter === "all" || p.kind === L.filter));
          return h("div", null, h("h3", null, LEVELS[level], h("span", { class: "muted small" }, some.filter((p) => p.solved).length + " of " + some.length + " solved · " + some[0].xp + " XP each")),
            h("div", { class: "lc-list" }, some.map((p) => h("a", { class: "card lc-row" + (A.due.includes(p.id) ? " due" : ""), href: "#/interview/code/" + p.id }, tile(KIND[p.kind].icon, KIND[p.kind].cls),
              h("span", { class: "lc-row-text" }, h("strong", null, p.title), h("small", null, name(p.company) + " · " + p.minutes + " min" + (A.due.includes(p.id) ? " · due today" : ""))), statusEl(p)))));
        }));
      }
      drawList();
      v.append(h("section", null, h("div", { class: "section-head" }, h("h2", { class: "section-title" }, "All problems"), h("div", { class: "lc-tabs", role: "group", "aria-label": "Show" }, filters)),
        h("p", { class: "muted small lc-totals" }, "In time: " + T.sql.in_time + " of " + T.sql.total + " in SQL, " + T.python.in_time + " of " + T.python.total + " in Python. Solved problems come back after a week, or after three days if you were slow."), list));
      return v;
    }
    const resumeEl = (text, href) => h("a", { class: "card lc-resume", href }, ICON("clock"), h("strong", null, text), h("span", { class: "btn small-btn" }, "Go on", ICON("arrow")));

    const rounds = ROUNDS({
      ...kit, say, youSay, backLink, brandEl, first, clockText, go, waiting, resumeEl,
      all: () => (listed() ? L.all : null), stale: () => { L.stale = true; },
    });

    return {
      view(arg) {
        const [what, id] = arg.split("/");
        if (what !== "screen") L.end = null;
        if (what !== "code" && L.p && !L.p.running) L.p = L.win = null;
        if (what === "code" && id) return problemView(id);
        if (what === "screen" && id) return screenView(id);
        if (what === "design") return id ? rounds.designView(id) : rounds.designList();
        if (what === "experience") return rounds.experienceView(id);
        if (what === "coding" || what === "code" || what === "screen") return codingView();
        return listed() ? rounds.hub(L.all, resumeCoding()) : waiting();
      },
      desk: makeDesk, runEl, filmEl, dropDraft,      // for the short way (show.js), and for the player's own files (app.js)
      forget() { rounds.forget(); L.all = L.p = L.desk = L.screen = L.end = L.win = null; stopClock(); },
    };
  };
})();
