/* Coming back after a break: what you did, with the important words covered, and the place where you go on (back.py).
   And the lights in front of a task: is everything running that it needs? (ready.py) */
(function () {
  "use strict";

  window.BACK = function (kit) {
    const { h, md, mdInline, api, tile, face, toast, plural, render, reload, game, TYPES, toStep, taskText, changed } = kit;

    // ------------------------------------------------------------ the lights
    // seen: {task: {at, data}}. The computer changes while the page is open, so an old look doesn't count.
    const seen = {};
    const FRESH = 20000;
    const NAMES = { docker: "Docker Desktop", db: "the database", airflow: "Airflow", warehouse: "the warehouse file", lake: "the lake", kafka: "Kafka" };
    const and = (words) => words.length < 2 ? words.join("") : words.slice(0, -1).join(", ") + " and " + words[words.length - 1];

    async function look(mid) {
      const x = seen[mid] = { ...seen[mid], busy: true };
      paint(mid);
      try {
        const was = x.data;
        x.data = await api("/api/ready/" + mid);
        x.at = Date.now();
        if (was && !was.ok && x.data.ok) { toast("Everything is running. You can go on.", "good"); changed(); }
      } catch (e) { x.data = null; }       // the task works without the lights, too
      x.busy = false;
      paint(mid);
      wait(mid);
    }
    // Something is starting: look every few seconds. Something is off: look slowly, because the player types in another window. But not at
    // the warehouse file: that means opening it, and at the same moment the player's own script may want it.
    function wait(mid) {
      const x = seen[mid], d = x.data;
      clearTimeout(x.timer);
      if (!d || d.ok || (x.tries = (x.tries || 0) + 1) > 60) return;
      const soon = d.things.some((t) => t.soon);
      if (!soon && d.things.some((t) => t.id === "warehouse")) return;
      x.timer = setTimeout(() => { if (document.querySelector('[data-ready="' + mid + '"]') && !x.busy) (document.hidden ? wait : look)(mid); }, soon ? 3000 : 12000);
    }
    const paint = (mid) => document.querySelectorAll('[data-ready="' + mid + '"]').forEach((el) => fill(el, mid));

    function fill(el, mid) {
      const x = seen[mid] || {}, d = x.data, needs = game().levels.flatMap((l) => l.missions).find((m) => m.id === mid).needs;
      el.className = "rd" + (!d ? " wait" : d.ok ? " ok" : " off");
      if (!d) {
        el.hidden = !x.busy;
        el.replaceChildren(h("p", { class: "rd-line" }, h("span", { class: "rd-lamp wait", "aria-hidden": "true" }), "Looking if everything is running: " + and(needs.map((i) => NAMES[i])) + " …"));
        return;
      }
      el.hidden = !d.things.length;
      const soon = !d.ok && d.things.every((t) => t.on || t.soon);        // the player has done their part
      const lamps = h("ul", { class: "rd-lamps" }, d.things.map((t) => h("li", null, h("span", { class: "rd-lamp " + (t.on ? "on" : t.soon ? "soon" : "no"), "aria-hidden": "true" }),
        h("span", null, h("strong", null, t.name), h("small", null, t.on ? t.now : t.now[0].toUpperCase() + t.now.slice(1))))));
      if (d.ok) { el.replaceChildren(h("p", { class: "rd-head" }, "Everything is running that this task needs"), lamps); return; }
      el.replaceChildren(
        h("div", { class: "rd-top" }, tile(soon ? "clock" : "plug", "t-gold"), h("div", null, h("h3", null, soon ? "One moment, it's starting" : "Before you begin: something is off"),
          h("p", { class: "muted small" }, soon ? "The game looks again every few seconds." : d.things.some((t) => t.now === "off") ? "After a restart of the computer, that's normal. Nothing is lost." : "Repair this first, so the task doesn't fail in the middle."))),
        lamps,
        h("ol", { class: "rd-how" }, d.how.map((s) => h("li", null, h("h4", null, mdInline(s.title)), md(s.text)))),
        h("div", { class: "rd-foot" },
          h("button", { type: "button", class: "btn", disabled: x.busy || null, onclick: () => look(mid) }, ICON("refresh"), x.busy ? "Looking …" : "Look again"),
          h("p", { class: "muted small" }, "The game also looks by itself when you come back to this window. Still off after two minutes? Let the ", h("a", { href: "#/help" }, "check of your setup"), " find out why.")));
    }

    // In front of a task that isn't done yet
    function readyEl(m) {
      if (!m.needs.length || m.status !== "open") return null;
      const el = h("section", { "data-ready": m.id, role: "status", "aria-label": "What has to run for this task" });
      const x = seen[m.id];
      fill(el, m.id);
      if (!x || (!x.busy && !(x.data && x.data.ok && Date.now() - x.at < FRESH))) setTimeout(() => look(m.id));
      return el;
    }
    addEventListener("focus", () => document.querySelectorAll("[data-ready]").forEach((el) => {
      const x = seen[el.dataset.ready];
      if (!x || x.busy || !x.data || x.data.ok) return;
      x.tries = 0;
      look(el.dataset.ready);
    }));

    // ------------------------------------------------------------ the recap
    const open = new Set();         // the words that the player has uncovered

    function sentence(t, redo) {
      let n = 0;
      return h("p", null, t.text.split(/(\[\[.+?\]\])/).filter(Boolean).map((part) => {
        const word = part.match(/^\[\[(.+)\]\]$/);
        if (!word) return mdInline(part);
        const key = t.id + ":" + n++;
        const plain = () => h("mark", { class: "bk-word", tabindex: "-1" }, mdInline(word[1]));
        if (open.has(key)) return plain();
        const b = h("button", { type: "button", class: "bk-cover", "aria-label": "Covered word. Press to show it", onclick: () => {
          open.add(key);
          const p = plain();
          p.classList.add("fresh");
          b.replaceWith(p);
          p.focus({ preventScroll: true });
          redo();
        } }, h("span", { "aria-hidden": "true" }, mdInline(word[1])));
        return b;
      }));
    }

    const when = (iso) => {
      const days = Math.round((new Date().setHours(12, 0, 0, 0) - new Date(iso + "T12:00:00")) / 864e5);
      return days <= 0 ? "today" : days === 1 ? "yesterday" : days < 14 ? days + " days ago" : new Date(iso + "T12:00:00").toLocaleDateString("en-GB", { day: "numeric", month: "long" });
    };
    // The beginning of a message: whole sentences if they fit, or else whole words.
    function short(text, n) {
      const t = text.replace(/\*\*|`/g, "");
      if (t.length <= n) return t;
      const whole = t.slice(0, n + 1).match(/^.*[.!?](?=\s)/s);
      return whole && whole[0].length > 30 ? whole[0] : t.slice(0, t.lastIndexOf(" ", n)).replace(/[\s,.:;!?]+$/, "") + " …";
    }

    // The step where the player stopped: {n, title}, or null at the beginning of a task
    function stopped(m) {
      const ticked = m.time.ticked || [];
      if (!ticked.length) return null;
      const steps = [...m.body.matchAll(/^## Step (\d+)\. *(.+)$/gm)].map((x) => ({ n: +x[1], title: x[2] }));
      return steps.find((x) => !m.time.behind.includes(x.n)) || null;
    }

    function nowEl(nxt) {
      const { m, l } = nxt, at = stopped(m), first = m.story.find((x) => x.npc !== "you" && x.npc !== "system");
      const python = /^\s*(python|dbt) /m.test(m.body) && !m.body.includes("Activate.ps1");     // some tasks begin with this step themselves
      return h("li", { class: "bk-frame now" },
        h("div", { class: "bk-pic lv" + l.id, "aria-hidden": "true" }, h("span", { class: "bk-room", html: ART.room(l.id, "xMidYMax slice") }), face("you")),
        h("div", { class: "bk-body" }, h("p", { class: "bk-when" }, "You're here"), h("h3", null, m.title),
          at ? h("p", null, "You stopped at step " + at.n + ": ", h("strong", null, mdInline(at.title)), ".")
            : first ? h("p", null, (game().npcs[first.npc] || {}).name.split(" ")[0] + " writes: “" + short(first.text, 105) + "”") : null,
          python ? h("p", { class: "muted small" }, "In a new terminal, first turn on Python: ", h("code", null, ".\\.venv\\Scripts\\Activate.ps1")) : null,
          h("button", { type: "button", class: "btn primary", onclick: () => { if (at) toStep(m.id, at.n); else location.hash = "#/task/" + m.id; } }, "Go on", ICON("arrow")),
          h("p", { class: "muted small" }, "Task " + m.id + " · " + TYPES[m.type].label + " · " + taskText(m).toLowerCase())));
    }

    function homeEl(nxt) {
      const B = game().back;
      if (!B || !nxt) return null;
      const all = B.tasks.flatMap((t) => (t.text.match(/\[\[.+?\]\]/g) || []).map((_, i) => t.id + ":" + i));
      const tip = h("p", { class: "bk-tip", role: "status" });
      const redo = () => {
        const left = all.filter((k) => !open.has(k)).length, due = game().review.unlocked ? game().review.queue.length : 0;
        tip.replaceChildren(ICON(left ? "bulb" : "check"), h("span", null, !all.length ? "This is where you were." : left === all.length ? "Some words are covered. Try to remember each of them first, and then press it."
          : left ? plural(left, "word") + " still covered." : due ? ["All uncovered. Want more? ", h("a", { href: "#/review" }, plural(due, "card") + " in your daily review"), "."] : "All uncovered. You're back in it."));
      };
      redo();
      const CROP = ["xMinYMax slice", "xMidYMax slice", "xMaxYMax slice"];       // three tasks of one level show three parts of its room
      const frames = B.tasks.map((t, i) => h("li", { class: "bk-frame" },
        h("div", { class: "bk-pic lv" + t.level, "aria-hidden": "true" }, h("span", { class: "bk-room", html: ART.room(t.level, CROP[i]) }), face(t.npc)),
        h("div", { class: "bk-body" }, h("p", { class: "bk-when" }, "Task " + t.id + " · " + when(t.day)), h("h3", null, h("a", { href: "#/task/" + t.id }, t.title)), sentence(t, redo))));
      const close = async () => {
        try { await api("/api/back/close", {}); await reload(); } catch (e) { toast(e.message, "bad"); }
      };
      return h("section", { class: "card bk", "aria-label": "Welcome back" },
        h("div", { class: "bk-head" }, h("div", null, h("p", { class: "eyebrow" }, "Welcome back"), h("h2", null, B.days ? "You were away for " + plural(B.days, "day") + ". Here's the story so far." : "Here's the story so far.")),
          h("button", { type: "button", class: "btn ghost", onclick: close }, ICON("x"), "Close")),
        h("ol", { class: "bk-strip n" + (frames.length + 1) }, frames, nowEl(nxt)),
        tip, readyEl(nxt.m));
    }

    return { homeEl, readyEl };
  };
})();
