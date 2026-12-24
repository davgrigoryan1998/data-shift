/* The two rounds of an interview without code: the design round, and the conversation about your own work.
   The server keeps the state (rounds.py), so a round goes on when the page is loaded again.
   Nothing on these pages says "right" or "wrong" before a round is over: the server doesn't tell them. */
(function () {
  "use strict";

  window.ROUNDS = function (kit) {
    const { $, h, md, mdInline, api, tile, medal, face, mark, pageHead, centerCard, nudgeEl, promoEl, badgeEl, toast, confetti, plural, fmtDate, reload, render,
      say, youSay, backLink, brandEl, first, clockText, sureBtn, go, waiting, resumeEl, all, stale } = kit;

    // d: the open case. won: what the last round brought. slot, column: what the player is working on.
    // x: the stories and the conversations. said: the feedback to the last answer. end: how the last conversation went.
    const R = { d: null, won: null, slot: null, column: null, x: null, said: null, end: null, asking: "", v: 0, kept: {} };
    const spoken = (s) => (s < 60 ? s + " seconds" : clockText(s) + " minutes");
    const LEVELS = ["", "A good first one", "Typical", "Hard"];
    const STAGES = ["ask", "tables", "pipeline", "then", "talk"];

    // A page that nobody changed stays the same element, so a running timer and a text field survive when the game draws again.
    function keep(key, make) {
      key += "·" + R.v;
      if (R.kept.key !== key) R.kept = { key, el: make() };
      return R.kept.el;
    }
    // Draw again, and give the focus back to the same button.
    function again() {
      const k = document.activeElement && document.activeElement.dataset.k;
      R.v++;
      render();
      const el = k && $('[data-k="' + k + '"]');
      if (el && !el.disabled) el.focus({ preventScroll: true });
    }
    async function get(key, path, then) {
      if (R.asking === key) return;
      R.asking = key;
      try { then(await api(path)); } catch (e) { R.asking = ""; toast(e.message, "bad"); go("#/interview"); return; }
      R.asking = "";
      again();
    }
    const rewards = (w) => [w.xp ? h("div", { class: "gains" }, h("span", { class: "gain xp" }, "+" + w.xp + " XP")) : null, w.rank_up ? promoEl(w.rank_up) : null, (w.achievements || []).map(badgeEl)];

    // ------------------------------------------------------------ talking out loud, with a clock and a microphone if you like
    let recording = null;      // the address of the last recording. There's only one, and only in the memory of this page.
    function forgetRecording() { if (recording) URL.revokeObjectURL(recording); recording = null; }
    function talkBox(least, most, onDone) {
      forgetRecording();
      const end = most * 1.2;
      let from = 0, timer = null, recorder = null, record = false;
      const time = h("span", { class: "ro-time" }, "0:00"), word = h("span", { class: "ro-word" }, "Good answers take " + clockText(least) + " to " + clockText(most) + " minutes.");
      const needle = h("i", { class: "ro-needle" });
      const good = h("span", { class: "ro-good", style: "left:" + least / end * 100 + "%;width:" + (most - least) / end * 100 + "%" });
      const heard = h("div", { class: "ro-heard", hidden: true });
      const main = h("button", { class: "btn primary big", type: "button", onclick: () => (timer ? stop() : start()) });
      const micBtn = h("button", { class: "btn ghost", type: "button", "aria-pressed": "false", title: "Only for you: the recording stays in this page, and it's gone when you leave", onclick: () => {
        record = !record;
        micBtn.setAttribute("aria-pressed", String(record));
        micBtn.lastChild.textContent = record ? "With a recording" : "Record me, too";
      } }, ICON("mic"), h("span", null, "Record me, too"));
      const box = h("section", { class: "ro-talk" }, h("div", { class: "ro-talk-top" }, ICON("mic"), time, word), h("div", { class: "ro-track", "aria-hidden": "true" }, good, needle), h("div", { class: "row-actions" }, main, micBtn), heard);
      const label = (icon, text) => main.replaceChildren(ICON(icon), text);
      label("play", "Start talking");
      function tick() {
        if (!box.isConnected) { stop(true); return; }      // the player has left the page
        const s = (Date.now() - from) / 1000;
        time.textContent = clockText(s);
        needle.style.left = Math.min(100, s / end * 100) + "%";
        word.textContent = s < least ? "Go on…" : s <= most ? "Good. Finish when you're ready." : "Time to stop: one last sentence.";
        box.classList.toggle("in", s >= least && s <= most);
        box.classList.toggle("over", s > most);
      }
      async function start() {
        main.disabled = micBtn.disabled = true;
        if (record) {
          try {
            const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
            const parts = [];
            recorder = new MediaRecorder(stream);
            recorder.ondataavailable = (e) => parts.push(e.data);
            recorder.onstop = () => {
              stream.getTracks().forEach((t) => t.stop());
              if (!box.isConnected) return;
              forgetRecording();
              recording = URL.createObjectURL(new Blob(parts, { type: parts[0] && parts[0].type }));
              heard.replaceChildren(h("p", { class: "small muted" }, "Listen to yourself. Where did you stop, and where did you say \"um\"?"), h("audio", { controls: true, src: recording }));
              heard.hidden = false;
            };
            recorder.start();
          } catch (e) { recorder = null; toast("The browser didn't get your microphone, so this goes on without a recording.", "bad"); }
        }
        main.disabled = false;
        heard.hidden = true;
        micBtn.hidden = true;
        box.classList.toggle("rec", !!recorder);
        from = Date.now();
        label("check", "I'm done");
        box.classList.add("on");
        timer = setInterval(tick, 250);
        tick();
      }
      function stop(left) {
        const s = Math.round((Date.now() - from) / 1000);
        clearInterval(timer);
        timer = null;
        if (recorder && recorder.state !== "inactive") recorder.stop();
        recorder = null;
        box.classList.remove("on");
        if (left) return;
        micBtn.hidden = micBtn.disabled = false;
        word.textContent = s < least ? "That was short. What did you leave out?" : s <= most ? "A good length." : "Too long. Which part does nobody need?";
        label("refresh", "Say it again");
        main.classList.remove("primary");
        onDone(s);
      }
      return box;
    }
    const tickEl = (text, on, onclick) => h("button", { class: "option tick" + (on ? " picked" : ""), type: "button", "aria-pressed": String(on), onclick }, h("span", { class: "opt-key" }, ICON("check")), h("span", null, mdInline(text)));

    // ============================================================ the first page: the four parts of an interview
    function hub(A, resume) {
      const G = kit.game(), D = A.rounds, I = G.interview, T = A.totals, inTime = T.sql.in_time + T.python.in_time, problems = T.sql.total + T.python.total;
      const good = D.designs.filter((c) => (c.best || 0) >= 70).length;
      const card = (n, art, href, title, text, done, total, status, action) => h("a", { class: "card ro-round", href },
        h("span", { class: "ro-art", "aria-hidden": "true", html: ART.round(art) }),
        h("span", { class: "ro-round-body" }, h("span", { class: "eyebrow" }, "Part " + n), h("strong", { class: "ro-round-name" }, title), h("span", { class: "muted" }, text),
          h("span", { class: "ro-round-foot" }, h("span", { class: "bar" }, h("span", { style: "width:" + Math.round(done / Math.max(1, total) * 100) + "%" })), h("span", { class: "small muted" }, status)),
          h("span", { class: "btn" + (action[1] ? " primary" : "") }, action[0], ICON("arrow"))));
      const fresh = !D.stories.started;
      return h("div", { class: "view" }, pageHead("interview", "Interview practice", "A company wants to know four things: who you are, what you know, if you can write it, and if you can plan it. Practise each of them here, where nobody is watching.", "Four parts, like in real life"),
        resume,
        D.design ? resumeEl("Your design round is still going on: " + D.design.title, "#/interview/design/" + D.design.id) : null,
        D.talk ? resumeEl("Your conversation at " + D.talk.company + " isn't finished", "#/interview/experience/round") : null,
        h("div", { class: "ro-rounds" },
          card(1, "talk", "#/interview/experience", "Your experience", "\"Tell me about a problem that you solved.\" Write your stories once, then practise telling them.", D.stories.ready, D.stories.total,
            D.stories.ready + " of " + D.stories.total + " answers are ready", [fresh ? "Start here" : "Go on", fresh]),
          card(2, "quiz", "#/interview/talk", "Quick questions", "\"What does idempotent mean?\" Six questions about ideas, and 45 seconds for each one.", I.runs ? I.best : 0, I.best_total || 6,
            G.review.unlocked < 4 ? "They come from tasks that you've finished" : I.runs ? "Best so far: " + I.best + " of " + I.best_total : "Not tried yet", ["Start talking", false]),
          card(3, "code", "#/interview/coding", "Live coding", "\"Which customers came back?\" Small problems in SQL and Python, while the clock is running.", inTime, problems,
            inTime + " of " + problems + " solved in time", [A.due.length ? plural(A.due.length, "problem") + " due today" : "Open the editor", !!A.due.length]),
          card(4, "design", "#/interview/design", "Design round", "\"How would you build this?\" Ask, draw a pipeline, and say what happens when it breaks.", good, D.designs.length,
            good + " of " + D.designs.length + " good enough for the next round", ["Draw something", false])),
        nudgeEl("bulb", "In real life, this is often three or four talks in two weeks. The first one is almost always about you, so start with your own stories, even if the rest feels more important."));
    }

    // Only the newest message fades in. The others are drawn again with every click, and nobody should notice.
    function mine(text, newest) {
      const el = youSay(text);
      el.classList.toggle("appear", newest);
      return el;
    }

    // ============================================================ the design round
    const design = (what, body) => api("/api/design/" + R.d.id + "/" + what, body || {});
    function took(d) { R.d = d; again(); }
    async function step(what, body) {
      if (R.busy) return;
      R.busy = true;
      try { took(await design(what, body)); } catch (e) { toast(e.message, "bad"); }
      R.busy = false;
    }
    const pick = (what, key, value) => step("pick", { what, key: String(key), value: value === undefined || value === null ? null : String(value) });

    function designList() {
      const A = all();
      if (!A) return waiting();
      const D = A.rounds;
      return h("div", { class: "view" }, backLink("#/interview", "← Interview practice"), pageHead("interview", "Design round", "Somebody describes a problem, and you plan the pipeline. There's more than one right answer. What counts is that your design fits what they need, and that you know what happens when it breaks.", "Four cases, about 30 minutes each"),
        D.design ? resumeEl("Still going on: " + D.design.title, "#/interview/design/" + D.design.id) : null,
        h("div", { class: "ro-cases" }, D.designs.map((c) => h("a", { class: "card ro-case", href: "#/interview/design/" + c.id },
          h("div", { class: "lc-company-top" }, brandEl(c.company.id), face(c.company.who)), h("div", { class: "ro-case-text" }, h("h2", null, c.title), h("p", { class: "muted" }, c.what),
            h("div", { class: "lc-pills" }, h("span", { class: "badge" }, c.company.name), h("span", { class: "badge" }, LEVELS[c.level]), h("span", { class: "badge" }, c.minutes + " minutes"))),
          c.best === null ? h("span", { class: "btn" }, "Open it", ICON("arrow")) : ringEl(c.best)))),
        h("section", { class: "card lc-lobby" }, h("h2", null, "The five parts of a design round"), phasesEl(D.phases)));
    }
    const ringEl = (percent, big) => h("span", { class: "ro-ring" + (big ? " big" : "") + (percent >= 70 ? "" : " low"), style: "--p:" + percent, role: "img", "aria-label": percent + " percent" }, h("span", null, percent, h("small", null, "%")));
    const phasesEl = (phases) => h("ol", { class: "ro-phases" }, phases.map((p, i) => h("li", null, h("span", { class: "lc-no", "aria-hidden": "true" }, i + 1), h("strong", null, p.name), h("p", { class: "small muted" }, p.text))));
    const caseHead = (d, clock) => h("header", { class: "lc-top" }, h("div", { class: "lc-title" }, backLink("#/interview/design", "← Design round"), h("h1", null, brandEl(d.company.id), d.title),
      h("div", { class: "lc-pills" }, h("span", { class: "badge" }, d.company.name), h("span", { class: "badge" }, LEVELS[d.level]), h("span", { class: "badge" }, "about " + d.minutes + " minutes"))), clock);

    function designView(id) {
      if (!R.d || R.d.id !== id) { get("d:" + id, "/api/design/" + encodeURIComponent(id), (d) => { R.d = d; R.won = null; R.slot = R.column = null; }); return waiting(); }
      const d = R.d;
      return keep("design:" + id, () => d.running ? runView(d) : d.result ? resultView(d) : lobbyView(d));
    }

    async function begin() {
      R.won = null;
      R.slot = R.column = null;
      await step("start");
      stale();
      scrollTo(0, 0);
    }
    function lobbyView(d) {
      return h("div", { class: "view" }, caseHead(d), h("section", { class: "card lc-lobby" }, h("div", { class: "chat" }, say(d.company, d.company.hello)),
        h("h2", null, "How it goes"), phasesEl(d.phases),
        h("div", { class: "row-actions" }, h("button", { class: "btn primary big", type: "button", onclick: begin }, ICON("play"), "Start the round"),
          h("p", { class: "small muted" }, "Take a sheet of paper and a pen, like in a real one. And talk while you think. You'll hear what " + first(d.company) + " thinks at the end."))));
    }

    function clockFor(d) {
      const from = Date.now() - d.running.seconds * 1000, limit = d.minutes * 60;
      const time = h("span", { class: "lc-time" }), of = h("span", { class: "lc-of" }), bar = h("span");
      const el = h("div", { class: "lc-clock", role: "timer" }, ICON("clock"), time, of, h("span", { class: "bar" }, bar));
      const tick = () => {
        const s = Math.max(0, (Date.now() - from) / 1000);
        time.textContent = clockText(s);
        of.textContent = s > limit ? "take your time, it still counts" : "of " + clockText(limit);
        bar.style.width = Math.min(100, s / limit * 100) + "%";
        el.classList.toggle("late", s > limit);
      };
      tick();
      const timer = setInterval(() => { if (el.isConnected) tick(); else if (R.kept.el && !R.kept.el.contains(el)) clearInterval(timer); }, 500);
      return el;
    }

    function runView(d) {
      const r = d.running, at = STAGES.indexOf(r.stage);
      const stage = { ask: askStage, tables: tablesStage, pipeline: pipelineStage, then: thenStage, talk: talkStage }[r.stage];
      return h("div", { class: "view" }, caseHead(d, clockFor(d)),
        h("ol", { class: "ro-steps", "aria-label": "Where you are" }, d.phases.map((p, i) => h("li", { class: i < at ? "done" : i === at ? "now" : "", "aria-current": i === at ? "step" : null }, h("span", { class: "lc-no" }, i < at ? ICON("check") : i + 1), h("span", null, p.name)))),
        h("div", { class: "ro-cols" }, h("div", { class: "ro-main" }, stage(d, r)), notesEl(d, r)),
        h("footer", { class: "lc-foot" }, sureBtn("x", "Leave this round", "Stop, and throw this design away?", async () => { await step("stop"); stale(); go("#/interview/design"); })));
    }
    async function onward() {
      if (R.busy) return;
      R.busy = true;
      try {
        const d = await design("next");
        R.won = d.won;
        R.busy = false;
        R.slot = R.column = null;
        took(d);
        scrollTo(0, 0);
        if (d.won) { stale(); await reload(); if (d.result.percent >= 70) confetti(d.result.percent >= 85); }
      } catch (e) { toast(e.message, "bad"); }
      R.busy = false;
    }
    const nextBtn = (text, ready) => h("div", { class: "row-actions" }, h("button", { class: "btn big" + (ready ? " primary" : ""), type: "button", "data-k": "next", onclick: onward }, text, ICON("arrow")));

    // Your notes, and later your design: in the follow-up questions, you have to know what you've built.
    function notesEl(d, r) {
      const line = (text, cls) => h("li", { class: cls }, text);
      const picks = [...(r.tables ? r.tables.choices : []), ...(r.slots || [])].filter((c) => c.pick).map((c) => ({ c, o: c.options.find((o) => o.id === c.pick) }));
      return h("aside", { class: "ro-notes" }, h("h2", null, ICON("pencil"), "Your notes"),
        h("p", { class: "ro-goal" }, d.what + "."),
        r.notes.length || r.missed.length ? h("ul", null, r.notes.map((n) => line(n)), r.missed.map((n) => line(n, "late"))) : h("p", { class: "small muted" }, "What " + first(d.company) + " tells you will be here."),
        STAGES.indexOf(r.stage) >= 2 && picks.length ? [h("h3", null, "Your design"), h("dl", null, picks.map(({ c, o }) => [h("dt", null, c.name), h("dd", null, o.text)]))] : null);
    }

    function askStage(d, r) {
      const left = r.most - r.order.length, who = d.company;
      const byI = Object.fromEntries(r.questions.map((q) => [q.i, q]));
      return [h("section", { class: "card lc-talk" }, h("div", { class: "chat" }, say(who, r.ask), r.order.map((i, n) => [mine(byI[i].q, n === r.order.length - 1), say(who, byI[i].a)]))),
        h("section", { class: "card ro-ask" }, h("div", { class: "section-head" }, h("h2", { class: "card-title" }, left ? "What do you want to know first?" : "No more time for questions"), h("span", { class: "ro-dots", role: "img", "aria-label": plural(left, "question") + " left" }, Array.from({ length: r.most }, (_, i) => h("i", { class: i < r.order.length ? "used" : "" })))),
          left ? h("p", { class: "small muted" }, "You have time for " + (r.order.length ? plural(left, "more question") : "four of these eight questions") + ". Choose the ones that would change your design.") : null,
          left ? r.questions.filter((q) => !q.asked).map((q) => h("button", { class: "lc-q", type: "button", "data-k": "ask" + q.i, onclick: () => pick("ask", q.i) }, ICON("chat"), h("span", null, q.q))) : null,
          nextBtn("Start with the tables", !left))];
    }

    const choiceEl = (what, c, lead) => h("section", { class: "card ro-choice" }, lead || null, h("h2", { class: "card-title" }, mdInline(c.q)),
      h("div", { class: "ro-opts", role: "group", "aria-label": c.q }, c.options.map((o) => h("button", { type: "button", class: "option tick" + (c.pick === o.id ? " picked" : ""), "aria-pressed": String(c.pick === o.id), "data-k": c.id + o.id, onclick: () => what(o.id) },
        h("span", { class: "opt-key" }, ICON("check")), h("span", null, h("strong", null, mdInline(o.text)), o.detail ? h("small", null, mdInline(o.detail)) : null)))));

    function tablesStage(d, r) {
      const t = r.tables, who = d.company, open = t.columns.filter((c) => !c.home);
      const now = R.column && t.columns.find((c) => c.name === R.column) || open[0];
      const put = (home) => { const name = now.name; R.column = null; pick("column", name, home); };
      const intro = r.missed.length ? "Before you draw, there's something that you didn't ask, and you should know it:\n\n" + r.missed.map((m) => "- " + m).join("\n") : "Good questions. That's all that I would have told you, too. Now show me your tables.";
      return [h("div", { class: "chat" }, say(who, intro)),
        t.choices.map((c) => choiceEl((id) => pick("choice", c.id, id), c)),
        h("section", { class: "card ro-choice" }, h("h2", { class: "card-title" }, "Which column goes where?"),
          now ? h("p", { class: "ro-now" }, "Where does ", h("code", null, now.name), " belong?", h("span", { class: "small muted" }, open.length ? open.length + " left" : "")) : h("p", { class: "ro-now" }, ICON("check"), "Every column has its place. Click on one to move it."),
          h("div", { class: "ro-homes" }, t.homes.map((x) => h("div", { class: "ro-home" + (x.id === "out" ? " out" : "") },
            h("button", { type: "button", class: "ro-home-head", disabled: !now || null, "data-k": "home" + x.id, onclick: () => put(x.id) }, ICON(x.id === "out" ? "x" : "table"), h("span", null, x.name), now ? h("small", null, "Put it here") : null),
            h("div", { class: "ro-cols-in" }, t.columns.filter((c) => c.home === x.id).map((c) => h("button", { type: "button", class: "ro-col" + (now && now.name === c.name ? " now" : ""), title: "Move it", onclick: () => { R.column = c.name; again(); } }, c.name))))))),
        nextBtn("Build the pipeline", !open.length && t.choices.every((c) => c.pick))];
    }

    // The pipeline as a picture: from the company's systems to the people who need the result.
    function flowEl(d, slots, active, onclick) {
      const line = () => h("span", { class: "ro-line", "aria-hidden": "true" }, h("i"));
      return h("div", { class: "ro-flow" + (slots.every((s) => s.pick) ? " full" : "") }, h("span", { class: "ro-end" }, brandEl(d.company.id)), slots.map((s) => {
        const o = s.options && s.options.find((x) => x.id === s.pick);
        const inside = [tile(s.icon), h("strong", null, s.name), h("small", null, o ? mdInline(o.text) : s.pick || "?")];
        return [line(), onclick ? h("button", { type: "button", class: "ro-part" + (s.pick ? " set" : "") + (s.id === active ? " now" : ""), "aria-pressed": String(s.id === active), "data-k": "part" + s.id, onclick: () => onclick(s.id) }, inside) : h("div", { class: "ro-part set" }, inside)];
      }), line(), h("span", { class: "ro-end" }, face(d.company.who)));
    }
    function pipelineStage(d, r) {
      const open = r.slots.filter((s) => !s.pick);
      const now = r.slots.find((s) => s.id === R.slot) || open[0] || r.slots[0];
      return [h("section", { class: "card ro-board" }, flowEl(d, r.slots, now.id, (id) => { R.slot = id; again(); })),
        choiceEl((id) => { R.slot = open.some((s) => s.id !== now.id) ? null : now.id; pick("choice", now.id, id); }, now),
        h("p", { class: "small muted" }, open.length ? "Click on a part above to go back to it. You can change everything until you show it." : "All parts are there. Look at the whole picture once more: does it do what your notes say?"),
        nextBtn("Show it to " + first(d.company), !open.length)];
    }

    function thenStage(d, r) {
      const who = d.company, qs = r.then.questions, last = qs[qs.length - 1], open = last.pick === undefined || last.pick === null;
      const n = qs.length - (open ? 1 : 0);
      return [h("section", { class: "card lc-talk" }, h("div", { class: "chat" }, say(who, "Thank you, now I can see it. Let's find out what happens to it in real life."),
        qs.map((q, i) => [say(who, q.q), q.pick === undefined || q.pick === null ? null : mine(q.options.find((o) => o.i === q.pick).text, i === n - 1)]))),
      open ? h("section", { class: "card ro-ask" }, h("div", { class: "section-head" }, h("h2", { class: "card-title" }, "What do you say?"), h("span", { class: "small muted" }, "Question " + (n + 1) + " of " + r.then.total)),
        h("p", { class: "small muted" }, "Look at your own design first. The answer isn't the same for every design."),
        h("div", { class: "options" }, last.options.map((o, i) => h("button", { type: "button", class: "option", "data-k": "say" + i, onclick: () => pick("then", last.id, o.i) }, h("span", { class: "opt-key" }, "ABCD"[i]), h("span", null, o.text)))))
        : nextBtn("One last thing", true)];
    }

    function talkStage(d, r) {
      const ticks = r.talk.map(() => false), list = h("div", { class: "options ro-ticks", hidden: true }), foot = h("div");
      const drawTicks = () => list.replaceChildren(h("p", { class: "small muted" }, "What did you say? Be honest, it's only for you."), ...r.talk.map((t, i) => tickEl(t, ticks[i], () => { ticks[i] = !ticks[i]; drawTicks(); })));
      foot.append(nextBtn("Finish without talking", false));
      return [h("section", { class: "card lc-talk" }, h("div", { class: "chat" }, say(d.company, "One last thing. My boss is coming in, and has never heard of this. Explain your design in two minutes, from the beginning to the end."))),
        h("section", { class: "card ro-board" }, flowEl(d, r.slots)),
        h("section", { class: "card ro-say" }, h("h2", { class: "card-title" }, "Out loud, please"), h("p", { class: "muted" }, "Also when you're alone. It feels strange, and that's the reason to do it here first."),
          talkBox(60, 150, () => { drawTicks(); list.hidden = false; foot.replaceChildren(nextBtn("Hear what " + first(d.company) + " thinks", true)); }), list),
        foot];
    }

    // ------------------------------------------------------------ the notes of the interviewer
    const fitMark = (fit) => h("span", { class: "mark ro-fit f" + fit, "aria-label": ["Doesn't fit", "Works, but has a price", "Good"][fit], role: "img" }, fit === 1 ? "~" : ICON(fit ? "check" : "x"));
    const judgedEl = (j) => h("li", null, fitMark(j.fit), h("div", null, j.name ? h("p", { class: "ro-jname" }, ICON(j.icon), j.name) : null, h("p", { class: "small muted" }, mdInline(j.q)), h("p", null, h("strong", null, mdInline(j.yours))), h("p", null, mdInline(j.why)),
      j.better.map((b) => h("p", { class: "ro-better" }, h("strong", null, (j.fit === 2 ? "Also good: " : "Better: ") + b.text), " ", mdInline(b.why)))));
    function areaEl(a, body) {
      return h("details", { class: "card lc-result ro-area", open: a.percent < 75 || null }, h("summary", null, h("span", { class: "ro-area-name" }, a.name), h("span", { class: "bar" }, h("span", { style: "width:" + a.percent + "%" })), h("strong", { class: "num" }, a.percent + "%")), h("div", { class: "lc-after" }, body));
    }
    function resultView(d) {
      const r = d.result, w = R.won, area = Object.fromEntries(r.areas.map((a) => [a.id, a])), good = r.percent >= 70;
      const list = (items) => h("ul", { class: "ro-judged" }, items);
      return h("div", { class: "view" }, caseHead(d),
        centerCard(ringEl(r.percent, true), h("h2", null, w ? (r.percent >= 85 ? "An offer!" : good ? "You're through" : "Not yet") : "Your last round"),
          h("p", { class: "muted" }, (w && w.new_best ? "Your new best. " : d.times > 1 ? "Your best so far: " + d.best + "%. " : "") + "It took you " + spoken(r.seconds) + (w ? "." : ", " + fmtDate(d.date) + ".")),
          h("div", { class: "chat lc-verdict" }, say(d.company, r.verdict)), w ? rewards(w) : null),
        h("section", { class: "card" }, h("h2", { class: "card-title" }, "One good way to explain it"), h("div", { class: "chat" }, say(d.company, r.good)), h("p", { class: "small muted lc-learn" }, "It's one way, not the only one. Read it out loud once: it's shorter than two minutes.")),
        h("div", { class: "lc-after" },
          areaEl(area.ask, [list(r.asked.map((a) => h("li", null, fitMark(a.fit), h("div", null, h("p", null, h("strong", null, a.q)), h("p", null, a.why))))),
            r.missed.length ? [h("h3", null, r.asked.length < 4 ? "You still had time for these" : "These were also worth asking"), list(r.missed.map((m) => h("li", null, h("span", { class: "mark" }, ICON("chat")), h("div", null, h("p", null, h("strong", null, m.q)), h("p", null, m.why)))))] : null]),
          areaEl(area.tables, [list(r.tables.map(judgedEl)), h("h3", null, "Your columns"), h("ul", { class: "ro-judged tight" }, r.columns.map((c) => h("li", null, fitMark(c.ok ? 2 : 0), h("div", null, h("p", null, h("code", null, c.name), " → ", h("strong", null, c.right), c.ok ? null : h("span", { class: "muted" }, " (you: " + c.yours + ")")), h("p", { class: "muted small" }, c.why)))))]),
          areaEl(area.pipeline, list(r.slots.map(judgedEl))),
          areaEl(area.then, list(r.then.map(judgedEl)))),
        r.learn.length ? h("section", { class: "card" }, h("h2", { class: "card-title" }, "What helps the most now"), h("ul", { class: "ro-learn" }, r.learn.map((t) => h("li", null, tile("book"), h("span", null, t.done ? h("a", { href: "#/task/" + t.id }, t.id + " " + t.title) : h("strong", null, t.id + " " + t.title), h("small", null, "For: " + t.for.toLowerCase() + (t.done ? ". You've done this one, so read it again." : ""))))))) : null,
        h("div", { class: "row-actions" }, h("button", { class: "btn" + (good ? "" : " primary"), type: "button", onclick: begin }, ICON("refresh"), "Draw it again"), h("a", { class: "btn" + (good ? " primary" : ""), href: "#/interview/design" }, "All cases", ICON("arrow"))));
    }

    // ============================================================ your experience
    function loadX() { get("x", "/api/experience", (x) => { R.x = x; }); }
    const itemOf = (id) => R.x.items.find((i) => i.id === id);
    const lengthOf = (it) => it.review.words ? clockText(it.review.seconds) + " min" : "";

    function jobsEl() {
      return h("div", { class: "lc-tabs", role: "group", "aria-label": "Your job so far" }, R.x.backgrounds.map((b) => h("button", { type: "button", class: "lc-tab", "aria-pressed": String(R.x.background === b.id), "data-k": "job" + b.id, onclick: async () => {
        await saving;      // what the player has just typed
        try { R.x = await api("/api/experience/background", { id: b.id }); again(); } catch (e) { toast(e.message, "bad"); }
      } }, b.name)));
    }
    function experienceList() {
      const X = R.x, ready = X.items.filter((i) => i.review.ready).length, stories = X.items.filter((i) => i.kind === "story"), cv = stories.filter((i) => i.texts.cv);
      const row = (i) => {
        const state = i.review.ready ? ["ok", "check", "Ready"] : i.review.words ? ["slow", "pencil", "Started"] : ["", "", "Not written yet"];
        return h("a", { class: "card ro-story " + state[0], href: "#/interview/experience/" + i.id }, tile(i.icon, i.review.ready ? "t-green" : ""), h("span", { class: "ro-story-text" }, h("strong", null, i.title), h("small", null, "\"" + i.asked[0] + "\"")),
          h("span", { class: "lc-status " + state[0] }, state[1] ? ICON(state[1]) : null, i.review.ready ? lengthOf(i) : state[2]));
      };
      return h("div", { class: "view" }, backLink("#/interview", "← Interview practice"), pageHead("interview", "Your experience", "They'll ask about you in every single interview. With two answers and six stories, you can reply to almost everything, because one good story fits many questions.", ready + " of " + X.items.length + " answers are ready"),
        X.round ? resumeEl("Your conversation at " + X.round.company.name + " isn't finished", "#/interview/experience/round") : null,
        h("section", { class: "card ro-job" }, h("div", null, h("h2", { class: "card-title" }, "What have you worked in so far?"), h("p", { class: "muted" }, X.background ? "The questions on each page help you to remember something from this job." : "Choose one, and every page helps you with questions about this kind of job.")), jobsEl()),
        h("section", null, h("div", { class: "section-head" }, h("h2", { class: "section-title" }, "The first two questions"), h("p", { class: "muted small" }, "Almost every interview starts with them")), h("div", { class: "ro-stories" }, X.items.filter((i) => i.kind === "opener").map(row))),
        h("section", null, h("div", { class: "section-head" }, h("h2", { class: "section-title" }, "Your six stories"), h("p", { class: "muted small" }, "Real ones, from your own work. One a day is a good speed.")), h("div", { class: "ro-stories" }, stories.map(row))),
        h("section", null, h("div", { class: "section-head" }, h("h2", { class: "section-title" }, "Tell them to somebody"), h("p", { class: "muted small" }, "Seven questions, about 15 minutes, out loud")),
          ready < 3 ? nudgeEl("bulb", "It works best when at least three stories are ready. But you can also try it now, and find out what's missing.") : null,
          h("div", { class: "lc-companies" }, X.companies.map((c) => h("button", { type: "button", class: "card lc-company ro-meet", onclick: () => startRound(c.id) }, h("span", { class: "lc-company-top" }, brandEl(c.id), face(c.who)), h("strong", { class: "ro-meet-name" }, c.person), h("span", { class: "small muted" }, c.role + ", " + c.name),
            h("span", { class: "lc-company-foot small" }, c.best === null ? "Not tried yet" : h("span", { class: c.best >= 4 ? "lc-good" : "" }, "Best: " + c.best + " of 6"), h("span", { class: "ro-go" }, "Sit down", ICON("arrow"))))))),
        X.translate.length ? h("section", { class: "card" }, h("h2", { class: "card-title" }, "How your work sounds to a data team"), h("p", { class: "muted" }, "It's the same work, only in their words. Use this when it's true for you."),
          h("dl", { class: "ro-translate" }, X.translate.map((t) => [h("dt", null, "\"" + t.said + "\""), h("dd", null, "\"" + t.better + "\"")]))) : null,
        cv.length ? h("section", { class: "card" }, h("div", { class: "section-head" }, h("h2", { class: "card-title" }, "Lines for your CV"), h("button", { class: "btn small-btn", type: "button", onclick: () => copy(cv.map((i) => "- " + i.texts.cv.trim()).join("\n")) }, ICON("file"), "Copy them")),
          h("ul", { class: "ro-cv" }, cv.map((i) => h("li", null, i.texts.cv)))) : null,
        h("p", { class: "small muted" }, "What you write here is private. It's only on this computer, in the game's save file. Git ignores that file, and nothing from here goes into your portfolio. Still, leave out names of customers and secrets of your company: you wouldn't say them in an interview either."));
    }
    async function copy(text) {
      try { await navigator.clipboard.writeText(text); toast("Copied."); } catch (e) { toast("The browser didn't let the game copy that.", "bad"); }
    }

    // ------------------------------------------------------------ writing one story
    let saving = Promise.resolve();
    function storyView(it) {
      const texts = { ...it.texts }, fields = {};
      let timer = null;
      const panel = h("div", { class: "ro-panel", "aria-live": "polite" });
      const store = (last) => {
        clearTimeout(timer);
        timer = null;
        const body = { texts: { ...texts } };
        it.texts = body.texts;
        // When the page is closing, a normal request would be stopped halfway.
        if (last) { fetch("/api/experience/story/" + it.id, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body), keepalive: true }).catch(() => {}); return; }
        saving = saving.then(async () => {
          try {
            const res = await api("/api/experience/story/" + it.id, body);
            it.review = res.review;
            drawPanel();
            stale();
            if (res.xp) {
              toast("\"" + it.title + "\" is ready. +" + res.xp + " XP");
              for (const a of res.achievements) toast("Badge: " + a.name);
              confetti(!!res.rank_up);
              await reload();
            }
          } catch (e) { note.textContent = "Not saved: " + e.message; return; }
          note.textContent = "Saved on this computer";
        });
      };
      const note = h("p", { class: "small muted ro-saved", role: "status" }, "What you write is saved while you type.");
      const field = (id, label, hint, rows) => {
        const area = h("textarea", { class: "ro-area-text", id: "ro-" + id, rows, style: "--rows:" + rows, maxlength: 3000, oninput: () => { texts[id] = area.value; note.textContent = "…"; clearTimeout(timer); timer = setTimeout(store, 600); }, onblur: () => { if (timer) store(); } });
        area.value = texts[id] || "";
        fields[id] = area;
        return h("div", { class: "ro-field" }, h("label", { for: "ro-" + id }, label), h("p", { class: "small muted" }, mdInline(hint)), area);
      };
      function drawPanel() {
        const r = it.review, end = it.words[1] * 1.25, at = Math.min(100, r.words / end * 100);
        panel.replaceChildren(h("div", { class: "ro-length" }, h("strong", { class: "num" }, clockText(r.seconds)), h("span", { class: "small muted" }, "when you say it (" + plural(r.words, "word") + ")")),
          h("div", { class: "ro-track", "aria-hidden": "true" }, h("span", { class: "ro-good", style: "left:" + it.words[0] / end * 100 + "%;width:" + (it.words[1] - it.words[0]) / end * 100 + "%" }), h("i", { class: "ro-needle", style: "left:" + at + "%" })),
          h("ul", { class: "ro-checks" }, r.checks.map((c) => h("li", { class: c.ok ? "ok" : "" }, mark(c.ok ? true : null), h("div", null, h("strong", null, c.label), r.words && c.detail ? h("p", { class: "small muted" }, c.detail) : null)))),
          ...r.tips.map((t) => nudgeEl("bulb", h("strong", null, "\"" + t.word + "\": "), t.text)),
          ...(r.cv ? [h("p", { class: "small ro-cvnote" + (r.cv.ok ? " ok" : "") }, ICON(r.cv.ok ? "check" : "file"), h("span", null, h("strong", null, "CV line: "), r.cv.text))] : []),
          ...(r.ready ? [h("p", { class: "explain" }, ICON("check"), h("span", null, "It's ready. Now tell it out loud, without reading."))] : []));
      }
      drawPanel();
      addEventListener("pagehide", function leave() { if (!el.isConnected) removeEventListener("pagehide", leave); else if (timer) store(true); });
      const ex = it.example, next = R.x.items[R.x.items.indexOf(it) + 1];
      const el = h("div", { class: "view" }, h("header", { class: "lc-top" }, h("div", { class: "lc-title" }, backLink("#/interview/experience", "← Your experience"), h("h1", null, it.title), h("p", { class: "muted" }, it.why))),
        h("section", { class: "ro-asked" }, h("span", { class: "small muted" }, "They ask it like this:"), it.asked.map((q) => h("span", { class: "ro-bubble" }, q))),
        h("div", { class: "ro-cols" }, h("div", { class: "ro-main" },
          it.think ? h("section", { class: "card ro-think" }, tile("bulb", "t-gold"), h("div", null, h("h2", { class: "card-title" }, "Nothing comes to your mind?"), h("ul", null, it.think.map((t) => h("li", null, mdInline(t)))))) : h("section", { class: "card ro-job" }, h("h2", { class: "card-title" }, "What have you worked in so far?"), jobsEl()),
          h("section", { class: "card ro-form" }, it.parts.map((p) => field(p.id, p.label, p.text, p.id === "action" ? 6 : 2)), it.cv_line ? h("div", { class: "ro-cvfield" }, field("cv", "And for your CV", it.cv_line, 2)) : null, note),
          h("details", { class: "card lc-task" }, h("summary", null, "How Jonas tells it"), h("p", { class: "small muted" }, "Jonas is the QA engineer at Playline, so this one is invented. Yours has to be true: they'll ask about the details."),
            h("dl", { class: "ro-example" }, it.parts.map((p) => [h("dt", null, p.label), h("dd", null, ex[p.id])]))),
          h("details", { class: "card lc-task" }, h("summary", null, "What many people say"), h("blockquote", { class: "ro-weak" }, it.weak.text), h("p", null, it.weak.why)),
          h("section", { class: "card ro-say" }, h("h2", { class: "card-title" }, "Now tell it"), h("p", { class: "muted" }, "Don't learn the words by heart. Remember the steps, and use the words that come. It'll be a bit different every time, and that sounds real."), talkBox(it.kind === "story" ? 45 : 35, it.kind === "story" ? 150 : 105, () => {}))),
        h("aside", { class: "ro-side" }, panel)),
        h("div", { class: "row-actions" }, next ? h("a", { class: "btn", href: "#/interview/experience/" + next.id }, "Next: " + next.title, ICON("arrow")) : null, h("a", { class: "btn ghost", href: "#/interview/experience" }, "All of them")));
      return el;
    }

    // ------------------------------------------------------------ the conversation
    async function startRound(company) {
      try {
        R.x.round = await api("/api/experience/round/start", { company });
        R.said = R.end = null;
        stale();
        R.v++;
        go("#/interview/experience/round");
        scrollTo(0, 0);
      } catch (e) { toast(e.message, "bad"); }
    }
    async function answer(body) {
      try {
        const res = await api("/api/experience/round/answer", { story: null, seconds: 0, ticks: [], picks: [], ...body });
        R.x.round = res.round;
        R.said = res.said;
        if (res.end) {
          R.end = res.end;
          const best = R.x.companies.find((c) => c.id === res.end.company.id);
          best.best = Math.max(best.best || 0, res.end.good);
          stale();
          await reload();
          if (res.end.good >= 4) confetti(res.end.good === res.end.total);
        }
        again();
        scrollTo(0, 0);
      } catch (e) { toast(e.message, "bad"); }
    }
    const pointsEl = (points) => h("ul", { class: "ro-checks" }, points.map((p) => h("li", { class: p.ok ? "ok" : p.ok === false ? "bad" : "" }, mark(p.ok), h("span", null, mdInline(p.text)))));

    function roundView() {
      if (R.end) return keep("end", () => endView(R.end));
      const r = R.x.round;
      if (R.said) return keep("said", () => saidView(R.said, r));
      if (!r) { setTimeout(() => go("#/interview/experience")); return waiting(); }
      return keep("round", () => questionView(r));
    }
    const roundHead = (r, at) => h("header", { class: "lc-top" }, h("div", { class: "lc-title" }, h("p", { class: "eyebrow" }, "A conversation about you"), h("h1", null, brandEl(r.company.id), r.company.name)),
      h("div", { class: "ro-count" }, h("span", { class: "small muted" }, "Question " + (at + 1) + " of " + r.total), h("span", { class: "wins", "aria-hidden": "true" }, Array.from({ length: r.total }, (_, i) => h("i", { class: i < at ? "done" : "" })))));
    const leaveEl = () => h("footer", { class: "lc-foot" }, sureBtn("x", "End the conversation", "Stop here, without a result?", async () => {
      try { R.x = await api("/api/experience/round/stop", {}); R.said = null; stale(); go("#/interview/experience"); } catch (e) { toast(e.message, "bad"); }
    }));

    function questionView(r) {
      const who = r.company, body = h("div", { class: "ro-main" }), chat = h("div", { class: "chat" }, r.at ? null : say(who, R.x.hello), say(who, r.q));
      const v = h("div", { class: "view ro-narrow" }, roundHead(r, r.at), h("section", { class: "card lc-talk" }, chat), body, leaveEl());
      if (r.kind === "back") {
        const picks = [];
        const btn = h("button", { class: "btn primary big", type: "button", disabled: true, onclick: () => answer({ picks }) }, "Ask them", ICON("arrow"));
        const list = h("div", { class: "options" });
        const draw = () => { list.replaceChildren(...r.options.map((o) => tickEl(o.text, picks.includes(o.i), () => { if (picks.includes(o.i)) picks.splice(picks.indexOf(o.i), 1); else if (picks.length < r.picks) picks.push(o.i); else { picks.shift(); picks.push(o.i); } draw(); }))); btn.disabled = picks.length !== r.picks; };
        draw();
        body.append(h("section", { class: "card ro-ask" }, h("h2", { class: "card-title" }, "Which two do you ask?"), list, h("div", { class: "row-actions" }, btn)));
        return v;
      }
      let story, seconds = null;
      const ticks = r.ticks.map(() => false);
      const talk = h("section", { class: "card ro-say" }), after = h("section", { class: "card ro-ask", hidden: true });
      const then = say(who, r.then);
      const drawTicks = () => after.replaceChildren(h("div", { class: "chat" }, then), h("p", { class: "small muted" }, "Answer this one out loud, too, in two or three sentences. No clock this time."),
        h("h2", { class: "card-title" }, "How was your first answer?"), h("p", { class: "small muted" }, "Tick what's true. Nobody checks it, so be honest."),
        h("div", { class: "options ro-ticks" }, r.ticks.map((t, i) => tickEl(t, ticks[i], () => { ticks[i] = !ticks[i]; drawTicks(); }))),
        h("div", { class: "row-actions" }, h("button", { class: "btn primary big", type: "button", onclick: () => answer({ story: story || null, seconds, ticks }) }, "Next", ICON("arrow"))));
      const done = (s) => {
        const firstTime = seconds === null;
        seconds = s;
        if (firstTime) { drawTicks(); after.hidden = false; }
      };
      const box = () => talk.replaceChildren(h("h2", { class: "card-title" }, "Your answer, out loud"), h("p", { class: "muted small" }, "Breathe, think for a moment, and look at the camera, not at your notes."), talkBox(r.least, r.most, done));
      if (r.stories) {
        const list = h("div", { class: "ro-picks" });
        const written = r.stories.some((x) => x.written);
        const draw = () => list.replaceChildren(...[...r.stories, { id: "", title: "Another one", icon: "chat", written: false }].map((x) => h("button", { type: "button", class: "ro-pick" + (story === x.id ? " picked" : "") + (x.told ? " told" : ""), disabled: seconds !== null || null, "aria-pressed": String(story === x.id), onclick: () => { story = x.id; draw(); if (!talk.childElementCount) { box(); body.append(talk, after); } } },
          ICON(x.icon), h("span", null, h("strong", null, x.title), h("small", null, x.told ? "They've heard it today" : x.id === "" ? "Something that isn't on your list" : x.written ? "Written down" : "Not written yet")))));
        draw();
        body.append(h("section", { class: "card ro-ask" }, h("h2", { class: "card-title" }, "Which story do you take?"), h("p", { class: "small muted" }, written ? "The question never has the same name as your story. That's the difficult part." : "You haven't written any of them yet, so choose what you'd tell. You can write it down later."), list));
      } else { box(); body.append(talk, after); }
      return v;
    }

    function saidView(said, r) {
      const good = said.good;
      return h("div", { class: "view ro-narrow" }, roundHead(r, r.at - 1),
        h("section", { class: "card ro-feedback " + (good ? "ok" : "") }, h("div", { class: "ro-feedback-top" }, tile(good ? "check" : "pencil", good ? "t-green" : "t-gold"), h("div", null, h("h2", null, good ? "A good answer" : "Something to work on"), h("p", { class: "muted" }, said.q))), pointsEl(said.points),
          h("p", { class: "ro-listen" }, h("strong", null, "What they listen for: "), said.listen)),
        h("div", { class: "row-actions" }, h("button", { class: "btn primary big", type: "button", "data-autofocus": "1", onclick: () => { R.said = null; again(); scrollTo(0, 0); } }, r.kind === "back" ? "The last question" : "Next question", ICON("arrow"))), leaveEl());
    }

    function endView(e) {
      const good = e.good >= 4, todo = e.work_on && itemOf(e.work_on);
      return h("div", { class: "view" }, h("header", { class: "lc-top" }, h("div", { class: "lc-title" }, backLink("#/interview/experience", "← Your experience"), h("h1", null, brandEl(e.company.id), "Your conversation at " + e.company.name))),
        centerCard(medal(e.good === e.total ? "trophy" : good ? "check" : "book", e.good === e.total ? "" : good ? "green" : "calm"), h("h2", null, e.good + " of " + e.total + " good answers"), h("p", { class: "muted" }, "You talked for " + spoken(e.seconds) + "."), h("div", { class: "chat lc-verdict" }, say(e.company, e.verdict)), rewards(e)),
        h("div", { class: "lc-after" }, e.results.map((x) => h("details", { class: "card lc-result" + (x.good ? " ok" : ""), open: !x.good || null }, h("summary", null, mark(x.good), h("span", null, h("strong", null, x.q), h("small", null, (x.story ? itemOf(x.story).title + " · " : "") + clockText(x.seconds)))), h("div", { class: "lc-after" }, pointsEl(x.points), h("p", { class: "ro-listen" }, h("strong", null, "What they listen for: "), x.listen))))),
        h("section", { class: "card" }, h("h2", { class: "card-title" }, "Your questions for them"), h("ul", { class: "ro-judged" }, e.back.map((b) => h("li", null, fitMark(b.fit), h("div", null, h("p", null, h("strong", null, b.q)), h("p", null, b.why))))), h("h3", { class: "ro-more" }, "More good ones"), h("ul", { class: "ro-cv" }, e.more_back.map((q) => h("li", null, q)))),
        h("div", { class: "row-actions" }, todo ? h("a", { class: "btn primary", href: "#/interview/experience/" + todo.id }, (todo.review.ready ? "Work on \"" : "Write \"") + todo.title + "\"", ICON("arrow")) : null, h("a", { class: "btn" + (todo ? "" : " primary"), href: "#/interview/experience" }, "Your experience")));
    }

    function experienceView(id) {
      if (!R.x) { loadX(); return waiting(); }
      if (id !== "round") R.end = null;
      if (id === "round") return roundView();
      const it = id && itemOf(id);
      if (it) return keep("story:" + id, () => storyView(it));
      return experienceList();
    }

    return {
      hub, designList, designView, experienceView,
      forget() { Object.assign(R, { d: null, won: null, slot: null, column: null, x: null, said: null, end: null, kept: {} }); },
    };
  };
})();
