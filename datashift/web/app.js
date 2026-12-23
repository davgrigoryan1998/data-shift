(function () {
  "use strict";

  // ------------------------------------------------------------ helpers
  const $ = (s, r = document) => r.querySelector(s);

  function h(tag, attrs, ...kids) {
    const el = document.createElement(tag);
    if (attrs) {
      for (const [k, v] of Object.entries(attrs)) {
        if (v == null || v === false) continue;
        if (k === "class") el.className = v;
        else if (k === "html") el.innerHTML = v;
        else if (k.startsWith("on")) el.addEventListener(k.slice(2), v);
        else el.setAttribute(k, v === true ? "" : v);
      }
    }
    for (const kid of kids.flat(Infinity)) {
      if (kid == null || kid === false) continue;
      el.append(kid.nodeType ? kid : document.createTextNode(String(kid)));
    }
    return el;
  }
  const md = (src, cls) => {
    const el = h("div", { class: "md " + (cls || ""), html: MD.render(src) });
    // Every code block gets a Copy button, so nobody has to retype YAML or SQL by hand.
    el.querySelectorAll("pre.code").forEach((pre) => {
      const btn = h("button", { type: "button", class: "copy-btn", "aria-label": "Copy this code" }, "Copy");
      btn.addEventListener("click", async () => {
        const code = pre.querySelector("code");
        let ok = false;
        try { await navigator.clipboard.writeText(code.textContent); ok = true; } catch (e) { /* try the older way below */ }
        if (!ok) {
          const range = document.createRange();
          range.selectNodeContents(code);
          const sel = getSelection();
          sel.removeAllRanges();
          sel.addRange(range);
          try { ok = document.execCommand("copy"); } catch (e) { ok = false; }
          if (ok) sel.removeAllRanges();
        }
        btn.textContent = ok ? "Copied ✓" : "Selected: press Ctrl+C";
        setTimeout(() => { btn.textContent = "Copy"; }, 1800);
      });
      const box = h("div", { class: "code-box" });   // the button stays in its corner while the code scrolls
      pre.replaceWith(box);
      box.append(pre, btn);
    });
    return el;
  };
  const mdInline = (src) => h("span", { html: MD.inline(src) });
  const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

  async function api(path, body) {
    const opts = body === undefined ? {} : {
      method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body),
    };
    const r = await fetch(path, opts);
    let j = {};
    try { j = await r.json(); } catch (e) { /* empty */ }
    if (!r.ok) throw new Error(j.detail || "The server didn't answer (" + r.status + ")");
    return j;
  }

  const TYPES = {
    lore: { label: "Lesson", icon: "📘", action: "Knowledge check" },
    field: { label: "Build", icon: "🛠", action: "Run checks" },
    sql: { label: "SQL", icon: "🔎", action: "Run checks" },
    puzzle: { label: "Puzzle", icon: "🧩", action: "Submit" },
    boss: { label: "Incident", icon: "🚨", action: "Run checks" },
  };
  const stars = (n, max = 3) => h("span", { class: "stars", "aria-label": n + " of " + max + " stars" },
    Array.from({ length: max }, (_, i) => h("span", { class: i < n ? "on" : "" }, "★")));

  // ------------------------------------------------------------ state
  let G = null;
  const ui = {
    reports: {}, wrong: {}, nudges: {},
    place: {}, locked: {}, flash: {}, explains: {}, selected: {},
    typing: {}, busy: false,
    qTried: {}, qMsg: {}, qTicks: {}, qNum: {}, again: {},
  };
  const seenKey = (id) => "pl-seen-" + id;
  const isSeen = (id) => localStorage.getItem(seenKey(id)) === "1";
  const reveal = {};

  function findMission(id) {
    for (const l of G.levels) for (const m of l.missions) if (m.id === id) return { m, l };
    return null;
  }
  function nextOpen() {
    for (const l of G.levels) for (const m of l.missions) if (m.status === "open") return { m, l };
    return null;
  }

  // ------------------------------------------------------------ toast / modal
  let toastTimer = null;
  function toast(text, kind) {
    const t = $("#toast");
    t.textContent = text;
    t.className = "toast" + (kind ? " " + kind : "");
    t.hidden = false;
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => { t.hidden = true; }, 4200);
  }

  let modalReturn = null;
  function openModal(content) {
    const m = $("#modal");
    modalReturn = document.activeElement;
    m.replaceChildren(h("div", { class: "modal-card", role: "dialog", "aria-modal": "true" }, content));
    m.hidden = false;
    const btn = m.querySelector("button");
    if (btn) btn.focus();
  }
  function closeModal() {
    $("#modal").hidden = true;
    if (modalReturn && modalReturn.focus) modalReturn.focus();
  }
  document.addEventListener("keydown", (e) => { if (e.key === "Escape" && !$("#modal").hidden) closeModal(); });
  $("#modal").addEventListener("click", (e) => { if (e.target.id === "modal") closeModal(); });

  function showReward(r) {
    const f = findMission(r.mission);
    const incident = f && f.m.type === "boss";
    const parts = [];
    parts.push(h("div", { class: "reward-icon", "aria-hidden": "true" }, incident ? "✅" : "🎉"));
    parts.push(h("p", { class: "eyebrow" }, incident ? "Incident closed" : "Task complete"));
    parts.push(h("h2", { class: "reward-title" }, r.title));
    parts.push(h("div", { class: "reward-stars", "aria-label": r.stars + " of 3 stars" },
      [0, 1, 2].map((i) => h("span", { class: "big-star" + (i < r.stars ? " on" : ""), style: "animation-delay:" + (0.2 + i * 0.2) + "s" }, "★"))));
    parts.push(h("div", { class: "gains" },
      h("span", { class: "gain xp" }, "+" + r.xp + " XP"),
      h("span", { class: "gain coffee" }, "+" + r.coffee + " ☕")));
    if (r.rank_up) {
      parts.push(h("div", { class: "promo" }, ICON("trophy", "promo-icon"), h("strong", null, "Promotion!"), h("span", { class: "promo-title" }, r.rank_up),
        h("span", { class: "small" }, "New job title, same desk. Lena is very proud.")));
    }
    const extras = [];
    if (r.level_cleared) extras.push(h("li", null, "🏁 Level complete: " + r.level_cleared));
    if (r.title_earned) extras.push(h("li", null, "🏅 New title: " + r.title_earned));
    if (r.codex) extras.push(h("li", null, "📄 New article in the knowledge base: " + r.codex));
    for (const a of r.achievements || []) extras.push(h("li", null, "🏆 Badge: " + a.name + " · " + a.desc));
    if (extras.length) parts.push(h("ul", { class: "reward-extras" }, extras));
    if (r.debrief && r.debrief.length) parts.push(h("div", { class: "chat compact" }, r.debrief.map(msgEl)));
    const actions = h("div", { class: "modal-actions" });
    if (r.next) actions.append(h("button", { class: "btn primary", type: "button", onclick: () => { closeModal(); location.hash = "#/task/" + r.next; } }, "Next task →"));
    actions.append(h("button", { class: "btn", type: "button", onclick: () => { closeModal(); location.hash = "#/roadmap"; } }, "Roadmap"));
    parts.push(actions);
    openModal(parts);
    confetti(!!(r.rank_up || r.level_cleared));
  }

  // ------------------------------------------------------------ data flow
  async function refresh() {
    G = await api("/api/game");
    render();
  }

  async function act(fn) {
    if (ui.busy) return;
    ui.busy = true;
    render();
    try {
      const res = await fn();
      G = await api("/api/game");
      ui.busy = false;
      render();
      if (res && res.reward) showReward(res.reward);
      return res;
    } catch (e) {
      ui.busy = false;
      render();
      toast(e.message, "bad");
    }
  }

  // ------------------------------------------------------------ sidebar profile
  // ------------------------------------------------------------ celebrations
  const calm = () => matchMedia("(prefers-reduced-motion: reduce)").matches;
  function confetti(big) {
    if (calm()) return;
    const c = h("canvas", { class: "confetti", "aria-hidden": "true" });
    document.body.append(c);
    const ctx = c.getContext("2d");
    const W = (c.width = innerWidth), H = (c.height = innerHeight);
    const colors = ["#0e9f6e", "#2fc48d", "#f5a524", "#2f6fdf", "#7c4ddb", "#d6456b"];
    const parts = Array.from({ length: big ? 220 : 120 }, () => ({
      x: W / 2 + (Math.random() - 0.5) * 160, y: H * 0.35, vx: (Math.random() - 0.5) * (big ? 22 : 15), vy: -Math.random() * 14 - 4,
      s: 4 + Math.random() * 6, r: Math.random() * 6, vr: (Math.random() - 0.5) * 0.4, c: colors[(Math.random() * colors.length) | 0],
    }));
    const t0 = performance.now();
    (function frame(t) {
      const k = (t - t0) / 2200;
      ctx.clearRect(0, 0, W, H);
      for (const p of parts) {
        p.vy += 0.35; p.vx *= 0.99; p.x += p.vx; p.y += p.vy; p.r += p.vr;
        ctx.save(); ctx.globalAlpha = Math.max(0, 1 - k); ctx.translate(p.x, p.y); ctx.rotate(p.r);
        ctx.fillStyle = p.c; ctx.fillRect(-p.s / 2, -p.s / 4, p.s, p.s / 2); ctx.restore();
      }
      if (k < 1) requestAnimationFrame(frame); else c.remove();
    })(t0);
  }

  function floatXp(n) {
    if (!n || calm()) return;
    const me = $("#me");
    const chip = h("span", { class: "xp-float" }, "+" + n + " XP");
    me.append(chip);
    setTimeout(() => chip.remove(), 1600);
  }

  // ------------------------------------------------------------ sidebar profile
  let shownXp = null;
  function renderMe() {
    const p = G.player;
    const r = p.rank;
    const pctOf = (xp) => r.next ? Math.max(0, Math.min(100, Math.round(((xp - r.floor) / (r.next.xp - r.floor)) * 100))) : 100;
    const pct = pctOf(p.xp);
    const gained = shownXp != null && p.xp > shownXp ? p.xp - shownXp : 0;
    const fill = h("span", { style: "width:" + (gained ? pctOf(shownXp) : pct) + "%" });
    $("#me").replaceChildren(
      h("div", { class: "me-top" },
        h("span", { class: "avatar me-avatar", "aria-hidden": "true" }, "You"),
        h("div", null, h("p", { class: "me-title" }, r.name), h("p", { class: "me-sub num" }, p.xp + " XP"))),
      h("div", { class: "bar", role: "progressbar", "aria-valuemin": "0", "aria-valuemax": "100", "aria-valuenow": String(pct), "aria-label": "XP to next job title" }, fill),
      h("p", { class: "me-next" }, r.next ? (r.next.xp - p.xp) + " XP to " + r.next.name : "Top of the ladder"),
      h("div", { class: "me-stats" },
        h("span", { title: "Coffee: spend it to ask a senior for a hint" }, ICON("coffee"), String(p.coffee)),
        h("span", { title: "Daily review streak", class: G.review.streak ? "hot" : "" }, ICON("flame"), String(G.review.streak)),
        h("span", { title: "Stars from task reviews" }, ICON("star"), p.stars + "/" + p.max_stars),
        h("span", { title: "Tasks done" }, ICON("check"), p.missions_done + "/" + p.missions_total)));
    if (gained) { requestAnimationFrame(() => requestAnimationFrame(() => { fill.style.width = pct + "%"; })); floatXp(gained); }
    shownXp = p.xp;
    const due = G.review.queue.length;
    const count = $("#review-count");
    count.textContent = due ? String(due) : "";
    count.hidden = !due;
    const alert = $("#oncall-count");
    const waiting = G.oncall.offered.length > 0 && !G.oncall.done_today;
    alert.textContent = waiting ? "1" : "";
    alert.hidden = !waiting;
  }

  // ------------------------------------------------------------ chat
  function avatar(npc) {
    return h("span", { class: "avatar c-" + npc.color, "aria-hidden": "true" }, npc.initials);
  }
  function msgEl(line) {
    const npc = G.npcs[line.npc] || { name: line.npc, initials: "?", color: "gray", role: "" };
    if (line.npc === "system") return h("div", { class: "msg-system" }, h("span", null, line.text));
    return h("div", { class: "msg" }, avatar(npc),
      h("div", { class: "msg-body" },
        h("p", { class: "msg-head" }, h("strong", null, npc.name), h("span", null, npc.role)),
        h("div", { class: "msg-text" }, mdInline(line.text))));
  }

  function chatEl(m) {
    const all = m.story;
    const skip = m.status === "done" || isSeen(m.id);
    if (skip) reveal[m.id] = all.length;
    if (reveal[m.id] == null) reveal[m.id] = all[0] && all[0].npc === "system" ? 2 : 1;
    const n = Math.min(reveal[m.id], all.length);
    const box = h("section", { class: "card chat-card" },
      h("div", { class: "chat" }, all.slice(0, n).map((l, i) => {
        const el = msgEl(l);
        if (i === n - 1 && !skip) el.classList.add("appear");
        return el;
      })));
    const chat = box.firstChild;
    if (n < all.length) {
      if (ui.typing[m.id]) {
        const npc = G.npcs[all[n].npc] || {};
        chat.append(h("div", { class: "typing" }, avatar(npc), h("span", { class: "dots", "aria-label": (npc.name || "Someone") + " is typing" }, h("i"), h("i"), h("i"))));
      } else {
        chat.append(h("div", { class: "chat-actions" },
          h("button", { class: "btn primary", type: "button", "data-autofocus": "1", onclick: async () => {
            ui.typing[m.id] = true; render();
            await sleep(650);
            ui.typing[m.id] = false; reveal[m.id]++;
            if (all[reveal[m.id] - 1] && all[reveal[m.id] - 1].npc === "system") reveal[m.id]++;
            render();
          } }, "Next message"),
          h("button", { class: "btn ghost", type: "button", onclick: () => { reveal[m.id] = all.length; render(); } }, "Show all")));
      }
      return { el: box, finished: false };
    }
    localStorage.setItem(seenKey(m.id), "1");
    return { el: box, finished: true };
  }

  // ------------------------------------------------------------ roadmap
  function hello() {
    const hr = new Date().getHours();
    return hr < 12 ? "Good morning" : hr < 18 ? "Good afternoon" : "Good evening";
  }

  // Playline's numbers from the player's own database, fetched in the background.
  let CO = null;
  let coFetched = 0;
  function loadCompany() {
    if (Date.now() - coFetched < 30000) return;
    coFetched = Date.now();
    api("/api/company").then((c) => { CO = c; const box = $("#company"); if (box) box.replaceWith(companyEl(true)); }).catch(() => {});
  }

  function countUp(el, to, fmt) {
    const reduce = matchMedia("(prefers-reduced-motion: reduce)").matches;
    if (reduce) { el.textContent = fmt(to); return; }
    const t0 = performance.now();
    const step = (t) => {
      const k = Math.min(1, (t - t0) / 900);
      el.textContent = fmt(to * (1 - Math.pow(1 - k, 3)));
      if (k < 1) requestAnimationFrame(step);
    };
    requestAnimationFrame(step);
  }

  const STAGES = ["Startup", "Startup", "Growing", "Scale-up", "Scale-up", "Established", "Established", "Market leader", "International"];
  function companyEl(animate) {
    const levelsDone = G.levels.filter((l) => l.done).length;
    const n0 = (v) => Math.round(v).toLocaleString();
    const eur = (v) => "€" + Math.round(v).toLocaleString();
    const pct = (v) => v.toFixed(1) + "%";
    const tile = (icon, label, value, fmt, hint) => {
      const num = h("span", { class: "kpi-num" }, value == null ? "–" : fmt(animate ? 0 : value));
      if (animate && value != null) countUp(num, value, fmt);
      return h("div", { class: "kpi" + (value == null ? " empty" : "") }, h("span", { class: "kpi-label" }, ICON(icon), label), num,
        hint ? h("span", { class: "kpi-hint" }, hint) : null);
    };
    const c = CO || {};
    const built = (findMission("1.2") || { m: {} }).m.status === "done";   // before that, there is no database yet
    const body = !CO ? h("p", { class: "muted small" }, "Connecting to your database…")
      : !c.online && !built ? h("p", { class: "company-off" }, ICON("chart"), "This will be Playline's live dashboard. It's empty, because the data team has no database yet. You'll build it in task 1.2.")
      : !c.online ? h("div", { class: "company-off" }, ICON("plug"), h("div", null,
        md("**Your database is off.** After a restart of your computer, that's normal, and your data is safe. Start **Docker Desktop** and wait until it says *Engine running*. Then type this in the VS Code terminal, in the project folder:\n\n```\ndocker compose up -d\n```\n\n*PostgreSQL without Docker (Plan B)?* Start its service in the Windows app **Services**."),
        h("button", { type: "button", class: "btn", onclick: () => { CO = null; coFetched = 0; $("#company").replaceWith(companyEl()); loadCompany(); } }, "Look again")))
      : h("div", { class: "kpis" },
        tile("users", "Players", c.players, n0, c.players == null ? "Task 1.3 creates them" : null),
        tile("ticket", "Bets", c.bets, n0, c.bets == null ? "Task 1.5 creates them" : null),
        tile("coins", "GGR, last 30 days", c.ggr_30d, eur, null),
        tile("chart", "House margin", c.margin, pct, null));
    return h("section", { class: "card company", id: "company" },
      h("div", { class: "company-head" },
        h("span", { class: "company-logo", html: '<svg aria-hidden="true"><use href="#pl-logo"/></svg>' }),
        h("div", null, h("p", { class: "company-name" }, h("span", { class: "wordmark" }, "Play", h("span", null, "line")), h("span", { class: "stage-pill" }, STAGES[Math.min(levelsDone, STAGES.length - 1)])),
          h("p", { class: "muted small" }, (G.levels.find((l) => l.unlocked && !l.done) || G.levels[G.levels.length - 1]).stage || "")),
        h("span", { class: "live" + (c.online ? " on" : "") }, !CO ? "Connecting…" : c.online ? "Live from your database" : built ? "Offline" : "Not built yet")),
      body);
  }

  const TYPE_ICON = { lore: "lesson", field: "wrench", sql: "search", puzzle: "puzzle", boss: "siren" };

  // A level as a path of task nodes, like a map through one floor of the office. When the tasks don't fit side by
  // side, the path turns around and comes back on the next row, so a long level stays readable in a small window.
  function levelMap(l) {
    const ms = l.missions;
    const lastDone = ms.reduce((acc, m, i) => (m.status === "done" ? i : acc), -1);
    const openIdx = ms.findIndex((m) => m.status === "open");
    const reach = openIdx >= 0 ? openIdx : lastDone;
    const nodes = ms.map((m) => {
      const inner = [
        h("span", { class: "node-dot" }, m.status === "done" ? ICON("check") : m.status === "locked" ? ICON("lock") : ICON(TYPE_ICON[m.type])),
        h("span", { class: "node-label" }, h("span", { class: "node-id" }, m.id), h("span", { class: "node-title" }, m.title)),
        m.status === "done" ? h("span", { class: "node-stars" }, "★".repeat(m.stars) + "☆".repeat(3 - m.stars)) : null,
        m.status === "open" ? h("span", { class: "you" }, "You") : null,
      ];
      const attrs = { class: "node s-" + m.status + " t-" + m.type + (m.type === "boss" ? " boss" : ""),
        title: m.title + " · " + TYPES[m.type].label + " · +" + m.xp + " XP" };
      return m.status === "locked" ? h("span", attrs, inner) : h("a", { ...attrs, href: "#/task/" + m.id }, inner);
    });
    const trail = h("div", { class: "map-trail", "aria-hidden": "true" });
    const map = h("div", { class: "map" }, trail, nodes);

    const NODE = 122, ROW = 164, PAD = 14, TURN = 92;   // pixels: a task with its title, a row, the edges, how wide a turn is
    const place = (width) => {
      const inside = width - 2 * PAD;
      const rows = Math.ceil(ms.length / Math.max(1, Math.floor(inside / NODE)));
      const cols = Math.ceil(ms.length / rows);
      const wave = rows > 1 ? 10 : 60;
      const pts = ms.map((m, i) => {
        const row = Math.floor(i / cols);
        const col = row % 2 ? cols - 1 - (i % cols) : i % cols;   // every second row runs from right to left
        return { row, x: PAD + (col + 0.5) * inside / cols, y: row * ROW + wave * Math.sin(i * 1.15 + 0.4) };
      });
      const up = Math.min(...pts.map((p) => p.y)) - 34;   // the highest task sits just under the level's title
      pts.forEach((p) => { p.y -= up; });
      const curve = (upto) => pts.slice(0, upto + 1).map((p, i) => {
        if (i === 0) return "M" + p.x + " " + p.y;
        const from = pts[i - 1];
        const mid = (from.x + p.x) / 2;
        const turn = from.row === p.row ? 0 : from.row % 2 ? -TURN : TURN;   // a turn goes around the titles
        return "C" + (turn ? from.x + turn : mid) + " " + from.y + " " + (turn ? p.x + turn : mid) + " " + p.y + " " + p.x + " " + p.y;
      }).join(" ");
      map.style.height = Math.max(...pts.map((p) => p.y)) + 96 + "px";
      nodes.forEach((el, i) => { el.style.left = pts[i].x + "px"; el.style.top = pts[i].y + "px"; });
      trail.innerHTML = '<svg><path class="trail" d="' + curve(ms.length - 1) + '"/>' +
        (reach > 0 ? '<path class="trail done" d="' + curve(reach) + '"/>' : "") + "</svg>";
    };
    const ruler = h("div");   // has a width but no height, so drawing the map doesn't trigger a new measurement
    new ResizeObserver(([e]) => place(e.contentRect.width)).observe(ruler);
    return h("div", { class: "map-wrap" }, ruler, map);
  }

  function todayCard(href, icon, eyebrow, title, due, btn) {
    return h("a", { class: "card today" + (due ? " due" : ""), href },
      h("span", { class: "today-icon" }, ICON(icon)),
      h("span", { class: "next-text" }, h("span", { class: "eyebrow" }, eyebrow), h("span", { class: "cta-title" }, title)),
      btn ? h("span", { class: "btn" }, btn) : null);
  }

  function viewRoadmap() {
    loadCompany();
    const nxt = nextOpen();
    const v = h("div", { class: "view" });
    v.append(h("header", { class: "page-head" },
      h("p", { class: "eyebrow" }, G.company.name + " · " + G.company.tagline),
      h("h1", null, hello() + ", " + G.player.rank.name),
      h("p", { class: "lede" }, "Each level is a new stage of the company, with real tasks from your colleagues. You do the work in your own tools, and the game checks it.")));
    v.append(companyEl(false));

    const today = h("div", { class: "today-grid" });
    if (nxt) {
      today.append(h("a", { class: "card next-task", href: "#/task/" + nxt.m.id },
        h("span", { class: "next-icon t-" + nxt.m.type }, ICON(TYPE_ICON[nxt.m.type])),
        h("span", { class: "next-text" },
          h("span", { class: "eyebrow" }, "Your next task · Level " + nxt.l.id),
          h("span", { class: "next-title" }, nxt.m.title),
          h("span", { class: "next-meta" }, TYPES[nxt.m.type].label + " · " + nxt.m.skill + " · +" + nxt.m.xp + " XP")),
        h("span", { class: "btn primary" }, "Open", ICON("arrow"))));
    } else {
      today.append(h("div", { class: "card empty-state" }, h("p", null, "You finished the whole course. 🎉 Your portfolio is on the Career page. Daily review and On call keep your knowledge fresh.")));
    }
    const R = G.review;
    if (R.unlocked) {
      const due = R.queue.length;
      today.append(todayCard("#/review", "refresh", "Daily review" + (R.streak ? " · " + R.streak + "-day streak" : ""),
        due ? due + " card" + (due > 1 ? "s" : "") + " to review" : "Done for today", due > 0, due ? "Review" : null));
    }
    const O = G.oncall;
    if (O.offered.length || O.picked) {
      today.append(todayCard("#/oncall", "bell", "On call · " + O.solved + "/" + O.total + " solved",
        O.done_today ? "Today's alert is handled" : O.picked ? "Open alert: " + O.picked.title : O.offered.length + " new alert" + (O.offered.length > 1 ? "s" : ""),
        !O.done_today, O.done_today ? null : "Open"));
    }
    v.append(today);

    const floors = h("section", { class: "floors" }, h("h2", { class: "section-title" }, "The road to Head of Data"));
    for (const l of G.levels) {
      const done = l.missions.filter((m) => m.status === "done").length;
      const total = l.missions.length;
      const state = l.sealed ? "soon" : l.done ? "done" : l.unlocked ? "active" : "locked";
      const badge = { soon: "Coming soon", done: "Done", active: "In progress", locked: "Locked" }[state];
      const head = h("div", { class: "floor-head" },
        h("span", { class: "lvl-num" }, String(l.id)),
        h("span", { class: "lvl-main" },
          h("a", { class: "lvl-name", href: l.unlocked ? "#/level/" + l.id : null }, l.name),
          h("span", { class: "lvl-topic" }, l.topic + (l.stage ? " · " + l.stage : ""))),
        h("span", { class: "lvl-side" },
          h("span", { class: "badge b-" + state }, badge),
          total ? h("span", { class: "lvl-count" }, done + "/" + total) : null));
      const showMap = total && state === "active";
      const starsWon = l.missions.reduce((a, m) => a + (m.stars || 0), 0);
      if (state === "done") head.querySelector(".lvl-side").prepend(h("span", { class: "floor-stars" }, ICON("star"), starsWon + "/" + total * 3));
      floors.append(h("div", { class: "card floor " + state }, head, showMap ? levelMap(l) : null));
    }
    v.append(floors);
    return v;
  }

  // ------------------------------------------------------------ level
  function viewLevel(id) {
    const l = G.levels.find((x) => String(x.id) === String(id));
    if (!l || !l.unlocked) return h("div", { class: "view" }, h("p", null, "This level is locked."), h("a", { href: "#/roadmap" }, "Back to the roadmap"));
    const rows = l.missions.map((m) => {
      const t = TYPES[m.type];
      const statusIcon = m.status === "done" ? ICON("check") : m.status === "locked" ? ICON("lock") : "";
      const inner = [
        h("span", { class: "task-status s-" + m.status, "aria-label": m.status }, statusIcon),
        h("span", { class: "task-id" }, m.id),
        h("span", { class: "task-title" }, m.title),
        h("span", { class: "pill t-" + m.type }, ICON(TYPE_ICON[m.type]), t.label),
        h("span", { class: "task-xp" }, "+" + m.xp + " XP"),
        m.status === "done" ? stars(m.stars) : h("span", { class: "task-stars-empty" }),
      ];
      return h("li", null, m.status === "locked"
        ? h("div", { class: "task-row locked" }, inner)
        : h("a", { class: "task-row " + m.status + (m.type === "boss" ? " is-incident" : ""), href: "#/task/" + m.id }, inner));
    });
    return h("div", { class: "view" },
      h("a", { class: "back", href: "#/roadmap" }, "← Roadmap"),
      h("header", { class: "page-head" },
        h("p", { class: "eyebrow" }, "Level " + l.id + " · " + l.book),
        h("h1", null, l.name),
        l.stage ? h("p", { class: "stage-chip" }, "🏢 " + l.stage) : null,
        h("p", { class: "lede" }, l.blurb)),
      h("ol", { class: "card task-list" }, rows));
  }

  // ------------------------------------------------------------ task
  function viewTask(id) {
    const f = findMission(id);
    if (!f) return h("div", { class: "view" }, h("p", null, "Task not found."), h("a", { href: "#/roadmap" }, "Back"));
    const { m, l } = f;
    if (m.status === "locked") {
      return h("div", { class: "view" }, h("a", { class: "back", href: "#/level/" + l.id }, "← " + l.name),
        h("p", { class: "muted" }, "🔒 Finish the task before this one first."));
    }
    const t = TYPES[m.type];
    const main = h("div", { class: "task-main" });
    const chat = chatEl(m);
    main.append(chat.el);

    if (chat.finished && m.clarify && !m.clarify.done) {
      main.append(clarifyPanel(m));
    } else if (chat.finished) {
      if (m.clarify) main.append(clarifyResult(m));
      if (m.status === "done" && m.debrief.length) {
        main.append(h("section", { class: "card done-card" }, h("p", { class: "eyebrow ok" }, "✓ Done"), h("div", { class: "chat compact" }, m.debrief.map(msgEl))));
      }
      if (m.body) main.append(h("section", { class: "card" }, h("h2", { class: "card-title" }, m.type === "lore" ? "Lesson" : "Description"), md(m.body)));
      if (m.objectives.length) {
        main.append(h("section", { class: "card" }, h("h2", { class: "card-title" }, "Acceptance criteria"),
          h("ul", { class: "criteria" }, m.objectives.map((o) => h("li", null, h("span", { class: "box", "aria-hidden": "true" }), mdInline(o))))));
      }
      if (m.questions) main.append(questionsPanel(m));
      if (m.type === "field" || m.type === "sql") main.append(checkPanel(m));
      if (m.type === "lore") main.append(h("section", { class: "card" }, h("h2", { class: "card-title" }, "Knowledge check"), quizEl(m)));
      if (m.type === "puzzle") main.append(puzzlePanel(m));
      if (m.type === "boss") main.append(incidentPanel(m));
    }

    const side = h("aside", { class: "task-side" },
      h("section", { class: "card details" },
        h("h2", { class: "card-title" }, "Details"),
        h("dl", null,
          h("dt", null, "Type"), h("dd", null, h("span", { class: "pill t-" + m.type }, ICON(TYPE_ICON[m.type]), t.label)),
          h("dt", null, "Skill"), h("dd", null, m.skill),
          h("dt", null, "Reward"), h("dd", null, "+" + m.xp + " XP · +" + m.coffee + " ☕"),
          h("dt", null, "Status"), h("dd", null, m.status === "done" ? h("span", { class: "badge b-done" }, "Done") : h("span", { class: "badge b-active" }, "In progress")),
          m.status === "done" ? [h("dt", null, "Review"), h("dd", null, stars(m.stars))] : null)),
      m.hints.length && chat.finished && !(m.clarify && !m.clarify.done) ? hintsPanel(m) : null);

    return h("div", { class: "view" },
      h("a", { class: "back", href: "#/level/" + l.id }, "← Level " + l.id + " · " + l.name),
      h("header", { class: "task-head" },
        h("p", { class: "eyebrow" }, "Task " + m.id),
        h("h1", null, m.title)),
      h("div", { class: "task-layout" }, main, side));
  }

  // ------------------------------------------------------------ clarify the request
  const picks = {};
  function clarifyPanel(m) {
    const c = m.clarify;
    const sel = (picks[m.id] = picks[m.id] || new Set());
    const npc = G.npcs[c.npc] || {};
    const box = h("section", { class: "card clarify" },
      h("p", { class: "eyebrow" }, "❓ Clarify the request"),
      h("p", null, mdInline(c.intro)),
      h("p", { class: "muted small" }, "Good questions make the task clear. Useless ones waste " + (npc.name || "their").split(" ")[0] + "'s time and cost a star from your review."));
    const list = h("div", { class: "options" });
    c.options.forEach((o) => {
      const on = sel.has(o.id);
      list.append(h("button", {
        type: "button", class: "option" + (on ? " picked" : ""), "aria-pressed": on ? "true" : "false",
        disabled: (!on && sel.size >= c.pick) || ui.busy || null,
        onclick: () => { on ? sel.delete(o.id) : sel.add(o.id); render(); },
      }, h("span", { class: "opt-key" }, on ? "✓" : ""), mdInline(o.text)));
    });
    box.append(list);
    box.append(h("div", { class: "row-actions" },
      h("button", { class: "btn primary big", type: "button", disabled: sel.size !== c.pick || ui.busy || null,
        onclick: () => act(async () => {
          const res = await api("/api/missions/" + m.id + "/clarify", { picks: [...sel] });
          toast(res.bad ? res.bad + " question" + (res.bad > 1 ? "s" : "") + " didn't help. That costs a star." : "Great questions! The task is clear now.", res.bad ? "bad" : "good");
          return res;
        }) }, "Ask " + c.pick + " questions"),
      h("span", { class: "muted small" }, sel.size + " of " + c.pick + " chosen")));
    return box;
  }

  function clarifyResult(m) {
    const c = m.clarify;
    return h("section", { class: "card clarify done" },
      h("p", { class: "eyebrow" }, "❓ What you found out"),
      h("div", { class: "chat compact" }, c.answers.map((a) => h("div", { class: "qa" + (a.asked ? "" : " missed") + (a.good ? "" : " bad") },
        h("p", { class: "qa-q" }, a.asked ? (a.good ? "✓ " : "✕ ") : "＋ ", mdInline(a.text), a.asked ? null : h("span", { class: "muted small" }, " (you didn't ask this, but you'll need it)")),
        msgEl(a.reply)))));
  }

  function reportEl(rep) {
    if (!rep) return document.createTextNode("");
    const passed = rep.checks.filter((c) => c.ok).length;
    return h("div", { class: "report" + (rep.passed ? " passed" : "") },
      h("p", { class: "report-sum" }, rep.passed ? "All checks passed" : passed + " of " + rep.checks.length + " checks passed"),
      h("ul", null, rep.checks.map((c) =>
        h("li", { class: c.ok ? "ok" : "bad" },
          h("span", { class: "mark", "aria-hidden": "true" }, c.ok ? "✓" : "✕"),
          h("span", { class: "r-text" }, h("span", { class: "r-label" }, mdInline(c.label)), c.detail ? h("span", { class: "r-detail" }, mdInline(c.detail)) : null)))));
  }

  function checkPanel(m) {
    const p = h("section", { class: "card" }, h("h2", { class: "card-title" }, "Checks"));
    if (m.sql) {
      p.append(h("p", null, "Save your query in ", h("code", null, m.sql.file), ". Expected columns:"),
        h("div", { class: "cols" }, m.sql.columns.map((c) => h("code", null, c))));
    } else {
      p.append(h("p", { class: "muted" }, "The checks look at your real files, tools and database. They never change anything."));
    }
    p.append(h("div", { class: "row-actions" },
      h("button", { class: "btn primary big", type: "button", disabled: ui.busy || null,
        onclick: () => act(async () => {
          const res = await api("/api/missions/" + m.id + "/verify", {});
          ui.reports[m.id] = res.report;
          if (!res.report.passed) toast("Not yet. Look at the failed checks.", "bad");
          return res;
        }) }, ui.busy ? "Running…" : m.status === "done" ? "Run checks again" : "Run checks"),
      m.fails ? h("span", { class: "muted small" }, m.fails + " failed run" + (m.fails > 1 ? "s" : "") + ". That's normal, it's how you learn.") : null));
    p.append(reportEl(ui.reports[m.id]));
    const rep = ui.reports[m.id];
    if (rep && !rep.passed && rep.checks.some((c) => !c.ok && /database|docker|\.env|postgres|connect/i.test(c.label))) {
      p.append(h("p", { class: "doctor-link" }, ICON("stethoscope"), " Problems with Docker, .env or the database? ",
        h("a", { href: "#/help", onclick: () => { doc.result = null; setTimeout(runDoctor, 50); } }, "Run the setup doctor →")));
    } else if (rep && !rep.passed) {
      p.append(h("p", { class: "doctor-link" }, ICON("help"), h("span", {}, "Did a command show an error? ", h("a", { href: "#/help" }, "Look it up in Help →"))));
    }
    return p;
  }

  function quizEl(m) {
    const box = h("div", { class: "quiz" });
    const wrong = (ui.wrong[m.id] = ui.wrong[m.id] || {});
    const nudges = (ui.nudges[m.id] = ui.nudges[m.id] || {});
    let shownOpen = false;
    m.quiz.forEach((q, qi) => {
      const answered = q.answer !== undefined;
      if (!answered && shownOpen) return;
      const card = h("div", { class: "question" + (answered ? " answered" : "") },
        h("p", { class: "q-num" }, "Question " + (qi + 1) + " of " + m.quiz.length),
        h("p", { class: "q-text" }, mdInline(q.q)));
      const opts = h("div", { class: "options" });
      q.options.forEach((o, oi) => {
        const tried = (wrong[q.id] || []).includes(oi);
        opts.append(h("button", {
          class: "option" + (answered && oi === q.answer ? " correct" : "") + (tried ? " wrong" : ""), type: "button",
          disabled: answered || tried || ui.busy || null,
          onclick: () => act(async () => {
            const res = await api("/api/missions/" + m.id + "/quiz", { qid: q.id, choice: oi });
            if (!res.correct) {
              (wrong[q.id] = wrong[q.id] || []).push(oi);
              nudges[q.id] = res.nudge;
              if (res.hurt) toast("Wrong answer. The team loses a little trust.", "bad");
            }
            return res;
          }),
        }, h("span", { class: "opt-key" }, "ABCDEF"[oi]), mdInline(o)));
      });
      card.append(opts);
      if (answered) card.append(h("p", { class: "explain" }, "✓ ", mdInline(q.explain)));
      else if (nudges[q.id]) card.append(h("p", { class: "nudge" }, "💡 ", mdInline(nudges[q.id])));
      box.append(card);
      if (!answered) shownOpen = true;
    });
    const left = m.quiz.filter((q) => q.answer === undefined).length - 1;
    if (left > 0) box.append(h("p", { class: "muted small" }, left + " more question" + (left > 1 ? "s" : "") + " after this one."));
    return box;
  }

  // ------------------------------------------------------------ questions about your own work
  // Some tasks ask questions in the game instead of a notes file: pick one, tick every right one, or type a number
  // that the game reads from your own files. Wrong answers cost nothing.
  function questionsPanel(m) {
    const qs = m.questions;
    const left = qs.filter((q) => q.given === undefined).length;
    const p = h("section", { class: "card questions" },
      h("div", { class: "q-head" },
        h("h2", { class: "card-title" }, "Questions"),
        h("span", { class: "badge " + (left ? "b-active" : "b-done") }, left ? (qs.length - left) + " of " + qs.length + " answered" : "All answered")),
      h("p", { class: "muted small" }, m.status === "done" && left
        ? "Optional: you finished this task before these questions existed. They're still good practice."
        : "Questions about your own work. A wrong answer costs nothing: read the tip and try again."));
    qs.forEach((q, i) => p.append(questionEl(m, q, i, qs.length)));
    return p;
  }

  function questionEl(m, q, i, total) {
    const key = m.id + "/" + q.id;
    const answered = q.given !== undefined;
    const msg = ui.qMsg[key];
    const card = h("div", { class: "question" + (answered ? " answered" : "") },
      h("p", { class: "q-num" }, "Question " + (i + 1) + " of " + total + (q.kind === "multi" ? " · tick every right answer" : "")),
      h("p", { class: "q-text" }, mdInline(q.q)));
    const send = (value) => act(async () => {
      const res = await api("/api/missions/" + m.id + "/question", { qid: q.id, value });
      if (res.correct) {
        delete ui.qMsg[key];
        if (res.left === 0 && m.status !== "done") toast("All questions answered. Now run the checks!", "good");
      } else {
        ui.qMsg[key] = { why: res.why, nudge: res.nudge };
        if (q.kind === "choice") (ui.qTried[key] = ui.qTried[key] || []).push(value);
      }
      return res;
    });

    if (q.kind === "number") {
      if (answered) {
        card.append(h("p", { class: "num-given" }, h("span", { class: "num-val" }, String(q.given)), " ", q.unit || ""));
      } else {
        const input = h("input", {
          class: "num-input", type: "text", inputmode: "decimal", autocomplete: "off",
          placeholder: q.placeholder || "a number", "aria-label": "Your answer", value: ui.qNum[key] || "",
          oninput: (e) => { ui.qNum[key] = e.target.value; },
          onkeydown: (e) => { if (e.key === "Enter" && e.target.value.trim()) send(e.target.value.trim()); },
        });
        card.append(h("div", { class: "num-row" }, input, q.unit ? h("span", { class: "muted" }, q.unit) : null,
          h("button", { class: "btn primary", type: "button", disabled: ui.busy || null,
            onclick: () => { const v = (ui.qNum[key] || "").trim(); if (v) send(v); else toast("Type a number first.", "bad"); } }, "Check")));
      }
    } else if (q.kind === "multi") {
      const ticks = (ui.qTicks[key] = ui.qTicks[key] || new Set());
      const right = new Set(answered ? q.answer : []);
      const opts = h("div", { class: "options" });
      q.options.forEach((o, oi) => {
        const on = answered ? right.has(oi) : ticks.has(oi);
        opts.append(h("button", {
          type: "button", role: "checkbox", "aria-checked": on ? "true" : "false",
          class: "option tick" + (on ? (answered ? " correct" : " picked") : ""),
          disabled: answered || ui.busy || null,
          onclick: () => { ticks.has(oi) ? ticks.delete(oi) : ticks.add(oi); delete ui.qMsg[key]; render(); },
        }, h("span", { class: "opt-key" }, on ? "✓" : ""), mdInline(o)));
      });
      card.append(opts);
      if (!answered) {
        card.append(h("div", { class: "row-actions" },
          h("button", { class: "btn primary", type: "button", disabled: !ticks.size || ui.busy || null,
            onclick: () => send([...ticks].sort((a, b) => a - b)) }, "Check my answer"),
          h("span", { class: "muted small" }, ticks.size + " ticked")));
      }
    } else {
      const tried = ui.qTried[key] || [];
      const opts = h("div", { class: "options" });
      q.options.forEach((o, oi) => {
        const bad = tried.includes(oi);
        opts.append(h("button", {
          type: "button",
          class: "option" + (answered && oi === q.answer ? " correct" : "") + (bad && !answered ? " wrong" : ""),
          disabled: answered || bad || ui.busy || null,
          onclick: () => send(oi),
        }, h("span", { class: "opt-key" }, "ABCDEFGH"[oi]), mdInline(o)));
      });
      card.append(opts);
    }

    if (answered) card.append(h("p", { class: "explain" }, "✓ ", mdInline(q.explain)));
    else if (msg) card.append(h("p", { class: "nudge" }, "💡 ", msg.why ? [mdInline(msg.why), " "] : null, msg.nudge ? mdInline(msg.nudge) : null));
    return card;
  }

  function puzzlePanel(m) {
    const panel = h("section", { class: "card puzzle" });
    m.puzzle.forEach((r, ri) => {
      if (ri > m.puzzle_round) return;
      const sec = h("div", { class: "round" }, h("h2", { class: "card-title" }, "Round " + (ri + 1) + " of " + m.puzzle.length + ": " + r.title));
      if (r.solved) {
        sec.classList.add("solved");
        sec.append(h("div", { class: "bins" }, r.categories.map((c) => h("div", { class: "bin" }, h("p", { class: "bin-title" }, c),
          r.items.filter((it) => it.answer === c).map((it) => h("div", { class: "pcard ok", title: it.explain }, mdInline(it.text)))))));
        panel.append(sec);
        return;
      }
      const place = (ui.place[m.id] = ui.place[m.id] || {});
      const locked = (ui.locked[m.id] = ui.locked[m.id] || new Set());
      const flash = ui.flash[m.id] || {};
      const explains = ui.explains[m.id] || {};
      const sel = ui.selected[m.id];
      const drop = (c) => { if (ui.selected[m.id]) { place[ui.selected[m.id]] = c; ui.selected[m.id] = null; render(); } };
      const cardEl = (it) => h("button", {
        type: "button",
        class: "pcard" + (locked.has(it.id) ? " ok" : "") + (flash[it.id] ? " flash" : "") + (sel === it.id ? " selected" : ""),
        disabled: locked.has(it.id) || null,
        title: explains[it.id] || null,
        onclick: () => {
          if (place[it.id]) { delete place[it.id]; ui.selected[m.id] = it.id; render(); return; }
          ui.selected[m.id] = sel === it.id ? null : it.id; render();
        },
      }, mdInline(it.text));
      const pool = r.items.filter((it) => !place[it.id]);
      sec.append(h("div", { class: "pool" + (pool.length ? "" : " empty") },
        pool.length ? pool.map(cardEl) : h("p", { class: "muted small" }, "All cards are placed. Submit when you're ready.")));
      sec.append(h("div", { class: "bins" }, r.categories.map((c) => h("div", {
        class: "bin" + (sel ? " target" : ""), role: "button", tabindex: "0", "aria-label": "Place card in " + c,
        onclick: (e) => { if (!e.target.closest(".pcard")) drop(c); },
        onkeydown: (e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); drop(c); } },
      }, h("p", { class: "bin-title" }, c), r.items.filter((it) => place[it.id] === c).map(cardEl)))));
      const allPlaced = r.items.every((it) => place[it.id]);
      sec.append(h("div", { class: "row-actions" },
        h("button", { class: "btn primary big", type: "button", disabled: !allPlaced || ui.busy || null,
          onclick: () => act(async () => {
            const answers = {};
            for (const it of r.items) answers[it.id] = place[it.id];
            const res = await api("/api/missions/" + m.id + "/puzzle", { round: ri, answers });
            const fl = {}, ex = {};
            for (const [itemId, rr] of Object.entries(res.results)) {
              if (rr.ok) { locked.add(itemId); ex[itemId] = rr.explain; } else { delete place[itemId]; fl[itemId] = true; }
            }
            ui.flash[m.id] = fl;
            ui.explains[m.id] = ex;
            if (res.all_ok) { ui.place[m.id] = {}; ui.locked[m.id] = new Set(); ui.flash[m.id] = {}; toast("All correct!", "good"); }
            else { const n = Object.keys(fl).length; toast(n + " card" + (n > 1 ? "s" : "") + " went back to the pile. Try again.", "bad"); }
            return res;
          }) }, "Submit"),
        h("span", { class: "muted small" }, "Click a card, then click where it belongs.")));
      panel.append(sec);
    });
    return panel;
  }

  function incidentPanel(m) {
    const b = m.boss;
    const total = b.phases.length;
    const panel = h("section", { class: "card incident" });
    panel.append(h("div", { class: "incident-head" },
      h("div", null, h("p", { class: "sev" }, "🔴 Incident · SEV-2"), h("p", { class: "incident-progress" }, "Step " + Math.min(b.phase + 1, total) + " of " + total)),
      h("div", { class: "trust", "aria-label": b.hearts + " of 3 trust points" },
        h("span", { class: "trust-label" }, "Team trust"),
        [0, 1, 2].map((i) => h("span", { class: "trust-dot" + (i < b.hearts ? " on" : "") })))));
    panel.append(h("div", { class: "bar incident-bar" }, h("span", { style: "width:" + Math.round(b.phase / total * 100) + "%" })));
    const list = h("ol", { class: "steps" });
    b.phases.forEach((p, i) => {
      const state = i < b.phase ? "done" : i === b.phase ? "current" : "future";
      const num = h("span", { class: "step-num" }, state === "done" ? "✓" : String(i + 1));
      if (state === "done") {   // a finished step stays readable: the next one often builds on it
        const key = m.id + ":" + i;
        list.append(h("li", { class: "step done" },
          h("details", { open: ui.again[key], ontoggle: (e) => { ui.again[key] = e.target.open; } },
            h("summary", { class: "step-title" }, num, p.title, h("span", { class: "again muted small" }, "Read again")),
            md(p.text, "step-text"), p.quiz ? quizEl(m) : null)));
        return;
      }
      const li = h("li", { class: "step " + state }, h("p", { class: "step-title" }, num, p.title));
      if (state === "current") {
        li.append(md(p.text, "step-text"));
        if (p.quiz) li.append(quizEl(m));
        else {
          if (p.costs_heart) li.append(h("p", { class: "warn small" }, "If the checks fail here, the team loses one trust point."));
          li.append(h("div", { class: "row-actions" },
            h("button", { class: "btn danger big", type: "button", disabled: ui.busy || null,
              onclick: () => act(async () => {
                const res = await api("/api/missions/" + m.id + "/verify", {});
                ui.reports[m.id] = res.report;
                if (res.report.passed) toast("Step done. Good work!", "good");
                else if (res.hurt) toast("The checks failed. The team loses one trust point.", "bad");
                else toast("Not yet. Look at the failed checks.", "bad");
                return res;
              }) }, ui.busy ? "Running…" : "Run checks")));
          li.append(reportEl(ui.reports[m.id]));
        }
      }
      list.append(li);
    });
    panel.append(list);
    return panel;
  }

  function hintsPanel(m) {
    const p = h("section", { class: "card hints" }, h("h2", { class: "card-title" }, "Ask a senior"),
      h("p", { class: "muted small" }, "Buy a senior engineer a coffee and they'll give you a hint. Each hint also takes one star from your review (you always keep at least one). Try on your own first!"));
    const next = m.hints.findIndex((x) => x.text == null);
    m.hints.forEach((hint, i) => {
      if (hint.text != null) {
        p.append(h("div", { class: "hint open" }, h("p", { class: "hint-num" }, "Hint " + (i + 1)), md(hint.text)));
      } else if (i === next) {
        const poor = G.player.coffee < hint.cost && m.status !== "done";
        p.append(h("div", { class: "hint" },
          h("button", { class: "btn", type: "button", disabled: ui.busy || poor || null,
            onclick: () => act(() => api("/api/missions/" + m.id + "/hint", { index: i })) },
          "Hint " + (i + 1) + " · " + hint.cost + " ☕"),
          poor ? h("span", { class: "muted small" }, " Not enough coffee.") : null));
      } else {
        p.append(h("p", { class: "hint locked muted small" }, "Hint " + (i + 1) + " · open the hint before it first"));
      }
    });
    return p;
  }

  // ------------------------------------------------------------ daily review
  const rv = { order: {}, last: null };
  const BOX_LABELS = ["New", "1 day", "3 days", "7 days", "14 days", "30 days"];

  function shuffled(cid, n) {
    if (!rv.order[cid]) {
      const a = Array.from({ length: n }, (_, i) => i);
      for (let i = a.length - 1; i > 0; i--) { const j = Math.floor(Math.random() * (i + 1)); [a[i], a[j]] = [a[j], a[i]]; }
      rv.order[cid] = a;
    }
    return rv.order[cid];
  }

  const tasksText = (n) => n + (n === 1 ? " task" : " tasks");
  const fmtDateTime = (iso) => new Date(iso).toLocaleString("en-GB", { day: "numeric", month: "long", hour: "2-digit", minute: "2-digit" });

  function fmtDate(iso) {
    const d = new Date(iso + "T12:00:00");
    const days = Math.round((d - new Date(new Date().toDateString() + " 12:00:00")) / 86400000);
    if (days <= 0) return "today";
    if (days === 1) return "tomorrow";
    return "in " + days + " days (" + d.toLocaleDateString(undefined, { weekday: "short", day: "numeric", month: "short" }) + ")";
  }

  function showReviewDone(res) {
    const s = res.session;
    const parts = [
      h("div", { class: "reward-icon", "aria-hidden": "true" }, "🔥"),
      h("p", { class: "eyebrow" }, "Daily review done"),
      h("h2", { class: "reward-title" }, s.streak + "-day streak"),
      h("p", { class: "muted" }, s.right + " right, " + s.wrong + " to practise again tomorrow."),
      h("div", { class: "gains" },
        h("span", { class: "gain xp" }, "+" + s.xp + " XP"),
        h("span", { class: "gain coffee" }, "+" + s.coffee + " ☕")),
    ];
    if (s.wrong === 0) parts.push(h("p", { class: "small muted" }, "Perfect review: one extra coffee for you."));
    if (s.freezes_used) parts.push(h("p", { class: "small muted" }, "🧊 " + s.freezes_used + " streak freeze" + (s.freezes_used > 1 ? "s" : "") + " saved your streak."));
    if (res.rank_up) parts.push(h("div", { class: "promo" }, h("strong", null, "Promotion! 🎊"), h("span", null, "You're now a " + res.rank_up + ".")));
    const extras = (res.achievements || []).map((a) => h("li", null, "🏆 Badge: " + a.name + " · " + a.desc));
    if (extras.length) parts.push(h("ul", { class: "reward-extras" }, extras));
    parts.push(h("div", { class: "modal-actions" },
      h("button", { class: "btn primary", type: "button", onclick: () => { closeModal(); location.hash = "#/roadmap"; } }, "Back to work →")));
    openModal(parts);
    confetti(false);
  }

  function reviewCardEl(card, answered) {
    const order = shuffled(card.id, card.options.length);
    const res = answered && answered.res;
    const box = h("div", { class: "card review-card" + (res ? (res.correct ? " is-right" : " is-wrong") : "") });
    box.append(h("div", { class: "review-meta" },
      card.interview ? h("span", { class: "pill t-sql" }, "🎤 Interview question") : null,
      h("span", { class: "muted small" }, "From task " + card.mission + " · " + card.mission_title)));
    box.append(h("p", { class: "q-text" }, mdInline(card.q)));
    const opts = h("div", { class: "options" });
    order.forEach((oi, pos) => {
      let cls = "option";
      if (res) {
        if (oi === res.answer) cls += " correct";
        else if (oi === answered.choice) cls += " wrong";
      }
      opts.append(h("button", {
        class: cls, type: "button", disabled: !!res || ui.busy || null,
        onclick: () => act(async () => {
          const r = await api("/api/review/answer", { card: card.id, choice: oi });
          rv.last = { card, choice: oi, res: r };
          return r;
        }),
      }, h("span", { class: "opt-key" }, "ABCDEF"[pos]), mdInline(card.options[oi])));
    });
    box.append(opts);
    if (res) {
      box.append(h("p", { class: res.correct ? "explain" : "nudge" },
        res.correct ? "✓ Right! +" + res.xp + " XP. " : "✕ Not quite. ", mdInline(res.explain)));
      box.append(h("p", { class: "muted small" }, res.correct
        ? "This card moves up to box " + res.box + ". You'll see it again in " + res.next_days + " days."
        : "Back to box 1: you'll see it again tomorrow. Mistakes are how memory gets stronger."));
      const finish = !!res.session;
      box.append(h("div", { class: "row-actions" },
        h("button", { class: "btn primary big", type: "button", "data-autofocus": "1", onclick: () => {
          rv.last = null;
          if (finish) showReviewDone(res);
          render();
        } }, finish ? "Finish review" : "Next card →")));
    }
    return box;
  }

  function viewReview() {
    const R = G.review;
    const v = h("div", { class: "view" });
    v.append(h("header", { class: "page-head" },
      h("p", { class: "eyebrow" }, "Spaced repetition · up to " + R.per_day + " cards a day"),
      h("h1", null, "Daily review"),
      h("p", { class: "lede" }, "Short questions about what you've already learned. Cards you know come back less and less often. Cards you miss come back tomorrow. A few minutes a day is how ideas stay in your head, and how you get ready for interviews.")));

    v.append(h("section", { class: "review-stats" },
      h("div", { class: "card stat" }, h("span", { class: "stat-num" }, "🔥 " + R.streak), h("span", { class: "stat-label" }, "day streak · best " + R.best)),
      h("div", { class: "card stat" }, h("span", { class: "stat-num" }, "🧊 " + R.freezes + "/" + R.max_freezes),
        h("span", { class: "stat-label" }, "streak freezes: each one saves your streak for a missed day"),
        R.freezes < R.max_freezes ? h("button", { class: "btn small-btn", type: "button", disabled: G.player.coffee < R.freeze_cost || ui.busy || null,
          onclick: () => act(async () => { const r = await api("/api/review/freeze", {}); toast("Streak freeze ready 🧊", "good"); return r; }) },
          "Buy one · " + R.freeze_cost + " ☕") : null),
      h("div", { class: "card stat" }, h("span", { class: "stat-num" }, R.mastered + "/" + R.unlocked), h("span", { class: "stat-label" }, "cards mastered")),
      h("div", { class: "card stat" }, h("span", { class: "stat-num" }, "🎤 " + R.interview_ready + "/" + R.interview_total), h("span", { class: "stat-label" }, "interview questions you know well")),
      h("div", { class: "card stat" }, h("span", { class: "stat-num" }, R.unlocked + "/" + R.total), h("span", { class: "stat-label" }, "cards unlocked"))));

    if (rv.last) {
      v.append(reviewCardEl(rv.last.card, rv.last));
    } else if (R.queue.length) {
      const done = R.today.right + R.today.wrong;
      v.append(h("div", { class: "review-progress" },
        h("span", { class: "muted small" }, "Card " + (done + 1) + " of " + (done + R.queue.length) + " today"),
        h("span", { class: "bar" }, h("span", { style: "width:" + Math.round(done / (done + R.queue.length) * 100) + "%" }))));
      v.append(reviewCardEl(R.queue[0], null));
    } else if (!R.unlocked) {
      v.append(h("div", { class: "card empty-state" }, h("p", null, "Your first cards unlock when you finish a task. Start with ", h("a", { href: "#/roadmap" }, "the roadmap"), ".")));
    } else {
      v.append(h("div", { class: "card review-done" },
        h("p", { class: "reward-icon", "aria-hidden": "true" }, R.done_today ? "✅" : "🌙"),
        h("h2", null, R.done_today ? "You're done for today" : "Nothing to review today"),
        h("p", { class: "muted" }, (R.done_today ? R.today.right + " right, " + R.today.wrong + " to practise again. " : "") +
          (R.next_due ? "Next cards: " + fmtDate(R.next_due) + "." : "Finish more tasks to unlock new cards.")),
        h("a", { class: "btn", href: "#/roadmap" }, "Back to work →")));
    }

    v.append(h("section", { class: "card" }, h("h2", { class: "card-title" }, "Your memory boxes"),
      h("p", { class: "muted small" }, "Every right answer moves a card one box to the right, so you see it less often. A wrong answer sends it back to the first box."),
      h("div", { class: "boxes" }, R.boxes.map((n, i) => h("div", { class: "mbox" + (i >= 4 ? " mastered" : "") },
        h("span", { class: "mbox-n" }, String(n)), h("span", { class: "mbox-l" }, BOX_LABELS[i]))))));
    return v;
  }

  // ------------------------------------------------------------ on call
  const DIFF = { 1: "Easy", 2: "Medium", 3: "Hard" };

  function viewOncall() {
    const O = G.oncall;
    const v = h("div", { class: "view" });
    v.append(h("header", { class: "page-head" },
      h("p", { class: "eyebrow" }, "📟 #alerts · one alert a day · " + O.solved + " of " + O.total + " solved"),
      h("h1", null, "On call"),
      h("p", { class: "lede" }, "Real data engineers spend part of their week on call: something breaks, and they find out why. Every day you get up to three alerts. Take one, read the code, find the bug. You get one answer, so think first.")));

    if (!O.unlocked) {
      v.append(h("div", { class: "card empty-state" }, h("p", null, "No alerts for you yet. They unlock as you finish tasks in Level 1.")));
      return v;
    }
    if (!O.picked) {
      if (!O.offered.length) {
        v.append(h("div", { class: "card empty-state" }, h("p", null, "🎉 You've solved every alert you've unlocked so far. Finish more tasks for new ones.")));
        return v;
      }
      v.append(h("h2", { class: "section-title" }, "Today's alerts: choose one"));
      v.append(h("div", { class: "alerts" }, O.offered.map((a) => {
        const npc = G.npcs[a.npc] || {};
        return h("button", { type: "button", class: "card alert d" + a.difficulty, disabled: ui.busy || null,
          onclick: () => act(() => api("/api/oncall/pick", { id: a.id })) },
          h("span", { class: "alert-top" }, h("span", { class: "sev-chip" }, DIFF[a.difficulty]), h("span", { class: "muted small" }, "+" + a.xp + " XP · +1 ☕")),
          h("span", { class: "alert-title" }, a.title),
          h("span", { class: "alert-from" }, avatar(npc), h("span", { class: "muted small" }, "from " + (npc.name || ""))));
      })));
      return v;
    }

    const a = O.picked;
    const npc = G.npcs[a.npc] || {};
    const res = a.result;
    const order = shuffled("oc:" + a.id, a.options.length);
    const card = h("section", { class: "card review-card d" + a.difficulty + (res ? (res.correct ? " is-right" : " is-wrong") : "") },
      h("div", { class: "review-meta" }, h("span", { class: "sev-chip" }, DIFF[a.difficulty]), avatar(npc),
        h("span", null, h("strong", null, a.title), h("span", { class: "muted small" }, " · from " + npc.name))),
      md(a.text));
    const opts = h("div", { class: "options" });
    order.forEach((oi, pos) => {
      let cls = "option";
      if (res) { if (oi === res.answer) cls += " correct"; else if (oi === res.choice) cls += " wrong"; }
      opts.append(h("button", { type: "button", class: cls, disabled: !!res || ui.busy || null,
        onclick: () => act(async () => {
          const r = await api("/api/oncall/answer", { id: a.id, choice: oi });
          toast(r.correct ? "Fixed! +" + r.xp + " XP, +1 ☕" : "Not this time. Read the explanation, the alert can come back another day.", r.correct ? "good" : "bad");
          if (r.rank_up) toast("Promotion! You're now a " + r.rank_up + ".", "good");
          return r;
        }) }, h("span", { class: "opt-key" }, "ABCDEF"[pos]), mdInline(a.options[oi])));
    });
    card.append(opts);
    if (res) {
      card.append(h("p", { class: res.correct ? "explain" : "nudge" }, res.correct ? "✓ " : "✕ ", mdInline(res.explain)));
      card.append(h("p", { class: "muted small" }, "That's today's alert. New alerts tomorrow."));
    }
    v.append(card);
    return v;
  }

  // ------------------------------------------------------------ mock interview
  const iv = { qs: null, i: 0, results: [], left: 0, timer: null, done: null, last: null };

  function stopTimer() { if (iv.timer) { clearInterval(iv.timer); iv.timer = null; } }
  function startTimer() {
    stopTimer();
    iv.left = iv.seconds;
    iv.timer = setInterval(() => {
      iv.left--;
      const bar = $("#iv-time");
      if (bar) { bar.style.width = Math.max(0, iv.left / iv.seconds * 100) + "%"; $("#iv-left").textContent = Math.max(0, iv.left) + " s"; }
      if (iv.left <= 0) { stopTimer(); answerIv(-1); }
    }, 1000);
  }
  async function answerIv(choice) {
    const q = iv.qs[iv.i];
    stopTimer();
    try {
      const r = await api("/api/interview/answer", { card: q.id, choice });
      iv.last = { q, choice, r };
      iv.results.push(r.correct);
    } catch (e) { toast(e.message, "bad"); }
    render();
  }
  async function nextIv() {
    iv.last = null;
    iv.i++;
    if (iv.i >= iv.qs.length) {
      iv.done = await api("/api/interview/finish", {});
      iv.qs = null;
      G = await api("/api/game");
    } else startTimer();
    render();
  }

  function viewInterview() {
    const v = h("div", { class: "view" });
    v.append(h("header", { class: "page-head" },
      h("p", { class: "eyebrow" }, "🎤 Practice · doesn't change your review cards"),
      h("h1", null, "Mock interview"),
      h("p", { class: "lede" }, "A hiring manager asks " + 6 + " questions about ideas you've already learned, interview questions first. You have 45 seconds for each one, like a real conversation: no time to look things up.")));
    if (iv.qs) {
      const q = iv.qs[iv.i];
      const last = iv.last;
      const card = h("section", { class: "card review-card" + (last ? (last.r.correct ? " is-right" : " is-wrong") : "") });
      card.append(h("div", { class: "review-meta" },
        h("span", { class: "muted small" }, "Question " + (iv.i + 1) + " of " + iv.qs.length),
        q.interview ? h("span", { class: "pill t-sql" }, "🎤 Interview question") : null,
        last ? null : h("span", { class: "iv-left", id: "iv-left" }, iv.left + " s")));
      if (!last) card.append(h("span", { class: "bar iv-bar" }, h("span", { id: "iv-time", style: "width:" + (iv.left / iv.seconds * 100) + "%" })));
      card.append(h("p", { class: "q-text" }, mdInline(q.q)));
      const order = shuffled("iv:" + q.id + ":" + iv.runId, q.options.length);
      const opts = h("div", { class: "options" });
      order.forEach((oi, pos) => {
        let cls = "option";
        if (last) { if (oi === last.r.answer) cls += " correct"; else if (oi === last.choice) cls += " wrong"; }
        opts.append(h("button", { type: "button", class: cls, disabled: !!last || null, onclick: () => answerIv(oi) },
          h("span", { class: "opt-key" }, "ABCDEF"[pos]), mdInline(q.options[oi])));
      });
      card.append(opts);
      if (last) {
        card.append(h("p", { class: last.r.correct ? "explain" : "nudge" },
          last.choice === -1 ? "⏱ Time's up. " : last.r.correct ? "✓ " : "✕ ", mdInline(last.r.explain)));
        card.append(h("div", { class: "row-actions" }, h("button", { class: "btn primary big", type: "button", "data-autofocus": "1", onclick: nextIv },
          iv.i + 1 < iv.qs.length ? "Next question →" : "See the result")));
      }
      v.append(card);
      return v;
    }
    if (iv.done) {
      const d = iv.done;
      v.append(h("section", { class: "card review-done" },
        h("p", { class: "reward-icon", "aria-hidden": "true" }, d.right === d.total ? "🎉" : d.right / d.total >= 0.7 ? "🙂" : "📚"),
        h("h2", null, d.right + " of " + d.total + " right"),
        h("p", null, d.verdict),
        h("p", { class: "muted small" }, (d.new_best ? "New personal best! " : "") + (d.coffee ? "+1 ☕ for a strong interview today." : "")),
        h("div", { class: "row-actions" },
          h("button", { class: "btn primary", type: "button", onclick: startInterview }, "Try another interview"),
          h("a", { class: "btn", href: "#/review" }, "Daily review"))));
      return v;
    }
    const I = G.interview;
    v.append(h("section", { class: "card review-done" },
      h("p", { class: "reward-icon", "aria-hidden": "true" }, "🎤"),
      h("h2", null, "Ready when you are"),
      h("p", { class: "muted" }, I.runs ? "Best so far: " + I.best + " of " + I.best_total + " · " + I.runs + " interview" + (I.runs > 1 ? "s" : "") + " done" : "Your first interview. Breathe, and read each question twice."),
      h("button", { class: "btn primary big", type: "button", disabled: G.review.unlocked < 4 || null, onclick: startInterview }, "Start the interview"),
      G.review.unlocked < 4 ? h("p", { class: "muted small" }, "Finish a few more tasks first: you need at least 4 review cards.") : null));
    return v;
  }

  async function startInterview() {
    try {
      const r = await api("/api/interview/start", {});
      Object.assign(iv, { qs: r.questions, seconds: r.seconds, i: 0, results: [], done: null, last: null, runId: Date.now() });
      startTimer();
      render();
    } catch (e) { toast(e.message, "bad"); }
  }

  // A web of the seven skills. Each axis fills as you earn XP in that skill.
  function skillRadar(skills, max) {
    const keys = Object.keys(skills);
    const n = keys.length, cx = 150, cy = 140, R = 100;
    const pt = (i, f) => {
      const a = -Math.PI / 2 + (i * 2 * Math.PI) / n;
      return [cx + Math.cos(a) * R * f, cy + Math.sin(a) * R * f];
    };
    const poly = (f) => keys.map((_, i) => pt(i, typeof f === "function" ? f(i) : f).map((v) => v.toFixed(1)).join(",")).join(" ");
    let s = '<svg viewBox="-45 0 390 280" class="radar" role="img" aria-label="Skill radar">';
    for (const f of [0.25, 0.5, 0.75, 1]) s += '<polygon class="radar-grid" points="' + poly(f) + '"/>';
    keys.forEach((_, i) => { const [x, y] = pt(i, 1); s += '<line class="radar-grid" x1="' + cx + '" y1="' + cy + '" x2="' + x.toFixed(1) + '" y2="' + y.toFixed(1) + '"/>'; });
    s += '<polygon class="radar-shape" points="' + poly((i) => Math.max(0.04, skills[keys[i]] / max)) + '"/>';
    keys.forEach((k, i) => {
      const [x, y] = pt(i, 1.2);
      const anchor = Math.abs(x - cx) < 10 ? "middle" : x < cx ? "end" : "start";
      s += '<text class="radar-label" x="' + x.toFixed(1) + '" y="' + (y + 4).toFixed(1) + '" text-anchor="' + anchor + '">' + k + "</text>";
    });
    return h("div", { class: "radar-box", html: s + "</svg>" });
  }

  // ------------------------------------------------------------ help: setup doctor + frequent problems
  const doc = { busy: false, result: null };

  async function runDoctor() {
    doc.busy = true;
    render();
    try { doc.result = await api("/api/doctor"); } catch (e) { toast(e.message, "bad"); }
    doc.busy = false;
    render();
  }

  // Does this entry answer the text? 2: it knows the pasted error. 1: it has all the typed words. 0: no.
  let helpQuery = "";
  function helpHit(entry, text) {
    if (!text) return 1;
    if ((entry.e || []).some((e) => new RegExp(e, "i").test(text))) return 2;
    const all = (entry.q + " " + entry.a).toLowerCase();
    return text.toLowerCase().split(" ").every((w) => all.includes(w)) ? 1 : 0;
  }

  function faqCard() {
    const none = h("p", { class: "muted", hidden: true }, "Nothing here matches. Try the last lines of the error, or only one or two words of it.");
    const groups = (window.HELP_FAQ || []).map((g) => {
      const items = g.items.map((f) => ({ f, el: h("details", null, h("summary", null, mdInline(f.q)), md(f.a)) }));
      return { items, el: h("section", { class: "faq-group" }, h("h3", { class: "eyebrow" }, g.group), h("div", { class: "faq" }, items.map((x) => x.el))) };
    });
    // Filter in place, so typing doesn't re-render the page or lose focus.
    const filter = () => {
      const text = helpQuery.replace(/\s+/g, " ").trim();
      const hits = groups.map((g) => g.items.map((x) => helpHit(x.f, text)));
      const best = Math.max(...hits.flat());   // an error we know: show only its answers, already open
      groups.forEach((g, i) => {
        g.items.forEach((x, k) => {
          const show = best > 0 && hits[i][k] === best;
          x.el.hidden = !show;
          if (best === 2) x.el.open = show;
        });
        g.el.hidden = g.items.every((x) => x.el.hidden);
      });
      none.hidden = best > 0;
    };
    const search = h("textarea", { class: "wiki-search help-search", rows: 2, placeholder: "Paste the whole error message here, or type a word like airflow",
      "aria-label": "Search the frequent problems", oninput: (e) => { helpQuery = e.target.value; filter(); } });
    search.value = helpQuery;
    filter();
    return h("section", { class: "card" }, h("h2", { class: "card-title" }, "Frequent problems"), search, none, groups.map((g) => g.el));
  }

  function viewHelp() {
    const v = h("div", { class: "view" });
    v.append(h("header", { class: "page-head" },
      h("p", { class: "eyebrow" }, "Help"),
      h("h1", null, "Stuck? Let's find out why"),
      h("p", { class: "lede" }, "Do you have an error message? Paste it below, and see if we know it. In the first levels, most problems come from the setup: Docker, the .env file or the database login. The setup doctor checks all of that on your computer, and tells you what to fix first. It only reads, like every check.")));
    const card = h("section", { class: "card doctor" },
      h("div", { class: "doctor-head" },
        h("span", { class: "today-icon" }, ICON("stethoscope")),
        h("div", null, h("h2", { class: "card-title" }, "Setup doctor"),
          h("p", { class: "muted small" }, doc.result ? doc.result.summary : "Takes a few seconds. Run it again after every fix.")),
        h("button", { class: "btn primary", type: "button", disabled: doc.busy || null, onclick: runDoctor },
          doc.busy ? "Checking…" : doc.result ? "Check again" : "Check my setup")));
    if (doc.result) {
      card.append(h("ul", { class: "doctor-list" }, doc.result.items.map((it) =>
        h("li", { class: it.ok === true ? "ok" : it.ok === false ? "bad" : "skip" },
          h("span", { class: "mark", "aria-hidden": "true" }, it.ok === true ? "✓" : it.ok === false ? "✕" : "–"),
          h("span", { class: "r-text" },
            h("span", { class: "r-label" }, mdInline(it.name)),
            it.detail ? h("span", { class: "r-detail" }, mdInline(it.detail)) : null,
            it.fix ? h("span", { class: "doctor-fix" }, h("strong", null, "Fix: "), mdInline(it.fix)) : null)))));
    }
    v.append(card);
    v.append(faqCard());
    v.append(h("section", { class: "card" }, h("h2", { class: "card-title" }, "New here?"),
      h("p", { class: "muted small" }, "A one-minute tour of how Data Shift works."),
      h("div", { class: "row-actions" }, h("button", { class: "btn", type: "button", onclick: () => showWelcome(0) }, "Show the welcome tour"))));
    return v;
  }

  // ------------------------------------------------------------ first-run welcome tour
  const WELCOME = [
    { icon: "building", title: "Welcome to Playline", text: "You've just joined the data team of **Playline**, a young online sportsbook and casino, as a **data intern**. Over 8 levels, the company grows from 5,000 to a million players, and you grow with it, all the way to **Head of Data**." },
    { icon: "wrench", title: "Real work, in real tools", text: "Your colleagues send you tasks in chat. You do them on your own computer, in **VS Code, the terminal, Docker, Postgres, DBeaver and DuckDB**. Then you press **Run checks**: the game looks at your real files and database, and tells you what's right and what to fix." },
    { icon: "star", title: "XP, stars and coffee", text: "Every task gives **XP**, and XP gives you new job titles. Your review score is 1 to 3 **stars**. Stuck? Spend **coffee ☕** to ask a senior for a hint, but each hint costs a star. Try on your own first." },
    { icon: "refresh", title: "Five minutes a day", text: "**Daily review** brings back what you learned, just before you'd forget it. **On call** gives you one short bug to find each day. Both keep your **streak** alive. When something doesn't work, the **Help** page checks your setup for you." },
  ];

  function showWelcome(i) {
    const s = WELCOME[i];
    const last = i === WELCOME.length - 1;
    openModal([
      h("div", { class: "welcome-icon" }, ICON(s.icon)),
      h("p", { class: "eyebrow" }, (i + 1) + " of " + WELCOME.length),
      h("h2", { class: "reward-title" }, s.title),
      md(s.text, "welcome-text"),
      h("div", { class: "welcome-dots" }, WELCOME.map((_, k) => h("span", { class: k === i ? "on" : "" }))),
      h("div", { class: "modal-actions" },
        i > 0 ? h("button", { class: "btn", type: "button", onclick: () => showWelcome(i - 1) }, "Back") : null,
        h("button", { class: "btn primary", type: "button", onclick: () => {
          if (last) { localStorage.setItem("pl-welcome", "1"); closeModal(); location.hash = "#/roadmap"; } else showWelcome(i + 1);
        } }, last ? "Start working" : "Next")),
    ]);
  }

  // ------------------------------------------------------------ knowledge base / career
  let wikiQuery = "";
  function viewWiki() {
    const open = G.codex.filter((c) => c.text);
    const grid = h("div", { class: "wiki" });
    const empty = h("p", { class: "muted", hidden: true }, "No article matches. Try a shorter word.");
    const cards = G.codex.map((c) => {
      const el = c.text
        ? h("article", { class: "card article" }, h("p", { class: "eyebrow" }, "From task " + c.mission), h("h2", null, c.title), md(c.text))
        : h("article", { class: "card article locked" }, h("p", { class: "eyebrow" }, ICON("lock"), " Locked"), h("h2", null, c.title),
          h("p", { class: "muted small" }, "Finish ", h("a", { href: "#/task/" + c.mission }, c.mission + " " + c.mission_title), " to unlock it."));
      return { el, text: (c.title + " " + (c.text || "")).toLowerCase() };
    });
    cards.forEach((c) => grid.append(c.el));
    // Filter in place, so typing doesn't re-render the page or lose focus.
    const filter = () => {
      const words = wikiQuery.toLowerCase().split(/\s+/).filter(Boolean);
      let shown = 0;
      for (const c of cards) {
        const hit = words.every((w) => c.text.includes(w));
        c.el.hidden = !hit;
        shown += hit;
      }
      empty.hidden = shown > 0;
    };
    const search = h("input", { type: "search", class: "wiki-search", placeholder: "Search: watermark, fan-out, star schema…", value: wikiQuery,
      "aria-label": "Search the knowledge base", oninput: (e) => { wikiQuery = e.target.value; filter(); } });
    filter();
    return h("div", { class: "view" },
      h("header", { class: "page-head" },
        h("p", { class: "eyebrow" }, open.length + " of " + G.codex.length + " articles"),
        h("h1", null, "Knowledge base"),
        h("p", { class: "lede" }, "Short summaries of everything you've learned. Great for revision before an interview.")),
      search, empty, grid);
  }

  function viewCareer() {
    const p = G.player;
    const maxSkill = Math.max(100, ...Object.values(p.skills));
    return h("div", { class: "view" },
      h("header", { class: "page-head" },
        h("p", { class: "eyebrow" }, p.titles.length ? "Titles: " + p.titles.join(", ") : "Your career at Playline"),
        h("h1", null, p.rank.name),
        h("p", { class: "lede" }, p.xp + " XP · " + p.stars + " stars · " + p.missions_done + " of " + p.missions_total + " tasks done")),
      h("section", { class: "card" }, h("h2", { class: "card-title" }, "Career ladder"),
        h("ol", { class: "ladder" }, p.ranks.map((r) => h("li", { class: p.rank.name === r.name ? "current" : p.xp >= r.xp ? "reached" : "" },
          h("span", null, r.name), h("span", { class: "muted small" }, r.xp + " XP"))))),
      h("section", { class: "card" }, h("h2", { class: "card-title" }, "Your portfolio"),
        h("p", { class: "muted small" }, "The game writes ", h("code", null, "PORTFOLIO.md"), " in your project folder: what you built, with links to your own code. Commit it with your work, and anyone who opens your GitHub repo can see it."),
        h("div", { class: "row-actions" },
          h("button", { class: "btn primary", type: "button", disabled: ui.busy || null, onclick: () => act(async () => {
            const r = await api("/api/portfolio", {});
            openModal([h("p", { class: "eyebrow" }, "Saved to " + r.path), h("div", { class: "portfolio-preview" }, md(r.text)),
              h("div", { class: "modal-actions" }, h("button", { class: "btn primary", type: "button", onclick: closeModal }, "Close"))]);
            return null;
          }) }, G.portfolio_exists ? "Update PORTFOLIO.md" : "Write PORTFOLIO.md"))),
      h("section", { class: "card" }, h("h2", { class: "card-title" }, "Interview readiness"),
        h("p", { class: "muted small" }, "Review cards marked 🎤 are typical questions from junior data engineer interviews. A card counts as known once it's in box 3 or higher in your ", h("a", { href: "#/review" }, "daily review"), "."),
        h("div", { class: "ready-row" },
          h("span", { class: "bar" }, h("span", { style: "width:" + Math.round(G.review.interview_ready / Math.max(1, G.review.interview_total) * 100) + "%" })),
          h("span", { class: "small" }, G.review.interview_ready + " of " + G.review.interview_total + " known")),
        h("div", { class: "row-actions" }, h("a", { class: "btn", href: "#/interview" }, "🎤 Practise a mock interview"))),
      h("section", { class: "card skills-card" }, h("h2", { class: "card-title" }, "Skills"),
        h("div", { class: "skills-wrap" }, skillRadar(p.skills, maxSkill),
          h("ul", { class: "skills" }, Object.entries(p.skills).map(([k, v]) =>
            h("li", null, h("span", null, k), h("span", { class: "bar" }, h("span", { style: "width:" + Math.round(v / maxSkill * 100) + "%" })), h("span", { class: "muted small num" }, v + " XP")))))),
      h("section", { class: "card" }, h("h2", { class: "card-title" }, "Badges"),
        h("ul", { class: "badges" }, p.achievements.map((a) => h("li", { class: a.on ? "on" : "" },
          h("span", { class: "badge-icon", "aria-hidden": "true" }, a.on ? "🏆" : "🔒"),
          h("span", null, h("strong", null, a.name), h("span", { class: "muted small" }, a.desc)))))),
      h("section", { class: "card" }, h("h2", { class: "card-title" }, "Start again"),
        h("p", { class: "muted small" }, "Takes the game back to day one. Your progress is backed up first, so you can bring it back here. Your code and your database stay as they are."),
        G.backup ? h("p", { class: "small", style: "margin: 10px 0" }, "Newest backup: " + tasksText(G.backup.tasks) + ", " + G.backup.xp + " XP, saved " + fmtDateTime(G.backup.at) + ".") : null,
        h("div", { class: "row-actions" },
          G.backup ? h("button", { class: "btn" + (p.missions_done ? "" : " primary"), type: "button", onclick: async () => {
            if (!confirm("Bring back " + tasksText(G.backup.tasks) + " from " + fmtDateTime(G.backup.at) + "? The progress you have now will be backed up in its place.")) return;
            try {
              const r = await api("/api/restore", {});
              rv.last = null;
              await refresh();
              toast("Your progress is back: " + tasksText(r.tasks) + " done.", "good");
            } catch (e) { toast(e.message, "bad"); }
          } }, "Bring my progress back") : null,
          h("button", { class: "btn", type: "button", onclick: async () => {
            if (!confirm("Start again from day one? Your progress is backed up first, so you can bring it back on this page.")) return;
            try {
              await api("/api/reset", {});
              Object.keys(localStorage).filter((k) => k.startsWith("pl-seen-")).forEach((k) => localStorage.removeItem(k));
              rv.last = null;
              location.hash = "#/roadmap";
              await refresh();
              toast("The game starts again from day one. Changed your mind? Open the Career page.");
            } catch (e) { toast(e.message, "bad"); }
          } }, "Reset progress"))));
  }

  // ------------------------------------------------------------ router
  let renderedRoute = null;
  function parseRoute() {
    const parts = (location.hash || "#/roadmap").slice(2).split("/");
    return { view: parts[0] || "roadmap", arg: decodeURIComponent(parts.slice(1).join("/")) };
  }

  function render() {
    if (!G) return;
    renderMe();
    const r = parseRoute();
    document.querySelectorAll(".nav a").forEach((a) => a.classList.toggle("active",
      a.dataset.tab === r.view || (a.dataset.tab === "roadmap" && (r.view === "level" || r.view === "task"))));
    let v;
    if (r.view === "level") v = viewLevel(r.arg);
    else if (r.view === "task") v = viewTask(r.arg);
    else if (r.view === "wiki") v = viewWiki();
    else if (r.view === "review") v = viewReview();
    else if (r.view === "oncall") v = viewOncall();
    else if (r.view === "interview") v = viewInterview();
    else if (r.view === "help") v = viewHelp();
    else if (r.view === "career") v = viewCareer();
    else v = viewRoadmap();
    if (location.hash !== renderedRoute) { v.classList.add("enter"); renderedRoute = location.hash; }
    const hadFocus = document.activeElement && document.activeElement.getAttribute("data-autofocus");
    $("#app").replaceChildren(v);
    const af = $("#app").querySelector("[data-autofocus]");
    if (af && hadFocus) af.focus({ preventScroll: true });
  }

  let lastHash = location.hash;
  window.addEventListener("hashchange", () => {
    if (location.hash !== lastHash) { window.scrollTo(0, 0); lastHash = location.hash; }
    render();
  });

  refresh().then(() => {
    // First visit: a one-minute tour. Players who already finished tasks have clearly found their way.
    if (!localStorage.getItem("pl-welcome") && G.player.missions_done === 0) showWelcome(0);
  }).catch((e) => {
    $("#app").replaceChildren(h("div", { class: "view" }, h("h1", null, "Can't reach the game server"),
      h("p", null, e.message), h("p", { class: "muted" }, "Start it from the project folder with: python -m datashift")));
  });
})();
