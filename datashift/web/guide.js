/* Makes the guides easier to use: colours and a label on every code block, callouts for "You should see" and "Your turn",
   and numbered steps you can tick. It works on the finished HTML from md.js and never changes a word of the text,
   so the Copy button always copies exactly what the guide says. */
(function () {
  "use strict";

  // ------------------------------------------------------------ colours in code
  const words = (s) => "\\b(?:" + s.trim().split(/\s+/).join("|") + ")\\b";
  const SQL_WORDS = words(`SELECT FROM WHERE GROUP BY ORDER HAVING LIMIT OFFSET JOIN LEFT RIGHT FULL INNER OUTER CROSS LATERAL ON USING AS AND
    OR NOT IN IS NULL LIKE ILIKE BETWEEN EXISTS CASE WHEN THEN ELSE END DISTINCT UNION ALL EXCEPT INTERSECT WITH RECURSIVE INSERT INTO VALUES
    UPDATE SET DELETE MERGE MATCHED DO NOTHING CONFLICT CREATE REPLACE TABLE VIEW SCHEMA DATABASE INDEX IF DROP ALTER ADD COLUMN CONSTRAINT
    PRIMARY KEY FOREIGN REFERENCES UNIQUE CHECK DEFAULT GRANT REVOKE USAGE ROLE USER LOGIN PASSWORD PRIVILEGES TABLES TO RETURNING OVER PARTITION
    ROWS RANGE UNBOUNDED PRECEDING FOLLOWING CURRENT ROW INTERVAL FILTER ASC DESC NULLS FIRST LAST TRUE FALSE EXPLAIN ANALYZE BEGIN COMMIT
    ROLLBACK COPY FORMAT PARQUET HEADER CAST DATE TIMESTAMP TIME ZONE AT ATTACH DETACH INSTALL LOAD DESCRIBE SHOW QUALIFY TRUNCATE CASCADE
    MATERIALIZED TEMP DAY DAYS MONTH HOUR FOR EACH EXECUTE OWNER ANY SOME`) +
    "|" + words(`select from where group by order having limit join left inner cross on using as and or not in is null like between case when then
    else end distinct union all with over partition filter asc desc`);   // dbt models are in small letters. Not "day" or "date": those are columns
  const PY_WORDS = words(`False None True and as assert async await break class continue def del elif else except finally for from global if
    import in is lambda nonlocal not or pass raise return try while with yield`);
  // Every part has exactly one group. Its letter is the CSS class: c comment, s text, n number, k keyword, f function, v name.
  const make = (flags, parts) => ({ re: new RegExp(parts.map((p) => "(" + p[1] + ")").join("|"), "g" + flags), cls: parts.map((p) => p[0]) });
  const DQ = '"(?:\\\\.|[^"\\\\\\n])*"', SQ = "'(?:\\\\.|[^'\\\\\\n])*'", NUM = "\\b\\d[\\d_]*(?:\\.\\d+)?\\b";
  const LANG = {
    sql: make("", [["c", "--[^\\n]*|/\\*[\\s\\S]*?\\*/"], ["s", "'(?:[^']|'')*'"], ["v", "\\{\\{|\\}\\}|\\{%-?|-?%\\}"], ["n", NUM], ["k", SQL_WORDS],
      ["v", words("integer bigint text timestamptz timestamp numeric decimal boolean date varchar double smallint")], ["f", "\\b[a-z_][a-z0-9_]*(?=\\()"]]),
    python: make("m", [["c", "#[^\\n]*"], ["s", "[rbfRBF]{0,2}(?:'''[\\s\\S]*?'''|\"\"\"[\\s\\S]*?\"\"\"|" + DQ + "|" + SQ + ")"], ["v", "^\\s*@[\\w.]+"],
      ["k", PY_WORDS], ["n", NUM], ["f", "\\b[A-Za-z_]\\w*(?=\\()"]]),
    yaml: make("m", [["c", "(?:^|[ \\t])#[^\\n]*"], ["v", "^[ \\t]*(?:- )?[\\w./-]+(?=:(?:\\s|$))"], ["s", DQ + "|" + SQ], ["k", "\\b(?:true|false|null)\\b"], ["n", NUM]]),
    dockerfile: make("m", [["c", "^\\s*#[^\\n]*"], ["k", "^\\s*(?:FROM|RUN|COPY|ADD|USER|ENV|ARG|WORKDIR|CMD|ENTRYPOINT|EXPOSE)\\b"], ["s", DQ + "|" + SQ], ["f", "\\s--?[A-Za-z][\\w-]*"]]),
    json: make("", [["v", '"(?:\\\\.|[^"\\\\])*"(?=\\s*:)'], ["s", '"(?:\\\\.|[^"\\\\])*"'], ["k", "\\b(?:true|false|null)\\b"], ["n", "-?" + NUM]]),
    terminal: make("m", [["c", "(?:^|\\s)#[^\\n]*"], ["s", DQ + "|" + SQ], ["f", "^[^\\s]+"], ["k", "\\s--?[A-Za-z][\\w-]*"]]),
  };

  function paint(code, lang) {
    const rule = LANG[lang];
    if (!rule) return;
    const text = code.textContent;
    const out = document.createDocumentFragment();
    let at = 0;
    for (const m of text.matchAll(rule.re)) {
      const s = document.createElement("span");
      s.className = "tk-" + rule.cls[m.slice(1).findIndex((g) => g !== undefined)];
      s.textContent = m[0];
      out.append(text.slice(at, m.index), s);
      at = m.index + m[0].length;
    }
    out.append(text.slice(at));
    code.replaceChildren(out);
  }

  // ------------------------------------------------------------ what is this block?
  const COMMAND = /^(?:#|\.\\|\.[a-z]+\b|(?:python|pip|dbt|docker|git|duckdb|cd|code|wsl|start|mkdir|type|exit|airflow|copy|winget|psql|curl)\s|(?:exit|duckdb|cd|code)$|[A-Z][a-z]+-[A-Z]\w+)/;
  const NAMES = { sql: "SQL", python: "Python", yaml: "YAML", dockerfile: "Dockerfile", json: "JSON" };
  function kindOf(lang, text, before) {
    if (lang) return { lang, name: NAMES[lang] || lang, icon: lang === "sql" ? "database" : "file" };
    const lines = text.split("\n").map((l) => l.trim()).filter(Boolean);
    if (lines.length && lines.every((l) => COMMAND.test(l))) {
      const duck = lines.every((l) => /^\.[a-z]/.test(l));   // .read and .quit are for the DuckDB prompt
      return { lang: "terminal", name: duck ? "DuckDB prompt" : "Terminal", icon: "terminal", cls: "is-terminal" };
    }
    if (/You should see/.test(before) || /^\|/.test(lines[0] || "")) return { name: "Output", icon: "eye", cls: "is-output" };
    if (/^\s*[{[]/.test(text)) return { lang: "json", name: "JSON", icon: "file" };
    if (lines.every((l) => /^[A-Z_]+=/.test(l))) return { name: ".env", icon: "file" };
    if (lines.length > 1 && /^\w+(,\w+)+$/.test(lines[0])) return { name: "CSV", icon: "file" };   // a first line with column names
    if (/^[\d*,/-]+( [\d*,/-]+){4}$/.test(lines[0] || "")) return { name: "Schedule", icon: "clock" };
    if (/\/$|\//.test(lines[0] || "") && !/\s\*\s/.test(lines[0])) return { name: "Folders", icon: "folder" };
    return { name: "Text", icon: "file" };
  }

  async function copy(code) {
    try { await navigator.clipboard.writeText(code.textContent); return true; } catch (e) { /* try the older way below */ }
    const range = document.createRange();
    range.selectNodeContents(code);
    const sel = getSelection();
    sel.removeAllRanges();
    sel.addRange(range);
    let ok = false;
    try { ok = document.execCommand("copy"); } catch (e) { ok = false; }
    if (ok) sel.removeAllRanges();
    return ok;
  }

  // An error message from Python: a 1 at the line that says what's wrong, a 2 at the line that says where. Its text stays the same.
  function traceback(code) {
    const lines = code.textContent.split("\n");
    const where = lines.findLastIndex((l) => /^\s*File "/.test(l)), what = lines.findLastIndex((l) => l.trim());
    code.replaceChildren(...lines.flatMap((l, i) => {
      const cls = i === what ? "tb-what" : i === where ? "tb-where" : null;
      return [cls ? el("span", cls, l) : l, "\n"];
    }).slice(0, -1));
  }

  function el(tag, cls, ...kids) {
    const e = document.createElement(tag);
    if (cls) e.className = cls;
    e.append(...kids.filter((k) => k != null));
    return e;
  }

  // ------------------------------------------------------------ dress a rendered guide
  const CALLOUTS = [
    { cls: "see", icon: "eye", test: (p) => /^You should see/.test(p.textContent) && p.firstElementChild && p.firstElementChild.tagName === "EM" },
    { cls: "turn", icon: "pencil", test: (p) => /^Your turn/.test(p.textContent) && p.firstElementChild && p.firstElementChild.tagName === "STRONG" },
    { cls: "read", icon: "lesson", test: (p) => /^How to read it/.test(p.textContent) && p.firstElementChild && p.firstElementChild.tagName === "STRONG" },
  ];

  function dress(root) {
    root.querySelectorAll("pre.code").forEach((pre) => {
      const code = pre.querySelector("code");
      const before = pre.previousElementSibling ? pre.previousElementSibling.textContent : "";
      const kind = kindOf(pre.dataset.lang, code.textContent, before);
      paint(code, kind.lang);
      if (/^Traceback /.test(code.textContent)) traceback(code);
      const bar = el("div", "code-bar", el("span", "code-name", ICON(kind.icon), kind.name));
      if (kind.cls !== "is-output") {   // every block that you type or paste has a Copy button
        const btn = el("button", "copy-btn", "Copy");
        btn.type = "button";
        btn.setAttribute("aria-label", "Copy this code");
        btn.addEventListener("click", async () => {
          const ok = await copy(code);
          btn.textContent = ok ? "Copied ✓" : "Selected: press Ctrl+C";
          btn.classList.toggle("ok", ok);
          setTimeout(() => { btn.textContent = "Copy"; btn.classList.remove("ok"); }, 1800);
        });
        bar.append(btn);
      }
      const box = el("div", "code-box" + (kind.cls ? " " + kind.cls : "") + ("watch" in pre.dataset ? " can-watch" : ""));
      pre.replaceWith(box);
      box.append(bar, pre);
    });

    [...root.children].forEach((p) => {
      if (p.tagName !== "P") return;
      const kind = CALLOUTS.find((c) => c.test(p));
      if (!kind) return;
      const body = el("div", "callout-body");
      const next = p.nextElementSibling;
      p.replaceWith(el("div", "callout " + kind.cls, ICON(kind.icon), body));
      body.append(p);
      // "You should see something like this:" belongs together with the block or the list after it
      if (/:$/.test(p.textContent.trim()) && next && (next.matches(".code-box, ul, ol, .table-wrap"))) body.append(next);
    });
    return root;
  }

  // ------------------------------------------------------------ steps and sections
  // Puts everything between two headings into one section. "Step 3. Describe the table" becomes a numbered step.
  // Returns [{n, title, node}]: n is null for a section that isn't a step.
  function sections(root) {
    const out = [];
    let box = null;
    [...root.children].forEach((node) => {
      if (node.tagName === "H3") {
        const step = node.textContent.match(/^Step (\d+)\.\s*/);
        box = el("section", step ? "gstep" : "gsec");
        node.replaceWith(box);
        if (step) {   // "Step 3. " moves into the badge, the rest of the heading keeps its formatting
          const first = node.firstChild;
          first.textContent = first.textContent.replace(/^Step \d+\.\s*/, "");
          node.prepend(el("span", "sr", "Step " + step[1] + ". "));
        }
        out.push({ n: step ? +step[1] : null, title: node.textContent.replace(/^Step \d+\.\s*/, ""), node: box });
        box.append(node);
      } else if (box) box.append(node);
    });
    return out;
  }

  window.GUIDE = { dress, sections, paint };
})();
