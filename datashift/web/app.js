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
  const md = (src, cls) => GUIDE.dress(h("div", { class: "md" + (cls ? " " + cls : ""), html: MD.render(src) }));
  const mdInline = (src) => h("span", { html: MD.inline(src) });
  const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
  const calm = () => matchMedia("(prefers-reduced-motion: reduce)").matches;
  const plural = (n, word) => n + " " + word + (n === 1 ? "" : "s");
  const tasksText = (n) => plural(n, "task");
  const num = (v) => Math.round(v).toLocaleString("en-GB");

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
    lore: { label: "Lesson", icon: "lesson" },
    field: { label: "Build", icon: "wrench" },
    sql: { label: "SQL", icon: "database" },
    puzzle: { label: "Puzzle", icon: "puzzle" },
    boss: { label: "Incident", icon: "siren" },
  };

  // ------------------------------------------------------------ small parts that many pages use
  const starSvg = (on, style) => '<svg class="star' + (on ? " on" : "") + '"' + (style ? ' style="' + style + '"' : "") +
    ' viewBox="0 0 24 24" aria-hidden="true"><path d="M12 1.8l3.05 6.2 6.85 1-4.95 4.8 1.15 6.8L12 17.4l-6.1 3.2 1.15-6.8L2.1 9l6.85-1z"/></svg>';
  const stars = (n, max = 3) => h("span", { class: "stars", role: "img", "aria-label": n + " of " + max + " stars",
    html: Array.from({ length: max }, (_, i) => starSvg(i < n)).join("") });
  const tile = (icon, cls) => h("span", { class: "tile" + (cls ? " " + cls : ""), "aria-hidden": "true" }, ICON(icon));
  const medal = (icon, cls) => h("span", { class: "medal" + (cls ? " " + cls : ""), "aria-hidden": "true" }, ICON(icon));
  const face = (who) => h("span", { class: "face", "aria-hidden": "true", html: ART.face(who) });
  const chip = (icon, text, cls) => h("span", { class: "chip" + (cls ? " " + cls : "") }, icon ? ICON(icon) : null, text);
  const mark = (ok) => h("span", { class: "mark", "aria-hidden": "true" }, ok === null ? "–" : ICON(ok ? "check" : "x"));
  const explainEl = (...kids) => h("p", { class: "explain" }, ICON("check"), h("span", null, kids));
  const nudgeEl = (icon, ...kids) => h("p", { class: "nudge" }, ICON(icon), h("span", null, kids));
  // One small window for each task of a level. It's lit when the task is done.
  const windows = (l, fresh) => h("span", { class: "wins", "aria-hidden": "true" },
    l.missions.map((m) => h("i", { class: (m.status === "locked" ? "" : m.status) + (m.id === fresh ? " fresh" : "") })));
  // The top of a page: a room of the building, with text on its left wall. Every level is a room, and so is every other page.
  const wallOf = (place) => (typeof place === "number" ? "lv" : "at-") + place;   // the class with the colour of its wall
  const roomTop = (place, text) => h("header", { class: "banner " + wallOf(place) },
    h("div", { class: "banner-art", "aria-hidden": "true", html: ART.room(place, "xMaxYMax meet") }), h("div", { class: "banner-text" }, text));
  const banner = (l, ...text) => roomTop(l.id, text);
  const pageHead = (place, title, lede, note) => roomTop(place,
    [h("h1", null, title), h("p", null, lede), note ? h("div", { class: "chips" }, chip(null, note)) : null]);
  // A button that asks before it does something you can't take back.
  function sureBtn(icon, text, sure, onclick) {
    const show = (asks) => { b.classList.toggle("danger", asks); b.classList.toggle("ghost", !asks); b.replaceChildren(ICON(icon), asks ? sure : text); };
    let asked = 0;
    const b = h("button", { class: "btn ghost", type: "button", onclick: () => {
      if (asked) { clearTimeout(asked); return onclick(); }
      show(true);
      asked = setTimeout(() => { asked = 0; show(false); }, 5000);
    } }, ICON(icon), text);
    return b;
  }
  async function copyText(text) {
    try { await navigator.clipboard.writeText(text); toast("Copied."); } catch (e) { toast("The browser didn't let the game copy that.", "bad"); }
  }
  const centerCard = (...kids) => h("section", { class: "card center-card" }, kids);
  // Your portrait, in a ring that closes as you come closer to the next job title.
  function ring(pct, from) {
    const LEN = 2 * Math.PI * 27;
    const at = (p) => (LEN * (1 - p / 100)).toFixed(1);
    const el = h("span", { class: "ring", role: "progressbar", "aria-valuemin": "0", "aria-valuemax": "100", "aria-valuenow": String(pct), "aria-label": "XP to the next job title",
      html: '<svg viewBox="0 0 60 60"><circle cx="30" cy="30" r="27"/><circle class="ring-on" cx="30" cy="30" r="27" stroke-dasharray="' + LEN.toFixed(1) + '" stroke-dashoffset="' + at(from == null ? pct : from) + '"/></svg>' });
    el.append(face("you"));
    if (from != null) requestAnimationFrame(() => requestAnimationFrame(() => { $(".ring-on", el).setAttribute("stroke-dashoffset", at(pct)); }));
    return el;
  }

  // ------------------------------------------------------------ state
  let G = null;
  const ui = {
    reports: {}, wrong: {}, nudges: {}, films: {},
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
  // A window on top of the page. Its picture and its buttons stay in place, and only the part between them scrolls.
  function openModal(parts, cls) {
    const m = $("#modal");
    if (m.hidden) modalReturn = document.activeElement;
    const some = (cls) => parts.filter((p) => p && p.classList.contains(cls));
    const art = some("modal-art"), foot = some("modal-actions");
    const card = h("div", { class: "modal-card" + (cls ? " " + cls : ""), role: "dialog", "aria-modal": "true" }, art,
      h("div", { class: "modal-body" }, parts.filter((p) => !art.includes(p) && !foot.includes(p))), foot);
    const title = $("h2", card);
    if (title) card.setAttribute("aria-label", title.textContent);
    m.replaceChildren(card);
    m.hidden = false;
    $(".shell").inert = true;   // the Tab key stays in the window
    const btn = $(".btn.primary", card) || $("button", card);
    if (btn) btn.focus({ preventScroll: true });
  }
  function closeModal() {
    $("#modal").hidden = true;
    $(".shell").inert = false;
    if (modalReturn && modalReturn.focus) modalReturn.focus();
  }
  document.addEventListener("keydown", (e) => { if (e.key === "Escape" && !$("#modal").hidden) closeModal(); });
  $("#modal").addEventListener("click", (e) => { if (e.target.id === "modal") closeModal(); });
  const roomArt = (place, wake) => h("div", { class: "modal-art " + wallOf(place) + (wake ? " wake" : ""), "aria-hidden": "true", html: ART.room(place) });
  const gainsEl = (xp, coffee) => h("div", { class: "gains" }, h("span", { class: "gain xp" }, "+" + xp + " XP"),
    coffee ? h("span", { class: "gain" }, ICON("coffee"), "+" + coffee + " coffee") : null);
  const promoEl = (name) => h("div", { class: "promo" }, ICON("trophy"), h("strong", null, "Promotion!"), h("span", { class: "promo-title" }, name),
    h("span", { class: "small muted" }, "New job title, same desk. Lena is very proud."));

  // A task is done: its window lights up, and when it was the last one, the whole room does.
  function showReward(r) {
    const f = findMission(r.mission);
    const incident = f && f.m.type === "boss";
    const parts = [];
    if (f) parts.push(roomArt(f.l.id, !!r.level_cleared), windows(f.l, r.mission));
    parts.push(h("div", null, h("p", { class: "eyebrow ok" }, r.level_cleared ? "Level " + f.l.id + " complete" : incident ? "Incident closed" : "Task complete"),
      h("h2", { class: "reward-title" }, r.level_cleared || r.title)));
    parts.push(h("div", { class: "reward-stars", role: "img", "aria-label": r.stars + " of 3 stars",
      html: [0, 1, 2].map((i) => starSvg(i < r.stars, "animation-delay:" + (0.2 + i * 0.18) + "s")).join("") }));
    parts.push(gainsEl(r.xp, r.coffee));
    if (r.rank_up) parts.push(promoEl(r.rank_up));
    if (r.shown) parts.push(h("p", { class: "muted" }, "You showed that you know this, so you don't need the guide."));
    const extras = [];
    if (r.minutes) extras.push(h("li", null, ICON("clock"), h("span", null, "You needed about ", h("strong", null, plan.mins(r.minutes)))));
    if (r.title_earned) extras.push(h("li", null, ICON("star"), h("span", null, "New title: ", h("strong", null, r.title_earned))));
    if (r.codex) extras.push(h("li", null, ICON("book"), h("span", null, "New article in the knowledge base: ", h("strong", null, r.codex))));
    for (const a of r.achievements || []) extras.push(h("li", null, ICON(MEDALS[a.id] || "trophy"), h("span", null, "Badge: ", h("strong", null, a.name), " · " + a.desc)));
    if (extras.length) parts.push(h("ul", { class: "reward-extras" }, extras));
    if (r.debrief && r.debrief.length) parts.push(h("div", { class: "chat compact" }, r.debrief.map(msgEl)));
    const actions = h("div", { class: "modal-actions" });
    actions.append(h("button", { class: "btn", type: "button", onclick: () => { closeModal(); location.hash = "#/roadmap"; } }, "Roadmap"));
    if (r.shown) actions.append(h("button", { class: "btn primary", type: "button", onclick: closeModal }, "What you'll need later", ICON("arrow")));    // it's on the page behind this window
    else if (r.next) actions.append(h("button", { class: "btn primary", type: "button", onclick: () => { closeModal(); location.hash = "#/task/" + r.next; } }, "Next task", ICON("arrow")));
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

  // ------------------------------------------------------------ celebrations
  function confetti(big) {
    if (calm()) return;
    const c = h("canvas", { class: "confetti", "aria-hidden": "true" });
    document.body.append(c);
    const ctx = c.getContext("2d");
    const W = (c.width = innerWidth), H = (c.height = innerHeight);
    const colors = ["#2fd08f", "#ffc95c", "#ff7d6b", "#7fabff", "#b79aff", "#48cbd8"];
    const parts = Array.from({ length: big ? 220 : 120 }, () => ({
      x: W / 2 + (Math.random() - 0.5) * 160, y: H * 0.35, vx: (Math.random() - 0.5) * (big ? 22 : 15), vy: -Math.random() * 14 - 4,
      s: 5 + Math.random() * 7, r: Math.random() * 6, vr: (Math.random() - 0.5) * 0.4, c: colors[(Math.random() * colors.length) | 0],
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
    const el = h("span", { class: "xp-float" }, "+" + n + " XP");
    $("#me").append(el);
    setTimeout(() => el.remove(), 1600);
  }

  // ------------------------------------------------------------ sidebar profile
  let shownXp = null;
  const rankPct = (r, xp) => r.next ? Math.max(0, Math.min(100, Math.round(((xp - r.floor) / (r.next.xp - r.floor)) * 100))) : 100;
  function renderMe() {
    const p = G.player;
    const r = p.rank;
    const gained = shownXp != null && p.xp > shownXp ? p.xp - shownXp : 0;
    const stat = (icon, text, title, cls) => h("span", { title, class: cls }, ICON(icon), text);
    $("#me").replaceChildren(
      h("a", { class: "me-top", href: "#/career", title: r.name + " · " + num(p.xp) + " XP" }, ring(rankPct(r, p.xp), gained ? rankPct(r, shownXp) : null),
        h("span", { class: "me-text" }, h("span", { class: "me-title" }, r.name), h("span", { class: "me-sub" }, num(p.xp) + " XP"))),
      h("p", { class: "me-next" }, r.next ? num(r.next.xp - p.xp) + " XP to " + r.next.name : "Top of the ladder"),
      h("div", { class: "me-stats" },
        stat("coffee", String(p.coffee), "Coffee: spend it to ask a senior for a hint"),
        stat("flame", String(G.review.streak), "Daily review streak", G.review.streak ? "hot" : ""),
        stat("star", p.stars + "/" + p.max_stars, "Stars from task reviews", "extra"),
        stat("check", p.missions_done + "/" + p.missions_total, "Tasks done", "extra")));
    if (gained) floatXp(gained);
    shownXp = p.xp;
    const due = G.review.queue.length;
    const count = $("#review-count");
    count.textContent = due ? String(due) : "";
    count.hidden = !due;
    const alert = $("#oncall-count");
    const waiting = G.oncall.offered.length > 0 && !G.oncall.done_today;
    alert.textContent = waiting ? "1" : "";
    alert.hidden = !waiting;
    const again = $("#live-count");
    again.textContent = G.live.due ? String(G.live.due) : "";
    again.hidden = !G.live.due;
  }

  // Colours: like the computer, always light or always dark. index.html sets it before the first paint.
  function setTheme(t) {
    if (t === "auto") { delete document.documentElement.dataset.theme; localStorage.removeItem("pl-theme"); }
    else { document.documentElement.dataset.theme = t; localStorage.setItem("pl-theme", t); }
    showTheme();
  }
  function showTheme() {
    const now = document.documentElement.dataset.theme || "auto";
    document.querySelectorAll("[data-theme-set]").forEach((b) => b.setAttribute("aria-pressed", String(b.dataset.themeSet === now)));
  }
  document.querySelectorAll("[data-theme-set]").forEach((b) => b.addEventListener("click", () => setTheme(b.dataset.themeSet)));
  showTheme();

  // ------------------------------------------------------------ chat
  const npcOf = (key) => G.npcs[key] || { name: key, role: "" };
  function msgEl(line) {
    const npc = npcOf(line.npc);
    if (line.npc === "system") return h("div", { class: "msg-system" }, h("span", null, line.text));
    return h("div", { class: "msg" }, face(line.npc),
      h("div", { class: "msg-body" },
        h("p", { class: "msg-head" }, h("strong", null, npc.name), h("span", null, npc.role)),
        h("div", { class: "msg-text" }, mdInline(line.text))));
  }

  // "Monday, 09:15 · #launch" at the start of a story becomes the top of the chat window. Other stories show who writes.
  const CHANNEL = /^(.+) · #(\S+)$/;
  const hasChannel = (story) => !!story.length && story[0].npc === "system" && CHANNEL.test(story[0].text);
  function channelEl(story) {
    if (hasChannel(story)) {
      const [, when, name] = story[0].text.match(CHANNEL);
      return h("div", { class: "channel" }, ICON("hash"), h("span", null, name), h("span", { class: "when" }, when));
    }
    const people = [...new Set(story.map((l) => l.npc).filter((n) => n !== "system"))].map((k) => npcOf(k).name);
    const names = people.length > 1 ? people.map((n) => n.split(" ")[0]).join(", ").replace(/, ([^,]+)$/, " and $1") : people[0];
    return h("div", { class: "channel" }, ICON("chat"), h("span", null, names));
  }

  function chatEl(m) {
    const all = m.story;
    const skip = m.status === "done" || isSeen(m.id);
    if (skip) reveal[m.id] = all.length;
    if (reveal[m.id] == null) reveal[m.id] = all[0] && all[0].npc === "system" ? 2 : 1;
    const n = Math.min(reveal[m.id], all.length);
    const from = hasChannel(all) ? 1 : 0;
    const chat = h("div", { class: "chat" }, all.slice(from, n).map((l, i) => {
      const el = msgEl(l);
      if (from + i === n - 1 && !skip) el.classList.add("appear");
      return el;
    }));
    const box = h("section", { class: "card chat-card" }, channelEl(all), chat);
    if (n < all.length) {
      if (ui.typing[m.id]) {
        chat.append(h("div", { class: "typing" }, face(all[n].npc), h("span", { class: "dots", "aria-label": npcOf(all[n].npc).name + " is typing" }, h("i"), h("i"), h("i"))));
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
    return hr < 5 ? "Working late" : hr < 12 ? "Good morning" : hr < 18 ? "Good afternoon" : "Good evening";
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
    if (calm()) { el.textContent = fmt(to); return; }
    const t0 = performance.now();
    const step = (t) => {
      const k = Math.min(1, (t - t0) / 900);
      el.textContent = fmt(to * (1 - Math.pow(1 - k, 3)));
      if (k < 1) requestAnimationFrame(step);
    };
    requestAnimationFrame(step);
  }

  const eur = (v) => (v < 0 ? "−€" : "€") + num(Math.abs(v));
  function ggrChart(days) {
    const date = (d, opts) => new Date(d.day + "T12:00:00").toLocaleDateString("en-GB", opts);
    return h("div", null,
      h("p", { class: "chart-head" }, h("strong", null, "GGR per day"), h("span", null, "Stakes minus payouts. Below zero, the players won more than they lost.")),
      CHART.bars({ name: "GGR per day for the last 30 days", fmt: eur, axis: eur, columns: ["Day (UTC)", "GGR", "Bets"],
        data: days.map((d) => ({ label: date(d, { weekday: "short", day: "numeric", month: "long" }), tick: date(d, { day: "numeric", month: "short" }), value: d.ggr, note: num(d.bets) + " bets" })) }));
  }

  function companyEl(animate) {
    const kpi = (label, value, fmt, hint) => {
      const el = h("span", { class: "kpi-num" }, value == null ? "–" : fmt(animate ? 0 : value));
      if (animate && value != null) countUp(el, value, fmt);
      return h("div", { class: "kpi" + (value == null ? " empty" : "") }, h("span", { class: "kpi-label" }, label), el, hint ? h("span", { class: "kpi-hint" }, hint) : null);
    };
    const c = CO || {};
    const built = (findMission("1.2") || { m: {} }).m.status === "done";   // before that, there is no database yet
    const body = !CO ? h("p", { class: "muted" }, "Connecting to your database…")
      : !c.online && !built ? h("div", { class: "company-off" }, tile("chart"), h("p", null, "This will be Playline's live dashboard. It's empty, because the data team has no database yet. You'll build it in task 1.2."))
      : !c.online && G.back && nextOpen() && nextOpen().m.needs.includes("db") ? h("div", { class: "company-off" }, tile("plug", "t-gold"), h("p", null, h("strong", null, "No connection to your database."), " Above, you see what to do. Then your numbers are here again."))
      : !c.online ? h("div", { class: "company-off" }, tile("plug", "t-gold"), h("div", null,
        md("**Your database is off.** After a restart of your computer, that's normal, and your data is safe. Start **Docker Desktop** and wait until it says *Engine running*. Then type this in the VS Code terminal, in the project folder:\n\n```\ndocker compose up -d\n```\n\n*PostgreSQL without Docker (Plan B)?* Start its service in the Windows app **Services**."),
        h("button", { type: "button", class: "btn", onclick: () => { CO = null; coFetched = 0; $("#company").replaceWith(companyEl()); loadCompany(); } }, ICON("refresh"), "Look again")))
      : [h("div", { class: "kpis" },
        kpi("Players", c.players, num, c.players == null ? "Task 1.3 creates them" : null),
        kpi("Bets", c.bets, num, c.bets == null ? "Task 1.5 creates them" : null),
        kpi("GGR, last 30 days", c.ggr_30d, eur),
        kpi("House margin", c.margin, (v) => v.toFixed(1) + "%")),
      (c.days || []).length ? ggrChart(c.days) : null];
    return h("section", { class: "card company" + (!CO && built ? " loading" : ""), id: "company" },
      h("div", { class: "company-head" }, h("h2", { class: "card-title" }, "Playline today"),
        h("span", { class: "live" + (c.online ? " on" : "") }, !CO ? "Connecting…" : c.online ? "Live from your database" : built ? "Offline" : "Not built yet")),
      body);
  }

  // A level as a path of task nodes, like a map through one floor of the office. When the tasks don't fit side by
  // side, the path turns around and comes back on the next row, so a long level stays readable in a small window.
  function levelMap(l) {
    const ms = l.missions;
    const lastDone = ms.reduce((acc, m, i) => (m.status === "done" ? i : acc), -1);
    const openIdx = ms.findIndex((m) => m.status === "open");
    const reach = openIdx >= 0 ? openIdx : lastDone;
    const nodes = ms.map((m) => {
      const inner = [
        m.status === "open" ? h("span", { class: "you" }, face("you")) : null,
        h("span", { class: "node-dot" }, ICON(m.status === "done" ? "check" : m.status === "locked" ? "lock" : TYPES[m.type].icon)),
        h("span", { class: "node-label" }, h("span", { class: "node-id" }, m.id), h("span", { class: "node-title" }, m.title),
          m.status === "done" ? stars(m.stars) : null),
      ];
      const attrs = { class: "node s-" + m.status + (m.type === "boss" ? " boss" : ""),
        title: m.title + " · " + TYPES[m.type].label + " · +" + m.xp + " XP" };
      return m.status === "locked" ? h("span", attrs, inner) : h("a", { ...attrs, href: "#/task/" + m.id }, inner);
    });
    const trail = h("div", { class: "map-trail", "aria-hidden": "true" });
    const map = h("div", { class: "map" }, trail, nodes);

    const NODE = 128, ROW = 200, PAD = 14, TURN = 92;   // pixels: a task with its title, a row, the edges, how wide a turn is
    const place = (width) => {
      const inside = width - 2 * PAD;
      const rows = Math.ceil(ms.length / Math.max(1, Math.floor(inside / NODE)));
      const cols = Math.ceil(ms.length / rows);
      const wave = rows > 1 ? 9 : 26;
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
      map.style.height = Math.max(...pts.map((p) => p.y)) + 138 + "px";
      nodes.forEach((el, i) => { el.style.left = pts[i].x + "px"; el.style.top = pts[i].y + "px"; });
      trail.innerHTML = '<svg><path class="trail" d="' + curve(ms.length - 1) + '"/>' +
        (reach > 0 ? '<path class="trail done" d="' + curve(reach) + '"/>' : "") + "</svg>";
    };
    const ruler = h("div");   // has a width but no height, so drawing the map doesn't trigger a new measurement
    new ResizeObserver(([e]) => place(e.contentRect.width)).observe(ruler);
    return h("div", { class: "map-wrap" }, ruler, map);
  }

  // "Task 1.3 · Build · about 1 h 10 min", or "Step 4 of 8 · about 35 min left" when you're in the middle of it.
  // A task with a short way also says how long that one takes.
  function ticketText(m) {
    const ticked = m.time.ticked || [];
    const step = Array.from({ length: m.time.steps }, (_, i) => i + 1).find((n) => !m.time.behind.includes(n));
    return (ticked.length && step ? "Step " + step + " of " + m.time.steps : "Task " + m.id + " · " + TYPES[m.type].label) + " · " + plan.taskText(m).toLowerCase()
      + (m.short && !ticked.length ? ", or " + plan.mins(m.short.minutes) + " if you know it" : "");
  }

  function heroEl(nxt) {
    const today = new Date().toLocaleDateString("en-GB", { weekday: "long", day: "numeric", month: "long" });
    const l = nxt ? nxt.l : G.levels[G.levels.length - 1];
    const ticket = nxt
      ? h("a", { class: "ticket t-" + nxt.m.type, href: "#/task/" + nxt.m.id }, tile(TYPES[nxt.m.type].icon),
        h("span", { class: "ticket-text" },
          h("span", { class: "ticket-meta" }, ticketText(nxt.m)),
          h("span", { class: "ticket-title" }, nxt.m.title)),
        h("span", { class: "btn primary big" }, isSeen(nxt.m.id) ? "Continue" : "Start", ICON("arrow")))
      : h("a", { class: "ticket t-gold", href: "#/career" }, tile("trophy"),
        h("span", { class: "ticket-text" }, h("span", { class: "ticket-meta" }, "All " + G.player.missions_total + " tasks done"),
          h("span", { class: "ticket-title" }, "Now show people what you built")),
        h("span", { class: "btn primary big" }, "Your portfolio", ICON("arrow")));
    const text = h("div", { class: "hero-text" }, h("p", { class: "eyebrow" }, today + " · " + G.company.name + " HQ"),
      h("h1", null, hello() + ",", h("br"), G.player.rank.name), h("p", { class: "hero-line" }, l.stage), ticket);
    // The floors of the tower are links for the mouse. With the keyboard, you reach the same levels in the list below.
    const art = h("div", { class: "hero-art", "aria-hidden": "true", html: ART.city(G.levels) });
    art.querySelectorAll("a").forEach((a) => a.setAttribute("tabindex", "-1"));
    return h("header", { class: "hero city " + ART.daytime() }, art, text);
  }

  function dailyJobs() {
    const jobs = [];
    const R = G.review;
    if (R.unlocked) {
      const due = R.queue.length;
      jobs.push(h("a", { class: "card job" + (due ? "" : " rest"), href: "#/review" },
        h("span", { class: "job-art fan", "aria-hidden": "true" }, h("i"), h("i"), h("i", null, due ? String(due) : "✓")),
        h("span", { class: "job-title" }, "Daily review"),
        h("span", { class: "job-text" }, due ? plural(due, "card") + " to review" : "Done for today"),
        h("span", { class: "job-foot" }, h("span", null, ICON("flame"), " " + (R.streak ? R.streak + "-day streak" : "No streak yet")), due ? h("span", { class: "btn small-btn" }, "Review") : null)));
    }
    const O = G.oncall;
    if (O.offered.length || O.picked) {
      const from = (O.picked || O.offered[0]).npc;
      jobs.push(h("a", { class: "card job" + (O.done_today ? " rest" : ""), href: "#/oncall" },
        h("span", { class: "job-art pager-face", "aria-hidden": "true" }, face(from)),
        h("span", { class: "job-title" }, "On call"),
        h("span", { class: "job-text" }, O.done_today ? "Today's alert is handled" : O.picked ? O.picked.title : plural(O.offered.length, "new alert") + " for you"),
        h("span", { class: "job-foot" }, h("span", null, O.solved + " of " + O.total + " solved"), O.done_today ? null : h("span", { class: "btn small-btn" }, "Open"))));
    }
    return jobs.length ? h("div", { class: "daily" }, jobs) : null;
  }

  // One level as a room of the building: dark until you get there, and lit when you're done.
  function roomTile(l) {
    const total = l.missions.length;
    const done = l.missions.filter((m) => m.status === "done").length;
    const state = l.sealed ? "locked" : l.done ? "done" : l.unlocked ? "active" : "locked";
    const inner = [
      h("span", { class: "room-pic", html: ART.room(l.id) }),
      h("span", { class: "room-body" }, h("span", { class: "room-no" }, "Level " + l.id + (state === "active" ? " · you're here" : "")), h("span", { class: "room-name" }, l.name), h("span", { class: "room-topic" }, l.topic),
        h("span", { class: "room-foot" }, total ? windows(l) : null,
          h("span", { class: "room-sum" }, h("span", null, l.sealed ? "Coming soon" : state === "locked" ? tasksText(total) : done + " of " + tasksText(total)),
            state === "done" ? h("span", { html: starSvg(true) + l.missions.reduce((a, m) => a + (m.stars || 0), 0) + "/" + total * 3 }) : null))),
    ];
    if (state === "locked") inner[0].append(h("span", { class: "room-lock" }, ICON("lock")));
    const cls = "card room lv" + l.id + " " + state;
    return l.unlocked && !l.sealed ? h("a", { class: cls, href: "#/level/" + l.id }, inner) : h("div", { class: cls }, inner);
  }

  function viewRoadmap() {
    loadCompany();
    const nxt = nextOpen();
    const v = h("div", { class: "view" }, heroEl(nxt), back.homeEl(nxt), plan.homeEl(), h("div", { class: "dash-row" }, companyEl(false), dailyJobs()));
    if (nxt) {
      const l = nxt.l;
      const top = banner(l, h("p", { class: "eyebrow" }, "Level " + l.id + " · you're here"), h("h2", null, l.name), h("p", null, l.topic), windows(l));
      v.append(h("section", { class: "card level-now", "aria-label": "Your level now" }, top, levelMap(l)));
    }
    v.append(h("section", null,
      h("div", { class: "section-head" }, h("h2", { class: "section-title" }, "The building"), h("p", { class: "muted small" }, "Every level is a floor. Every task you finish turns on a light.")),
      h("div", { class: "rooms" }, G.levels.map(roomTile))));
    return v;
  }

  // ------------------------------------------------------------ level
  function viewLevel(id) {
    const l = G.levels.find((x) => String(x.id) === String(id));
    if (!l || !l.unlocked) return h("div", { class: "view" }, centerCard(medal("lock", "calm"), h("h1", null, "This level is locked"), h("a", { class: "btn", href: "#/roadmap" }, "Back to the roadmap")));
    const lifts = l.missions.filter((m) => m.short && !m.short.shown);
    const rows = l.missions.map((m) => {
      const t = TYPES[m.type];
      const inner = [
        tile(m.status === "locked" ? "lock" : t.icon, "t-" + m.type),
        h("span", { class: "row-text" }, h("span", { class: "row-title" }, m.title), h("span", { class: "row-meta" }, m.id + " · " + t.label + (m.skill === t.label ? "" : " · " + m.skill))),
        h("span", { class: "task-time" }, m.status === "done" ? null : plan.mins(m.time.left), m.short && !m.short.shown ? h("small", null, "or " + plan.mins(m.short.minutes)) : null),
        h("span", { class: "task-xp" }, "+" + m.xp + " XP"),
        h("span", { class: "row-end" }, m.status === "done" ? stars(m.stars) : m.status === "open" ? ICON("arrow") : h("span", { class: "sr" }, "locked")),
      ];
      return h("li", null, m.status === "locked"
        ? h("div", { class: "card task-row locked" }, inner)
        : h("a", { class: "card task-row " + m.status, href: "#/task/" + m.id }, inner));
    });
    return h("div", { class: "view lv" + l.id },
      banner(l, h("a", { class: "back", href: "#/roadmap" }, "← Roadmap"), h("h1", null, l.name), h("p", null, l.blurb),
        windows(l), h("div", { class: "chips" }, chip(null, "Level " + l.id), l.stage ? chip("users", l.stage) : null, chip("book", l.book), l.done ? null : chip("clock", "About " + plan.work(l.missions.reduce((a, m) => a + m.time.left, 0)) + " left"))),
      lifts.length ? nudgeEl("rocket", "Do you know some ", lifts.some((m) => m.short.kind === "python") ? "Python or SQL" : "SQL", " already? " + (lifts.length === 1 ? "One task here has" : lifts.length + " tasks here have") + " a short way: solve one small problem in about 5 minutes instead of the whole task.") : null,
      h("ol", { class: "task-list" }, rows));
  }

  // ------------------------------------------------------------ on this page: where you are in a long task
  // toc is a list of { n or icon, title, node, done }. The list marks the part you're reading, and jumps to the others.
  // A finished step keeps its number, so that you can still find "step 4". The tick sits in the corner.
  const numbered = (n, done) => [String(n), done ? h("span", { class: "num-ok", "aria-hidden": "true" }, ICON("check")) : null].filter(Boolean);
  let spy = null;   // called on every scroll while a task is open
  function outlineEl(toc, tools) {
    const rows = toc.map((t) => {
      const dot = h("span", { class: "dot" });
      const li = h("li", { class: t.n == null ? "plain" : "" }, h("button", { type: "button", onclick: () => t.node.scrollIntoView({ behavior: calm() ? "auto" : "smooth", block: "start" }) },
        dot, h("span", { class: "o-label" }, t.title)));
      t.paint = () => {
        const on = t.done && t.done();
        li.classList.toggle("done", !!on);
        dot.replaceChildren(...(t.n != null ? numbered(t.n, on) : [ICON(on ? "check" : t.icon)]));
      };
      t.paint();
      return li;
    });
    const list = h("ol", null, rows);
    let current = -1;
    spy = () => {
      const bottom = scrollY > 0 && innerHeight + scrollY >= document.documentElement.scrollHeight - 110;   // only the empty space under the last card is left
      const line = Math.min(200, innerHeight * 0.3);
      const at = bottom ? toc.length - 1 : Math.max(0, toc.findLastIndex((t) => t.node.getBoundingClientRect().top <= line));
      if (at === current) return;
      if (rows[current]) { rows[current].classList.remove("current"); rows[current].firstChild.removeAttribute("aria-current"); }
      current = at;
      rows[at].classList.add("current");
      rows[at].firstChild.setAttribute("aria-current", "true");
      list.scrollLeft = rows[at].offsetLeft - 70;   // in a small window the list is a strip
    };
    return h("nav", { class: "card outline", "aria-label": "On this page" }, h("p", { class: "outline-title" }, "On this page"), list,
      tools ? h("button", { class: "o-error", type: "button", "aria-label": "Paste an error message", title: "Did something stop with an error? Paste the message, and see what it means", onclick: openErrors },
        ICON("bug"), h("span", { class: "o-long" }, "Paste an error message"), h("span", { class: "o-short" }, "Error?")) : null);
  }
  addEventListener("scroll", () => { if (spy) spy(); }, { passive: true });

  // The guide of a task. You can tick its numbered steps: the checks don't look at them, but the game knows how much is left.
  const stepKey = (id) => "pl-steps-" + id;      // where older versions of the game kept them
  async function saveSteps(m, done) {
    try {
      m.time = (await api("/api/missions/" + m.id + "/steps", { done })).time;
      localStorage.removeItem(stepKey(m.id));
      const at = $("#task-time");
      if (at) at.replaceWith(timeChip(m));
    } catch (e) { toast(e.message, "bad"); }
  }
  const timeChip = (m) => { const text = plan.taskText(m), c = text && chip("clock", text); if (c) c.id = "task-time"; return c; };
  const followed = (m) => m.status === "done" && !(m.short && !m.short.built);     // with the short way, nobody did the steps
  // The page draws itself again after every answer. A picture with the player's own data stays the same one: it keeps its height, so nothing jumps, and the view that was chosen.
  const pictures = {};
  function livePicture(el, m, cls, path, runs) {        // runs: it starts the player's own script, so it's a POST
    const box = el.querySelector(cls), old = pictures[m.id + cls];
    if (!box) return;
    if (old) { box.replaceWith(old); old.again(); return; }
    pictures[m.id + cls] = box;
    box.follow(() => runs ? api("/api/missions/" + m.id + "/" + path, {}) : api("/api/missions/" + m.id + "/" + path));
  }
  /* The game sees your work (sees.py): one line that moves with the player. It stands under the first step whose result is missing, and says what the game sees.
     When the result is there, the step gets its tick by itself. The page often stands next to VS Code, so it doesn't wait for a click: it looks again every few seconds while it's visible. */
  const eyes = {};
  function watchWork(m, el, steps, save) {
    const my = eyes[m.id] = eyes[m.id] || { no: new Set(), good: {}, got: null };       // no: steps where the player took the tick away. The game doesn't put it back
    const ticks = (text) => text.split(/(`[^`]+`|\*\*[^*]+\*\*|\*[^*]+\*)/).map((x) => x[0] === "`" && x.length > 1 ? h("code", null, x.slice(1, -1)) : /^\*\*./.test(x) ? h("strong", null, x.slice(2, -2)) : /^\*./.test(x) ? h("em", null, x.slice(1, -1)) : x);
    const line = h("p", { class: "saw", role: "status" });
    const good = (s) => { if (!s.saw) s.tick.before(s.saw = h("p", { class: "saw saw-good" }, ICON("eye"), h("span", null, ticks(my.good[s.n])))); };
    const show = (got) => {
      const fresh = steps.filter((s) => got.steps[s.n] && got.steps[s.n].done && !s.on() && !my.no.has(s.n));
      fresh.forEach((s) => { my.good[s.n] = got.steps[s.n].text; s.set(); if (s.done()) s.node.classList.add("just-seen"); });
      if (fresh.length) save();
      steps.forEach((s) => { if (my.good[s.n] && s.on()) good(s); else if (s.saw) { s.saw.remove(); s.saw = null; } });
      const past = Math.max(0, ...steps.filter((s) => s.on()).map((s) => s.n));
      const open = (s) => { const g = got.steps[s.n]; return g && !g.done && !s.on() && (s.n > past || !g.gone); };
      const now = steps.find(open), it = now && got.steps[now.n];
      if (!it) { line.remove(); line.dataset.is = ""; return; }
      if (line.dataset.is !== now.n + it.text) {
        line.dataset.is = now.n + it.text;
        line.className = "saw" + (it.odd ? " saw-odd" : "");
        line.replaceChildren(ICON("eye"), h("span", null, h("strong", { class: "saw-who" }, "The game sees: "), ticks(it.text)));
      }
      if (line.nextSibling !== now.tick) now.tick.before(line);
    };
    let timer = 0, busy = false, quiet = 0;
    const look = async () => {
      clearTimeout(timer);
      if (!el.isConnected) { removeEventListener("focus", back); return; }
      let every = 15;
      if (!busy && document.visibilityState === "visible") {
        busy = true;
        try {
          const got = await api("/api/missions/" + m.id + "/sees", {}), same = JSON.stringify(got) === JSON.stringify(my.got);
          quiet = same ? quiet + 1 : 0;
          my.got = got;
          every = got.every * (quiet > 80 ? 8 : 1);       // nobody has saved anything for minutes: look less often
          if (el.isConnected) show(got);
        } catch (e) { /* the game is off, or the task is done: the lights and the checks speak about that */ }
        busy = false;
      } else every = 3;
      clearTimeout(timer);
      timer = setTimeout(look, every * 1000);
    };
    const back = () => { quiet = 0; look(); };
    addEventListener("focus", back);
    timer = setTimeout(() => { if (my.got) show(my.got); look(); }, 0);       // the guide isn't on the page yet
    return { off: (n) => { my.no.add(n); delete my.good[n]; }, again: () => { if (my.got) show(my.got); } };
  }

  function guideEl(m, toc) {
    const el = md(m.body);
    el.querySelectorAll(".can-watch").forEach((box, n) => FILM.attach(box, m.id + "/" + n, () => api("/api/missions/" + m.id + "/watch/" + n)));
    livePicture(el, m, ".mm", "memory");
    livePicture(el, m, ".er", "tables");
    el.querySelectorAll(".db").forEach((box) => { box.one = () => api("/api/missions/" + m.id + "/one-row"); });
    livePicture(el, m, ".db", "mydata");
    el.querySelectorAll(".pt").forEach((_, n) => livePicture(el, m, ".pt-" + n, "parts"));
    el.querySelectorAll(".ru").forEach((_, n) => livePicture(el, m, ".ru-" + n, "rules"));
    el.querySelectorAll(".ln").forEach((box, n) => livePicture(el, m, ".ln-" + n, box.classList.contains("ln-ask") ? "columns" : "lineage"));
    livePicture(el, m, ".sq", "players");
    livePicture(el, m, ".vi", "visits");
    livePicture(el, m, ".fu", "visits");
    livePicture(el, m, ".st", "streaks");
    [".fg-4217", ".fg-2086"].forEach((cls) => livePicture(el, m, cls, "copies"));
    [".iv-tree", ".iv-groups"].forEach((cls) => livePicture(el, m, cls, "invites"));
    [".ab-balance", ".ab-shuffle"].forEach((cls) => livePicture(el, m, cls, "experiment"));
    [".rv-waterfall", ".rv-games"].forEach((cls) => livePicture(el, m, cls, "revenue"));
    el.querySelectorAll(".lk").forEach((_, n) => livePicture(el, m, ".lk-" + n, "locks"));
    livePicture(el, m, ".fa", "family");
    livePicture(el, m, ".gt", "team");
    livePicture(el, m, ".bp", "blueprint", true);
    [".fr-priya", ".fr-own"].forEach((cls) => livePicture(el, m, cls, "frames", true));
    let ticked = m.time.ticked;
    if (!ticked) {
      try { ticked = JSON.parse(localStorage.getItem(stepKey(m.id)) || "[]"); } catch (e) { ticked = []; }
      if (ticked.length && m.status === "open") saveSteps(m, ticked);
    }
    const parts = GUIDE.sections(el);
    const steps = parts.filter((p) => p.n != null), seen = [];
    let work = null;
    parts.forEach((p) => {
      const entry = { n: p.n, icon: "lesson", title: p.title, node: p.node };
      toc.push(entry);
      if (p.n == null) return;
      const badge = h("span", { class: "gstep-n", "aria-hidden": "true" });
      const label = h("span");
      const tick = h("button", { type: "button", class: "step-tick" }, h("span", { class: "tickbox", "aria-hidden": "true" }, ICON("check")), label);
      const asked = (m.questions || []).filter((q) => q.step === p.n);
      const worked = () => followed(m) || ticked.includes(p.n);        // the player's work is there, but maybe a question is still open
      const open = m.status === "done" ? 0 : asked.filter((q) => q.given === undefined).length;
      entry.done = () => worked() && !open;
      const paint = () => {
        const on = entry.done(), waits = worked() && !on;
        p.node.classList.toggle("done", on);
        tick.classList.toggle("waits", waits);
        badge.replaceChildren(...numbered(p.n, on));
        tick.setAttribute("aria-pressed", String(on));
        label.textContent = on ? "Step " + p.n + " is done" : waits ? (open > 1 ? "Now answer the " + open + " questions" : "Now answer the question") : "I've done step " + p.n;
        if (entry.paint) entry.paint();
      };
      tick.addEventListener("click", () => {
        if (worked() && open) {        // the work is done already: the button leads to the question
          const q = $(".question:not(.answered)", p.node), field = $("input, .option", q);
          q.scrollIntoView({ behavior: calm() ? "auto" : "smooth", block: "center" });
          if (field) field.focus({ preventScroll: true });
          return;
        }
        const off = ticked.includes(p.n);
        ticked = off ? ticked.filter((n) => n !== p.n) : [...ticked, p.n];
        paint();
        if (work) { if (off) work.off(p.n); work.again(); }
        saveSteps(m, ticked);
      });
      p.node.id = "step-" + p.n;
      if (m.short && !m.short.shown && m.short.steps.some((x) => x.n === p.n)) $("h3", p.node).append(h("span", { class: "badge b-active" }, "Missing in your last try"));
      p.node.prepend(badge);
      if (asked.length) p.node.append(stepQuestions(m, asked));
      if (m.status !== "done") p.node.append(tick);
      p.node.classList.toggle("last", p === steps[steps.length - 1]);
      seen.push({ n: p.n, node: p.node, tick, on: worked, done: entry.done, set: () => { ticked = [...ticked, p.n]; paint(); } });
      paint();
    });
    if (m.sees && m.status === "open") work = watchWork(m, el, seen, () => saveSteps(m, ticked));
    return el;
  }

  // From another page to one step of a guide. The story is on the way there, so it counts as read.
  let jump = null;
  function toStep(id, n) {
    localStorage.setItem(seenKey(id), "1");
    jump = { id, n };
    if (location.hash !== "#/task/" + id) { location.hash = "#/task/" + id; return; }
    render();
    land();
  }
  function land() {
    if (!jump || parseRoute().arg !== jump.id) return;
    const at = document.getElementById("step-" + jump.n);
    jump = null;
    if (at) at.scrollIntoView({ block: "start" });
  }

  // ------------------------------------------------------------ task
  function viewTask(id) {
    const f = findMission(id);
    if (!f) return h("div", { class: "view" }, centerCard(medal("search", "calm"), h("h2", null, "Task not found"), h("a", { class: "btn", href: "#/roadmap" }, "Back to the roadmap")));
    const { m, l } = f;
    if (m.status === "locked") {
      return h("div", { class: "view" }, centerCard(medal("lock", "calm"), h("h1", null, m.id + " " + m.title),
        h("p", { class: "muted" }, "This task is still locked. Finish the task before this one first."), h("a", { class: "btn", href: l.unlocked ? "#/level/" + l.id : "#/roadmap" }, l.unlocked ? "Back to Level " + l.id : "Back to the roadmap")));
    }
    const t = TYPES[m.type];
    const done = m.status === "done";
    const main = h("div", { class: "task-main" });
    const toc = [];
    const add = (node, icon, title, isDone) => { main.append(node); if (title) toc.push({ icon, title, node, done: isDone }); return node; };
    const chat = chatEl(m);
    add(chat.el, "chat", "The message");

    if (chat.finished && m.clarify && !m.clarify.done) {
      main.append(clarifyPanel(m));
    } else if (chat.finished) {
      if (m.clarify) add(clarifyResult(m), "help", "What you found out");
      if (done && m.debrief.length) {
        main.append(h("section", { class: "card done-card" }, h("h2", { class: "card-title", style: "margin:0" }, m.short ? "You showed that you know this" : "You finished this task"), h("div", { class: "chat compact" }, m.debrief.map(msgEl)),
          m.short ? [h("h3", null, "Take these with you"), show.keepEl(m)] : null));
      }
      if (m.short && !done) add(show.card(m), "rocket", "The short way");
      const lights = back.readyEl(m);
      if (lights) main.append(lights);
      if (m.body) main.append(h("section", { class: "card" }, guideEl(m, toc)));
      if (m.objectives.length) {
        add(h("section", { class: "card" }, h("h2", { class: "card-title" }, "Acceptance criteria"),
          h("ul", { class: "criteria" + (followed(m) ? " done" : "") }, m.objectives.map((o) => h("li", null, h("span", { class: "box", "aria-hidden": "true" }, ICON("check")), mdInline(o))))),
        "target", "Acceptance criteria", () => followed(m));
      }
      const loose = (m.questions || []).filter((q) => q.step == null);       // the others stand in their steps
      if (loose.length) add(questionsPanel(m, loose), "help", "Questions", () => loose.every((q) => q.given !== undefined));
      if (m.type === "field" || m.type === "sql") add(checkPanel(m), "play", "Checks", () => done);
      if (m.type === "lore") add(h("section", { class: "card" }, h("h2", { class: "card-title" }, "Knowledge check"), quizEl(m)), "play", "Knowledge check", () => done);
      if (m.type === "puzzle") add(puzzlePanel(m), "puzzle", "The puzzle", () => done);
      if (m.type === "boss") main.append(incidentPanel(m, toc));
    }

    const showHints = m.hints.length && chat.finished && !(m.clarify && !m.clarify.done);
    const side = toc.length > 2 || showHints ? h("aside", { class: "task-side" }, toc.length > 2 ? outlineEl(toc, m.type !== "lore") : null, showHints ? hintsPanel(m) : null) : null;
    return h("div", { class: "view" },
      banner(l, h("a", { class: "back", href: "#/level/" + l.id }, "← Level " + l.id + " · " + l.name), h("h1", null, m.title),
        h("div", { class: "chips" }, chip(t.icon, "Task " + m.id + " · " + t.label), m.skill === t.label ? null : chip(null, m.skill), chip(null, "+" + m.xp + " XP", done ? "" : "gold"), chip("coffee", "+" + m.coffee), timeChip(m),
          done ? h("span", { class: "chip" }, "Done ", stars(m.stars)) : null)),
      h("div", { class: "task-layout" }, main, side));
  }

  // ------------------------------------------------------------ clarify the request
  const picks = {};
  function clarifyPanel(m) {
    const c = m.clarify;
    const sel = (picks[m.id] = picks[m.id] || new Set());
    const name = (npcOf(c.npc).name || "their").split(" ")[0];
    const box = h("section", { class: "card clarify" },
      h("h2", { class: "card-title" }, "Clarify the request"),
      h("p", null, mdInline(c.intro)),
      h("p", { class: "muted small" }, "Good questions make the task clear. Useless ones waste " + name + "'s time and cost a star from your review."));
    const list = h("div", { class: "options" });
    c.options.forEach((o) => {
      const on = sel.has(o.id);
      list.append(h("button", {
        type: "button", class: "option tick" + (on ? " picked" : ""), "aria-pressed": on ? "true" : "false",
        disabled: (!on && sel.size >= c.pick) || ui.busy || null,
        onclick: () => { on ? sel.delete(o.id) : sel.add(o.id); render(); },
      }, h("span", { class: "opt-key" }, ICON("check")), mdInline(o.text)));
    });
    box.append(list);
    box.append(h("div", { class: "row-actions" },
      h("button", { class: "btn primary big", type: "button", disabled: sel.size !== c.pick || ui.busy || null,
        onclick: () => act(async () => {
          const res = await api("/api/missions/" + m.id + "/clarify", { picks: [...sel] });
          toast(res.bad ? plural(res.bad, "question") + " didn't help. That costs a star." : "Great questions! The task is clear now.", res.bad ? "bad" : "good");
          return res;
        }) }, "Ask " + c.pick + " questions"),
      h("span", { class: "muted small" }, sel.size + " of " + c.pick + " chosen")));
    return box;
  }

  function clarifyResult(m) {
    return h("section", { class: "card clarify" }, h("h2", { class: "card-title" }, "What you found out"),
      m.clarify.answers.map((a) => h("div", { class: "qa" + (a.asked ? "" : " missed") + (a.good ? "" : " bad") },
        h("p", { class: "qa-q" }, ICON(a.asked ? (a.good ? "check" : "x") : "help"),
          h("span", null, mdInline(a.text), a.asked ? null : h("span", { class: "muted small" }, " (you didn't ask this, but you'll need it)"))),
        msgEl(a.reply))));
  }

  // ------------------------------------------------------------ checks
  // An error of the database in plain words: the place in the query, what's wrong there, and how to fix it (sqlerrors.py). What the database
  // says itself always stands below, because at work it's often all you get.
  // `why` explains an error of the database, or one of Python. Python's own also have the values at that moment, and maybe words around them.
  // On the Help page, there's no `said`: the message already stands above.
  function whyEl(why, said) {
    const python = why.who === "Python", quiet = arguments.length < 2;
    const place = why.lines.length ? h("div", { class: "why-code", tabindex: "0", role: "group", "aria-label": why.who ? "The place in your code" : "The place in your query" }, why.lines.map((l) => h("div", { class: "why-line" + (l.to ? " here" : "") },
      h("span", { class: "why-n" }, l.n), h("code", null, l.to ? [l.text.slice(0, l.from), h("mark", null, l.text.slice(l.from, l.to) || " "), l.text.slice(l.to)] : l.text)))) : null;
    if (place) requestAnimationFrame(() => {        // on a phone, the place can be far to the right
      const m = place.querySelector("mark");
      if (m.offsetLeft + m.offsetWidth > place.clientWidth - 12 && m.offsetLeft > place.clientWidth / 2) place.scrollLeft = m.offsetLeft - 60;
    });
    const values = python && why.values.length ? h("div", { class: "why-values" }, h("p", { class: "why-said" }, "At that moment:"),
      h("dl", null, why.values.map((v) => h("div", null, h("dt", null, v.name), h("dd", null, h("code", null, v.is), h("span", null, v.kind)))))) : null;
    return h("div", { class: "why" }, why.before ? h("p", null, mdInline(why.before)) : null, place, values,
      why.what ? h("p", null, mdInline(why.what)) : null,
      why.fix ? h("p", { class: "why-fix" }, ICON("wrench"), h("span", null, mdInline(why.fix))) : null,
      quiet ? null : [h("p", { class: "why-said" }, python ? "Python says:" : "The database says:"), h("pre", { class: "lc-plain", tabindex: "0" }, python ? why.said : said)],
      why.after ? h("p", null, mdInline(why.after)) : null);
  }
  function reportEl(rep) {
    if (!rep) return document.createTextNode("");
    const passed = rep.checks.filter((c) => c.ok).length;
    return h("div", { class: "report" + (rep.passed ? " passed" : "") },
      h("p", { class: "report-sum" }, rep.passed ? "All checks passed" : passed + " of " + rep.checks.length + " checks passed",
        h("span", { class: "wins", "aria-hidden": "true" }, rep.checks.map((c) => h("i", { class: c.ok ? "done" : "" })))),
      h("ul", null, rep.checks.map((c) => h("li", { class: c.ok ? "ok" : "bad" }, mark(c.ok),
        h("span", { class: "r-text" }, h("span", { class: "r-label" }, mdInline(c.label)), c.why ? whyEl(c.why, c.detail) : c.detail ? h("span", { class: "r-detail" }, mdInline(c.detail)) : null)))));
  }
  const runButton = (cls, text, onclick) => h("button", { class: "btn big " + cls + (ui.busy ? " busy" : ""), type: "button", disabled: ui.busy || null, onclick },
    ICON(ui.busy ? "refresh" : "play"), ui.busy ? "Checking…" : text);

  // The film of the query or the script in the player's own file. It stays open, at the same step, when the page is drawn again.
  function watchFileEl(m) {
    const place = h("div", { class: "lc-out" });
    const label = h("span"), btn = h("button", { class: "btn small-btn", type: "button", onclick: () => press() }, ICON("eye"), label);
    const draw = () => {
      const f = ui.films[m.id];
      label.textContent = f ? "Close the film" : m.script ? "Watch my script run" : "Watch my query run";
      btn.setAttribute("aria-expanded", String(!!f));
      place.replaceChildren(...(!f ? [] : m.script ? scriptEl(f.film, f.state) : live.filmEl(f.film.sql, f.film, f.state)));
    };
    async function press(again) {
      if (btn.disabled) return;
      if (again) { delete ui.films[m.id]; draw(); }        // the old film is gone, also if there's no new one
      if (ui.films[m.id]) { delete ui.films[m.id]; draw(); return; }
      btn.disabled = true;
      try {
        const film = m.script ? await api("/api/missions/" + m.id + "/watch-script", {}) : await api("/api/missions/" + m.id + "/watch-file");
        ui.films[m.id] = { film, state: { at: film.end === "error" ? film.steps.length - 1 : 0 } };       // after an error, you want to see the place first
        draw();
      } catch (e) { toast(e.message, "bad"); }
      btn.disabled = false;
    }
    draw();
    const own = h("div", { class: "sf-own" }, h("p", { class: "muted" }, m.script ? ["Is the result not what you want? The game can play ", h("code", null, m.script), " line by line, and show what Python remembers."] :
      "Is the result not what you want? The game can play your file step by step, on a few small example tables."), btn, place);
    own.film = () => press(true);
    return own;
  }
  function scriptEl(film, state) {
    const said = film.problem ? h("div", { class: "why-own" }, film.problem.why ? whyEl(film.problem.why, film.problem.detail) : h("p", null, mdInline(film.problem.detail))) : null;
    if (!film.steps.length) return [h("p", null, "There's no film yet: Python can't read this file, so not even the first line runs."), ...(said ? [said] : [])];
    const root = md("``````````python\n" + film.python.replace(/\s+$/, "") + "\n``````````");
    return [h("p", { class: "muted small" }, film.end === "error" ? "This is the step where Python stops. Go back to see how it came to this." : "Tip: click a line of your code, and the film goes to the next time that it runs."), FILM.open(root, film, state), ...(said ? [said] : [])];
  }

  function checkPanel(m) {
    const p = h("section", { class: "card checks" }, h("h2", { class: "card-title" }, "Checks"));
    if (m.sql) {
      p.append(h("div", null, h("p", null, "Save your query in ", h("code", null, m.sql.file), ". Expected columns:"),
        h("div", { class: "cols", style: "margin-bottom:0" }, m.sql.columns.map((c) => h("code", null, c)))));
    } else {
      p.append(h("p", { class: "muted" }, "The checks look at your real files, tools and database. They never change anything."));
    }
    const waiting = openQuestions(m);
    if (waiting) p.append(waiting);
    p.append(h("div", { class: "row-actions" },
      runButton("primary", m.status === "done" ? "Run checks again" : "Run checks", () => act(async () => {
        const res = await api("/api/missions/" + m.id + "/verify", {});
        ui.reports[m.id] = res.report;
        if (!res.report.passed) toast("Not yet. Look at the failed checks.", "bad");
        return res;
      })),
      m.fails ? h("span", { class: "muted small" }, plural(m.fails, "failed run") + ". That's normal, it's how you learn.") : null));
    if (m.script || m.sql && m.sql.watch) p.append(watchFileEl(m));
    p.append(reportEl(ui.reports[m.id]));
    const rep = ui.reports[m.id];
    if (rep && !rep.passed && rep.checks.some((c) => !c.ok && /database|docker|\.env|postgres|connect/i.test(c.label))) {
      p.append(h("p", { class: "doctor-link" }, ICON("stethoscope"), h("span", null, "Problems with Docker, .env or the database? ",
        h("a", { href: "#/help", onclick: () => { doc.result = null; setTimeout(runDoctor, 50); } }, "Run the setup doctor →"))));
    } else if (rep && !rep.passed) {
      p.append(h("p", { class: "doctor-link" }, ICON("help"), h("span", null, "Did a command show an error? ", h("button", { type: "button", onclick: openErrors }, "Paste it here →"))));
    }
    return p;
  }

  // ------------------------------------------------------------ quiz
  // Options in a mixed order, so the right answer has no usual place. The order depends only on the question, so it's the same after a reload.
  function mixed(id, n) {
    let x = 2166136261;
    const next = (k) => { x = Math.imul(x ^ k, 16777619); x ^= x >>> 13; return x >>> 0; };
    for (const c of id) next(c.charCodeAt(0));
    const a = Array.from({ length: n }, (_, i) => i);
    for (let i = n - 1; i > 0; i--) { const j = next(i) % (i + 1); [a[i], a[j]] = [a[j], a[i]]; }
    return a;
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
      mixed(m.id + q.id, q.options.length).forEach((oi, pos) => {
        const o = q.options[oi], tried = (wrong[q.id] || []).includes(oi);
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
        }, h("span", { class: "opt-key" }, "ABCDEF"[pos]), mdInline(o)));
      });
      card.append(opts);
      if (answered) card.append(explainEl(mdInline(q.explain)));
      else if (nudges[q.id]) card.append(nudgeEl("bulb", mdInline(nudges[q.id])));
      box.append(card);
      if (!answered) shownOpen = true;
    });
    const left = m.quiz.filter((q) => q.answer === undefined).length - 1;
    if (left > 0) box.append(h("p", { class: "muted small" }, plural(left, "more question") + " after this one."));
    return box;
  }

  // ------------------------------------------------------------ questions about your own work
  // Some tasks ask questions in the game instead of a notes file: pick one, tick every right one, or type a number
  // that the game reads from your own files. Wrong answers cost nothing. Each one stands in the step that it's about (content/places.py).
  function stepQuestions(m, qs) {
    const optional = m.status === "done" && qs.some((q) => q.given === undefined);
    return h("section", { class: "questions step-questions", "aria-label": qs.length > 1 ? "Questions" : "Question" },
      optional ? h("p", { class: "muted small" }, m.short ? "Optional: you took the short way." : "Optional: this task is finished already.") : null,
      qs.map((q, i) => questionEl(m, q, i, qs.length)));
  }
  // Above the checks: which steps still wait for an answer
  function openQuestions(m) {
    const at = [...new Set((m.questions || []).filter((q) => q.step != null && q.given === undefined).map((q) => q.step))].sort((a, b) => a - b);
    if (!at.length || m.status === "done") return null;
    return h("p", { class: "still-open" }, ICON("help"), h("span", null, "Open questions: ", at.map((n, i) => [i ? (i === at.length - 1 ? " and " : ", ") : "",
      h("button", { type: "button", onclick: () => $("#step-" + n + " .question:not(.answered)").scrollIntoView({ behavior: calm() ? "auto" : "smooth", block: "center" }) }, "step " + n)])));
  }
  function questionsPanel(m, qs) {
    const left = qs.filter((q) => q.given === undefined).length;
    const p = h("section", { class: "card questions" },
      h("div", null, h("div", { class: "q-head" },
        h("h2", { class: "card-title" }, "Questions"),
        h("span", { class: "badge " + (left ? "b-active" : "b-done") }, left ? (qs.length - left) + " of " + qs.length + " answered" : "All answered")),
      h("p", { class: "muted small" }, m.status === "done" && left
        ? (m.short ? "Optional: you took the short way. The questions are about your own database and your own files." : "Optional: you finished this task before these questions existed. They're still good practice.")
        : "Questions about your own work. A wrong answer costs nothing: read the tip and try again.")));
    qs.forEach((q, i) => p.append(questionEl(m, q, i, qs.length)));
    return p;
  }

  function questionEl(m, q, i, total) {
    const key = m.id + "/" + q.id;
    const answered = q.given !== undefined;
    const msg = ui.qMsg[key];
    const card = h("div", { class: "question" + (answered ? " answered" : "") },
      h("p", { class: "q-num" }, (total > 1 ? "Question " + (i + 1) + " of " + total : "Question") + (q.kind === "multi" ? " · tick every right answer" : "")),
      h("p", { class: "q-text" }, mdInline(q.q)),
      q.shows ? h("dl", { class: "q-shows" }, q.shows.map(([what, text]) => h("div", null, h("dt", null, what), h("dd", null, h("code", null, text))))) : null);
    const send = (value) => act(async () => {
      const res = await api("/api/missions/" + m.id + "/question", { qid: q.id, value });
      if (res.correct) {
        delete ui.qMsg[key];
        if (res.left === 0 && m.status !== "done") toast("That was the last question of this task.", "good");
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
      mixed(m.id + q.id, q.options.length).forEach((oi) => {
        const o = q.options[oi], on = answered ? right.has(oi) : ticks.has(oi);
        opts.append(h("button", {
          type: "button", role: "checkbox", "aria-checked": on ? "true" : "false",
          class: "option tick" + (on ? (answered ? " correct" : " picked") : ""),
          disabled: answered || ui.busy || null,
          onclick: () => { ticks.has(oi) ? ticks.delete(oi) : ticks.add(oi); delete ui.qMsg[key]; render(); },
        }, h("span", { class: "opt-key" }, ICON("check")), mdInline(o)));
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
      mixed(m.id + q.id, q.options.length).forEach((oi, pos) => {
        const o = q.options[oi], bad = tried.includes(oi);
        opts.append(h("button", {
          type: "button",
          class: "option" + (answered && oi === q.answer ? " correct" : "") + (bad && !answered ? " wrong" : ""),
          disabled: answered || bad || ui.busy || null,
          onclick: () => send(oi),
        }, h("span", { class: "opt-key" }, "ABCDEFGH"[pos]), mdInline(o)));
      });
      card.append(opts);
    }

    if (answered) card.append(explainEl(mdInline(q.explain)));
    else if (msg) card.append(nudgeEl("bulb", msg.why ? [mdInline(msg.why), " "] : null, msg.nudge ? mdInline(msg.nudge) : null));
    return card;
  }

  // ------------------------------------------------------------ puzzle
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
            else { toast(plural(Object.keys(fl).length, "card") + " went back to the pile. Try again.", "bad"); }
            return res;
          }) }, "Submit"),
        h("span", { class: "muted small" }, "Click a card, then click where it belongs.")));
      panel.append(sec);
    });
    return panel;
  }

  // ------------------------------------------------------------ incident
  function incidentPanel(m, toc) {
    const b = m.boss;
    const total = b.phases.length;
    const closed = b.phase >= total;
    const panel = h("section", { class: "card incident" + (closed ? " closed" : "") });
    panel.append(h("div", { class: "incident-head" },
      h("div", null, h("p", { class: "sev" }, ICON(closed ? "check" : "siren"), closed ? "Incident closed" : "Incident · SEV-2"),
        h("p", { class: "incident-progress" }, closed ? "All " + total + " steps done" : "Step " + (b.phase + 1) + " of " + total)),
      h("div", { class: "trust", role: "img", "aria-label": b.hearts + " of 3 trust points" },
        h("span", { class: "trust-label" }, "Team trust"),
        [0, 1, 2].map((i) => h("span", { class: "trust-dot" + (i < b.hearts ? " on" : "") }, ICON("shield"))))));
    panel.append(h("div", { class: "bar incident-bar" }, h("span", { style: "width:" + Math.round(b.phase / total * 100) + "%" })));
    const list = h("ol", { class: "steps" });
    b.phases.forEach((p, i) => {
      const state = i < b.phase ? "done" : i === b.phase ? "current" : "future";
      const no = h("span", { class: "step-num" }, numbered(i + 1, state === "done"));
      let li;
      if (state === "done") {   // a finished step stays readable: the next one often builds on it
        const key = m.id + ":" + i;
        li = h("li", { class: "step done" },
          h("details", { open: ui.again[key], ontoggle: (e) => { ui.again[key] = e.target.open; } },
            h("summary", { class: "step-title" }, no, p.title, h("span", { class: "again muted small" }, "Read again")),
            md(p.text, "step-text"), p.quiz ? quizEl(m) : null));
      } else {
        li = h("li", { class: "step " + state }, h("p", { class: "step-title" }, no, p.title));
        if (state === "current") {
          li.append(md(p.text, "step-text"));
          if (p.quiz) li.append(quizEl(m));
          else {
            if (p.costs_heart) li.append(h("p", { class: "warn small" }, "If the checks fail here, the team loses one trust point."));
            li.append(h("div", { class: "row-actions" }, runButton("danger", "Run checks", () => act(async () => {
              const res = await api("/api/missions/" + m.id + "/verify", {});
              ui.reports[m.id] = res.report;
              if (res.report.passed) toast("Step done. Good work!", "good");
              else if (res.hurt) toast("The checks failed. The team loses one trust point.", "bad");
              else toast("Not yet. Look at the failed checks.", "bad");
              return res;
            }))));
            li.append(reportEl(ui.reports[m.id]));
          }
        }
      }
      toc.push({ n: i + 1, title: p.title, node: li, done: () => state === "done" });
      list.append(li);
    });
    panel.append(list);
    return panel;
  }

  // ------------------------------------------------------------ hints
  function hintsPanel(m) {
    const p = h("section", { class: "card hints" }, h("h2", { class: "card-title" }, "Ask a senior"),
      h("p", { class: "muted small" }, "Buy a senior engineer a coffee and they'll give you a hint. Each hint also takes one star from your review (you always keep at least one). Try on your own first! You have " + plural(G.player.coffee, "coffee") + "."));
    const next = m.hints.findIndex((x) => x.text == null);
    m.hints.forEach((hint, i) => {
      if (hint.text != null) {
        p.append(h("div", { class: "hint open" }, h("p", { class: "hint-num" }, "Hint " + (i + 1)), md(hint.text)));
      } else if (i === next) {
        const poor = G.player.coffee < hint.cost && m.status !== "done";
        p.append(h("div", { class: "hint" },
          h("button", { class: "btn", type: "button", disabled: ui.busy || poor || null,
            onclick: () => act(() => api("/api/missions/" + m.id + "/hint", { index: i })) },
          ICON("coffee"), "Hint " + (i + 1) + " for " + plural(hint.cost, "coffee")),
          poor ? h("span", { class: "muted small" }, " Not enough coffee.") : null));
      } else {
        p.append(h("p", { class: "hint locked small" }, "Hint " + (i + 1) + ": open the hint before it first"));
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

  const fmtDateTime = (iso) => new Date(iso).toLocaleString("en-GB", { day: "numeric", month: "long", hour: "2-digit", minute: "2-digit" });

  function fmtDate(iso) {
    const d = new Date(iso + "T12:00:00");
    const days = Math.round((d - new Date(new Date().toDateString() + " 12:00:00")) / 86400000);
    if (days <= 0) return "today";
    if (days === 1) return "tomorrow";
    return "in " + days + " days (" + d.toLocaleDateString("en-GB", { weekday: "short", day: "numeric", month: "short" }) + ")";
  }

  function showReviewDone(res) {
    const s = res.session;
    const parts = [
      h("div", { style: "display:grid;place-items:center" }, medal("flame")),
      h("div", null, h("p", { class: "eyebrow ok" }, "Daily review done"), h("h2", { class: "reward-title" }, s.streak + "-day streak")),
      h("p", { class: "muted" }, s.right + " right, " + s.wrong + " to practise again tomorrow."),
      gainsEl(s.xp, s.coffee),
    ];
    if (s.wrong === 0) parts.push(h("p", { class: "small muted" }, "Perfect review: one extra coffee for you."));
    if (s.freezes_used) parts.push(h("p", { class: "small muted" }, plural(s.freezes_used, "streak freeze") + " saved your streak."));
    if (res.rank_up) parts.push(promoEl(res.rank_up));
    const extras = (res.achievements || []).map((a) => h("li", null, ICON(MEDALS[a.id] || "trophy"), h("span", null, "Badge: ", h("strong", null, a.name), " · " + a.desc)));
    if (extras.length) parts.push(h("ul", { class: "reward-extras" }, extras));
    parts.push(h("div", { class: "modal-actions" },
      h("button", { class: "btn primary", type: "button", onclick: () => { closeModal(); location.hash = "#/roadmap"; } }, "Back to work", ICON("arrow"))));
    openModal(parts);
    confetti(false);
  }

  function reviewCardEl(card, answered, more) {
    const order = shuffled(card.id, card.options.length);
    const res = answered && answered.res;
    const box = h("div", { class: "card review-card" + (res ? (res.correct ? " is-right" : " is-wrong") : "") });
    box.append(h("div", { class: "review-meta" },
      card.interview ? h("span", { class: "pill t-sql" }, ICON("mic"), "Interview question") : null,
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
      box.append(res.correct ? explainEl("Right! +" + res.xp + " XP. ", mdInline(res.explain)) : nudgeEl("bulb", "Not quite. ", mdInline(res.explain)));
      box.append(h("p", { class: "muted small" }, res.correct
        ? "This card moves up to box " + res.box + ". You'll see it again in " + plural(res.next_days, "day") + "."
        : "Back to box 1: you'll see it again tomorrow. Mistakes are how memory gets stronger."));
      const finish = !!res.session;
      box.append(h("div", { class: "row-actions" },
        h("button", { class: "btn primary big", type: "button", "data-autofocus": "1", onclick: () => {
          rv.last = null;
          if (finish) showReviewDone(res);
          render();
        } }, finish ? "Finish review" : "Next card", ICON("arrow"))));
    }
    return h("div", { class: more ? "deck" : "" }, box);
  }

  function viewReview() {
    const R = G.review;
    const v = h("div", { class: "view" });
    v.append(pageHead("review", "Daily review", "Short questions about what you've already learned. Cards you know come back less and less often. Cards you miss come back tomorrow. A few minutes a day is how ideas stay in your head, and how you get ready for interviews."));
    const main = h("div", { class: "review-main" });

    if (rv.last) {
      main.append(reviewCardEl(rv.last.card, rv.last, R.queue.length > 0));
    } else if (R.queue.length) {
      const done = R.today.right + R.today.wrong;
      main.append(h("div", { class: "review-progress" },
        h("span", { class: "muted small" }, "Card " + (done + 1) + " of " + (done + R.queue.length) + " today"),
        h("span", { class: "bar" }, h("span", { style: "width:" + Math.round(done / (done + R.queue.length) * 100) + "%" }))));
      main.append(reviewCardEl(R.queue[0], null, R.queue.length > 1));
    } else if (!R.unlocked) {
      main.append(centerCard(medal("lock", "calm"), h("h2", null, "No cards yet"), h("p", { class: "muted" }, "Your first cards unlock when you finish a task."), h("a", { class: "btn", href: "#/roadmap" }, "To the roadmap")));
    } else {
      main.append(centerCard(medal(R.done_today ? "check" : "moon", R.done_today ? "green" : "calm"),
        h("h2", null, R.done_today ? "You're done for today" : "Nothing to review today"),
        h("p", { class: "muted" }, (R.done_today ? R.today.right + " right, " + R.today.wrong + " to practise again. " : "") +
          (R.next_due ? "Next cards: " + fmtDate(R.next_due) + "." : "Finish more tasks to unlock new cards.")),
        h("a", { class: "btn", href: "#/roadmap" }, "Back to work", ICON("arrow"))));
    }

    const stat = (icon, cls, value, label, extra) => h("div", { class: "stat" }, tile(icon, cls),
      h("span", null, h("span", { class: "stat-num" }, value), h("span", { class: "stat-label" }, label), extra));
    v.append(h("div", { class: "review-layout" }, main, h("section", { class: "card stats", "aria-label": "Your numbers" },
      stat("flame", "t-flame", R.streak, "day streak, best " + R.best),
      stat("snow", "t-snow", R.freezes + "/" + R.max_freezes, "streak freezes: each one saves your streak for a missed day",
        R.freezes < R.max_freezes ? h("button", { class: "btn small-btn", type: "button", disabled: G.player.coffee < R.freeze_cost || ui.busy || null,
          onclick: () => act(async () => { const r = await api("/api/review/freeze", {}); toast("Your streak freeze is ready.", "good"); return r; }) },
        ICON("coffee"), "Buy one for " + R.freeze_cost) : null),
      stat("bulb", "t-green", R.mastered + "/" + R.unlocked, "cards mastered"),
      stat("mic", "t-sql", R.interview_ready + "/" + R.interview_total, "interview questions you know well"),
      stat("lesson", "t-lore", R.unlocked + "/" + R.total, "cards unlocked"))));

    v.append(h("section", { class: "card" }, h("h2", { class: "card-title" }, "Your memory boxes"),
      h("p", { class: "muted small" }, "Every right answer moves a card one box to the right, so you see it less often. A wrong answer sends it back to the first box."),
      h("div", { class: "boxes" }, R.boxes.map((n, i) => h("div", { class: "mbox" + (i >= 4 ? " mastered" : "") },
        h("span", { class: "mbox-pic" }, h("span", { class: "mbox-cards", "aria-hidden": "true" }, Array.from({ length: Math.min(6, Math.ceil(n / 3)) }, () => h("i"))),
          h("span", { class: "mbox-front" }, String(n))),
        h("span", { class: "mbox-l" }, BOX_LABELS[i]))))));
    return v;
  }

  // ------------------------------------------------------------ on call
  const DIFF = { 1: "Easy", 2: "Medium", 3: "Hard" };

  function viewOncall() {
    const O = G.oncall;
    const v = h("div", { class: "view" });
    v.append(pageHead("oncall", "On call", "Real data engineers spend part of their week on call: something breaks, and they find out why. Every day you get up to three alerts. Take one, read the code, find the bug. You get one answer, so think first.",
      O.solved + " of " + O.total + " solved"));

    if (!O.unlocked) {
      v.append(centerCard(medal("lock", "calm"), h("h2", null, "No alerts yet"), h("p", { class: "muted" }, "They unlock as you finish tasks in Level 1.")));
      return v;
    }
    if (!O.picked) {
      if (!O.offered.length) {
        v.append(centerCard(medal("trophy"), h("h2", null, "All quiet"), h("p", { class: "muted" }, "You've solved every alert you've unlocked so far. Finish more tasks for new ones.")));
        return v;
      }
      v.append(h("section", null, h("div", { class: "section-head" }, h("h2", { class: "section-title" }, "Today's alerts"), h("p", { class: "muted small" }, "Choose one")),
        h("div", { class: "alerts" }, O.offered.map((a) => h("button", { type: "button", class: "card alert d" + a.difficulty, disabled: ui.busy || null,
          onclick: () => act(() => api("/api/oncall/pick", { id: a.id })) },
        h("span", { class: "alert-top" }, h("span", { class: "sev-chip" }, DIFF[a.difficulty]), h("span", { class: "muted small" }, "+" + a.xp + " XP, +1 coffee")),
        h("span", { class: "alert-title" }, a.title),
        h("span", { class: "alert-from" }, face(a.npc), h("span", null, "from " + npcOf(a.npc).name)))))));
      return v;
    }

    const a = O.picked;
    const res = a.result;
    const order = shuffled("oc:" + a.id, a.options.length);
    const card = h("section", { class: "card review-card pager d" + a.difficulty },
      h("div", { class: "review-meta" }, face(a.npc), h("span", { class: "muted" }, "from " + npcOf(a.npc).name), h("span", { class: "sev-chip" }, DIFF[a.difficulty])),
      h("h2", { class: "section-title" }, a.title), md(a.text));
    const opts = h("div", { class: "options" + (res ? (res.correct ? " is-right" : " is-wrong") : "") });
    order.forEach((oi, pos) => {
      let cls = "option";
      if (res) { if (oi === res.answer) cls += " correct"; else if (oi === res.choice) cls += " wrong"; }
      opts.append(h("button", { type: "button", class: cls, disabled: !!res || ui.busy || null,
        onclick: () => act(async () => {
          const r = await api("/api/oncall/answer", { id: a.id, choice: oi });
          toast(r.correct ? "Fixed! +" + r.xp + " XP, +1 coffee" : "Not this time. Read the explanation, the alert can come back another day.", r.correct ? "good" : "bad");
          if (r.rank_up) toast("Promotion! You're now a " + r.rank_up + ".", "good");
          return r;
        }) }, h("span", { class: "opt-key" }, "ABCDEF"[pos]), mdInline(a.options[oi])));
    });
    card.append(opts);
    if (res) {
      card.append(res.correct ? explainEl(mdInline(res.explain)) : nudgeEl("bulb", mdInline(res.explain)));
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

  function viewTalk() {
    const v = h("div", { class: "view" });
    v.append(pageHead("interview", "Quick questions", "A hiring manager asks six questions about ideas you've already learned, interview questions first. You have 45 seconds for each one, like a real conversation: no time to look things up.", "Practice: it doesn't change your review cards"));
    if (iv.qs) {
      const q = iv.qs[iv.i];
      const last = iv.last;
      const card = h("section", { class: "card review-card" + (last ? (last.r.correct ? " is-right" : " is-wrong") : "") });
      card.append(h("div", { class: "review-meta" },
        h("span", { class: "muted small" }, "Question " + (iv.i + 1) + " of " + iv.qs.length),
        q.interview ? h("span", { class: "pill t-sql" }, ICON("mic"), "Interview question") : null,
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
        const why = mdInline(last.r.explain);
        card.append(last.choice === -1 ? nudgeEl("clock", "Time's up. ", why) : last.r.correct ? explainEl(why) : nudgeEl("bulb", why));
        card.append(h("div", { class: "row-actions" }, h("button", { class: "btn primary big", type: "button", "data-autofocus": "1", onclick: nextIv },
          iv.i + 1 < iv.qs.length ? "Next question" : "See the result", ICON("arrow"))));
      }
      v.append(card);
      return v;
    }
    if (iv.done) {
      const d = iv.done;
      const good = d.right / d.total >= 0.7;
      v.append(centerCard(medal(d.right === d.total ? "trophy" : good ? "check" : "book", d.right === d.total ? "" : good ? "green" : "calm"),
        h("h2", null, d.right + " of " + d.total + " right"),
        h("p", null, d.verdict),
        h("p", { class: "muted small" }, (d.new_best ? "New personal best! " : "") + (d.coffee ? "+1 coffee for a strong interview today." : "")),
        h("div", { class: "row-actions" },
          h("button", { class: "btn primary", type: "button", onclick: startInterview }, "Six more questions"),
          h("a", { class: "btn", href: "#/interview" }, "Interview practice"))));
      return v;
    }
    const I = G.interview;
    v.append(centerCard(medal("mic"), h("h2", null, "Ready when you are"),
      h("p", { class: "muted" }, I.runs ? "Best so far: " + I.best + " of " + I.best_total + " · " + plural(I.runs, "round") + " done" : "Your first round. Breathe, and read each question twice."),
      h("button", { class: "btn primary big", type: "button", disabled: G.review.unlocked < 4 || null, onclick: startInterview }, "Start"),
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

  // ------------------------------------------------------------ interview practice: the pages are in live.js
  const kit = {
    $, h, md, mdInline, api, chip, tile, medal, face, mark, pageHead, centerCard, nudgeEl, explainEl, reportEl, whyEl, promoEl, toast, confetti, plural, fmtDate, render, sureBtn, copyText, TYPES,
    reload: refresh, game: () => G, after: (level) => plan.after(level),
    badgeEl: (a) => h("p", { class: "lc-badge" }, ICON(MEDALS[a.id] || "trophy"), h("span", null, "Badge: ", h("strong", null, a.name), " · " + a.desc)),
  };
  const live = LIVE(kit), ads = JOBS(kit), plan = PLAN(kit);
  const show = SHOW({ ...kit, task: findMission, next: nextOpen, toStep, reward: showReward, desk: live.desk, runEl: live.runEl, filmEl: live.filmEl, dropDraft: live.dropDraft });
  const back = BACK({ ...kit, toStep, taskText: plan.taskText, changed: () => { coFetched = 0; loadCompany(); } });

  // ------------------------------------------------------------ help: a pasted error (errors.js), the setup doctor and the frequent problems
  const doc = { busy: false, result: null };
  const errors = ERRORS({ ...kit, calm, changed: () => !!filterFaq && filterFaq() });

  async function runDoctor() {
    doc.busy = true;
    render();
    try { doc.result = await api("/api/doctor"); } catch (e) { toast(e.message, "bad"); }
    doc.busy = false;
    render();
  }

  // On a task page, it all comes into a window, so nobody loses their place. The guides have links to it, too.
  function openErrors() {
    openModal([errors.card(), faqCard(null), h("div", { class: "modal-actions" }, h("button", { class: "btn", type: "button", onclick: closeModal }, "Back to the task"))], "wide");
    filterFaq();
    errors.focus();
  }
  document.addEventListener("click", (e) => {
    if (e.target.closest(".to-film")) {          // a new film every time, because the file is probably a new one, too
      const own = document.querySelector(".sf-own");
      if (own) own.film().then(() => own.scrollIntoView({ block: "start" }));
    } else if (e.target.closest(".to-error")) openErrors();
  });

  let filterFaq = null;
  // Does this entry answer the text? 2: it knows the pasted error. 1: it has all the typed words. 0: no.
  function helpHit(entry, text) {
    if (!text) return 1;
    if ((entry.e || []).some((e) => new RegExp(e, "i").test(text))) return 2;
    const all = (entry.q + " " + entry.a).toLowerCase();
    return text.toLowerCase().split(" ").every((w) => all.includes(w)) ? 1 : 0;
  }

  function faqCard(doctor) {
    const title = h("h2", { class: "card-title" });
    const none = h("p", { class: "muted", hidden: true });
    const groups = (window.HELP_FAQ || []).map((g) => {
      const items = g.items.map((f) => ({ f, el: h("details", null, h("summary", null, mdInline(f.q)), md(f.a)) }));
      return { items, el: h("section", { class: "faq-group" }, h("h3", null, g.group), h("div", { class: "faq" }, items.map((x) => x.el))) };
    });
    const card = h("section", { class: "card" }, title, none, groups.map((g) => g.el));
    // Filter in place, so typing doesn't re-render the page or lose focus.
    filterFaq = () => {
      const text = errors.words(), found = errors.answer();
      const hits = groups.map((g) => g.items.map((x) => helpHit(x.f, text)));
      const best = Math.max(...hits.flat());   // an error we know: show only its answers. They're open, if the game can't explain the text itself
      groups.forEach((g, i) => {
        g.items.forEach((x, k) => {
          const show = best > 0 && hits[i][k] === best;
          x.el.hidden = !show;
          if (best === 2) x.el.open = show && !(found && found.why && found.why.what);
        });
        g.el.hidden = g.items.every((x) => x.el.hidden);
      });
      none.hidden = best > 0;
      none.textContent = text.length < 60 ? "Nothing here matches. Try only one or two words of it." : "The game doesn't know this message. Look for the line in it that says error or failed, and search for that line on the internet, without your own names, folders and passwords.";
      title.textContent = best === 2 ? "Frequent problems that fit" : text && best ? "Frequent problems with these words" : "Frequent problems";
      card.hidden = !best && !!found || !text && !doctor;
      if (doctor) text ? doctor.before(card) : doctor.after(card);        // what fits stands right under the text
      return best === 2;
    };
    return card;
  }

  function viewHelp() {
    const v = h("div", { class: "view" });
    v.append(pageHead("help", "Stuck? Let's find out why", "Did something stop with an error? Paste the message below. The game shows you which lines matter, finds the place, and says in plain words what's wrong. Is there no message, or does nothing start at all? Then let the setup doctor look at your computer."));
    const card = h("section", { class: "card doctor" },
      h("div", { class: "doctor-head" }, tile("stethoscope", "t-puzzle"),
        h("div", null, h("h2", { class: "card-title" }, "Setup doctor"),
          h("p", { class: "muted small" }, doc.result ? doc.result.summary : "It checks Docker, the .env file, the database login and more, and says what to fix first. It only reads, and takes a few seconds.")),
        h("button", { class: "btn primary" + (doc.busy ? " busy" : ""), type: "button", disabled: doc.busy || null, onclick: runDoctor },
          doc.busy ? [ICON("refresh"), "Checking…"] : doc.result ? "Check again" : "Check my setup")));
    if (doc.result) {
      card.append(h("ul", { class: "doctor-list" }, doc.result.items.map((it) =>
        h("li", { class: it.ok === true ? "ok" : it.ok === false ? "bad" : "skip" }, mark(it.ok === true || it.ok === false ? it.ok : null),
          h("span", { class: "r-text" },
            h("span", { class: "r-label" }, mdInline(it.name)),
            it.detail ? h("span", { class: "r-detail" }, mdInline(it.detail)) : null,
            it.fix ? h("span", { class: "doctor-fix" }, h("strong", null, "Fix: "), mdInline(it.fix)) : null)))));
    }
    v.append(errors.card(), card);
    faqCard(card);
    filterFaq();
    v.append(h("section", { class: "card" }, h("h2", { class: "card-title" }, "New here?"),
      h("p", { class: "muted" }, "A one-minute tour of how Data Shift works."),
      h("div", { class: "row-actions" }, h("button", { class: "btn", type: "button", onclick: () => showWelcome(0) }, "Show the welcome tour"))));
    return v;
  }

  // ------------------------------------------------------------ first-run welcome tour
  const WELCOME = [
    { room: 0, title: "Welcome to Playline", text: "You've just joined the data team of **Playline**, a young online sportsbook and casino, as a **data intern**. Over 13 levels, the company grows from 5,000 to two million players, and you grow with it, all the way to **Head of Data**." },
    { room: 3, title: "Real work, in real tools", text: "Your colleagues send you tasks in chat. You do them on your own computer, in **VS Code, the terminal, Docker, Postgres, DBeaver and DuckDB**. Then you press **Run checks**: the game looks at your real files and database, and tells you what's right and what to fix." },
    { room: 8, title: "XP, stars and coffee", text: "Every task turns on a light in the office and gives you **XP**, and XP gives you new job titles. Your review score is 1 to 3 **stars**. Stuck? Spend **coffee** to ask a senior for a hint, but each hint costs a star. Try on your own first." },
    { room: "review", title: "Five minutes a day", text: "**Daily review** brings back what you learned, just before you'd forget it. **On call** gives you one short bug to find each day. Both keep your **streak** alive. Did something stop with an error? Paste the message on the **Help** page, and the game tells you what it means." },
  ];

  function showWelcome(i) {
    const s = WELCOME[i];
    const last = i === WELCOME.length - 1;
    openModal([
      roomArt(s.room),
      h("h2", { class: "reward-title" }, s.title),
      md(s.text, "welcome-text"),
      h("div", { class: "welcome-dots", role: "img", "aria-label": (i + 1) + " of " + WELCOME.length }, WELCOME.map((_, k) => h("span", { class: k === i ? "on" : "" }))),
      h("div", { class: "modal-actions" },
        i > 0 ? h("button", { class: "btn", type: "button", onclick: () => showWelcome(i - 1) }, "Back") : null,
        h("button", { class: "btn primary", type: "button", onclick: () => {
          if (last) { localStorage.setItem("pl-welcome", "1"); closeModal(); location.hash = "#/roadmap"; } else showWelcome(i + 1);
        } }, last ? "Start working" : "Next")),
    ]);
  }

  // ------------------------------------------------------------ knowledge base
  let wikiQuery = "";
  function viewWiki() {
    const open = G.codex.filter((c) => c.text);
    const grid = h("div", { class: "wiki" });
    const empty = h("p", { class: "muted", hidden: true }, "No article matches. Try a shorter word.");
    const cards = G.codex.map((c) => {
      const f = findMission(c.mission);
      const floor = f ? " lv" + f.l.id : "";
      const el = c.text
        ? h("article", { class: "card article" + floor }, h("p", { class: "eyebrow" }, "From task " + c.mission), h("h2", null, c.title), md(c.text))
        : h("article", { class: "card article locked" + floor }, h("p", { class: "eyebrow" }, ICON("lock"), " Locked"), h("h2", null, c.title),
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
      pageHead("wiki", "Knowledge base", "Short summaries of everything you've learned. Great for revision before an interview.", open.length + " of " + G.codex.length + " articles"),
      search, empty, grid);
  }

  // ------------------------------------------------------------ career
  const MEDALS = { "first-task": "flag", onboarded: "building", flawless: "star", "never-give-up": "mountain", bookworm: "book", fanout: "branch", windows: "table",
    incident: "siren", trusted: "shield", "self-made": "wrench", "lake-builder": "waves", "feed-cleaner": "sparkle", "safe-rerun": "refresh", "first-warehouse": "box",
    guardian: "bug", cohorts: "users", "cost-cutter": "scissors", star: "nodes", contract: "file", autopilot: "clock", pager: "bell", launch: "rocket", "no-guide": "map", owner: "box", unmasked: "search", released: "rocket", locksmith: "key", "fair-share": "users", "good-manners": "chat", "exactly-once": "waves", graduate: "trophy",
    "streak-3": "flame", "streak-7": "flame", "sharp-memory": "bulb", "beat-the-clock": "clock", offer: "briefcase", architect: "nodes", storyteller: "chat", scout: "eye", "out-there": "target" };

  // A web of the skills. Each axis fills as you earn XP in that skill.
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

  function viewCareer() {
    const p = G.player;
    const maxSkill = Math.max(100, ...Object.values(p.skills));
    const won = p.achievements.filter((a) => a.on).length;
    return h("div", { class: "view" },
      h("header", { class: "career-head" }, ring(rankPct(p.rank, p.xp)),
        h("div", null, h("p", { class: "eyebrow" }, p.titles.length ? "Also known as " + p.titles.join(", ") : "Your career at Playline"),
          h("h1", null, p.rank.name),
          h("p", { class: "lede" }, num(p.xp) + " XP · " + p.stars + " stars · " + p.missions_done + " of " + p.missions_total + " tasks done"))),
      h("section", { class: "card" }, h("h2", { class: "card-title" }, "Career ladder"),
        h("ol", { class: "ladder" }, p.ranks.map((r, i) => h("li", { class: p.rank.name === r.name ? "current" : p.xp >= r.xp ? "reached" : "", style: "--i:" + i, "aria-current": p.rank.name === r.name ? "step" : null },
          p.rank.name === r.name ? h("span", { class: "here face", "aria-hidden": "true", html: ART.face("you") }) : null,
          h("span", { class: "rung" }, r.name, h("small", null, num(r.xp) + " XP")), h("span", { class: "stair", "aria-hidden": "true" }))))),
      ads.careerEl(),
      h("div", { class: "two" },
        h("section", { class: "card" }, h("h2", { class: "card-title" }, "Your portfolio"),
          h("p", { class: "muted" }, "The game writes ", h("code", null, "PORTFOLIO.md"), " in your project folder: what you built, with links to your own code. Commit it with your work, and anyone who opens your GitHub repo can see it."),
          h("div", { class: "row-actions" },
            h("button", { class: "btn primary", type: "button", disabled: ui.busy || null, onclick: () => act(async () => {
              const r = await api("/api/portfolio", {});
              openModal([h("p", { class: "eyebrow ok" }, "Saved to " + r.path), h("div", { class: "portfolio-preview" }, md(r.text)),
                h("div", { class: "modal-actions" }, h("button", { class: "btn primary", type: "button", onclick: closeModal }, "Close"))]);
              return null;
            }) }, G.portfolio_exists ? "Update PORTFOLIO.md" : "Write PORTFOLIO.md"))),
        h("section", { class: "card" }, h("h2", { class: "card-title" }, "Interview readiness"),
          h("p", { class: "muted" }, "Some review cards are typical questions from junior data engineer interviews. A card counts as known once it's in box 3 or higher in your ", h("a", { href: "#/review" }, "daily review"), "."),
          h("div", { class: "ready-row" },
            h("span", { class: "bar" }, h("span", { style: "width:" + Math.round(G.review.interview_ready / Math.max(1, G.review.interview_total) * 100) + "%" })),
            h("span", null, G.review.interview_ready + " of " + G.review.interview_total + " known")),
          h("p", { class: "muted" }, "In a technical interview, you also write SQL and Python while the clock is running. A problem counts once you've solved it in time."),
          h("div", { class: "ready-row" },
            h("span", { class: "bar" }, h("span", { style: "width:" + Math.round(G.live.in_time / G.live.total * 100) + "%" })),
            h("span", null, G.live.in_time + " of " + G.live.total + " in time")),
          h("p", { class: "muted" }, "And they ask how you'd build something, and what you've done so far. For that, you need your own stories."),
          h("div", { class: "ready-row" },
            h("span", { class: "bar" }, h("span", { style: "width:" + Math.round((G.live.designs + G.live.stories) / (G.live.designs_total + G.live.stories_total) * 100) + "%" })),
            h("span", null, G.live.designs + " of " + G.live.designs_total + " designs, " + G.live.stories + " of " + G.live.stories_total + " answers")),
          h("div", { class: "row-actions" }, h("a", { class: "btn", href: "#/interview" }, ICON("mic"), "Practise for an interview")))),
      h("section", { class: "card" }, h("h2", { class: "card-title" }, "Skills"),
        h("div", { class: "skills-wrap" }, skillRadar(p.skills, maxSkill),
          h("ul", { class: "skills" }, Object.entries(p.skills).map(([k, v]) =>
            h("li", null, h("span", null, k), h("span", { class: "bar" }, h("span", { style: "width:" + Math.round(v / maxSkill * 100) + "%" })), h("span", { class: "muted small num" }, v + " XP")))))),
      h("section", { class: "card" }, h("div", { class: "section-head" }, h("h2", { class: "card-title", style: "margin:0" }, "Badges"), h("span", { class: "muted small" }, won + " of " + p.achievements.length)),
        h("ul", { class: "badges" }, p.achievements.map((a) => h("li", { class: a.on ? "on" : "" },
          medal(a.on ? MEDALS[a.id] || "trophy" : "lock", a.on ? "" : "off"), h("strong", null, a.name), h("span", { class: "small" }, a.desc), a.on ? null : h("span", { class: "sr" }, " (not yet)"))))),
      h("section", { class: "card" }, h("h2", { class: "card-title" }, "Start again"),
        h("p", { class: "muted" }, "Takes the game back to day one. Your progress is backed up first, so you can bring it back here. Your code, your database, your own stories, your job ads and your plan stay as they are."),
        G.backup ? h("p", { style: "margin: 10px 0" }, "Newest backup: " + tasksText(G.backup.tasks) + ", " + G.backup.xp + " XP, saved " + fmtDateTime(G.backup.at) + ".") : null,
        h("div", { class: "row-actions" },
          G.backup ? h("button", { class: "btn" + (p.missions_done ? "" : " primary"), type: "button", onclick: async () => {
            if (!confirm("Bring back " + tasksText(G.backup.tasks) + " from " + fmtDateTime(G.backup.at) + "? The progress you have now will be backed up in its place.")) return;
            try {
              const r = await api("/api/restore", {});
              live.forget(); ads.forget(); plan.forget(); show.forget();
              rv.last = null;
              await refresh();
              toast("Your progress is back: " + tasksText(r.tasks) + " done.", "good");
            } catch (e) { toast(e.message, "bad"); }
          } }, "Bring my progress back") : null,
          h("button", { class: "btn", type: "button", onclick: async () => {
            if (!confirm("Start again from day one? Your progress is backed up first, so you can bring it back on this page.")) return;
            try {
              await api("/api/reset", {});
              live.forget(); ads.forget(); plan.forget(); show.forget();
              Object.keys(localStorage).filter((k) => /^pl-(seen|steps)-/.test(k)).forEach((k) => localStorage.removeItem(k));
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
    spy = null;
    const r = parseRoute();
    document.querySelectorAll(".nav a").forEach((a) => {
      const on = a.dataset.tab === r.view || (a.dataset.tab === "roadmap" && (r.view === "level" || r.view === "task" || r.view === "show" || r.view === "plan"));
      a.classList.toggle("active", on);
      on ? a.setAttribute("aria-current", "page") : a.removeAttribute("aria-current");
    });
    let v;
    if (r.view === "level") v = viewLevel(r.arg);
    else if (r.view === "task") v = viewTask(r.arg);
    else if (r.view === "show") v = show.view(r.arg);
    else if (r.view === "wiki") v = viewWiki();
    else if (r.view === "review") v = viewReview();
    else if (r.view === "oncall") v = viewOncall();
    else if (r.view === "interview") v = r.arg === "talk" ? viewTalk() : live.view(r.arg);
    else if (r.view === "help") v = viewHelp();
    else if (r.view === "plan") v = plan.view();
    else if (r.view === "career") v = /^ads\b/.test(r.arg) ? ads.view(r.arg.slice(4)) : viewCareer();
    else v = viewRoadmap();
    if (location.hash !== renderedRoute) { v.classList.add("enter"); renderedRoute = location.hash; }
    const hadFocus = document.activeElement && document.activeElement.getAttribute("data-autofocus");
    if ($("#app").firstElementChild !== v) $("#app").replaceChildren(v);   // a page that stays the same keeps its cursor
    const af = $("#app").querySelector("[data-autofocus]");
    if (af && hadFocus) af.focus({ preventScroll: true });
    if (spy) spy();
  }

  // A sign for the plan that you're here, and which task is open: once a minute while you do something, and on every new page.
  let lastSign = 0;
  function here(now) {
    if (!G || (!now && Date.now() - lastSign < 60000)) return;
    lastSign = Date.now();
    const r = parseRoute();
    api("/api/here", { task: r.view === "task" || r.view === "show" ? r.arg : null }).then((x) => plan.week(x.week)).catch(() => {});
  }
  for (const e of ["pointerdown", "keydown", "scroll", "focus"]) addEventListener(e, () => here(), { passive: true });

  let lastHash = location.hash;
  window.addEventListener("hashchange", () => {
    const moved = location.hash !== lastHash;
    lastHash = location.hash;
    here(true);
    const go = () => { render(); if (moved) window.scrollTo(0, 0); land(); };
    // The browser blends the old page into the new one, and the big picture at the top changes its shape.
    if (!moved || calm() || document.hidden || !document.startViewTransition) { go(); return; }
    const t = document.startViewTransition(go);
    const enough = setTimeout(() => t.skipTransition(), 600);   // a window that draws no frames would wait forever
    t.ready.catch(() => {});                                    // skipped: the new page is there anyway
    t.finished.catch(() => {}).finally(() => clearTimeout(enough));
  });

  refresh().then(() => {
    here(true);
    // First visit: a one-minute tour. Players who already finished tasks have clearly found their way.
    if (!localStorage.getItem("pl-welcome") && G.player.missions_done === 0) showWelcome(0);
  }).catch((e) => {
    $("#app").replaceChildren(h("div", { class: "view" }, h("h1", null, "Can't reach the game server"),
      h("p", null, e.message), h("p", { class: "muted" }, "Start it from the project folder with: python -m datashift")));
  });
})();
