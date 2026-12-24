/* The short way through a task that starts from zero: one small problem for a player who knows the topic already.
   In the building it's the lift, and the guide is the stairs. The editor is the one of the interview practice (live.js), without its clock.
   The server checks the answer (shortcut.py). */
(function () {
  "use strict";

  window.SHOW = function (kit) {
    const { h, md, mdInline, api, tile, medal, pageHead, centerCard, reportEl, toast, plural, reload, render, task, next, toStep, reward, desk, runEl, filmEl, dropDraft } = kit;

    // id: the open problem. el: its page, which stays the same while you write. asking: the problem that's on its way
    const S = { id: null, el: null, asking: null };
    const min = (n) => plural(n, "minute");

    // ------------------------------------------------------------ parts for other pages too
    // The steps of the guide that explain what was missing. A click goes there.
    const stepsEl = (id, steps) => h("ul", { class: "sh-steps" }, steps.map((x) => h("li", null, h("button", { type: "button", onclick: () => toStep(id, x.n) },
      h("span", { class: "sh-n", "aria-hidden": "true" }, x.n), h("span", null, h("span", { class: "sr" }, "Step " + x.n + ": "), x.title), ICON("arrow")))));

    // On the page of an open task, above its guide.
    function card(m) {
      const w = m.short;
      const text = !w.tries ? [h("h2", null, "You know this already?"), h("p", null, "Then take the lift. Solve one small problem, and this task is done, with all its XP. If it doesn't work out, you lose nothing."), h("p", { class: "muted small" }, "In the problem: ", mdInline(w.covers))]
        : w.steps.length ? [h("h2", null, "You know most of this"), h("p", null, "In your last try, only this was missing. Read it, and take the lift again:"), stepsEl(m.id, w.steps)]
          : [h("h2", null, "The lift is still here"), h("p", null, "Your last try didn't work yet. The guide below explains every part of it. You can come back whenever you like.")];
      return h("section", { class: "card sh-card" }, h("span", { class: "sh-pic", "aria-hidden": "true", html: ART.room("lift", "xMaxYMax slice") }),
        h("div", { class: "sh-text" }, text, h("a", { class: "btn", href: "#/show/" + m.id }, w.tries ? "Try again" : "Show what you know", h("span", { class: "sh-min" }, "about " + w.minutes + " min"))));
    }

    // What the small problem can't show, and what later tasks need.
    const keepEl = (m) => h("ul", { class: "sh-keep" }, m.short.keep.map((k) => h("li", null, tile("bulb", "t-gold"), h("div", null, md(k.text),
      h("button", { type: "button", class: "sh-more", onclick: () => toStep(m.id, k.step) }, "Step " + k.step + " of the guide has more", ICON("arrow"))))));

    // ------------------------------------------------------------ the page
    const back = (m) => h("a", { class: "back lc-back", href: "#/task/" + m.id }, "← Task " + m.id + " · " + m.title);

    async function open(m) {
      if (S.asking === m.id) return;
      S.asking = m.id;
      try {
        const p = await api("/api/short/" + m.id);
        S.id = m.id;
        S.el = build(m, p);
      } catch (e) { toast(e.message, "bad"); location.hash = "#/task/" + m.id; }
      S.asking = null;
      render();
    }

    function build(m, p) {
      const d = desk(p.sheet, p.who, [], {
        run: async (code) => runEl(await api("/api/short/" + m.id + "/run", { code })),
        watch: async (code) => filmEl(code, await api("/api/short/" + m.id + "/watch", { code: code.trim() })),
        submit: async (code) => {
          const res = await api("/api/short/" + m.id + "/submit", { code });
          if (res.reward) {
            dropDraft(p.sheet.id);
            forget();
            await reload();
            scrollTo(0, 0);
            reward(res.reward);
            return null;
          }
          await reload();      // the page of the task shows what was missing, too
          return [reportEl(res.report), h("section", { class: "card sh-missing" },
            res.steps.length ? [h("h2", null, "Almost! Read only this"), h("p", { class: "muted" }, "Everything else in your answer worked. Your code stays here."), stepsEl(m.id, res.steps)]
              : [h("h2", null, "Not yet"), h("p", { class: "muted" }, "Look at the red line, and try again as often as you like. If the topic is new for you, take the stairs: ", h("a", { href: "#/task/" + m.id }, "the guide starts from zero"), ". Your code stays here.")])];
        },
      });
      return h("div", { class: "view sh-view" }, back(m),
        pageHead("lift", "Show what you know", "One small problem. If your answer is right, task " + m.id + " is done.", "About " + min(p.sheet.minutes) + ", and no clock"),
        d.root);
    }

    function doneView(m) {
      const n = next(), w = n && n.m.short;
      return h("div", { class: "view" }, back(m),
        pageHead("lift", "You know this one", "Task " + m.id + " is done. Before you go on, take a look at the things that a small problem can't show."),
        h("section", { class: "card sh-take" }, h("h2", { class: "card-title" }, "Take these with you"), keepEl(m),
          h("p", { class: "muted small" }, "The cards of this topic are in your ", h("a", { href: "#/review" }, "daily review"), " now, so you'll notice when something fades.")),
        n ? h("section", { class: "card sh-next" }, tile(w ? "rocket" : "arrow", w ? "t-gold" : ""),
          h("div", null, h("h2", null, n.m.title), h("p", { class: "muted" }, w ? "Task " + n.m.id + ". The lift goes there, too: " + min(w.minutes) + " instead of the whole guide." : "Task " + n.m.id + " is next. This one has no lift, because you build something new in it.")),
          h("div", { class: "row-actions" }, w ? h("a", { class: "btn primary", href: "#/show/" + n.m.id }, "Take the lift", ICON("arrow")) : null,
            h("a", { class: "btn" + (w ? "" : " primary"), href: "#/task/" + n.m.id }, w ? "Open the guide" : "Next task", w ? null : ICON("arrow")))) : null);
    }

    function view(id) {
      const f = task(id), m = f && f.m;
      const sorry = (icon, title, text, href, label) => h("div", { class: "view" }, centerCard(medal(icon, "calm"), h("h1", null, title), h("p", { class: "muted" }, text), h("a", { class: "btn", href }, label)));
      if (!m) return sorry("search", "Task not found", "There's no task with this number.", "#/roadmap", "Back to the roadmap");
      if (!m.short) return sorry("building", "The lift doesn't stop here", "This task has no short way, or you've finished it already.", "#/task/" + id, "Open the task");
      if (m.status === "locked") return sorry("lock", m.id + " " + m.title, "This task is still locked. Finish the task before this one first.", "#/roadmap", "Back to the roadmap");
      if (m.short.shown) return doneView(m);
      if (S.id === id) return S.el;
      open(m);
      return h("div", { class: "view" }, h("p", { class: "loading" }, "The lift is coming…"));
    }

    function forget() { S.id = S.el = null; }

    return { view, card, keepEl, forget };
  };
})();
