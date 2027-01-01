// A tiny markdown renderer for the game's own content: headings, paragraphs,
// lists, tables, code blocks, inline code, bold, italic and links.
(function () {
  "use strict";

  function esc(s) {
    return s.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");
  }

  // A word with a dash stays in one piece, so a line never ends with the first dash of `--full`. Long paths may break.
  // In a narrow table, other long words break at a good place (<wbr>): before `::`, and after a bracket or a slash
  function code(c) {
    return "<code>" + esc(c).replace(/\S*-\S*/g, (w) => (w.length > 28 ? w : '<span class="nb">' + w + "</span>"))
      .replace(/(^|\s)([^\s<>]{12,})(?=\s|$)/g, (_, gap, w) => gap + w.replace(/::|[(/](?=.)/g, (x) => (x === "::" ? "<wbr>::" : x + "<wbr>"))) + "</code>";
  }

  function inline(s) {
    const codes = [];
    s = s.replace(/`([^`]+)`/g, (_, c) => { codes.push(c); return "\u0000" + (codes.length - 1) + "\u0000"; });
    s = esc(s);
    s = s.replace(/\*\*([^*]+)\*\*/g, "<strong>$1</strong>");
    s = s.replace(/(^|[^*])\*([^*\s][^*]*)\*/g, "$1<em>$2</em>");
    // [paste it here](#error) opens the window for error messages (app.js)
    s = s.replace(/\[([^\]]+)\]\(#error\)/g, '<button type="button" class="to-error">$1</button>');
    // [Watch your own script run](#my-film) starts the film of the player's file, next to the checks
    s = s.replace(/\[([^\]]+)\]\(#my-film\)/g, '<button type="button" class="to-error to-film">$1</button>');
    // [`sql/a.sql`](sql/a.sql) in PORTFOLIO.md: a link on GitHub, but from this page it leads nowhere
    s = s.replace(/\[(\u0000\d+\u0000)\]\([\w.\/-]+\)/g, "$1");
    // [text](address), or an address on its own, without the full stop or comma after it
    s = s.replace(/\[([^\]]+)\]\((https?:[^)\s]+)\)|https?:\/\/(?:(?!&quot;)[^\s<>*)])*(?!&quot;)[^\s<>*).,;:!?]/g, (all, text, url) =>
      '<a href="' + (url || all) + '" target="_blank" rel="noopener">' + (text || all) + "</a>");
    s = s.replace(/\u0000(\d+)\u0000/g, (_, i) => code(codes[+i]));
    return s;
  }

  function render(src) {
    const lines = String(src || "").replace(/\r/g, "").split("\n");
    const out = [];
    let i = 0;
    while (i < lines.length) {
      const line = lines[i];
      const t = line.trim();
      if (!t) { i++; continue; }

      if (t.startsWith("```")) {
        const fence = t.match(/^`+/)[0];   // a longer fence (````) can show a shorter one inside
        const [lang, watch] = t.slice(fence.length).trim().split(/\s+/);   // ```python watch: an example that you can play line by line
        const buf = [];
        i++;
        while (i < lines.length && !lines[i].trim().startsWith(fence)) { buf.push(lines[i]); i++; }
        i++;
        out.push('<pre class="code"' + (lang ? ' data-lang="' + esc(lang) + '"' : "") + (watch === "watch" ? " data-watch" : "") +
          "><code>" + esc(buf.join("\n")) + "</code></pre>");
        continue;
      }
      const hm = t.match(/^(#{1,4})\s+(.*)$/);
      if (hm) {
        const lvl = Math.min(4, hm[1].length + 1);
        out.push("<h" + lvl + ">" + inline(hm[2]) + "</h" + lvl + ">");
        i++;
        continue;
      }
      if (t.startsWith("|")) {
        const rows = [];
        while (i < lines.length && lines[i].trim().startsWith("|")) { rows.push(lines[i].trim()); i++; }
        const cells = (r) => r.replace(/^\||\|$/g, "").split("|").map((c) => c.trim());
        const head = cells(rows[0]);
        const body = rows.slice(rows.length > 1 && /^\|?\s*:?-+/.test(rows[1]) ? 2 : 1);
        out.push('<div class="table-wrap"><table><thead><tr>' + head.map((c) => "<th>" + inline(c) + "</th>").join("") +
          "</tr></thead><tbody>" + body.map((r) => "<tr>" + cells(r).map((c) => "<td>" + inline(c) + "</td>").join("") + "</tr>").join("") +
          "</tbody></table></div>");
        continue;
      }
      if (/^[-*]\s+/.test(t) || /^\d+\.\s+/.test(t)) {
        // Items indented by 2+ spaces more than the list's first item become a nested list under the item before them.
        const items = [];
        while (i < lines.length && (/^\s*[-*]\s+/.test(lines[i]) || /^\s*\d+\.\s+/.test(lines[i]))) {
          const raw = lines[i];
          items.push({ indent: raw.match(/^\s*/)[0].length, ordered: /^\s*\d+\./.test(raw), text: raw.trim().replace(/^([-*]|\d+\.)\s+/, "") });
          i++;
        }
        const build = (from, base) => {
          const tag = items[from].ordered ? "ol" : "ul";
          let html = "<" + tag + ">";
          let k = from;
          while (k < items.length && items[k].indent >= base) {
            let li = inline(items[k].text);
            k++;
            if (k < items.length && items[k].indent >= base + 2) {
              const sub = build(k, items[k].indent);
              li += sub.html;
              k = sub.next;
            }
            html += "<li>" + li + "</li>";
          }
          return { html: html + "</" + tag + ">", next: k };
        };
        out.push(build(0, items[0].indent).html);
        continue;
      }
      const para = [];
      while (i < lines.length && lines[i].trim() && !/^(```|#{1,4}\s|\||[-*]\s|\d+\.\s)/.test(lines[i].trim())) {
        para.push(lines[i].trim());
        i++;
      }
      out.push("<p>" + inline(para.join(" ")) + "</p>");
    }
    return out.join("\n");
  }

  window.MD = { render, inline };
})();
