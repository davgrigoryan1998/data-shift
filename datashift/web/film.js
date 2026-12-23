/* "Watch it run": plays an example from a guide, line by line. The server runs the example once and sends every step (see watch.py).
   The code stays the same text all the time, so you can still copy it: the marks lie under and over it. */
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
    const all = v.list || v.tuple;
    if (!all.length) return el("span", "f-val f-empty", "[ ]");
    return el("span", "f-cells", ...all.map((x, i) =>
      el("span", "f-cell" + (i === at ? " on" : "") + (i === part ? " new" : ""), valueEl(x), el("small", null, String(i)))));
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

  // ------------------------------------------------------------ the player
  const plain = (markdown) => markdown.replace(/[`*]/g, "");
  const reading = (markdown) => 1000 + 270 * plain(markdown).split(" ").length;   // milliseconds to read a sentence without hurry

  function player(box, steps, state) {
    const code = box.querySelector("pre code");
    const line = el("i", "f-line");
    const veils = code.textContent.split("\n").map((_, i) => { const v = el("i", "f-veil"); v.style.setProperty("--n", i); return v; });
    const marks = [line, ...veils];
    marks.forEach((m) => m.setAttribute("aria-hidden", "true"));
    code.append(...marks);

    const states = steps.map(stateEl), says = steps.map((s) => text("p", "f-say", s.say));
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
      const s = steps[state.at];
      if (shown >= 0) { states[shown].classList.remove("on"); says[shown].classList.remove("on"); }
      shown = state.at;
      states[shown].classList.add("on");
      says[shown].classList.add("on");
      line.style.setProperty("--n", s.line - 1);
      veils.forEach((v, n) => v.classList.toggle("on", s.skip.includes(n + 1)));
      slider.value = shown + 1;
      slider.style.setProperty("--done", (100 * shown) / (steps.length - 1) + "%");
      slider.setAttribute("aria-valuetext", "Step " + (shown + 1) + ": line " + s.line);
      count.textContent = shown + 1 + " of " + steps.length;
      back.disabled = shown === 0;
      next.lastChild.textContent = shown === steps.length - 1 ? "Again" : "Next";
      live.textContent = "Line " + s.line + ". " + plain(s.say);
    }
    slider.addEventListener("input", () => { stop(); show(slider.value - 1); });

    const film = el("div", "film",
      el("div", "f-states", ...states),
      el("div", "f-says", ...says),
      el("div", "f-controls", back, next, play, slider, count), live);
    const keys = (e) => {
      if (e.target === slider || !["ArrowLeft", "ArrowRight"].includes(e.key)) return;
      e.preventDefault();
      stop();
      show(state.at + (e.key === "ArrowRight" ? 1 : -1));
    };
    film.addEventListener("keydown", keys);
    box.append(film);
    box.classList.add("filming");
    show(state.at);
    return { next, close() { stop(); film.remove(); marks.forEach((m) => m.remove()); box.classList.remove("filming"); } };
  }

  // ------------------------------------------------------------ the button on an example
  const opened = {};   // the page is drawn again when you answer a question: then the film is still open, at the same step

  function attach(box, key, load) {
    let on = null;
    const btn = button("watch-btn", "Watch it run", "play", async () => {
      if (on) { close(); return; }
      btn.disabled = true;
      try {
        const { steps } = await load();
        opened[key] = { steps, at: 0 };
        open();
        on.next.focus({ preventScroll: true });
      } catch (e) {
        btn.lastChild.textContent = "The game doesn't answer. Is it still running?";
      }
      btn.disabled = false;
    });
    const open = () => {
      on = player(box, opened[key].steps, opened[key]);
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

  window.FILM = { attach };
})();
