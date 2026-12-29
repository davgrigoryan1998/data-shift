/* "Watch it run": plays an example, step by step. The server runs it once and sends every step (see watch.py and watchsql.py).
   The code stays the same text all the time, so you can still copy it: the marks lie under and over it.
   For Python, a step is a line, and the stage shows what Python remembers. For SQL, a step is a part of the query (see sqlfilm.js). */
(function () {
  "use strict";

  const el = (tag, cls, ...kids) => {
    const e = document.createElement(tag);
    if (cls) e.className = cls;
    e.append(...kids.filter((k) => k != null));
    return e;
  };
  const text = (tag, cls, markdown) => { const e = el(tag, cls); e.innerHTML = MD.inline(markdown); return e; };
  const button = (cls, label, icon, onclick) => {
    const b = el("button", cls, ICON(icon), el("span", null, label));
    b.type = "button";
    b.addEventListener("click", onclick);
    return b;
  };

  // ------------------------------------------------------------ values as boxes
  const colour = (v) => (/^["']/.test(v) ? "tk-s" : /^-?\d/.test(v) ? "tk-n" : "tk-k");
  // `at` is the place where a loop is now, `part` is the part that this step changed
  function valueEl(v, at, part) {
    if (v.v !== undefined) return el("span", "f-val " + colour(v.v), v.v);
    if (v.dict) {
      if (!v.dict.length) return el("span", "f-val f-empty", "{ }");
      return el("span", "f-dict", ...v.dict.map(([key, x]) =>
        el("span", "f-pair" + (key === part ? " new" : ""), el("span", "tk-s", key), el("span", "f-to", "→"), valueEl(x))));
    }
    if (v.obj) {          // an object: the name of its class, and its fields. `same` is the other name of the very same object
      return el("span", "f-obj", el("span", "f-class", v.obj, v.same ? el("small", null, "= " + v.same) : null),
        ...v.fields.map(([key, x]) => el("span", "f-pair" + (key === part ? " new" : ""), el("span", "f-field", key), el("span", "f-to", "→"), valueEl(x))));
    }
    const all = v.list || v.tuple;
    if (!all.length) return el("span", "f-val f-empty", "[ ]");
    const place = (i) => (v.index ? v.index[i] : i);        // of a very long list, only the first and the last values are here
    const mark = (i) => (place(i) === at ? " on" : "") + (place(i) === part ? " new" : "");
    const gap = (i) => i && place(i) !== place(i - 1) + 1;
    // dictionaries with the same names, or tuples of the same length: a small table
    const parts = all.map((x) => x.dict || (x.tuple && !x.of ? x.tuple.map((y, n) => [String(n), y]) : [])), heads = parts[0].map(([key]) => key);
    if (all.length > 1 && heads.length && parts.every((p) => p.map(([key]) => key).join() === heads.join())) {
      const rows = all.map((_, i) => el("tr", mark(i).trim(), el("th", null, String(place(i))), ...parts[i].map(([, y]) => el("td", null, valueEl(y)))));
      return el("span", "f-table", el("table", null, el("tr", null, el("th"), ...heads.map((k) => el("th", null, k.replace(/^"|"$/g, "")))), ...rows));
    }
    return el("span", "f-cells", ...all.flatMap((x, i) => [gap(i) ? el("span", "f-gap", "…") : null,
      el("span", "f-cell" + mark(i), valueEl(x), el("small", null, String(place(i))))].filter(Boolean)));
  }

  // Everything that Python remembers after one step, and the terminal as it looks then
  function stateEl(step) {
    const last = step.values.length - 1;
    const groups = step.values.map((g, i) => el("div", "f-group" + (g.where ? " inside" : ""),
      last ? text("p", "f-where", g.where ? "Inside `" + g.where + "`" : "In the script") : null,
      ...(g.names.length ? g.names.map(([name, v]) => {
        const fresh = i === last && step.new.includes(name);
        const row = el("div", "f-name" + (fresh && step.part == null ? " new" : ""), el("span", "f-label", name),
          valueEl(v, step.at && step.at[0] === name ? step.at[1] : null, fresh ? step.part : null));
        return row;
      }) : [el("p", "f-nothing", "Nothing yet")])));
    return el("div", "f-state",
      el("div", "f-memory", el("p", "f-title", "What Python remembers"), ...groups),
      el("div", "f-terminal", el("p", "f-title", "What you see in the terminal"),
        el("pre", "f-screen" + (step.screen ? "" : " f-nothing"), step.screen.trimEnd() || "Nothing yet")));
  }

  // The stage for Python: a light on the line that runs, and under the code everything that Python remembers
  function lines(box, { steps }) {
    const code = box.querySelector("pre code");
    const line = el("i", "f-line");
    const veils = code.textContent.split("\n").map((_, i) => { const v = el("i", "f-veil"); v.style.setProperty("--n", i); return v; });
    const marks = [line, ...veils];
    // A long film makes its pictures only when they come. A short one makes all of them now, and the highest one gives the height, so nothing jumps
    const lazy = steps.length > 40, states = lazy ? [] : steps.map(stateEl), place = el("div", "f-states", ...states);
    let high = 0;
    marks.forEach((m) => m.setAttribute("aria-hidden", "true"));
    code.append(...marks);
    return {
      el: place,
      name: (i) => "Line " + steps[i].line,
      show(i) {
        if (lazy) {
          const now = stateEl(steps[i]);
          now.classList.add("on");
          place.replaceChildren(now);
          high = Math.max(high, Math.min(place.offsetHeight, 520));
          place.style.minHeight = high + "px";
        }
        states.forEach((s, n) => s.classList.toggle("on", n === i));
        line.style.setProperty("--n", steps[i].line - 1);
        line.classList.toggle("f-bad", !!steps[i].error);
        const pre = code.parentElement;             // a long script scrolls in its box: the running line stays in the middle
        if (pre.scrollHeight > pre.clientHeight + 4) pre.scrollTop = ((steps[i].line - 0.5) * code.offsetHeight) / veils.length - pre.clientHeight / 2;
        veils.forEach((v, n) => v.classList.toggle("on", steps[i].skip.includes(n + 1)));
      },
      remove: () => marks.forEach((m) => m.remove()),
    };
  }

  // ------------------------------------------------------------ the player
  const plain = (markdown) => markdown.replace(/[`*]/g, "");
  const reading = (markdown) => 1000 + 270 * plain(markdown).split(" ").length;   // milliseconds to read a sentence without hurry

  function player(box, film, state) {
    const steps = film.steps, sql = !!steps[0].view;
    const stage = sql ? SQLFILM(box, film, (i) => { stop(); show(i); }) : lines(box, film);
    const says = steps.map((s) => text("p", "f-say", s.say));
    const code = sql ? [] : box.querySelector("pre code").textContent.split("\n"), now = sql ? null : el("code", "f-now");
    if (now) now.setAttribute("aria-hidden", "true");
    const live = el("p", "sr");
    live.setAttribute("aria-live", "polite");
    const count = el("span", "f-count");
    const slider = el("input", "f-slider");
    Object.assign(slider, { type: "range", min: 1, max: steps.length, step: 1 });
    slider.setAttribute("aria-label", "Step");
    let timer = 0;
    const stop = () => { clearTimeout(timer); timer = 0; play.replaceChildren(ICON("play"), el("span", null, "Play")); play.setAttribute("aria-pressed", "false"); };
    const back = button("f-btn", "Back", "arrow", () => { stop(); show(state.at - 1); });
    const next = button("f-btn main", "Next", "arrow", () => { stop(); show(state.at === steps.length - 1 ? 0 : state.at + 1); });
    const play = button("f-btn f-play", "Play", "play", () => {
      if (timer) { stop(); return; }
      if (state.at === steps.length - 1) show(0);
      play.replaceChildren(ICON("pause"), el("span", null, "Pause"));
      play.setAttribute("aria-pressed", "true");
      const wait = () => {
        timer = setTimeout(() => {
          if (!box.isConnected) return;      // the page was drawn again: there's a new player now
          show(state.at + 1);
          if (state.at < steps.length - 1) wait(); else stop();
        }, reading(steps[state.at].say));
      };
      wait();
    });
    back.classList.add("f-back");

    let shown = -1;
    function show(i) {
      state.at = Math.max(0, Math.min(steps.length - 1, i));
      if (state.at === shown) return;
      if (shown >= 0) says[shown].classList.remove("on");
      shown = state.at;
      says[shown].classList.add("on");
      root.classList.toggle("f-stopped", !!steps[shown].error);
      stage.show(shown);
      if (now) { now.textContent = code[steps[shown].line - 1].trim(); GUIDE.paint(now, "python"); }
      const name = stage.name(shown);
      slider.value = shown + 1;
      slider.style.setProperty("--done", (100 * shown) / Math.max(1, steps.length - 1) + "%");
      slider.setAttribute("aria-valuetext", "Step " + (shown + 1) + ": " + name);
      count.textContent = shown + 1 + " of " + steps.length;
      back.disabled = shown === 0;
      next.lastChild.textContent = shown === steps.length - 1 ? "Again" : "Next";
      live.textContent = name + ". " + plain(steps[shown].say);
    }
    slider.addEventListener("input", () => { stop(); show(slider.value - 1); });
    // A click on a line goes to the next time that this line runs. In a loop, every click is one round further
    const place = sql ? null : box.querySelector("pre code");
    const jump = (e) => {
      if (String(getSelection())) return;       // they want to copy something
      const top = place.getBoundingClientRect().top, n = 1 + Math.floor((e.clientY - top) / (place.offsetHeight / code.length));
      const runs = steps.flatMap((s, i) => (s.line === n ? [i] : []));
      if (!runs.length) return;
      stop();
      show(runs.find((i) => i > state.at) ?? runs[0]);
    };
    if (place) place.addEventListener("click", jump);

    const root = el("div", "film",
      stage.el, now,
      el("div", "f-says", ...says),
      el("div", "f-controls", back, next, play, sql ? null : slider, count), stage.note, live);
    root.setAttribute("aria-live", "off");      // under an editor, the film lies in a box that reads out everything new
    const keys = (e) => {
      if (e.target === slider || e.target.scrollWidth > e.target.clientWidth || !["ArrowLeft", "ArrowRight"].includes(e.key)) return;
      e.preventDefault();
      stop();
      show(state.at + (e.key === "ArrowRight" ? 1 : -1));
    };
    root.addEventListener("keydown", keys);
    box.append(root);
    box.classList.add("filming");
    show(state.at);
    const refresh = () => {
      box.classList.toggle("f-tall", box.offsetHeight > innerHeight - 90);        // then the line is said again, next to the buttons
      if (!sql) stage.show(shown);
    };
    refresh();
    return { next, refresh, close() { stop(); if (place) place.removeEventListener("click", jump); root.remove(); stage.remove(); box.classList.remove("filming", "f-tall"); } };
  }

  // ------------------------------------------------------------ the button on an example
  const opened = {};   // the page is drawn again when you answer a question: then the film is still open, at the same step

  function attach(box, key, load) {
    let on = null;
    const btn = button("watch-btn", "Watch it run", "play", async () => {
      if (on) { close(); return; }
      btn.disabled = true;
      try {
        opened[key] = { film: await load(), at: 0 };
        open();
        on.next.focus({ preventScroll: true });
      } catch (e) {
        btn.lastChild.textContent = "The game doesn't answer. Is it still running?";
      }
      btn.disabled = false;
    });
    const open = () => {
      on = player(box, opened[key].film, opened[key]);
      btn.replaceChildren(ICON("x"), el("span", null, "Close"));
      btn.setAttribute("aria-expanded", "true");
    };
    const close = () => {
      on.close();
      on = null;
      delete opened[key];
      btn.replaceChildren(ICON("play"), el("span", null, "Watch it run"));
      btn.setAttribute("aria-expanded", "false");
    };
    btn.setAttribute("aria-expanded", "false");
    box.querySelector(".code-name").after(btn);
    if (opened[key]) open();
  }

  // Without a button: the film of a query that the player wrote. `root` is the text of the query, dressed like a guide. `state` remembers the step.
  function open(root, film, state) {
    const box = root.querySelector(".code-box");
    box.classList.add("can-watch");
    const { refresh } = player(box, film, state || { at: 0 });
    requestAnimationFrame(refresh);         // only now is the box on the page, and has a height
    return root;
  }

  window.FILM = { attach, open, el, text };
})();
