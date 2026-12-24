/* Real job ads: paste one, and see what you can show already, and what to say about the rest.
   The server reads the ad (jobs.py). Nothing on these pages goes to the internet. */
(function () {
  "use strict";

  window.JOBS = function (kit) {
    const { $, h, mdInline, api, chip, tile, mark, pageHead, nudgeEl, badgeEl, toast, confetti, plural, render, sureBtn, copyText, after } = kit;

    // all: the overview. ad: the open ad. text: what's in the box and not read yet. tab: whose ads the chart shows. open: the rows that are open.
    const J = { all: null, ad: null, won: null, asking: "", at: "", text: "", tab: null, more: false, open: new Set(), v: 0, kept: {} };
    const GOOD = 60;
    const STATE = {
      show: { icon: "check", title: "You can show this", short: "You can show it", lede: "A sentence for each one, to start with. Say it in your own words." },
      near: { icon: "sparkle", title: "You know something close", short: "You know something close", lede: "Never say that you know a tool when you don't. Say what you know instead: it's honest, and it's better than \"no\"." },
      soon: { icon: "lesson", title: "You'll learn it in this course", short: "Level ", lede: "Open one to see where, and what you'll be able to say after that." },
      later: { icon: "lesson", title: "You'll learn something close", short: "Something close: Level ", lede: "The course uses another tool for the same idea." },
      new: { icon: "search", title: "Not in this course", short: "Not in this course", lede: "What it is, so that you understand the ad. Only learn it when many of your ads need it." },
    };
    const PART = { must: "Must", work: "Daily work", nice: "Nice to have" };
    const PLACE = { remote: "Remote", hybrid: "Hybrid", office: "In the office" };
    const NEXT = {
      sent: "Now it's their turn. The game tells you here when ten days are over.",
      talk: "Before the talk, choose two of your own stories, and three questions for them.",
      offer: "Congratulations! Before you say yes: is everything that you talked about also in the contract?",
      closed: "This happens to everybody who applies. Keep the ad: it still counts when the game looks at what companies ask for.",
    };
    const LANGUAGE = { B1: "You can talk about your work with simple words.", B2: "You can follow a meeting, and explain what you've built.", C1: "You can discuss a difficult topic without preparing it first." };
    const levelOf = (x) => STATE[x.state].short + (x.state === "soon" || x.state === "later" ? x.level : "");
    const nameOf = (a) => a.title || "A job without a name";
    const ringEl = (percent, big) => h("span", { class: "ro-ring" + (big ? " big" : "") + (percent >= GOOD ? "" : " low"), style: "--p:" + percent, role: "img", "aria-label": percent + " percent" }, h("span", null, percent, h("small", null, "%")));
    const dayOf = (iso) => new Date(iso + "T12:00:00").toLocaleDateString("en-GB", { day: "numeric", month: "long" });
    const link = (href, text) => h("a", { href }, text);

    // A page that nobody changed stays the same element, so the text in the box and the cursor survive when the game draws again.
    function keep(key, make) {
      key += "·" + J.v;
      if (J.kept.key !== key) J.kept = { key, el: make() };
      return J.kept.el;
    }
    function again() {
      const k = document.activeElement && document.activeElement.dataset.k;
      J.v++;
      render();
      const el = k && $('[data-k="' + k + '"]');
      if (el && !el.disabled) el.focus({ preventScroll: true });
    }
    async function get(key, path, then) {
      if (J.asking === key) return;
      J.asking = key;
      try { then(await api(path)); } catch (e) { J.asking = ""; toast(e.message, "bad"); if (location.hash !== "#/career/ads") location.hash = "#/career/ads"; return; }
      J.asking = "";
      again();
    }
    async function post(path, body, then) {
      try { then(await api(path, body)); again(); } catch (e) { toast(e.message, "bad"); }
    }
    const waiting = () => h("div", { class: "view" }, h("p", { class: "loading" }, "Reading…"));
    const back = (href, text) => h("a", { class: "back", href }, text);

    // ------------------------------------------------------------ how much you can show, today and after each level
    function roadEl(road, about) {
      const today = road[0].pct, good = road.find((x) => x.pct >= GOOD), last = road[road.length - 1];
      const text = today >= GOOD ? "You can already show most of what " + about + "."
        : good ? ["After Level " + good.level + " (" + good.name + "), you can show most of what " + about + ". ", after(good.level) ? ["With ", link("#/plan", "your plan"), ", that's " + after(good.level) + "."] : ["When is that? ", link("#/plan", "Make a plan"), "."]]
          : "At the end of the course, you can show " + last.pct + "% of what " + about + ". The rest are tools that you'd learn at work.";
      const label = (x, i) => i === 0 || x === good || x === last;
      return h("div", { class: "jb-road-box" }, h("p", null, text),
        h("ol", { class: "jb-road", style: "--good:" + GOOD }, road.map((x, i) => h("li", { class: i === 0 ? "today" : x.pct >= GOOD ? "good" : "", title: (i ? "After Level " + x.level + " · " + x.name : "Today") + ": " + x.pct + "%" },
          h("span", { class: "jb-col" }, h("i", { style: "height:" + Math.max(1.5, x.pct) + "%" }, label(x, i) ? h("b", { "aria-hidden": "true" }, x.pct + "%") : null)),
          h("span", { class: "jb-x", "aria-hidden": "true" }, i ? x.level : "Today"),
          h("span", { class: "sr" }, (i ? "After Level " + x.level : "Today") + ": " + x.pct + "%")))),
        h("p", { class: "small muted" }, "The numbers at the bottom are the levels. The line is at " + GOOD + "%: from there on, applying makes sense. Something close to a tool counts half."));
    }

    // ------------------------------------------------------------ the list
    function listView() {
      const A = J.all, real = A.ads.filter((a) => !a.example), fresh = !A.ads.length;
      const box = h("textarea", { id: "jb-text", class: "ro-area-text jb-text", rows: fresh ? 7 : 3, spellcheck: "false", placeholder: "Data Engineer\nWhat you'll do…\nWhat you bring…", oninput: () => { J.text = box.value; read.disabled = !box.value.trim(); } });
      box.value = J.text;
      const read = h("button", { class: "btn primary", type: "button", disabled: !J.text.trim() || null, onclick: () => add({ text: J.text }) }, ICON("search"), "Read this ad");
      async function add(body) {
        read.disabled = true;
        try {
          const r = await api("/api/ads", body);
          if (body.text) J.text = "";
          if (r.old) toast("You already had this one.");
          J.all = null;
          J.won = r;
          J.open.clear();
          await kit.reload();
          location.hash = "#/career/ads/" + r.id;
        } catch (e) { toast(e.message, "bad"); read.disabled = !box.value.trim(); }
      }
      return h("div", { class: "view" }, back("#/career", "← Career"),
        pageHead("jobs", "Job ads", "Find a real ad, on LinkedIn or anywhere else, and paste it here. The game shows what you can already prove, which level teaches the rest, and what to say about tools that you haven't used.",
          real.length ? plural(real.length, "ad") + " so far" : "Reading ads is useful from the first day on"),
        h("section", { class: "card jb-add" }, h("label", { class: "card-title", for: "jb-text" }, "Paste a job ad"),
          h("p", { class: "muted" }, "Mark the whole text of the ad, from the title to the last line, and copy it with ", h("kbd", null, "Ctrl"), " + ", h("kbd", null, "C"), ". It stays on this computer."), box,
          h("div", { class: "row-actions" }, read, A.ads.some((a) => a.example) ? null : h("button", { class: "btn", type: "button", onclick: () => add({ example: true }) }, "Show me an example first"))),
        real.length && A.years == null ? youEl(A) : null,
        A.ads.length ? h("section", null, h("h2", { class: "section-title jb-gap" }, "Your ads"), h("div", { class: "jb-ads" }, A.ads.map(cardEl))) : null,
        chartEl(A),
        real.length && A.years == null ? null : youEl(A));
    }

    function cardEl(a) {
      return h("a", { class: "card jb-ad" + (a.status === "closed" ? " closed" : ""), href: "#/career/ads/" + a.id }, ringEl(a.pct),
        h("span", { class: "jb-ad-text" }, h("strong", null, nameOf(a)), h("small", null, [a.company, a.example ? "an example" : null].filter(Boolean).join(" · ") || "Saved on " + dayOf(a.added)),
          h("span", { class: "jb-pills" }, h("span", { class: "badge" + (a.status === "saved" ? "" : " b-done") }, J.all.status.find((x) => x[0] === a.status)[1]),
            a.place ? h("span", { class: "badge" }, PLACE[a.place]) : null, a.years ? h("span", { class: "badge" }, a.years + "+ years") : null),
          h("small", { class: a.wait ? "jb-wait" : "" }, a.wait ? "No answer for " + a.wait + " days: write to them" : a.show + " of " + a.total + " you can show" + (a.near ? ", " + a.near + " close" : ""))));
    }

    function chartEl(A) {
      const W = A.wanted, M = A.market, mine = W && (J.tab ? J.tab === "mine" : W.ads >= 3);
      const rows = mine ? W.skills : M.skills, most = mine ? W.ads : 100;
      const tabs = [["mine", W ? "Your " + plural(W.ads, "ad") : ""], ["all", M.ads.toLocaleString("en-GB") + " ads from " + M.when]];
      return h("section", { class: "card" }, h("div", { class: "section-head" }, h("h2", { class: "card-title" }, "What companies ask for"),
        W ? h("div", { class: "lc-tabs", role: "group", "aria-label": "Which ads" }, tabs.map(([id, text]) => h("button", { class: "lc-tab", type: "button", "data-k": "tab-" + id, "aria-pressed": String((id === "mine") === !!mine), onclick: () => { J.tab = id; again(); } }, text))) : null),
        h("ul", { class: "jb-wanted" }, rows.map((x) => {
          const n = mine ? x.ads : x.share;
          return h("li", { class: "is-" + x.state }, h("span", { class: "jb-name" }, x.name), h("span", { class: "bar" }, h("span", { style: "width:" + (n / most * 100).toFixed(1) + "%" })),
            h("span", { class: "jb-n" }, mine ? n + " of " + most : n + "%"), h("span", { class: "jb-state" }, ICON(STATE[x.state].icon), levelOf(x)));
        })),
        mine ? h("p", { class: "small muted" }, "Counted in " + (W.ads === 1 ? "your ad." : "all your ads, also in the ones that are closed."))
          : h("p", { class: "small muted" }, "How many ads for data engineers name each skill. Counted by " + M.by + ", mostly in English-speaking countries and India. ", h("a", { href: M.url, target: "_blank", rel: "noopener" }, "Read the study"), ". Only 3 of 100 of these ads were for beginners, so your years in another data job count."),
        h("h2", { class: "card-title jb-when" }, "When can you apply?"), roadEl((mine ? W : M).road, mine ? (W.ads === 1 ? "your ad asks for" : "your ads ask for") : "these ads ask for"));
    }

    function youEl(A) {
      const years = h("select", { id: "jb-years", class: "jb-select", "data-k": "years", onchange: () => post("/api/ads/you", { years: Number(years.value) }, (r) => { J.all = r; }) },
        A.years == null ? h("option", { value: "" }, "Choose…") : null, [0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10].map((n) => h("option", { value: n }, n === 0 ? "less than a year" : n === 10 ? "10 years or more" : plural(n, "year"))));
      years.value = A.years == null ? "" : Math.min(10, A.years);
      const rest = A.ask.filter((x) => x.more && !x.on).length, shown = A.ask.filter((x) => J.more || !x.more || x.on);
      return h("section", { class: "card jb-you" }, h("h2", { class: "card-title" }, "What you bring from your job"),
        h("p", { class: "jb-years" }, h("label", { for: "jb-years" }, "I've worked with data for "), years),
        h("p", { class: "small muted" }, "Testing, reports and support count, too: you've looked at real data, and somebody needed it to be right."),
        h("p", null, "Which of these do you really use at work? They count as \"you can show it\", without the course."),
        h("div", { class: "jb-chips" }, shown.map((x) => h("button", { class: "lc-tab", type: "button", "data-k": "has-" + x.id, "aria-pressed": String(x.on), onclick: () => post("/api/ads/you", { skill: x.id, on: !x.on }, (r) => { J.all = r; J.ad = null; }) }, x.on ? ICON("check") : null, x.name)),
          rest ? h("button", { class: "lc-tab jb-more", type: "button", "data-k": "more", "aria-expanded": String(!!J.more), onclick: () => { J.more = !J.more; again(); } }, J.more ? "Show fewer" : "Show " + rest + " more") : null));
    }

    // ------------------------------------------------------------ one ad
    function adView() {
      const a = J.ad, won = J.won && J.won.id === a.id ? J.won.achievements : [];
      const n = (s) => a.rows.filter((r) => r.state === s).length;
      const groups = Object.keys(STATE).map((s) => [s, a.rows.filter((r) => r.state === s)]).filter(([, rows]) => rows.length);
      return h("div", { class: "view" },
        h("header", { class: "lc-top" }, h("div", { class: "lc-title" }, back("#/career/ads", "← Job ads"), h("h1", null, nameOf(a)),
          h("p", { class: "muted" }, a.company || "Which company?", a.example ? " · an example, so it doesn't count" : "", a.url ? [" · ", h("a", { href: a.url, target: "_blank", rel: "noopener noreferrer" }, "Open the ad")] : null))),
        won.map(badgeEl),
        stepsEl(a),
        h("section", { class: "card jb-verdict " + a.verdict.tone }, ringEl(a.pct, true), h("div", null, h("h2", null, a.verdict.title), h("p", null, a.verdict.text),
          h("div", { class: "jb-pills" }, h("span", { class: "badge b-done" }, n("show") + " you can show"), n("near") ? h("span", { class: "badge" }, n("near") + " close") : null,
            n("soon") + n("later") ? h("span", { class: "badge" }, n("soon") + n("later") + " still to learn here") : null, n("new") ? h("span", { class: "badge" }, n("new") + " not in this course") : null))),
        h("div", { class: "jb-cols" },
          h("div", { class: "jb-main" }, groups.map(([s, rows], g) => h("section", { class: "jb-group is-" + s }, h("h2", { class: "section-title" }, STATE[s].title), h("p", { class: "muted" }, STATE[s].lede), h("div", { class: "jb-rows" }, rows.map((r, i) => rowEl(r, g === 0 && i === 0))))),
            h("section", { class: "card" }, h("h2", { class: "card-title" }, "How this ad looks later"), roadEl(a.road, "this ad asks for")),
            a.about.length ? aboutEl(a) : null, askEl(a), a.cv.length ? cvEl(a) : null, editEl(a)),
          h("aside", { class: "jb-side" }, factsEl(a), textEl(a))));
    }

    function stepsEl(a) {
      const wait = a.wait ? "It's been " + a.wait + " days. Write two sentences: you're still interested, and is there any news? That's polite, and it often helps." : null;
      return h("section", { class: "card jb-steps" }, h("div", { class: "jb-status", role: "group", "aria-label": "Where are you with this job?" }, a.statuses.map(([id, name]) => h("button", { type: "button", class: "lc-tab", "data-k": "st-" + id, "aria-pressed": String(a.status === id), onclick: () => set({ status: id }) }, name))),
        wait ? nudgeEl("clock", wait) : h("p", { class: "muted" }, a.status !== "saved" ? "Since " + dayOf(a.changed) + ". " : "", a.status === "saved" ? savedText(a) : NEXT[a.status], a.status === "talk" ? [" ", link("#/interview/experience", "Practise your stories"), "."] : null));
    }
    const savedText = (a) => (a.verdict.tone === "calm" ? "Your list of ads shows how close you are, and it changes with every task that you finish." : "Next step: send your CV." + (a.cv.length ? " Lines for it are further down." : "")) + " Did you apply? Press \"Applied\", and the game reminds you after ten days.";
    function set(change) {
      const was = J.ad.status;
      return post("/api/ads/" + J.ad.id, change, (r) => {
        J.ad = r;
        J.all = null;
        if (r.achievements.length) { J.won = { id: r.id, achievements: r.achievements }; kit.reload(); }
        if (r.status !== was && (r.status === "sent" || r.status === "offer")) confetti(r.status === "offer");
      });
    }

    const bubble = (text) => h("blockquote", { class: "jb-say" }, text);
    function rowEl(r, first) {
      const key = r.ids.join("+"), more = r.ids.length - 1;
      const taskEls = h("ul", { class: "jb-tasks" }, r.tasks.map((t) => h("li", { class: t.done ? "done" : "" }, mark(t.done ? true : null), link("#/task/" + t.id, t.id + " · " + t.title))));
      const body = r.state === "show" ? (r.how === "job" ? [h("p", null, "You use it at work. So tell them about that, and not about the course: what did you do with it, and for whom?"), h("p", null, link("#/interview/experience", "Write it down as a story"), ".")]
        : [bubble(r.say), h("p", { class: "small muted" }, "You did this in:"), taskEls])
        : r.state === "near" ? [bubble(r.say), r.how === "job" ? null : [h("p", { class: "small muted" }, "What you know comes from:"), taskEls]]
          : r.state === "new" ? [h("p", null, mdInline(r.what)), h("p", null, h("strong", null, "A first step: "), r.start)]
            : [h("p", null, r.state === "soon" ? "It comes in Level " + r.level + ":" : "The course has the same idea with another tool, in Level " + r.level + ":"), taskEls, h("p", { class: "small muted" }, "After that, you can say:"), bubble(r.say)];
      const el = h("details", { class: "card jb-row", id: "jb-" + r.id, open: J.open.has(key) || (first && !J.open.size) || null, ontoggle: () => (el.open ? J.open.add(key) : J.open.delete(key)) },
        h("summary", null, h("span", { class: "jb-mark", "aria-hidden": "true" }, ICON(STATE[r.state].icon)), h("span", { class: "jb-row-name" }, h("strong", null, r.name, more > 2 ? " or others" : ""), h("small", null, "\"" + r.words.join("\", \"") + "\"")),
          h("span", { class: "badge jb-part p-" + r.part }, PART[r.part]), r.level != null && (r.state === "soon" || r.state === "later") ? h("span", { class: "badge jb-level" }, "Level " + r.level) : null),
        h("div", { class: "jb-row-body" }, body, h("button", { class: "btn small-btn", type: "button", "data-k": "job-" + r.id, onclick: async () => {
          try { J.all = await api("/api/ads/you", { skill: r.id, on: !r.mine }); J.ad = await api("/api/ads/" + J.ad.id); again(); } catch (e) { toast(e.message, "bad"); }
        } }, r.mine ? "I don't use this at work" : "I use this at work")));
      return el;
    }

    function factsEl(a) {
      const f = a.facts, p = f.place, item = (icon, strong, note, cls) => h("li", { class: cls || "" }, tile(icon), h("span", null, h("strong", null, strong), note ? h("small", null, note) : null));
      const where = !p.kind ? "It doesn't say where you'd work" : PLACE[p.kind] + (p.both ? ", or hybrid" : "") + (p.days && p.kind !== "office" ? ": " + plural(p.days, "day") + " in the office" : "");
      const years = f.years == null ? ["It names no number of years", null] : f.years === 0 ? ["For beginners", "They expect that you're new."]
        : [f.years + "+ years", a.years == null ? h("span", null, "How many do you have? ", link("#/career/ads", "Say it once"), ", and the game compares.") : a.years >= f.years ? "You have " + (a.years >= 10 ? "enough" : a.years) + ". That fits." : "You have " + a.years + ". Say what you did in them. Good work is a stronger argument than a number."];
      return h("section", { class: "card jb-facts" }, h("h2", { class: "card-title" }, "The conditions"), h("ul", null,
        item("building", where, p.said.length ? h("span", null, p.said.map((t) => h("q", null, t))) : null), item("clock", years[0], years[1]), f.rank ? item("mountain", f.rank.name + " level") : null,
        f.languages.map((l) => item("chat", l, LANGUAGE[(l.match(/[BC][12]/) || [])[0]])), f.pay ? item("coins", f.pay) : item("coins", "No number for the pay", "Ask in the first talk. That's normal."),
        f.degree ? item("lesson", f.degree === "open" ? "A degree, or something instead of it" : "They'd like a degree", f.degree === "open" ? "Your work counts as \"something instead\"." : "Many companies talk to people without one, if the work is good.") : null));
    }

    function textEl(a) {
      const state = {};
      a.rows.forEach((r) => r.ids.forEach((i) => { state[i] = r; }));
      const show = (r) => {
        const el = document.getElementById("jb-" + r.id);
        if (!el) return;
        el.open = true;
        el.scrollIntoView({ block: "center" });
        el.querySelector("summary").focus({ preventScroll: true });
      };
      const parts = (l) => {
        const out = [];
        let at = 0;
        l.marks.forEach((m) => {
          out.push(l.text.slice(at, m.a), state[m.id] ? h("button", { type: "button", class: "jb-word is-" + state[m.id].state, title: STATE[state[m.id].state].title, onclick: () => show(state[m.id]) }, l.text.slice(m.a, m.b)) : l.text.slice(m.a, m.b));
          at = m.b;
        });
        return [...out, l.text.slice(at)];
      };
      return h("details", { class: "card jb-text-card", open: matchMedia("(min-width: 1101px)").matches || null }, h("summary", { class: "card-title" }, "The ad"),
        h("p", { class: "small muted" }, "Did the game read it right? Press a marked word to see what it means for you."), h("div", { class: "jb-ad-lines" }, a.lines.map((l) => h("p", { class: l.head ? "head" : "" }, l.text ? parts(l) : "\u00a0"))));
    }

    function aboutEl(a) {
      return h("section", { class: "card" }, h("h2", { class: "card-title" }, "They also want somebody who can…"), h("p", { class: "muted" }, "No course can prove these. Only your own stories can."),
        h("ul", { class: "jb-about" }, a.about.map((x) => {
          const ready = x.stories.find((s) => s.ready), s = ready || x.stories[0];
          return h("li", null, mark(ready ? true : null), h("span", null, h("strong", null, x.name), h("small", null, x.text), s ? link("#/interview/experience/" + s.id, (ready ? "Your story is ready: " : "Write the story: ") + s.title) : null));
        })));
    }

    function askEl(a) {
      const row = (x) => h("li", null, h("strong", null, x.q), x.why ? h("small", null, x.why) : null);
      return h("section", { class: "card" }, h("h2", { class: "card-title" }, "What you can ask them"), h("p", { class: "muted" }, "At the end, they always say: \"Do you have any questions?\" Three good ones are enough."), h("ul", { class: "jb-ask" }, a.questions.map(row)));
    }

    function cvEl(a) {
      return h("section", { class: "card" }, h("div", { class: "section-head" }, h("h2", { class: "card-title" }, "Lines for your CV that fit this ad"), h("button", { class: "btn small-btn", type: "button", onclick: () => copyText(a.cv.map((t) => "- " + t.replace(/`/g, "")).join("\n")) }, ICON("file"), "Copy them")),
        h("p", { class: "muted" }, "From tasks that you've finished. Put them under \"Projects\", and not under \"Work\": it's a course, and you should say so."), h("ul", { class: "ro-cv" }, a.cv.map((t) => h("li", null, mdInline(t)))));
    }

    function editEl(a) {
      const field = (id, label, value, more) => { const el = h("input", { id: "jb-" + id, class: "wiki-search jb-input", type: "text", autocomplete: "off", maxlength: id === "url" ? 1000 : id === "company" ? 60 : 100, ...more }); el.value = value; return [h("label", { for: "jb-" + id }, label), el]; };
      const title = field("title", "The name of the job", a.title), company = field("company", "The company", a.company), url = field("url", "The address of the ad", a.url, { placeholder: "https://…", inputmode: "url" });
      return h("footer", { class: "jb-foot" }, h("details", { class: "card jb-edit" }, h("summary", { class: "card-title" }, "Change the name, the company or the address"),
        h("form", { onsubmit: async (e) => { e.preventDefault(); await set({ title: title[1].value, company: company[1].value, url: url[1].value }); } }, title, company, url, h("button", { class: "btn primary", type: "submit" }, "Save"))),
        sureBtn("x", "Delete this ad", "Really delete it?", () => post("/api/ads/" + a.id + "/delete", {}, (r) => { J.all = r; J.ad = null; location.hash = "#/career/ads"; kit.reload(); })));
    }

    // ------------------------------------------------------------ the card on the Career page
    function careerEl() {
      const s = kit.game().jobs;
      return h("a", { class: "card jb-career", href: "#/career/ads" }, h("span", { class: "jb-career-art", "aria-hidden": "true", html: ART.room("jobs", "xMaxYMax slice") }),
        h("span", { class: "jb-career-text" }, h("span", { class: "eyebrow" }, "Real job ads"), h("strong", null, "What do companies want, and what can you show?"),
          h("span", { class: "muted" }, s.waiting ? (s.waiting === 1 ? "One company hasn't" : s.waiting + " companies haven't") + " answered for ten days. Write to them."
            : s.ads ? plural(s.ads, "ad") + " saved, " + s.sent + " applied for." : "Paste an ad, and the game compares it with what you've done here and at work."),
          h("span", { class: "btn" + (s.ads ? "" : " primary") }, s.ads ? "Go to your ads" : "Read your first ad", ICON("arrow"))));
    }

    return {
      careerEl,
      view(arg) {
        const id = Number(arg) || 0, G = kit.game(), now = [G.player.xp, G.player.missions_done, G.live.stories].join();
        if (J.at !== now) { J.at = now; J.all = J.ad = null; }          // a finished task or a new story changes every ad
        if (!id) {
          J.won = null;
          if (!J.all) { get("all", "/api/ads", (r) => { J.all = r; }); return waiting(); }
          return keep("list", listView);
        }
        if (!J.ad || J.ad.id !== id) { if (J.ad) J.open.clear(); get("ad" + id, "/api/ads/" + id, (r) => { J.ad = r; }); return waiting(); }
        return keep("ad" + id, adView);
      },
      forget() { J.all = J.ad = J.won = J.tab = null; J.open.clear(); J.kept = {}; },
    };
  };
})();
