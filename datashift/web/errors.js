/* The first card of the Help page: paste an error message, and see which of its lines matter, where the mistake is, and how to fix it.
   A query plan of Postgres (EXPLAIN) works, too: the card shows its steps in their order, and what's slow (plans.py).
   The server reads the text (pasted.py). Nothing runs, and nothing leaves the computer. */
(function () {
  "use strict";

  window.ERRORS = function (kit) {
    const { h, md, mdInline, api, chip, nudgeEl, whyEl, toast, plural, copyText, calm, changed } = kit;

    const TOOL = { python: "Python", spark: "Spark", airflow: "Airflow", pytest: "pytest", dbt: "dbt", sql: "SQL", pip: "pip", linux: "Linux", docker: "Docker", git: "Git", terraform: "Terraform", windows: "Windows", plan: "Query plan" };
    const FLAG = { what: "What went wrong", where: "Where", detail: "More about it", hint: "A tip" };
    const LEAST = 8;        // letters. Everything shorter is a word to search for
    const EXAMPLE = "SELECT username, contry\nFROM players\nORDER BY username;\n\nSQL Error [42703]: ERROR: column \"contry\" does not exist\n  Hint: Perhaps you meant to reference the column \"players.country\".\n  Position: 18";
    const COPY = "- **In the terminal of VS Code:** mark the text with the mouse, from the first line of the error to the last one, and press **Ctrl+C**.\n"
      + "- **In DBeaver:** mark the message under your query, and press **Ctrl+C**. Paste your query here, too, above the message.\n"
      + "- **In Airflow:** click on the red task. Its log has a button that copies all of it.\n"
      + "- **On GitHub:** open the red step, and mark its lines with the mouse.\n"
      + "- **A query plan:** in DBeaver, click into the result, and press **Ctrl+A** and **Ctrl+C**.\n\n"
      + "Better too much than too little: the game finds the lines that matter.";

    // The card is built once, so the text and the cursor stay when the game draws the page again.
    let el = null, intro, box, code, codeName, codeWhy, start, clear, paper, ask, rest, said;
    let answer = null, asked = 0, timer = 0, show = false;        // show: bring the answer onto the screen when it's there
    let fits = false;       // one of the frequent problems below has the answer

    function build() {
      box = h("textarea", { class: "wiki-search help-search", rows: 4, spellcheck: "false", "data-autofocus": "error", placeholder: "Paste the whole message here. Or type a word to search for, like airflow",
        "aria-label": "Error message, query plan, or a word to search for", oninput: () => { code.value = ""; later(); }, onpaste: () => { show = true; } });
      code = h("textarea", { class: "wiki-search help-search err-code", rows: 5, spellcheck: "false", oninput: later });
      codeName = h("summary");
      codeWhy = h("p", { class: "muted small" });
      ask = h("details", { class: "err-ask", hidden: true }, codeName, codeWhy, code);
      start = h("div", { class: "err-start" },
        h("button", { class: "btn small-btn", type: "button", onclick: () => { box.value = EXAMPLE; code.value = ""; show = true; read(); } }, ICON("play"), "Show me an example"),
        h("details", null, h("summary", null, "How do I copy an error?"), md(COPY)));
      clear = h("button", { class: "btn small-btn ghost", type: "button", hidden: true, onclick: () => { box.value = code.value = ""; read(); box.focus(); } }, ICON("x"), "Clear");
      paper = h("div", { class: "err-top" });
      rest = h("div", { class: "err-rest" });
      said = h("p", { class: "err-said", role: "status" });
      intro = h("p", { class: "muted small" }, "All of it, also the lines that you don't understand. A query plan from EXPLAIN works, too. The game only reads the text: nothing runs, and nothing leaves your computer.");
      el = h("section", { class: "card err" },
        h("div", { class: "err-title" }, h("h2", { class: "card-title" }, "Paste an error or a query plan"), clear),
        intro, box, start, said, paper, ask, rest);
      return el;
    }

    function later() {
      el.classList.add("old");        // the answer below belongs to the text before
      clearTimeout(timer);
      timer = setTimeout(read, 250);
    }

    async function read() {
      clearTimeout(timer);
      const n = ++asked, text = box.value;
      let found = null;
      if (text.trim().length >= LEAST) {
        try { found = await api("/api/explain", { text, code: code.value }); } catch (e) { if (n === asked) toast(e.message, "bad"); }
      }
      if (n !== asked) return;        // there's a newer text already
      answer = found && found.kind ? found : null;
      fits = changed();
      el.classList.remove("old");
      draw();
      if (show && answer && el.getBoundingClientRect().bottom > innerHeight) el.scrollIntoView({ behavior: calm() ? "auto" : "smooth", block: "start" });
      show = false;
    }

    function draw() {
      const a = answer, solved = a && a.why && a.why.what;
      start.hidden = !!box.value.trim();
      clear.hidden = !start.hidden;
      box.rows = a ? 2 : 4;           // the lines that matter stand below it, so it can be small
      intro.hidden = !!a;
      paper.replaceChildren(...(a ? [a.plan ? planEl(a.plan) : paperEl(a)] : []));
      ask.hidden = !a || (a.needs !== "query" && a.needs !== "script" && !code.value);
      code.rows = solved ? 2 : 5;
      if (!ask.hidden) {
        const script = a.needs === "script" || (!a.needs && a.kind !== "sql");
        codeName.textContent = code.value ? (script ? "Your script" : "Your query") : solved ? "Did you run another query?" : script ? "Now paste the script, too" : "Now paste the query, too";
        codeWhy.replaceChildren(solved ? "" : mdInline(script ? "The game can't find this file in your project. With the script, it can show you the exact place." : "The message alone doesn't show it. With the query, the game can show you the exact place."));
        code.setAttribute("aria-label", script ? "The script" : "The query");
        if (!solved) ask.open = true;
      }
      rest.replaceChildren(...(a && !a.plan ? restEl(a, solved) : []));
      said.textContent = a ? (a.where ? a.where.replace(/`/g, "") + ". " : "") + (solved ? a.why.what.replace(/`/g, "") : a.said) : "";
    }

    // The text itself, like a piece of the terminal: a flag on every line that matters, and the rest is folded.
    const paperEl = (a) => h("div", { class: "err-paper", role: "group", "aria-label": "The lines that matter" }, a.rows.map((r) =>
      r.more ? h("p", { class: "err-more" }, h("span", null, plural(r.more, "more line")))
        : h("div", { class: "err-row" + (r.flag ? " " + r.flag : "") }, r.flag ? h("span", { class: "err-flag" }, FLAG[r.flag]) : null, h("code", null, r.text))));

    // A query plan. The pale bar shows how many rows a step has read, and the strong one how many of them went on.
    const TONE = { bad: "siren", tip: "bulb", good: "check" };
    const many = (n) => n.toLocaleString("en-US");
    const count = (n, word) => many(n) + " " + word + (n === 1 ? "" : "s");
    const time = (ms) => (ms >= 1000 ? (ms / 1000).toFixed(1) + " s" : ms.toFixed(ms < 10 ? 2 : 0) + " ms");

    function planEl(p) {
      const most = Math.max(1, ...p.steps.map((s) => s.of || s.rows || 0));
      const whole = [p.pages === null || !p.real ? "" : count(p.pages, "page"), p.ms === null ? "" : time(p.ms)].filter(Boolean).join(" · ");
      return h("div", { class: "qp" },
        h("div", { class: "err-head" }, chip(null, TOOL.plan, "tool"), h("h3", null, whole || (p.real ? "What Postgres did" : "What Postgres would do"))),
        p.say.map((s) => h("div", { class: "qp-say " + s.tone }, ICON(TONE[s.tone]), h("div", null, h("p", null, mdInline(s.what)), s.fix ? h("p", null, mdInline(s.fix)) : null))),
        h("ol", { class: "qp-steps" }, p.steps.map((s) => h("li", null,
          h("p", { class: "qp-name" }, h("code", null, s.name), s.pages ? h("span", null, count(s.pages, "page")) : null),
          s.text ? h("p", null, mdInline(s.text)) : null,
          s.rows === null ? null : h("p", { class: "qp-rows" },
            h("span", { class: "qp-bar", "aria-hidden": "true" }, h("i", { style: `width: ${(s.of || s.rows) / most * 100}%` }, h("b", { style: `width: ${s.rows / (s.of || s.rows || 1) * 100}%` }))),
            h("span", null, s.of && s.of !== s.rows ? [many(s.of) + " → ", h("strong", null, count(s.rows, "row"))] : h("strong", null, count(s.rows, "row"))))))),
        h("p", { class: "err-how" }, ICON("lesson"), h("span", null, h("strong", null, "How to read it: "), "Postgres writes a plan upside down: the step that starts stands at the bottom, behind the longest space. Here, the steps come in their real order.",
          p.real ? " A page is a piece of 8 kB, and the fewer pages a query has to read, the less work it is." : "")));
    }

    function restEl(a, solved) {
      const out = [];
      if (a.where || a.open) out.push(h("div", { class: "err-head" }, chip(null, TOOL[a.kind], "tool"), h("h3", null, mdInline(a.where)),
        a.open ? h("a", { class: "btn small-btn", href: inCode(a.open) }, ICON("pencil"), "Open in VS Code") : null));
      if (a.why) out.push(whyEl(a.why));
      if (a.note) out.push(nudgeEl("bulb", mdInline(a.note)));
      if (!solved && !a.note && !a.needs) out.push(fits ? nudgeEl("bulb", "This is one of the frequent problems. Its answer stands right below.")
        : nudgeEl("search", "The game has no explanation for this one. Do what everybody does at work: copy the red line, and search for it on the internet. Leave out your own names and folders, because nobody else has them. And never paste a password."));
      if (a.look) out.push(h("div", { class: "err-look" },
        h("p", null, h("strong", null, "Do you want to see the values? "), "Write this line directly above line " + a.look.line + (a.look.code[0] === " " ? ", with the same spaces at its start" : "") + ", and run it again. The last thing that it prints belongs to the error."),
        h("div", { class: "err-print" }, h("pre", { tabindex: "0" }, a.look.code), h("button", { class: "btn small-btn", type: "button", onclick: () => copyText(a.look.code) }, "Copy"))));
      if (a.how) out.push(h("p", { class: "err-how" }, ICON("lesson"), h("span", null, h("strong", null, "How to read it: "), mdInline(a.how))));
      return out;
    }

    // "C:/projects/data-shift/practice/bet.py:6" -> a link that opens VS Code at this line.
    const inCode = (place) => "vscode://file/" + place.replace(/^\//, "").split("/").map((part, i) => (i ? encodeURIComponent(part).replace(/%3A(\d+)$/, ":$1") : part)).join("/");

    // What the list of frequent problems should look for. Of a long log, only the lines that matter and its end.
    function words() {
      const text = box ? box.value : "";
      return (text.length < 20000 ? text : (answer ? answer.rows.map((r) => r.text || "").join(" ") : "") + " " + text.slice(-8000)).replace(/\s+/g, " ").trim();
    }

    return { card: () => el || build(), answer: () => answer, words, focus: () => box.focus({ preventScroll: true }) };
  };
})();
