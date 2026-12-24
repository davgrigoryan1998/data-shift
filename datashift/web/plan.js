/* Your plan: hours for a week, a date for every level, and what fits into the time you have now.
   The server counts everything (plan.py). These pages only show it. */
(function () {
  "use strict";

  window.PLAN = function (kit) {
    const { h, api, tile, pageHead, nudgeEl, toast, plural, render, reload, game, TYPES } = kit;

    // data: the page, for the hours on the slider. el: the page on the screen. now: {minutes, items}, what fits into the time you have
    const P = { data: null, el: null, now: null, turn: 0 };
    const DAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"];

    // ------------------------------------------------------------ words for times and days
    const mins = (n) => n < 60 ? n + " min" : Math.floor(n / 60) + " h" + (n % 60 ? " " + (n % 60) + " min" : "");
    const work = (n) => n < 300 ? mins(Math.max(5, Math.round(n / 5) * 5)) : plural(Math.round(n / 60), "hour");
    const dateOf = (iso) => new Date(iso + "T12:00:00");
    const dayMonth = (iso) => dateOf(iso).toLocaleDateString("en-GB", { day: "numeric", month: "long" });
    const daysTo = (iso) => Math.round((dateOf(iso) - new Date().setHours(12, 0, 0, 0)) / 864e5);
    // Nobody knows a day in spring, so a date that's far away is only a part of a month.
    function when(iso, sentence) {
      const far = daysTo(iso);
      if (far <= 0) return "today";
      if (far === 1) return "tomorrow";
      if (far <= 45) return (sentence ? "around " : "") + dayMonth(iso);
      const d = dateOf(iso), part = d.getDate() <= 10 ? "early " : d.getDate() <= 20 ? "mid-" : "late ";
      const year = d.getFullYear() === new Date().getFullYear() ? "" : " " + d.getFullYear();
      return (sentence ? "in " : "") + part + d.toLocaleDateString("en-GB", { month: "long" }) + year;
    }
    const first = (text) => text[0].toUpperCase() + text.slice(1);
    // for other pages: when is this level done? null without a plan
    const after = (level) => { const d = game().plan.levels; return d && d[level] ? when(d[level], true) : null; };

    // ------------------------------------------------------------ the card on the home page
    function weekEl() {
      const W = game().plan.week, goal = game().plan.hours * 60, top = Math.max(60, goal / 4, ...W.days);
      return h("ol", { class: "pn-days", "aria-label": "This week" }, W.days.map((n, i) => h("li", { class: (i === W.today ? "today" : "") + (n ? " on" : ""), title: DAYS[i] + ": " + (n ? mins(n) : "nothing yet") },
        h("span", { class: "pn-bar", "aria-hidden": "true" }, h("i", { style: "height:" + (n ? Math.max(12, Math.min(100, n / top * 100)) : 0) + "%" })),
        h("span", { "aria-hidden": "true" }, DAYS[i][0]), h("span", { class: "sr" }, DAYS[i] + ": " + (n ? mins(n) : "nothing yet")))));
    }

    function nextLine(p) {
      const l = game().levels.find((x) => p.levels[x.id]);
      if (!l) return "You've finished the course. Now the daily review and the interview practice keep it fresh.";
      const goal = p.goal.now ? " Job ads fit you already." : p.goal.date && p.goal.level !== l.id ? " Job ads start to fit you " + when(p.goal.date, true) + "." : "";
      return "Level " + l.id + " is done " + when(p.levels[l.id], true) + "." + goal;
    }

    function homeEl() {
      const p = game().plan;
      const percent = p.hours ? Math.min(100, Math.round(p.week.minutes / (p.hours * 60) * 100)) : 0;
      const left = p.hours
        ? h("div", { class: "pn-week" },
          h("span", { class: "ro-ring" + (percent >= 100 ? "" : " low"), style: "--p:" + percent, "aria-hidden": "true" }, h("span", null, percent, h("small", null, "%"))),
          h("div", { class: "pn-week-text" }, h("h2", null, "Your week"), h("p", null, h("strong", null, mins(p.week.minutes)), " of " + plural(p.hours, "hour")), weekEl(),
            h("p", { class: "muted small" }, nextLine(p), " ", h("a", { href: "#/plan" }, "Your plan"))))
        : h("div", { class: "pn-week" }, h("span", { class: "pn-pic", "aria-hidden": "true", html: ART.room("plan", "xMaxYMax slice") }),
          h("div", { class: "pn-week-text" }, h("h2", null, "When will you get there?"),
            h("p", { class: "muted" }, "About " + work(p.left) + " of work are left. Say how much time you have in a week, and every level gets a date."),
            h("a", { class: "btn", href: "#/plan" }, "Make my plan", ICON("arrow"))));
      return h("section", { class: "card pn-home", id: "pn-home" }, left, nowEl());
    }

    // "I have half an hour": a short list for right now
    function nowEl() {
      const list = h("div", { class: "pn-fit", role: "status" });
      const buttons = [15, 30, 60, 120].map((n) => h("button", { type: "button", class: "pn-pick", "aria-pressed": "false", onclick: () => ask(n) }, n < 60 ? n + " min" : plural(n / 60, "hour")));
      const show = () => {
        buttons.forEach((b, i) => b.setAttribute("aria-pressed", String(!!P.now && P.now.minutes === [15, 30, 60, 120][i])));
        if (!P.now) { list.replaceChildren(h("p", { class: "muted small" }, "The game picks what fits: cards, an alert, and the next steps of your task.")); return; }
        list.replaceChildren(P.now.items.length ? h("ol", null, P.now.items.map((x) => h("li", null, h("a", { href: x.kind === "task" ? "#/task/" + x.id : "#/" + x.kind },
          tile({ review: "refresh", oncall: "bell", interview: "mic" }[x.kind] || TYPES[x.type].icon, x.kind === "task" ? "t-" + x.type : ""),
          h("span", { class: "pn-fit-text" }, h("strong", null, x.title), h("small", null, x.text)), h("span", { class: "pn-min" }, mins(x.minutes))),
          x.short ? h("a", { class: "pn-lift", href: "#/show/" + x.id }, ICON("rocket"), h("span", null, "You know this? Show it in " + mins(x.short))) : null)))
          : h("p", { class: "muted small" }, "Everything is done for today. Take the evening off, or practise for an ", h("a", { href: "#/interview" }, "interview"), "."));
      };
      async function ask(minutes) {
        try { P.now = { minutes, items: await api("/api/plan/fit?minutes=" + minutes) }; show(); } catch (e) { toast(e.message, "bad"); }
      }
      show();
      if (P.now) ask(P.now.minutes);      // it was chosen some time ago, and since then a task may be done
      return h("div", { class: "pn-now" }, h("h2", null, "How much time do you have now?"), h("div", { class: "pn-picks" }, buttons), list);
    }

    // The server counts while you work. New minutes go into the card without drawing the whole page again.
    function week(w) {
      if (!game()) return;
      const old = game().plan.week;
      game().plan.week = w;
      const at = document.getElementById("pn-home");
      if (at && game().plan.hours && w.minutes !== old.minutes) at.querySelector(".pn-week").replaceWith(homeEl().firstElementChild);
    }

    // ------------------------------------------------------------ the page
    async function ask(hours) {
      const turn = ++P.turn;
      try {
        const d = await api("/api/plan" + (hours ? "?hours=" + hours : ""));
        if (turn !== P.turn) return;       // the slider has moved on
        const fresh = !P.data;
        P.data = d;
        if (fresh) { P.el = build(); render(); } else P.el.paint();
      } catch (e) { toast(e.message, "bad"); }
    }
    async function choose(hours) {
      try {
        P.data = await api("/api/plan", { hours });
        P.turn++;
        await reload();
        P.el.paint(true);
        toast(plural(hours, "hour") + " a week. That's your plan.", "good");
      } catch (e) { toast(e.message, "bad"); }
    }

    function view() {
      if (P.el && P.el.isConnected) return P.el;
      P.el = P.data ? build() : h("div", { class: "view" }, h("p", { class: "loading" }, "Counting…"));
      P.data = P.data && { ...P.data, hours: P.data.saved || P.data.hours };
      ask(P.data && P.data.hours);
      return P.el;
    }

    const example = (hours) => {
      const each = (n) => mins(Math.max(5, Math.round(hours * 60 / n / 5) * 5));
      return hours <= 2 ? "For example: one evening with " + mins(hours * 60) + ", or two with " + each(2) + "."
        : hours <= 9 ? "For example: " + each(7) + " every day, or three evenings with " + each(3) + "."
          : "For example: " + each(7) + " every day. That's a lot next to a job. Can you really do it in a normal week?";
    };

    function build() {
      const number = h("span", { class: "pn-number" }), about = h("p", { class: "muted small" }), save = h("div", { class: "pn-save" });
      const range = h("input", { type: "range", id: "pn-hours", class: "pn-range", min: 1, max: P.data.most, step: 1, oninput: () => { label(); ask(+range.value); } });
      const results = h("ul", { class: "pn-results" }), notes = h("div", { class: "pn-notes" });
      const floors = h("ol", { class: "pn-floors", reversed: "" }), speed = h("p", { class: "muted" });
      const weeks = h("section", { class: "card pn-weeks" });

      function label() {
        const n = +range.value;
        number.replaceChildren(h("strong", null, String(n)), n === 1 ? " hour a week" : " hours a week");
        about.textContent = example(n);
        range.style.setProperty("--at", (n - 1) / (P.data.most - 1) * 100 + "%");
        range.setAttribute("aria-valuetext", plural(n, "hour") + " a week");
        const saved = P.data.saved;
        save.replaceChildren(saved === n ? h("p", { class: "pn-saved" }, ICON("check"), "This is your plan")
          : h("button", { type: "button", class: "btn primary", onclick: () => choose(n) }, saved ? "Change my plan to " + plural(n, "hour") : "This is my plan"));
      }

      function paint(move) {
        const D = P.data;
        if (move || !range.value || document.activeElement !== range) range.value = D.hours;
        label();
        const next = D.floors.find((f) => D.levels[f.id]);
        const row = (icon, cls, name, date, more) => h("li", null, tile(icon, cls), h("span", null, h("small", null, name), h("strong", null, date), more ? h("small", null, more) : null));
        const goal = D.goal, whose = goal.mine ? "Your job ads start to fit you" : "Job ads start to fit you";
        results.replaceChildren(...(next ? [
          row("building", "", "Level " + next.id + " is done", first(when(D.levels[next.id])), work(next.until) + " of work"),
          goal.now ? row("target", "t-gold", goal.mine ? "Your job ads fit you" : "Job ads fit you", "Already today", h("a", { href: "#/career/ads" }, "Look at them now"))
            : goal.date ? row("target", "t-gold", whose, first(when(goal.date)), h("span", null, "After Level " + goal.level + ". ", h("a", { href: "#/career/ads" }, "Why then?"))) : null,
          row("trophy", "", "The whole course is done", first(when(D.end)), work(D.left) + " of work"),
        ].filter(Boolean) : [row("trophy", "t-gold", "The whole course is done", "You're there", "Now show people what you built")]));

        notes.replaceChildren(...[
          D.moved ? nudgeEl("clock", "When you made this plan on " + dayMonth(D.moved.day) + ", its last day was " + when(D.moved.end, true) + ". Now it's " + when(D.end, true) + (D.moved.days > 0 ? ". That happens to every plan. The dates count from today again, so there's nothing to catch up on." : ". You're faster than your plan!")) : null,
          D.real ? h("div", { class: "pn-real" }, nudgeEl("chart", "In your last " + D.real.weeks + " full weeks, you worked about " + work(D.real.minutes) + " a week. " + (D.real.end ? "With that, the course ends " + when(D.real.end, true) + "." : "A smaller plan that you keep is worth more than a big one.")),
            D.real.hours !== D.hours ? h("button", { type: "button", class: "btn", onclick: () => choose(D.real.hours) }, "Plan with " + plural(D.real.hours, "hour")) : null) : null,
          D.short ? h("div", { class: "pn-real" }, nudgeEl("rocket", "Level " + D.short.level + " teaches " + D.short.topics.join(" and ") + " from zero. If you know that already, take the short way in " + plural(D.short.tasks, "task") + ": " + mins(D.short.minutes) + " instead of " + work(D.short.minutes + D.short.saves) + ". Then Level " + D.short.level + " is done " + when(D.short.done, true) + "."),
            h("a", { class: "btn", href: D.short.next ? "#/show/" + D.short.next : "#/level/" + D.short.level }, D.short.next ? "Try the first one" : "Look at them")) : null,
        ].filter(Boolean));

        const levels = game().levels, at = next ? next.id : null;
        floors.replaceChildren(...D.floors.map((f) => {
          const l = levels.find((x) => x.id === f.id), state = f.done ? "done" : f.id === at ? "now" : "later";
          const inner = [
            h("span", { class: "pn-slice", "aria-hidden": "true" }, h("span", { class: "pn-wall" }, l.missions.map((m) => h("i", { class: m.status === "done" ? "on" : m.status === "open" ? "open" : "" })))),
            h("span", { class: "pn-name" }, h("small", null, "Level " + f.id + (state === "now" ? " · you're here" : "")), h("strong", null, f.name), h("small", null, f.topic),
              !f.done && f.id === goal.level ? h("span", { class: "pn-flag" }, ICON("target"), whose) : null),
            h("span", { class: "pn-when" }, f.done ? h("span", { class: "pn-done" }, ICON("check"), "Done") : [h("strong", null, first(when(D.levels[f.id]))), h("small", null, work(f.left) + (state === "now" ? " left" : ""))]),
          ];
          return h("li", { class: "lv" + f.id + " " + state, value: f.id }, l.unlocked ? h("a", { class: "pn-floor", href: "#/level/" + f.id }, inner) : h("div", { class: "pn-floor" }, inner));
        }).reverse());
        speed.textContent = !D.left ? "Every floor is built, and you did the work on all of them." : D.speed ? (D.speed > 1.05 ? "You need about " + D.speed + " times as long as the game guessed, so all times here follow your speed. Slow isn't bad: you're doing it for the first time."
          : D.speed < 0.95 ? "You're faster than the game guessed, so all times here follow your speed." : "The game's guesses fit your speed quite well.")
          : "These times are guesses: nobody has measured them yet. After " + D.enough + " finished tasks, the game uses your own speed.";
        weeks.replaceChildren(...weeksEl(D));
      }

      const el = h("div", { class: "view" },
        pageHead("plan", "Your plan", "Choose the hours, not the days. Every date counts from today, so a week without time only moves the plan. You're never behind."),
        h("section", { class: "card pn-top" },
          h("div", { class: "pn-ask" }, h("label", { class: "card-title", for: "pn-hours" }, "How much time do you have in a normal week?"), number, range, about, save),
          results, notes),
        h("section", { class: "card pn-building" }, h("h2", { class: "card-title" }, "What gets built when"), speed, h("div", { class: "pn-tower" }, h("span", { class: "pn-roof", "aria-hidden": "true", html: ART.roof() }), floors, h("span", { class: "pn-street", "aria-hidden": "true" }))),
        weeks);
      el.paint = paint;
      paint(true);
      return el;
    }

    function weeksEl(D) {
      const any = D.weeks.some((w) => w.minutes), goal = (D.saved || 0) * 60, top = Math.max(60, goal * 1.25, ...D.weeks.map((w) => w.minutes * 1.12));
      const name = (w, i) => i === D.weeks.length - 1 ? "This week" : dateOf(w.from).toLocaleDateString("en-GB", { day: "numeric", month: "short" });
      return [h("h2", { class: "card-title" }, "Your weeks"),
        any ? h("ol", { class: "jb-road pn-chart" + (goal ? "" : " free"), style: "--good:" + goal / top * 100 }, D.weeks.map((w, i) => h("li", { class: goal && w.minutes >= goal ? "good" : i === D.weeks.length - 1 ? "today" : "" },
          h("span", { class: "jb-col", "aria-hidden": "true" }, h("i", { style: "height:" + Math.max(1, w.minutes / top * 100) + "%" }, w.minutes ? h("b", null, w.minutes < 60 ? w.minutes + " min" : Math.round(w.minutes / 6) / 10 + " h") : null)),
          h("span", { class: "jb-x", "aria-hidden": "true" }, name(w, i)), h("span", { class: "sr" }, (i === D.weeks.length - 1 ? "This week" : "Week from " + dayMonth(w.from)) + ": " + mins(w.minutes)))))
          : h("p", { class: "muted" }, "Your first week starts now. Here you'll see how many hours it really was."),
        any && goal ? h("p", { class: "small muted" }, "The line is your plan: " + plural(D.saved, "hour") + " a week.") : null,
        D.measured.length ? h("div", { class: "pn-measured" }, h("h3", null, "Your last tasks"), h("ul", null, D.measured.map((x) => h("li", null, h("a", { href: "#/task/" + x.id }, x.title), h("span", { class: "muted" }, "guess: " + mins(x.about)), h("strong", null, mins(x.took)))))) : null,
        h("details", { class: "pn-how" }, h("summary", null, "How does the game know how long you work?"),
          h("p", null, "It notices when you click, scroll or type on its pages, and counts the time in between. When you write code in VS Code and come back to the guide, that time counts, too."),
          h("p", null, "After a break of more than 30 minutes, it starts to count again. So the numbers are a bit lower than the truth, but a long dinner isn't work."),
          h("p", null, "All of this stays in the save file on your computer."))].filter(Boolean);
    }

    function forget() { P.data = null; P.el = null; P.now = null; P.turn++; }

    // the time of one task, for the task page, the home page and the lists
    const taskText = (m) => {
      const t = m.time;
      if (m.status === "done") return t.took ? "You needed " + mins(t.took) : null;
      return t.ticked && t.ticked.length ? "About " + mins(t.left) + " left" : "About " + mins(t.about);
    };
    return { view, homeEl, week, after, mins, work, taskText, forget };
  };
})();
