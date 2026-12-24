/* Data Shift's drawings: Playline's building, the rooms inside it, and the people who work there.
   Plain SVG made by hand, so the game needs no image files and works offline.

   ART.face(who)        a portrait (64 x 64)
   ART.room(place)      the room of a level (0 to 12), or of a page ("review", "help"...). 360 x 150, the floor starts at y = 126
   ART.round(name)      one part of an interview: "talk", "quiz", "code" or "design"
   ART.roof()           a crane, for the top of a tower that isn't finished
   ART.city(levels)     the office tower: every level is a floor, every task is a window */
(function () {
  "use strict";

  // ------------------------------------------------------------ small helpers
  const rect = (x, y, w, h, fill, r, more) => '<rect x="' + x + '" y="' + y + '" width="' + w + '" height="' + h + '" fill="' + fill + '"' + (r ? ' rx="' + r + '"' : "") + (more ? " " + more : "") + "/>";
  const circ = (x, y, r, fill, more) => '<circle cx="' + x + '" cy="' + y + '" r="' + r + '" fill="' + fill + '"' + (more ? " " + more : "") + "/>";
  const elli = (x, y, rx, ry, fill, more) => '<ellipse cx="' + x + '" cy="' + y + '" rx="' + rx + '" ry="' + ry + '" fill="' + fill + '"' + (more ? " " + more : "") + "/>";
  const shape = (d, fill, more) => '<path d="' + d + '" fill="' + fill + '"' + (more ? " " + more : "") + "/>";
  const line = (d, color, w, more) => '<path d="' + d + '" fill="none" stroke="' + color + '" stroke-width="' + w + '" stroke-linecap="round" stroke-linejoin="round"' + (more ? " " + more : "") + "/>";
  const group = (x, y, s, inner, more) => '<g transform="translate(' + x + " " + y + ") scale(" + s + ')"' + (more ? " " + more : "") + ">" + inner + "</g>";
  const times = (n, f) => Array.from({ length: n }, (_, i) => f(i)).join("");
  // The same "random" numbers every time, so a drawing never changes between two looks.
  const noise = (i) => { const x = Math.sin(i * 127.1 + 311.7) * 43758.5453; return x - Math.floor(x); };

  const GOLD = "#ffc95c", INK = "#241c33";

  // ------------------------------------------------------------ people
  // Every face has the same build, so they look like one team. Only hair, clothes and skin are different.
  const PEOPLE = {
    lena: { bg: "#1f9d7a", skin: "#f3c7a6", shade: "#dfa883", hair: "#8c3f24", top: "#f4efe6", top2: "#1d3f3a", style: "bob" },
    sam: { bg: "#3f78e0", skin: "#8a5a3c", shade: "#6f4630", hair: "#1d1722", top: "#ffb84d", top2: "#e39a2c", style: "crop", beard: true },
    maya: { bg: "#e08a1e", skin: "#efc9a0", shade: "#d9a878", hair: "#1f1a2b", top: "#5a2f5e", top2: "#ffffff", style: "long", blazer: true },
    daniel: { bg: "#8056d6", skin: "#d9a276", shade: "#bd845a", hair: "#33241f", top: "#23304f", top2: "#e9edf7", style: "wave", beard: true },
    jonas: { bg: "#dc5272", skin: "#f6d3ba", shade: "#e2b094", hair: "#d8a24a", top: "#35506e", top2: "#27405b", style: "side", glasses: true },
    priya: { bg: "#1494a8", skin: "#b97b50", shade: "#9b623d", hair: "#241a22", top: "#f2637e", top2: "#d64b67", style: "bun", earrings: true },
    // the interviewers. They work at other companies
    nora: { bg: "#c4506a", skin: "#f7d9c4", shade: "#e3b79c", hair: "#d9b45b", top: "#e9eef7", top2: "#2b4a5e", style: "bob", glasses: true },
    theo: { bg: "#23808a", skin: "#6e4530", shade: "#573423", hair: "#17131b", top: "#f0e3c8", top2: "#cdb98d", style: "crop", glasses: true },
    ines: { bg: "#d4702a", skin: "#dba67c", shade: "#bf875d", hair: "#3b2218", top: "#1f6d5c", top2: "#ffffff", style: "bun", earrings: true },
    marek: { bg: "#46578a", skin: "#efc8a8", shade: "#d6a684", hair: "#8d93a3", top: "#262b41", top2: "#e9edf7", style: "wave", beard: true },
    you: { bg: "#2a3354", skin: "#e8b88f", shade: "#cf9a70", hair: "#4a3140", top: "#2fc48d", top2: "#1f9d6f", style: "you", headset: true },
  };

  const HAIR_BACK = {
    bob: (c) => shape("M17.6 33C15.8 16 23.4 10 32 10s16.2 6 14.4 23c-.4 5.6-1.6 10-4.6 11.4H22.2C19.2 43 18 38.6 17.6 33z", c),
    long: (c) => shape("M17 34C15 15.5 23 9.6 32 9.6S49 15.5 47 34c.4 8 .8 14 2 19-4 2-9 2.6-17 2.6S19 55 15 53c1.2-5 1.6-11 2-19z", c),
    bun: (c) => circ(32, 9.5, 6.2, c) + shape("M18.5 32c-1-14 6-19 13.5-19s14.5 5 13.5 19l-2 5h-23z", c),
    you: (c) => shape("M18.4 31C17 15.5 24.5 10.8 32 10.8S47 15.5 45.6 31l-2 4.5H20.4z", c),
  };
  const HAIR_FRONT = {
    bob: (c) => shape("M19.6 28.5C18.6 17.5 24.8 12.4 33 12.6c7.8.2 12 6 11.4 15.6-4.2-1.2-8.6-4-11-7.8C31.2 24.6 25.6 27.6 19.6 28.5z", c),
    crop: (c) => shape("M19.8 27.5c-1.3-3-1-7.5 1.2-10.3C23 13.3 27.2 11.3 32 11.3s9 2 11 5.9c2.2 2.8 2.5 7.3 1.2 10.3-.7-3-1.8-5.2-3.4-6.4-5.6 1.3-12 1.3-17.6 0-1.6 1.2-2.7 3.4-3.4 6.4z", c),
    long: (c) => shape("M19.6 31.5c-1.2-11.5 4.4-18.6 12.4-18.9C40 12.9 45.6 20 44.4 31.5c-1.7-6.2-5.8-10.6-12-13.5C26.8 21 21.4 25.3 19.6 31.5z", c),
    wave: (c) => shape("M19.9 27.6c-1.5-4.6-.7-9.2 2.5-11.3 1-3.8 5.8-6 10-4.7 4.2-1.7 9.2.2 10.5 4 2.7 2.5 2.9 7.4 1.2 12-.8-2.6-1.6-4.3-2.9-5.6-3.2.9-6.3.4-8.8-1.2-3 2-6.8 2.4-9.9 1.5-1.2 1.2-1.9 2.9-2.6 5.3z", c),
    side: (c) => shape("M19.9 27.4c-1.7-5.5-.3-11.6 5-13.9 5.6-3.3 14.4-2.2 17.6 2.6 2.3 2.9 2.7 7.2 1.6 11.3-.8-2.7-1.9-4.7-3.5-6-5.5 1-11.6.2-15.7-2.4-1.9 2-3.7 5-5 8.4z", c),
    bun: (c) => shape("M19.7 29C18.7 18.5 24.3 12.9 32 12.9S45.3 18.5 44.3 29c-2.3-5.2-6.5-8.3-12.3-8.7-5.8.4-10 3.5-12.3 8.7z", c),
    you: (c) => shape("M20 28.5c-.8-9.5 4.8-14.6 12.4-14.6S44.6 19 44 28.5c-1.8-3.4-3.2-5.2-5-6.3-2 1.3-4.3 1.6-6.6 1.1-1.7 1.2-4 1.7-6 1.2-2.6.5-4.6 1.9-6.4 4z", c),
  };

  function bust(p) {
    let s = "";
    if (HAIR_BACK[p.style]) s += HAIR_BACK[p.style](p.hair);
    // shoulders and clothes
    s += shape("M8.5 66c0-11.5 8.5-16.6 23.5-16.6S55.5 54.5 55.5 66z", p.top);
    if (p.blazer) s += shape("M26 48.5 32 60l6-11.5 3 1L34 66h-4l-7-16.5z", p.top2) + shape("M25.5 49 31 66h-6.5l-5-14.8zM38.5 49 33 66h6.5l5-14.8z", p.top);
    else if (p.style === "bob") s += shape("M25 49.5c2 4.6 4.2 6.7 7 6.7s5-2.1 7-6.7z", p.top2);
    else if (p.style === "wave") s += shape("M25.5 46.5h13v5.2c-2 1.5-4.2 2.2-6.5 2.2s-4.5-.7-6.5-2.2z", p.top2);
    else s += shape("M24.5 49.6c1.6 4.2 4.3 6.3 7.5 6.3s5.9-2.1 7.5-6.3l-2-.9h-11z", p.top2);
    // neck and head
    s += shape("M27.3 38h9.4v10.3c-1.3 2.5-2.9 3.7-4.7 3.7s-3.4-1.2-4.7-3.7z", p.shade);
    s += circ(20.5, 30.5, 2.5, p.skin) + circ(43.5, 30.5, 2.5, p.skin);
    s += shape("M20.6 26c0-8 4.7-12.4 11.4-12.4S43.4 18 43.4 26v5.2c0 7.2-5.2 12-11.4 12s-11.4-4.8-11.4-12z", p.skin);
    if (p.beard) s += shape("M20.7 31.5c.9.8 1.7 1.9 2.3 3.3 2.2-1.4 5.3-2.1 9-2.1s6.8.7 9 2.1c.6-1.4 1.4-2.5 2.3-3.3-.1 7.4-5.2 12.2-11.3 12.2s-11.2-4.8-11.3-12.2z", p.hair, 'opacity=".86"');
    // the face: the same dots and lines for everybody
    s += circ(27.4, 29.6, 1.5, INK) + circ(36.6, 29.6, 1.5, INK);
    s += line("M25.3 25.9q2.1-1.3 4.2-.4M34.5 25.5q2.1-.9 4.2.4", p.hair === "#d8a24a" ? "#a87a2f" : p.hair, 1.3);
    s += line("M32 30.8l-.9 2.7h1.5", p.shade, 1.1);
    s += p.beard ? line("M28.9 37.2q3.1 2.1 6.2 0", "#fff", 1.5) : line("M28.7 37q3.3 2.7 6.6 0", "#a3474a", 1.4);
    if (!p.beard) s += circ(24.9, 34.2, 1.9, "#e8705f", 'opacity=".22"') + circ(39.1, 34.2, 1.9, "#e8705f", 'opacity=".22"');
    if (HAIR_FRONT[p.style]) s += HAIR_FRONT[p.style](p.hair);
    if (p.glasses) s += '<g fill="none" stroke="#23304f" stroke-width="1.3">' + '<circle cx="27.3" cy="29.7" r="3.9"/><circle cx="36.7" cy="29.7" r="3.9"/><path d="M31.2 29.3q.8-.6 1.6 0"/></g>';
    if (p.earrings) s += circ(20.3, 34.4, 1.3, GOLD) + circ(43.7, 34.4, 1.3, GOLD);
    if (p.headset) s += line("M19.2 29.5C18.6 16.5 25 9.8 32 9.8s13.4 6.7 12.8 19.7", "#eef2fb", 2.1) + rect(16.8, 27, 4.6, 8, "#eef2fb", 2.3) + rect(42.6, 27, 4.6, 8, "#eef2fb", 2.3);
    return s;
  }

  function face(who) {
    const p = PEOPLE[who];
    if (!p) return "";
    return '<svg viewBox="0 0 64 64" aria-hidden="true">' + rect(0, 0, 64, 64, p.bg) + circ(32, 34, 25, "#fff", 'opacity=".1"') + bust(p) + "</svg>";
  }
  // The signs of the companies where you have an interview.
  const BRANDS = {
    applebox: () => rect(0, 0, 64, 64, "#c4506a") + rect(14, 27, 36, 25, "#fff", 4) + rect(14, 27, 36, 8, "#ffd9df", 4) + rect(28.5, 27, 7, 12, "#c4506a", 1.5) +
      line("M32 26c0-5 1-8 4-11", "#fff", 3) + shape("M35 20c1-6 6-9 13-9 0 7-5 10-13 9z", "#7fe0a5"),
    hummi: () => rect(0, 0, 64, 64, "#23808a") + [[13, 26, 12], [21, 19, 26], [29, 11, 42], [37, 21, 22], [45, 15, 34]].map(([x, y, tall]) => rect(x, y, 5.6, tall, "#fff", 2.8)).join("") + circ(53.5, 32, 2.8, "#ffc95c"),
    kickaway: () => rect(0, 0, 64, 64, "#d4702a") + line("M37 14h8M41 14l6 31M47 45c-3-7-9-7-13-1H17", "#fff", 4.4) + circ(16, 48, 6, "#fff") + circ(48, 48, 6, "#fff") + circ(16, 48, 2.3, "#d4702a") + circ(48, 48, 2.3, "#d4702a") +
      line("M8 24h12M6 32h9", "#ffd3a8", 3),
    fennbank: () => rect(0, 0, 64, 64, "#46578a") + shape("M32 11 54 24H10z", "#fff") + [15, 28.5, 42].map((x) => rect(x, 28, 7, 17, "#fff", 1.5)).join("") + rect(11, 48, 42, 5.5, "#fff", 2) + circ(32, 19.4, 2.6, "#46578a"),
  };
  const brand = (id) => (BRANDS[id] ? '<svg viewBox="0 0 64 64" aria-hidden="true">' + BRANDS[id]() + "</svg>" : "");
  // The same person, standing behind something in a room.
  const person = (who, x, y, s) => group(x, y, s, bust(PEOPLE[who]));

  // ------------------------------------------------------------ rooms: one for each level
  // A room is 360 x 150 with the floor at y = 126. Walls and floor go on far outside the picture, so the same
  // drawing works as a small tile and as a wide banner. Things with class "glow" and "led" go out when a level is locked.
  const FLOOR = 126;
  const base = (wall, low, floor) => rect(-3000, -200, 6600, 326, wall) + rect(-3000, 98, 6600, 28, low) + rect(-3000, FLOOR, 6600, 400, floor) + rect(-3000, FLOOR, 6600, 3, "#fff", 0, 'opacity=".1"');
  const lamp = (x, len) => line("M" + x + " -200V" + len, "#fff", 1.4, 'opacity=".35"') +
    '<path class="glow" d="M' + (x - 9) + " " + (len + 9) + "h18l30 " + (FLOOR - len - 9) + "h-78z" + '" fill="' + GOLD + '" opacity=".16"/>' +
    shape("M" + (x - 12) + " " + (len + 9) + "a12 11 0 0 1 24 0z", "#f7f1e6") + elli(x, len + 9.5, 7, 2.2, GOLD, 'class="glow"');
  const plant = (x, y, s) => group(x, y, s, shape("M0-16C-16-18-20-32-18-40-6-38 0-28 0-16zM0-16C16-18 20-32 18-40 6-38 0-28 0-16zM0-14C-7-26-6-40 0-50 6-40 7-26 0-14z", "#46c98f") +
    shape("M0-14C-16-12-24-20-26-27-13-28-3-24 0-14zM0-14C16-12 24-20 26-27 13-28 3-24 0-14z", "#2fa873") + shape("M-10-14h20l-3 14H-7z", "#f0d9b8"));
  const crate = (x, y, w, h, c) => rect(x, y, w, h, c, 2) + rect(x, y, w, h * 0.28, "#fff", 2, 'opacity=".16"') + rect(x + w / 2 - 2, y, 4, h, "#000", 0, 'opacity=".12"');
  // a cloud, 46 wide, with its flat side at y = 8
  const puff = (c, o) => shape("M-19 8c-9 0-11-13-1-15 1-9 13-12 18-5 6-8 19-5 19 4 10 0 11 16 1 16z", c, o < 1 ? 'opacity="' + o + '"' : "");
  const LED = ["#5ff0b4", "#5ff0b4", "#5ff0b4", GOLD, "#ff7d6b"];

  const ROOMS = [
    // 0 · Onboarding: the lobby
    () => base("#1c6f60", "#175d51", "#0f443b") +
      '<use href="#pl-logo" x="54" y="24" width="42" height="42"/>' +
      rect(30, 86, 90, 26, "#d8694f", 9) + rect(36, 100, 78, 16, "#ee8567", 6) + rect(24, 96, 14, 24, "#c95a42", 6) + rect(112, 96, 14, 24, "#c95a42", 6) + rect(34, 118, 5, 8, "#3a221c") + rect(111, 118, 5, 8, "#3a221c") +
      lamp(196, 8) + person("lena", 166, 38, 0.82) +
      rect(224, 64, 28, 19, "#20344a", 2.5) + rect(226.5, 66.5, 23, 14, "#5b86a8", 1.5) + rect(235, 83, 6, 5, "#20344a") +
      rect(144, 87, 122, 7, "#ffe4b8", 2.5) + rect(150, 94, 110, 32, "#e0a25a", 2) + rect(150, 94, 110, 6, "#000", 0, 'opacity=".1"') + times(4, (i) => rect(160 + i * 24, 104, 17, 16, "#c98a45", 2)) +
      plant(284, 126, 0.82) +
      rect(308, 36, 46, 90, "#124a40", 3) + rect(312, 40, 38, 86, "#bfe9f2", 2) + shape("M312 104c10-8 24-10 38-4v26h-38z", "#7fc9a0") + circ(338, 58, 6, "#fff4c9") + rect(330, 40, 2.5, 86, "#124a40") + rect(325, 82, 2.5, 12, "#f0d9b8", 1),

    // 1 · The First Database: the server room
    () => base("#343d92", "#2b337d", "#1c2259") +
      times(3, (r) => rect(22 + r * 48, 28, 42, 98, "#161a45", 3) + times(8, (i) => rect(26 + r * 48, 34 + i * 11, 34, 7.5, "#28306d", 1.5) +
        times(3, (k) => circ(30.5 + r * 48 + k * 5, 37.8 + i * 11, 1.5, LED[Math.floor(noise(r * 40 + i * 7 + k) * 5)], 'class="led"')) + rect(47 + r * 48, 37, 10, 1.5, "#4a55a8") + rect(47 + r * 48, 37 + i * 11, 10, 1.5, "#4a55a8"))) +
      line("M146 122c14 6 26 4 42 2", "#ffb84d", 2.2) + line("M94 124c30 10 70 6 96 0", "#ff7d6b", 2.2) +
      lamp(222, 2) +
      times(3, (i) => rect(188, 100 - i * 23, 68, 17, i % 2 ? "#27b87f" : "#2fd08f") + elli(222, 117 - i * 23, 34, 7, i % 2 ? "#27b87f" : "#2fd08f") + elli(222, 100 - i * 23, 34, 7, "#8df5cd") + rect(196, 109 - i * 23, 12, 3, "#fff", 1.5, 'opacity=".55"')) +
      person("sam", 288, 42, 0.8) + rect(276, 90, 76, 6, "#dfe5ff", 2.5) + rect(282, 96, 6, 30, "#8f9be0") + rect(340, 96, 6, 30, "#8f9be0") + shape("M296 90l4-16h30l4 16z", "#1c2259") + circ(315, 82, 2.2, "#8df5cd"),

    // 2 · Storage and File Formats: the archive
    () => base("#84552a", "#704722", "#4a2f17") +
      rect(18, 14, 214, 112, "#5a3a1c", 3) + times(3, (r) => rect(23, 19 + r * 36, 204, 30, "#3f2812") + times(r === 1 ? 5 : 15, (i) => {
        if (r === 1) return crate(27 + i * 40, 60, 35, 25, ["#2fbf8a", "#f0b44c", "#5f93ee", "#ef7d5f", "#a583ea"][i]) +
          '<text x="' + (44.5 + i * 40) + '" y="77" text-anchor="middle" font-family="JetBrains Mono, Consolas, monospace" font-weight="700" font-size="8.5" fill="#fff">' + ["CSV", "JSON", "PARQ", "CSV", "AVRO"][i] + "</text>";
        const t = 20 + noise(r * 31 + i) * 8;
        return rect(26 + i * 13.4, 49 + r * 36 - t, 11, t, ["#ef7d5f", "#f6e3c2", "#2fbf8a", "#5f93ee", "#f0b44c", "#a583ea"][Math.floor(noise(i * 9 + r * 5) * 6)], 1.2) + rect(28.5 + i * 13.4, 54 + r * 36 - t, 6, 2, "#000", 0, 'opacity=".25"');
      })) +
      line("M196 8 172 126M212 8l-20 118", "#e8b672", 3.4) + times(7, (i) => line("M" + (193.5 - i * 2.9) + " " + (21 + i * 15) + "h15.5", "#e8b672", 2.6)) +
      lamp(300, 4) + person("priya", 274, 44, 0.8) + rect(250, 92, 104, 6, "#ffe4b8", 2.5) + rect(256, 98, 92, 28, "#c58a48", 2) + rect(268, 105, 68, 3, "#000", 1, 'opacity=".16"') +
      shape("M322 92l3-17h20l3 17z", "#f6e3c2") + shape("M326 75h18l-2-6h-14z", "#fff"),

    // 3 · Moving Data: the loading dock
    () => base("#a04d30", "#8a4027", "#552718") +
      line("M-3000 16H236M-3000 24H236", "#c96f4e", 4) + line("M236 16v30M228 24v22", "#c96f4e", 4) +
      rect(256, 22, 96, 104, "#3a1d14", 2) + rect(262, 28, 84, 98, "#ffd99b") + shape("M262 92c20-10 60-12 84-4v38h-84z", "#f2b766") +
      rect(272, 46, 64, 68, "#f7f5f1", 4) + rect(302.5, 46, 3, 68, "#c9c4bb") + '<use href="#pl-logo" x="279" y="58" width="17" height="17"/>' + rect(268, 112, 72, 7, "#2b2d42", 2) + rect(277, 118, 12, 8, "#1c1d2c", 2) + rect(319, 118, 12, 8, "#1c1d2c", 2) + rect(276, 103, 8, 5, "#ff6b57", 1) + rect(324, 103, 8, 5, "#ff6b57", 1) +
      times(8, (i) => shape("M256 " + (30 + i * 12) + "h6v6l-6 6z", GOLD) + shape("M346 " + (30 + i * 12) + "h6v6l-6 6z", GOLD)) +
      person("you", 190, 47, 0.84) +
      crate(24, 74, 28, 25, "#f0b870") + crate(66, 80, 22, 19, "#e39a55") + crate(134, 72, 30, 27, "#f0b870") + circ(149, 86, 4.5, "#fff", 'opacity=".7"') +
      rect(-3000, 98, 3248, 9, "#2b2d42", 4.5) + times(20, (i) => circ(-120 + i * 19, 102.5, 2.7, "#6f7390")) + rect(30, 107, 7, 19, "#3c3f59") + rect(112, 107, 7, 19, "#3c3f59") + rect(210, 107, 7, 19, "#3c3f59") +
      rect(122, 44, 7, 56, "#e8ecf7", 2) + rect(169, 44, 7, 56, "#e8ecf7", 2) + rect(117, 36, 64, 12, "#e8ecf7", 3) + circ(149, 42, 3, "#5ff0b4", 'class="led"') +
      '<path class="glow" d="M132 48h34l5 50h-44z" fill="#5ff0b4" opacity=".28"/>',

    // 4 · The Data Warehouse
    () => base("#2c6199", "#245282", "#173a5e") +
      lamp(66, 0) + lamp(162, 0) +
      times(2, (k) => times(3, (r) => times(3, (i) => {
        const w = 22 + noise(k * 50 + r * 11 + i) * 6, t = 18 + noise(k * 17 + r * 5 + i * 3) * 9;
        return crate(26 + k * 98 + i * 28.5, 51 + r * 36 - t, w, t, ["#f0b870", "#ef7d5f", "#5fd6a8", "#e8ecf7", "#f0b44c"][Math.floor(noise(k * 7 + r * 13 + i * 29) * 5)]);
      }))) +
      times(3, (k) => rect(16 + k * 98, 18, 6, 108, "#ff8a4c", 1)) + times(2, (r) => rect(16, 51 + r * 36, 202, 5, "#ff8a4c", 1)) + rect(16, 121, 202, 5, "#d96b30", 1) +
      person("maya", 276, 44, 0.62) +
      shape("M270 48h42v4h-38v40h-4z", "#3a3f57") + rect(308, 50, 4, 44, "#3a3f57") + rect(266, 84, 62, 26, "#ffc04a", 6) + rect(266, 98, 62, 12, "#e39f2b", 5) + rect(312, 76, 18, 16, "#e39f2b", 4) +
      rect(256, 40, 5, 78, "#3a3f57", 1) + rect(228, 97, 33, 4, "#3a3f57", 1) + crate(227, 70, 27, 27, "#5fd6a8") +
      circ(278, 113, 12, "#1c2136") + circ(278, 113, 5, "#8f98b8") + circ(318, 113, 12, "#1c2136") + circ(318, 113, 5, "#8f98b8"),

    // 5 · Data Modeling with dbt: the studio
    () => base("#5b3c9d", "#4d3288", "#34215f") +
      times(5, (i) => rect(16 + (i % 2) * 22, 26 + Math.floor(i / 2) * 22, 17, 17, ["#ffc95c", "#5ff0b4", "#ff9c8a", "#8fc1ff", "#ffc95c"][i], 1.5)) +
      rect(66, 14, 158, 88, "#d9d2ee", 4) + rect(70, 18, 150, 80, "#fdfcff", 2) +
      line("M145 58 95 36M145 58l50-22M145 58 95 81M145 58l50 23", "#b7a9dc", 2) +
      [[78, 26, "#2fbf8a"], [178, 26, "#f0a53c"], [78, 71, "#4f8df5"], [178, 71, "#f2637e"]].map(([x, y, c]) => rect(x, y, 34, 20, "#f1ecfb", 2.5) + rect(x, y, 34, 7, c, 2.5) + rect(x + 4, y + 10, 20, 2, "#c9bfe6") + rect(x + 4, y + 14.5, 14, 2, "#c9bfe6")).join("") +
      rect(124, 43, 42, 31, "#ece4fb", 3) + rect(124, 43, 42, 9, "#6d43cf", 3) + times(3, (i) => rect(129, 56 + i * 5.5, 28 - i * 5, 2.2, "#b7a9dc")) +
      rect(92, 102, 3, 24, "#a596d6") + rect(196, 102, 3, 24, "#a596d6") +
      lamp(292, 2) + person("lena", 268, 42, 0.84) + rect(240, 94, 114, 6, "#ffe4b8", 2.5) + rect(248, 100, 6, 26, "#c9a06a") + rect(340, 100, 6, 26, "#c9a06a") +
      crate(322, 78, 16, 16, "#f0a53c") + crate(338, 78, 14, 16, "#2fbf8a") + crate(330, 63, 15, 15, "#4f8df5"),

    // 6 · Automation with Airflow: the control room
    () => base("#176273", "#125261", "#0b3742") +
      rect(22, 12, 226, 80, "#061d26", 6) +
      line("M52 52h34M112 52c16 0 12-20 28-20h12M112 52c16 0 12 20 28 20h12M178 32c16 0 12 20 28 20M178 72c16 0 12-20 28-20", "#3f8ea0", 2) +
      [[32, 44, 1], [88, 44, 1], [152, 24, 1], [152, 64, 0], [204, 44, -1]].map(([x, y, on]) => rect(x, y, 27, 16, on > 0 ? "#2fd08f" : on === 0 ? GOLD : "#2c5563", 4, on === 0 ? 'class="led"' : "") +
        (on > 0 ? line("M" + (x + 9) + " " + (y + 8) + "l3.5 3.5 6-7", "#06301f", 2.2) : on === 0 ? circ(x + 13.5, y + 8, 3, "#5a3b00") : rect(x + 8, y + 7, 11, 2, "#6f9aa6"))).join("") +
      '<text class="led" x="32" y="30" font-family="JetBrains Mono, Consolas, monospace" font-weight="700" font-size="11" fill="' + GOLD + '">03:00</text>' +
      times(6, (i) => rect(32 + i * 7, 82 - i * 1.6, 4, 4 + i * 1.6, "#3f8ea0", 1)) +
      circ(306, 26, 15, "#eaf6f8") + circ(306, 26, 12.5, "#fff") + line("M306 26v-8M306 26l6 3", "#0b3742", 2) +
      person("daniel", 280, 44, 0.84) +
      rect(14, 102, 344, 6, "#d8f0f4", 2.5) + rect(20, 108, 332, 18, "#1d7487", 2) + times(12, (i) => rect(30 + i * 20, 113, 9, 4, LED[Math.floor(noise(i + 3) * 5)], 1, 'class="led"')) +
      shape("M108 102l3-9h36l3 9z", "#eaf6f8") + times(4, (i) => rect(114 + i * 8, 96, 5, 2.5, "#8fbcc6", 1)) +
      group(262, 90, 1, line("M0 12V0", "#eaf6f8", 1.6) + [["#ff7d6b", 0], [GOLD, 90], ["#5ff0b4", 180], ["#8fc1ff", 270]].map(([c, a]) => shape("M0 0C-1-7 4-11 9-10 8-5 5-1 0 0z", c, 'transform="rotate(' + a + ')"')).join("") + circ(0, 0, 1.8, "#fff")),

    // 7 · Data Quality and Incidents: the test lab
    () => base("#8b3b62", "#773153", "#4f1f38") +
      shape("M56 14c10 6 18 8 28 8 0 22-6 36-28 46-22-10-28-24-28-46 10 0 18-2 28-8z", "#ffd9e4") + shape("M56 21c7 4 13 5.5 21 6-.5 16-5.5 26-21 33.5C40.5 53 35.5 43 35 27c8-.5 14-2 21-6z", "#e2577d") + line("M46.5 40l7 7.5 13-15", "#fff", 4) +
      rect(108, 34, 92, 5, "#ffe9ef", 1.5) + [[116, "#5ff0b4"], [136, GOLD], [156, "#8fc1ff"], [176, "#ff9c8a"]].map(([x, c]) => rect(x, 14, 8, 20, "#fff", 3, 'opacity=".35"') + rect(x, 22, 8, 12, c, 3) + rect(x - 1.5, 12, 11, 3, "#ffe9ef", 1.5)).join("") +
      person("jonas", 262, 42, 0.86) +
      rect(-3000, 94, 3352, 6, "#ffe9ef", 2.5) + rect(-3000, 100, 3346, 26, "#a24a74") + times(6, (i) => rect(22 + i * 56, 105, 46, 17, "#8f3f65", 2) + rect(39 + i * 56, 109, 12, 2.5, "#ffe9ef", 1)) +
      rect(36, 78, 68, 16, "#fff", 2) + times(3, (r) => times(4, (i) => rect(41 + i * 15.5, 81.5 + r * 4, 11, 2.2, r === 1 && i === 2 ? "#ff5a49" : "#d9b9c7"))) +
      circ(81, 72, 17, "#bfe3f5", 'opacity=".5"') + '<circle cx="81" cy="72" r="17" fill="none" stroke="#2b1b2c" stroke-width="4"/>' + line("M94 84l12 10", "#2b1b2c", 5) +
      shape("M150 94l4-18v-12h12v12l4 18z", "#d9f4ff", 'opacity=".55"') + shape("M151.5 94l2.5-11h12l2.5 11z", "#5ff0b4") + rect(152, 61, 16, 4, "#ffe9ef", 1.5) +
      rect(200, 52, 22, 42, "#2b1b2c", 5) + circ(211, 61, 5, "#6d2f3d") + circ(211, 73, 5, "#6d5a2f") + circ(211, 85, 5, "#5ff0b4", 'class="led"') +
      rect(326, 74, 22, 20, "#2b1b2c", 3) + shape("M330 88a7 7 0 0 1 14 0z", "#ffe9ef") + line("M337 88l3.5-4.5", "#e2577d", 1.8),

    // 8 · Launch Day: the stage
    () => base("#2d2a6c", "#26235d", "#171536") +
      '<path class="glow" d="M60-10 20 126h96z" fill="#fff" opacity=".09"/><path class="glow" d="M300-10 246 126h104z" fill="' + GOLD + '" opacity=".13"/>' +
      rect(84, 12, 176, 86, "#0f1433", 6) + rect(88, 16, 168, 78, "#141b45", 3) +
      times(8, (i) => rect(100 + i * 18, 84 - (10 + i * 5.5 + noise(i) * 6), 11, 10 + i * 5.5 + noise(i) * 6, i === 7 ? GOLD : "#2fd08f", 2)) + line("M100 66C130 62 150 56 176 46s40-18 68-20", "#fff", 2.2) + circ(244, 26, 3.4, "#fff") +
      line("M-60-6C40 22 90 14 172 6s130 8 260-14", "#fff", 1, 'opacity=".5"') +
      [[8, 9], [40, 12.5], [72, 13], [104, 11], [204, 6.5], [236, 7], [268, 7.5], [300, 6.5], [332, 3]].map(([x, y], i) => shape("M" + x + " " + y + "h15l-7.5 14z", ["#ff7d6b", GOLD, "#5ff0b4", "#8fc1ff", "#f2637e", GOLD, "#a583ea", "#5ff0b4", "#ff7d6b"][i])).join("") +
      shape("M-3000-200H22c4 100-2 220-26 326H-3000z", "#b23a5e") + shape("M8-10c2 60 0 100-14 136M-14-10c2 60 0 100-14 136", "none", 'stroke="#8f2b4a" stroke-width="3" fill="none"') +
      rect(56, 112, 290, 14, "#5a52bd", 3) + rect(56, 112, 290, 4, "#8a82ea", 2) + rect(36, 119, 24, 7, "#4a43a3", 2) +
      person("maya", 282, 36, 0.88) + shape("M284 84h52l-5 30h-42z", "#ffe4b8") + shape("M284 84h52l-1.5 8h-49z", "#e0a25a") + '<use href="#pl-logo" x="302" y="95" width="14" height="14"/>' + line("M296 84c-2-8 0-12 6-14", "#d9d5f5", 1.8) + circ(303, 69, 3, "#1b1a3a") +
      times(16, (i) => rect(70 + noise(i) * 210, 2 + noise(i + 50) * 92, 4.5, 2.6, ["#ff7d6b", GOLD, "#5ff0b4", "#8fc1ff"][i % 4], 0.6, 'transform="rotate(' + Math.round(noise(i + 9) * 90) + " " + (72 + noise(i) * 210).toFixed(0) + " " + (3 + noise(i + 50) * 92).toFixed(0) + ')" class="glow"')),
    // 9 · Your Own Project: the fan shop
    () => base("#4c6424", "#415620", "#26330f") + lamp(96, 0) + lamp(250, 0) +
      // shirts on a rail
      line("M14 26h138", "#e9efd8", 2.4) + line("M22 26v-240M144 26v-240", "#e9efd8", 1.2, 'opacity=".5"') +
      times(4, (i) => group(33 + i * 34, 28, 1, line("M0-2v4M-9 6 0 2l9 4", "#e9efd8", 1.2) +
        shape("M-9 5-16 11l4 7 4-2.5v24H8v-24l4 2.5 4-7-7-6c-4 4-14 4-18 0z", ["#2fd08f", "#f7f1e6", "#2fd08f", "#ff7d6b"][i]) + shape("M-4 6.2c2.5 1.6 5.5 1.6 8 0l-1 3h-6z", "#000", 'opacity=".16"') +
        '<use href="#pl-logo" x="-5" y="18" width="10" height="10"/>')) +
      // scarves and mugs on two shelves
      rect(196, 22, 146, 4, "#d9b27a", 1) + rect(196, 58, 146, 4, "#d9b27a", 1) +
      times(5, (i) => rect(203 + i * 14, 26, 10, 24, ["#2fd08f", GOLD, "#ff7d6b", "#8fc1ff", "#2fd08f"][i], 1) + rect(203 + i * 14, 32, 10, 3, "#fff", 0, 'opacity=".55"') + rect(203 + i * 14, 41, 10, 3, "#fff", 0, 'opacity=".55"') +
        times(4, (k) => line("M" + (204.5 + i * 14 + k * 2.4) + " 50v3.5", "#fff", 0.9, 'opacity=".6"'))) +
      times(4, (i) => rect(282 + i * 15, 12, 9, 10, i % 2 ? "#f7f1e6" : "#2fd08f", 1.5) + '<path d="M' + (291 + i * 15) + ' 14h1.5a2.2 2.2 0 0 1 0 5h-1.5" fill="none" stroke="' + (i % 2 ? "#f7f1e6" : "#2fd08f") + '" stroke-width="1.4"/>') +
      // you, behind the counter, with your own pipeline on the screen
      person("you", 206, 52, 0.86) + rect(168, 100, 150, 7, "#f3dcae", 2.5) + rect(174, 107, 138, 19, "#b98a4c", 2) + rect(182, 111, 122, 2.5, "#000", 1, 'opacity=".14"') +
      rect(258, 72, 46, 28, "#10151f", 2.5) + rect(261, 75, 40, 22, "#1a2338", 1.5) + rect(252, 98.5, 58, 2.5, "#cfd6e6", 1.2) +
      times(3, (i) => circ(267 + i * 14, 82, 2.6, i === 2 ? GOLD : "#5ff0b4", 'class="led"')) + line("M269.6 82h8.8M283.6 82h8.8", "#7f8cb0", 1.2) + rect(265, 89, 30, 2, "#5ff0b4", 1, 'class="glow"') +
      // parcels, ready to go
      crate(20, 98, 34, 28, "#d9a765") + crate(58, 106, 26, 20, "#c98f4c") + crate(28, 80, 22, 18, "#e8bd80") + rect(33, 105, 9, 5, "#fff", 1, 'opacity=".7"') + plant(334, 126, 0.62),
    // 10 · Ship It Safely: the test line, and the robot that checks every parcel
    () => base("#46506b", "#3b4460", "#232a3f") + lamp(48, -6) + lamp(312, -6) +
      // the board: test, review, merge, publish
      rect(92, 8, 176, 32, "#10162a", 5) + rect(95, 11, 170, 26, "#18203a", 3) + line("M116 24h128", "#5ff0b4", 2, 'opacity=".55"') +
      times(4, (i) => circ(116 + i * 42.6, 24, 8.5, i === 3 ? "#ff8a4c" : "#2fd08f", 'class="led"') +
        line(i === 3 ? "M243.8 28.4v-8.4M240.4 23l3.4-3.4 3.4 3.4" : "M" + (112.4 + i * 42.6) + " 24.3l2.6 2.7 4.8-5.6", "#fff", 2)) +
      // the robot, with one hand on the gate
      line("M102 62V52", "#cfd6e6", 2) + circ(102, 50, 3.2, "#ff8a4c", 'class="led"') + rect(84, 60, 36, 25, "#dfe5f4", 8) + rect(88, 65, 28, 14, "#18203a", 5) +
      circ(96, 72, 2.8, "#5ff0b4", 'class="led"') + circ(108, 72, 2.8, "#5ff0b4", 'class="led"') + rect(97, 85, 10, 4, "#8f98b8") + rect(82, 88, 40, 30, "#b9c3dc", 6) + circ(102, 97, 3.6, "#ff8a4c", 'class="glow"') +
      line("M121 94c12 4 16-4 24-20", "#dfe5f4", 6) + circ(146, 72, 5, "#ff8a4c") + line("M83 94c-9 3-11 9-10 16", "#dfe5f4", 6) +
      person("jonas", 286, 52, 0.84) +
      // the gate
      '<path class="glow" d="M160 60h52l8 48h-68z" fill="#5ff0b4" opacity=".2"/>' + rect(148, 50, 9, 62, "#ff8a4c", 2) + rect(215, 50, 9, 62, "#ff8a4c", 2) + rect(143, 44, 86, 14, "#ff8a4c", 4) +
      times(6, (i) => shape("M" + (150 + i * 13) + " 58l6-14h5l-6 14z", "#232a3f", 'opacity=".7"')) +
      // the belt with its parcels: only the ones behind the gate have a green seal
      crate(14, 86, 30, 22, "#d9a765") + crate(171, 84, 30, 24, "#e8bd80") + crate(238, 86, 30, 22, "#d9a765") + crate(336, 84, 32, 24, "#c98f4c") +
      [253, 352].map((x) => circ(x, 97, 7, "#2fd08f") + line("M" + (x - 3) + " 97.2l2.2 2.3 4-4.6", "#fff", 1.8)).join("") +
      rect(-3000, 108, 6600, 6, "#aab4cf", 1) + rect(-3000, 114, 6600, 8, "#2b3350") + times(12, (i) => circ(-14 + i * 34, 118, 4.6, "#8f98b8") + circ(-14 + i * 34, 118, 1.7, "#232a3f")) +
      // this one has to go back
      '<g transform="rotate(-7 70 134)">' + crate(54, 124, 30, 21, "#b98a4c") + circ(69, 135, 7, "#f2637e") + line("M66.4 132.4l5.2 5.2M71.6 132.4l-5.2 5.2", "#fff", 1.8) + "</g>",
    // 11 · Into the Cloud: buckets on a cloud, a door for one key, and four workers. One of them has a mountain on the table
    () => base("#3d86bd", "#3479ad", "#d9ecf7") + circ(180, 6, 34, "#ffe9a8", 'opacity=".22"') + circ(180, 6, 20, "#ffe9a8", 'opacity=".5"') +
      [[60, 16, 0.8, 0.5], [286, 22, 1, 0.45], [150, 34, 0.55, 0.35], [226, 12, 0.5, 0.3]].map(([x, y, s, o]) => group(x, y, s, puff("#fff", o))).join("") +
      // the lake: three buckets full of files
      group(62, 124, 1.9, puff("#f4fafe", 1)) +
      [[14, 82, "#2fd08f"], [50, 76, GOLD], [86, 82, "#ff8a4c"]].map(([x, y, c]) =>
        times(4, (i) => rect(x + 4 + i * 5.6, y - 13 + noise(x + i) * 6, 7, 16, ["#fff", "#e6f1fa", "#fff", "#d3e6f5"][i], 1) + rect(x + 5.4 + i * 5.6, y - 9 + noise(x + i) * 6, 4, 1.4, c, 0.5)) +
        shape("M" + x + " " + y + "h31l-4 30h-23z", c) + rect(x - 1.5, y - 2, 34, 5, "#fff", 2.5, 'opacity=".85"') + shape("M" + (x + 4) + " " + (y + 9) + "h23l-.7 5h-21.6z", "#000", 'opacity=".12"')).join("") +
      // the door that opens for one key only
      group(158, 125, 1.05, puff("#f4fafe", 1)) + rect(137, 52, 42, 70, "#1f3f63", 4) + rect(141, 56, 34, 66, "#2f6fd0", 3) + rect(145, 61, 26, 20, "#5b95ea", 2) + rect(145, 86, 26, 30, "#5b95ea", 2) +
      circ(158, 97, 6.4, "#14243f") + shape("M155.4 98h5.2l1.8 9h-8.8z", "#14243f") +
      group(192, 74, 1, '<circle r="6.4" fill="none" stroke="' + GOLD + '" stroke-width="3.4"/>' + line("M0 6.4V26M0 19h6M0 25h7.4", GOLD, 3.4), 'class="glow"') +
      // the workers: a small pile for three of them, and a mountain for the fourth
      group(280, 128, 2.3, puff("#f4fafe", 1)) + rect(206, 104, 150, 5, "#f7f1e6", 2) + rect(212, 109, 5, 16, "#c9b48c") + rect(345, 109, 5, 16, "#c9b48c") +
      [[220, "#5ff0b4"], [246, "#5ff0b4"], [272, "#5ff0b4"], [299, "#ff7d6b"]].map(([x, c], i) =>
        line("M" + x + " 76v-6", "#1f3f63", 1.6) + circ(x, 69, 2.4, c, 'class="led"') + rect(x - 9, 75, 18, 14, "#f1f5fb", 4.5) + rect(x - 6.4, 78, 12.8, 7, "#14243f", 2.6) + circ(x - 2.8, 81.5, 1.4, c) + circ(x + 2.8, 81.5, 1.4, c) + rect(x - 7.5, 90, 15, 14, "#b9cfe2", 3) +
        (i < 3 ? rect(x - 6, 97, 6, 7, GOLD, 1) + rect(x + 0.6, 97, 6, 7, "#e0a43c", 1) + rect(x - 2.6, 90.4, 6, 7, "#ffdb8a", 1) : "")).join("") +
      times(21, (i) => { const r = Math.floor((Math.sqrt(8 * i + 1) - 1) / 2), k = i - r * (r + 1) / 2; return rect(328 - r * 4 + k * 8 - 3.6, 62 + r * 7, 7.4, 6.6, [GOLD, "#e0a43c", "#ffdb8a"][(i * 7) % 3], 1); }),
    // 12 · The Live Room: the match on the big screen, three belts that never stop, and Daniel, who sees everything
    () => base("#7b2f7f", "#66256a", "#e9d3ea") +
      // the match, and next to it the bets in five-minute windows. The last one is still open
      rect(14, 10, 128, 66, "#1b1230", 5) + rect(18, 14, 120, 58, "#2f9e5b", 2) + times(6, (i) => rect(18 + i * 20, 14, 10, 58, "#37ad66")) +
      rect(23, 19, 110, 48, "none", 1, 'stroke="#fff" stroke-width="1.3" opacity=".8"') + line("M78 19V67", "#fff", 1.3, 'opacity=".8"') + circ(78, 43, 10, "none", 'stroke="#fff" stroke-width="1.3" opacity=".8"') +
      rect(23, 31, 14, 24, "none", 0, 'stroke="#fff" stroke-width="1.3" opacity=".8"') + rect(119, 31, 14, 24, "none", 0, 'stroke="#fff" stroke-width="1.3" opacity=".8"') +
      [[42, 30], [56, 52], [66, 34], [90, 50]].map(([x, y]) => circ(x, y, 2.6, "#ffd86b")).join("") + [[74, 56], [96, 30], [106, 44], [114, 60]].map(([x, y]) => circ(x, y, 2.6, "#ff5a6e")).join("") + circ(101, 40, 2, "#fff", 'class="led"') +
      rect(55, 11, 46, 11, "#1b1230", 3) + '<text x="78" y="19.6" text-anchor="middle" font-family="JetBrains Mono, Consolas, monospace" font-weight="700" font-size="8.5" fill="#fff">1 : 0</text>' +
      rect(150, 29, 74, 47, "#1b1230", 5) + line("M156 69H218", "#8d79b5", 1) + [15, 23, 18, 34, 26].map((t, i) => rect(158 + i * 10, 69 - t, 7, t, i === 3 ? GOLD : "#8fc1ff", 1.5)).join("") +
      rect(208.5, 57, 7, 12, "none", 1.5, 'stroke="#f59bf2" stroke-width="1.4" stroke-dasharray="2.4 2" class="led"') +
      // on air
      line("M187 -200V12", "#fff", 1.2, 'opacity=".35"') + rect(161, 11, 52, 15, "#1b1230", 4) + rect(163.5, 13.5, 47, 10, "#e8304a", 2.5, 'class="glow"') + '<text x="187" y="21.4" text-anchor="middle" font-family="JetBrains Mono, Consolas, monospace" font-weight="700" font-size="7.6" fill="#fff">ON AIR</text>' +
      // Daniel at the control desk
      person("daniel", 262, 26, 0.98) + rect(236, 84, 3300, 7, "#f7e8f8", 2.5) + rect(242, 91, 3300, 35, "#a9559f", 2) +
      times(4, (i) => rect(250 + i * 27, 97, 21, 23, "#92458a", 2) + times(3, (k) => line("M" + (255 + i * 27 + k * 5.5) + " 101V116", "#5f2563", 1.6) + rect(253.4 + i * 27 + k * 5.5, 103 + noise(i * 3 + k) * 9, 3.4, 3.4, [GOLD, "#5ff0b4", "#ff7d9c"][k], 1))) +
      mug(334, 74, "#fff", true) +
      // three belts, one for each partition. The bets come from the match, and each player always takes the same belt
      [0, 1, 2].map((b) => { const y = 90 + b * 12, c = ["#5ff0b4", GOLD, "#8fc1ff"][b];
        return rect(-3000, y, 3210, 8, "#2a1536", 0) + rect(-3000, y, 3210, 1.4, "#fff", 0, 'opacity=".18"') + times(10, (i) => rect(-8 + i * 21 + noise(i + b * 17) * 9, y - 5, 11, 8.5, c, 1.6) + rect(-5.6 + i * 21 + noise(i + b * 17) * 9, y - 2.6, 6, 1.4, INK, 0.5, 'opacity=".45"')) + circ(210, y + 4, 5, "#d7b3d8") + circ(210, y + 4, 1.8, "#66256a"); }).join("") +
      // the box for the dead letters
      rect(217, 100, 17, 26, "#e8304a", 3) + rect(220, 105, 11, 2.6, "#1b1230", 1) + '<g transform="rotate(-14 226 98)">' + rect(219, 93, 13, 9, "#fff", 1) + line("M219.6 93.6l6 4.4 6-4.4", "#b9a3bd", 1) + "</g>",
  ];

  // ------------------------------------------------------------ the other places in the building, one for each page
  const mug = (x, y, c, steam) => shape("M" + x + " " + y + "h11v8a3 3 0 0 1-3 3h-5a3 3 0 0 1-3-3z", c) + '<path d="M' + (x + 11) + " " + (y + 2) + 'h2a2.5 2.5 0 0 1 0 5h-2" fill="none" stroke="' + c + '" stroke-width="1.6"/>' +
    (steam ? line("M" + (x + 3.5) + " " + (y - 3) + "c-2-3 2-4 0-7M" + (x + 7.5) + " " + (y - 3) + "c-2-3 2-4 0-7", "#fff", 1.2, 'opacity=".55" class="glow"') : "");
  const books = (x, y, w, h, seed, colors) => {   // one shelf, filled from left to right; every sixth place is a gap or a leaning book
    let s = "", at = x + 2;
    for (let i = 0; at < x + w - 9; i++) {
      const bw = 5.5 + Math.round(noise(seed + i) * 5), t = h * (0.66 + noise(seed * 2 + i) * 0.28), c = colors[Math.floor(noise(seed + i * 7) * colors.length)];
      if (i % 6 === 5) { s += rect(at + 4, y - t, bw - 1, t, c, 1, 'transform="rotate(12 ' + (at + 4) + " " + y + ')"'); at += bw + 11; continue; }
      s += rect(at, y - t, bw, t, c, 1) + rect(at + 1.5, y - t + 4, bw - 3, 1.8, "#fff", 0, 'opacity=".5"');
      at += bw + 1;
    }
    return s;
  };

  const PLACES = {
    // Daily review: the coffee corner. The cards on the line are the ones you learn.
    review: () => base("#56703a", "#4a6232", "#303f20") +
      line("M70 20C104 40 150 40 186 18", "#f6f1de", 1.4, 'opacity=".8"') +
      [[84, 29, -9, "#ffc95c"], [110, 35, -3, "#fff"], [136, 34.5, 4, "#8df5cd"], [161, 28, 10, "#ff9c8a"]].map(([x, y, a, c]) => '<g transform="rotate(' + a + " " + (x + 9) + " " + y + ')">' + rect(x, y, 19, 25, c, 2.5) + rect(x + 7.5, y - 3, 4, 7, "#c58a48", 1) +
        rect(x + 4, y + 9, 11, 2, INK, 1, 'opacity=".4"') + rect(x + 4, y + 13.5, 8, 2, INK, 1, 'opacity=".4"') + "</g>").join("") +
      rect(202, 32, 146, 5, "#f0d9b8", 1.5) + [[210, "#ff9c8a"], [230, "#fff"], [250, "#8fc1ff"]].map(([x, c]) => mug(x, 21, c)).join("") + rect(280, 14, 13, 18, "#fff", 2, 'opacity=".4"') + rect(280, 20, 13, 12, "#6b4226", 2) + rect(279, 11, 15, 4, "#c58a48", 1.5) +
      rect(299, 14, 13, 18, "#fff", 2, 'opacity=".4"') + rect(299, 23, 13, 9, "#e0a25a", 2) + rect(298, 11, 15, 4, "#c58a48", 1.5) + shape("M326 32l-3-10h18l-3 10z", "#e0744f") + shape("M332 22c-9-3-10-10-8-14 5 1 8 6 8 14zM332 22c9-3 10-10 8-14-5 1-8 6-8 14z", "#46c98f") +
      lamp(180, 2) +
      person("sam", 284, 40, 0.86) + mug(281, 78, "#fff", true) +
      rect(204, 48, 52, 42, "#2b2d42", 5) + rect(204, 48, 52, 12, "#454966", 5) + circ(212, 54, 2.2, "#5ff0b4", 'class="led"') + circ(219, 54, 2.2, GOLD, 'class="led"') + rect(216, 62, 28, 6, "#8f98b8", 2) + rect(222, 68, 3, 4, "#8f98b8") + rect(235, 68, 3, 4, "#8f98b8") + mug(224, 77, "#ffc95c") +
      rect(150, 88, 3300, 7, "#ffe9c9", 2.5) + rect(156, 95, 3300, 31, "#c58a48", 2) + times(5, (i) => rect(163 + i * 39, 100, 33, 22, "#b27a3c", 2) + rect(175 + i * 39, 104, 9, 2.5, "#ffe9c9", 1)) +
      crate(160, 72, 22, 16, "#f0b870") + '<g transform="rotate(-5 171 68)">' + rect(159, 66, 24, 5, "#fff", 1) + rect(160, 61, 24, 5, "#8df5cd", 1) + rect(158, 56, 24, 5, "#ffc95c", 1) + "</g>" +
      plant(116, 126, 0.9),

    // On call: the desk at night
    oncall: () => base("#262d55", "#1f2547", "#141931") +
      rect(38, 18, 116, 66, "#0c1130", 3) + times(16, (i) => circ((42 + noise(i + 4) * 108).toFixed(0), (22 + noise(i + 90) * 34).toFixed(0), 0.8, "#fff", 'opacity=".8"')) + circ(132, 35, 9, "#f3ecd2") + circ(129, 33, 2, "#ddd3b0") + circ(135, 38, 1.5, "#ddd3b0") +
      shape("M38 84V64h12v-8h14v14h10V52h16v18h9V60h13v12h10V56h15v10h17v18z", "#1b2250") + times(9, (i) => rect(42 + i * 12, 70 + noise(i + 5) * 8, 2.5, 3, GOLD)) + rect(94, 18, 3, 66, "#4a5390") + rect(38, 50, 116, 2.5, "#4a5390") + rect(34, 83, 124, 5, "#6470b8", 1.5) +
      '<path class="glow" d="M196 24 150-60h92z" fill="#ff5a49" opacity=".18"/><path class="glow" d="M196 24 120 0v60zM196 24l76-24v60z" fill="#ff5a49" opacity=".16"/>' + shape("M184 30a12 13 0 0 1 24 0z", "#ff5a49", 'class="led"') + rect(181, 30, 30, 5, "#dfe5ff", 1.5) +
      rect(226, 16, 62, 24, "#0c1130", 4) + '<text class="led" x="257" y="33.5" text-anchor="middle" font-family="JetBrains Mono, Consolas, monospace" font-weight="700" font-size="15" fill="#ff7d6b">02:47</text>' +
      person("you", 236, 42, 0.86) +
      rect(150, 56, 62, 38, "#0b0f26", 4) + rect(153, 59, 56, 32, "#2a1626", 2) + shape("M181 63l13 22h-26z", "#ff6b57", 'class="led"') + rect(179.8, 70, 2.4, 8, "#fff", 1) + circ(181, 81.5, 1.5, "#fff") + rect(177, 94, 8, 5, "#8f9be0") + rect(168, 98, 26, 2.5, "#8f9be0", 1) +
      rect(296, 60, 54, 34, "#0b0f26", 4) + rect(299, 63, 48, 28, "#141b45", 2) + times(5, (i) => rect(303, 67 + i * 4.6, [30, 38, 22, 34, 16][i], 2, i === 3 ? "#ff7d6b" : "#5ff0b4", 1, 'opacity=".9"')) + rect(320, 94, 7, 5, "#8f9be0") +
      rect(118, 99, 3300, 6, "#dfe5ff", 2.5) + rect(128, 105, 7, 21, "#8f9be0") + rect(336, 105, 7, 21, "#8f9be0") + rect(262, 105, 58, 21, "#3a4380", 2) + rect(284, 113, 14, 2.5, "#dfe5ff", 1) +
      mug(214, 88, "#ffc95c", true) + rect(126, 94, 20, 5, "#f7f5f1", 1.5, 'transform="rotate(-6 136 96)"') + line("M124 88c-3-2-4-5-3-8M147 85c3-3 3-6 2-8M119 90c-5-4-6-9-5-13M152 87c5-4 5-8 4-12", "#ff7d6b", 1.6, 'class="led"'),

    // Mock interview: the meeting room
    interview: () => base("#4a5d80", "#3f506f", "#2a364d") +
      rect(70, 12, 226, 66, "#bfe4f5", 3) + circ(96, 30, 9, "#fff4c9") + shape("M70 78V56h18V44h20v18h14V38h22v22h16V48h18v14h20V42h16v18h22V50h20v14h20v14z", "#8fbcd8") + shape("M70 78V66h26v-8h20v12h30V62h24v10h34v-8h22v8h30v-6h20v12z", "#6f9fc0") + rect(143, 12, 4, 66, "#dfe8f7") + rect(219, 12, 4, 66, "#dfe8f7") + rect(66, 76, 234, 5, "#dfe8f7", 1.5) +
      person("maya", 112, 45, 0.84) + person("jonas", 168, 45, 0.84) + person("you", 276, 45, 0.84) +
      shape("M206 28h36a7 7 0 0 1 7 7v10a7 7 0 0 1-7 7h-26l-10 8v-8a7 7 0 0 1-7-7V35a7 7 0 0 1 7-7z", "#fff") + '<text x="224" y="46.5" text-anchor="middle" font-family="Gabarito, Trebuchet MS, sans-serif" font-weight="800" font-size="19" fill="#5b3c9d">?</text>' +
      shape("M266 18h36a6 6 0 0 1 6 6v8a6 6 0 0 1-6 6v7l-8-7h-28a6 6 0 0 1-6-6v-8a6 6 0 0 1 6-6z", "#5ff0b4") + times(3, (i) => circ(276 + i * 8, 28, 2.2, "#0f443b")) +
      rect(92, 96, 262, 8, "#ffe4b8", 3) + rect(104, 104, 238, 22, "#c98a45", 3) + rect(104, 104, 238, 5, "#000", 0, 'opacity=".12"') +
      rect(150, 91, 26, 5, "#fff", 1, 'transform="rotate(-3 163 94)"') + rect(222, 86, 8, 10, "#d9f4ff", 1.5, 'opacity=".75"') + rect(222, 90, 8, 6, "#8fd3f2", 1.5, 'opacity=".9"') + rect(262, 86, 8, 10, "#d9f4ff", 1.5, 'opacity=".75"') + rect(262, 90, 8, 6, "#8fd3f2", 1.5, 'opacity=".9"') + mug(196, 85, "#ff9c8a") +
      plant(334, 126, 0.95),

    // Job ads: a big board in the corridor, and you in front of it
    jobs: () => base("#4d4a78", "#43406a", "#2d2a4b") +
      rect(58, 6, 190, 98, "#9a6b3f", 4) + rect(63, 11, 180, 88, "#d9b382", 2) + times(40, (i) => circ(70 + (i % 10) * 18.6, 17 + Math.floor(i / 10) * 24, 0.9, "#b98e55")) +
      [[70, 17, "#fff", -3, 0], [108, 15, "#ffe9c9", 2, 1], [146, 18, "#dff3ff", -1.5, 0], [186, 15, "#fff", 3, 2], [72, 60, "#dff7ea", 2, 1], [110, 58, "#fff", -2, 2], [149, 61, "#ffe1dc", 2.5, 0], [187, 58, "#fff7d6", -2.5, 1]].map(([x, y, c, turn, sign]) =>
        '<g transform="rotate(' + turn + " " + (x + 16) + " " + (y + 17) + ')">' + rect(x + 1.2, y + 1.6, 32, 35, "#000", 2, 'opacity=".16"') + rect(x, y, 32, 35, c, 2) + rect(x + 5, y + 8, 17, 3.4, "#4a5d80", 1.5) + times(3, (i) => rect(x + 5, y + 15 + i * 4.4, [22, 19, 13][i], 1.9, "#a9b3c9", 1)) +
        (sign === 1 ? circ(x + 25, y + 28.5, 5, "#2fc48d") + line("M" + (x + 22.7) + " " + (y + 28.6) + "l1.7 1.8 3.1-3.6", "#fff", 1.5) : sign === 2 ? rect(x + 19, y + 26, 10, 5, GOLD, 2.5) : "") + circ(x + 16, y + 1.5, 2.6, ["#ff7d6b", "#5f93ee", "#ffc95c"][(x + y) % 3]) + "</g>").join("") +
      lamp(292, 2) + person("you", 262, 50, 0.92) + shape("M262 126v-16c0-3 3-5 6-5h48c3 0 6 2 6 5v16z", "#6a4a8f") + rect(276, 98, 34, 21, "#20344a", 2.5) + rect(278.5, 100.5, 29, 16, "#8df5cd", 1.5) + rect(282, 104, 14, 2.4, "#1b6b52", 1) + rect(282, 109, 20, 2.4, "#1b6b52", 1) +
      plant(342, 126, 0.86),

    // Your plan: the drawing of the tower on the wall, a calendar, and a small model on the table
    plan: () => base("#274b8f", "#224280", "#152a58") +
      rect(56, 2, 140, 98, "#e9f1ff", 3) + rect(60, 6, 132, 90, "#2f62b8", 2) + times(10, (i) => line("M" + (72 + i * 12) + " 6v90", "#fff", 0.5, 'opacity=".17"')) + times(7, (i) => line("M60 " + (15 + i * 11) + "h132", "#fff", 0.5, 'opacity=".17"')) +
      times(6, (i) => rect(98, 74 - i * 11, 50, 11, i < 2 ? "#5f93ee" : "none", 0, 'stroke="#fff" stroke-width="1.2"' + (i < 2 ? "" : ' stroke-dasharray="3 2.6"')) + times(4, (k) => rect(103 + k * 11, 77.5 - i * 11, 7, 4.5, i < 2 ? GOLD : "none", 0.8, i < 2 ? 'class="glow"' : 'stroke="#fff" stroke-width=".8" opacity=".75"'))) +
      line("M84 85.5h84", "#fff", 1.6) + line("M160 19v66M156.500 19h7M156.500 85h7", GOLD, 1.2) + line("M98 13h50M98 10v6M148 10v6", GOLD, 1.2) + times(3, (i) => rect(68, 14 + i * 5, [18, 13, 16][i], 1.8, "#fff", 1, 'opacity=".7"')) +
      rect(209, 12, 56, 58, "#fff", 4) + shape("M209 16c0-2.200 1.800-4 4-4h48c2.200 0 4 1.800 4 4v9h-56z", "#ff7d6b") + rect(220, 8, 3, 8, "#d9e2f5", 1.5) + rect(251, 8, 3, 8, "#d9e2f5", 1.5) +
      times(20, (i) => { const x = 214 + (i % 5) * 9.6, y = 30 + Math.floor(i / 5) * 9.6; return i < 9 && i !== 5 ? rect(x, y, 7.6, 7.6, "#d8f5e7", 1.6) + line("M" + (x + 1.8) + " " + (y + 4) + "l1.500 1.600 2.700-3.200", "#148a5b", 1.2) : rect(x, y, 7.6, 7.6, i === 9 ? GOLD : "#e8ecf6", 1.6); }) +
      lamp(306, 0) + person("lena", 284, 38, 0.9) + rect(196, 98, 160, 7, "#ffe4b8", 2.5) + rect(204, 105, 144, 21, "#c58a48", 2) + rect(204, 105, 144, 5, "#000", 0, 'opacity=".12"') +
      times(3, (i) => rect(228, 88 - i * 10, 30, 10, ["#5b3c9d", "#6a48b3", "#7a56c6"][i], 0.8) + times(3, (k) => rect(231.5 + k * 8.5, 90.500 - i * 10, 6, 5, i < 2 || k < 1 ? GOLD : "#3b2670", 0.8, 'class="glow"'))) + rect(225, 66, 36, 2.4, "#ffe4b8", 1) + line("M268 98V56M218 58h54M232 58v6M268 50l-22 8M268 50l6 8", "#ff8a4c", 1.8) +
      rect(320, 90, 27, 8, "#5f93ee", 1.5) + rect(323, 84, 22, 6, "#fff", 1) + mug(203, 87, "#8df5cd", true),

    // The short way through a task: the lift, next to the stairs
    lift: () => base("#7c2f3b", "#6a2732", "#421620") +
      times(9, (i) => rect(38 + i * 20, FLOOR - (i + 1) * 13, 22, (i + 1) * 13, i % 2 ? "#944553" : "#9c4b59") + rect(37 + i * 20, FLOOR - (i + 1) * 13, 22, 2.6, "#e8b7a4", 1)) + line("M42 82L200 -20.700", "#e0b45c", 3) + times(4, (i) => line("M" + (52 + i * 40) + " " + (75.500 - i * 26) + "v" + 27, "#e0b45c", 1.6)) +
      rect(200, -40, 126, 166, "#8a3743") + rect(206, 0, 114, 126, "#b9862f", 5) + rect(210, 3, 106, 123, "#e0b45c", 4) + rect(238, 5, 50, 14, "#241c33", 3) + '<g class="glow">' + shape("M249 15.500l5-7 5 7z", GOLD) + line("M268 9.500l3.500-2v9M267.500 16.500h7", GOLD, 1.8) + "</g>" +
      rect(218, 22, 90, 104, "#fff1d2") + rect(218, 22, 90, 9, GOLD, 0, 'class="glow"') + times(3, (i) => rect(224 + i * 27, 36, 24, 62, "#f6dfae", 2)) + line("M222 84h82", "#c98a17", 2.4) + elli(263, 125, 40, 3, "#c58a48", 'opacity=".45"') +
      person("you", 237, 48, 0.82) + rect(234, 98, 58, 28, "#c58a48", 2) + rect(234, 98, 58, 6, "#000", 0, 'opacity=".12"') + rect(248, 108, 30, 12, "#ffe4b8", 2) + line("M255 111.500l-3.500 2.700 3.500 2.700M271 111.500l3.500 2.700-3.500 2.700M264.500 111l-3 6.500", "#7c2f3b", 1.5) +
      books(238, 98, 50, 11, 7, ["#5f93ee", "#46c98f", "#f0b44c", "#a583ea"]) +
      // the doors are as wide as in a real lift, and this small picture cuts off what's inside the wall
      '<svg x="218" y="22" width="90" height="104" viewBox="0 0 90 104"><g class="lift-l">' + rect(-26, 0, 45, 104, "#aeb8d4") + rect(-20, 7, 33, 90, "#c4cce2", 2) + rect(18, 0, 1.4, 104, "#7d88a8") + '</g><g class="lift-r">' + rect(71, 0, 45, 104, "#aeb8d4") + rect(77, 7, 33, 90, "#c4cce2", 2) + rect(70.6, 0, 1.4, 104, "#7d88a8") + "</g></svg>" +
      rect(329, 62, 13, 27, "#e0b45c", 3) + circ(335.5, 70, 3.8, GOLD, 'class="glow"') + shape("M333.500 71.300l2-2.800 2 2.800z", "#7c2f3b") + circ(335.5, 81, 3.8, "#8f6a22") + plant(342, 128, 0.62),

    // Knowledge base: the library
    wiki: () => base("#2b5a45", "#244d3b", "#183427") +
      rect(64, 6, 176, 120, "#7a4e2a", 3) + times(3, (r) => rect(69, 11 + r * 38, 81, 32, "#4a2d16") + rect(154, 11 + r * 38, 81, 32, "#4a2d16") + books(69, 43 + r * 38, 81, 32, 11 + r * 17, ["#ef7d5f", "#f6e3c2", "#46c98f", "#5f93ee", "#f0b44c", "#a583ea"]) + books(154, 43 + r * 38, 81, 32, 5 + r * 23, ["#f0b44c", "#5f93ee", "#f6e3c2", "#ef7d5f", "#46c98f", "#f2637e"])) +
      '<path class="glow" d="M338 40l30 86h-62z" fill="' + GOLD + '" opacity=".2"/>' + rect(336.5, 34, 3, 88, "#d9b98a") + rect(326, 121, 24, 5, "#d9b98a", 2) + shape("M326 40l6-18h12l6 18z", "#ffe4b8") + elli(338, 40, 12, 2.6, GOLD, 'class="glow"') +
      rect(256, 64, 70, 54, "#c95a42", 14) + person("priya", 262, 40, 0.88) + rect(248, 88, 18, 32, "#b14c36", 8) + rect(316, 88, 18, 32, "#b14c36", 8) + rect(260, 104, 62, 16, "#d8694f", 5) + rect(256, 118, 6, 8, "#3a221c") + rect(320, 118, 6, 8, "#3a221c") +
      shape("M291 88c-7-5-15-6-23-4v21c8-2 16-1 23 4 7-5 15-6 23-4V84c-8-2-16-1-23 4z", "#fff") + line("M291 88v20", "#c9c4bb", 1.5) + times(3, (i) => line("M273 " + (90 + i * 4.5) + "c5-.5 9 .3 13 2.5M309 " + (90 + i * 4.5) + "c-5-.5-9 .3-13 2.5", "#b9b2c9", 1.2)) +
      elli(196, 133, 60, 5, "#c95a42", 'opacity=".45"') + rect(200, 120, 34, 6, "#5f93ee", 1) + rect(203, 114, 30, 6, "#f0b44c", 1) + rect(199, 108, 32, 6, "#f6e3c2", 1),

    // Help: the workshop
    help: () => base("#8a6420", "#79571a", "#4d3710") +
      rect(84, 10, 150, 70, "#e8c48f", 4) + times(48, (i) => circ(94 + (i % 12) * 11.8, 20 + Math.floor(i / 12) * 16.5, 1, "#b98e55")) +
      rect(100, 30, 5, 34, "#b4552f", 2) + rect(91, 20, 24, 12, "#6b7390", 2.5) +
      line("M136 34v28", "#7d88a8", 6) + '<circle cx="136" cy="27" r="7" fill="none" stroke="#7d88a8" stroke-width="5"/>' + shape("M132.5 14h7v11h-7z", "#e8c48f") +
      rect(159, 20, 9, 20, "#e2577d", 3.5) + rect(162, 40, 3, 24, "#7d88a8", 1) +
      '<circle cx="200" cy="36" r="13" fill="#2f8fd8"/><circle cx="200" cy="36" r="5.5" fill="#e8c48f"/>' + line("M200 49c10 2 18 8 18 18", "#2f8fd8", 4) +
      lamp(264, 0) + person("lena", 270, 42, 0.86) +
      rect(-3000, 92, 3354, 7, "#ffe9c9", 2.5) + rect(-3000, 99, 3348, 27, "#a8752c") + times(5, (i) => rect(98 + i * 52, 104, 44, 18, "#94641f", 2) + rect(115 + i * 52, 109, 10, 2.5, "#ffe9c9", 1)) +
      rect(118, 56, 58, 36, "#2b2d42", 4) + rect(121.5, 59.5, 51, 29, "#8fd3f2", 2) + shape("M112 92h70l-4-4h-62z", "#c8d0e6") +
      circ(139, 71, 2, INK) + circ(155, 71, 2, INK) + line("M141 80q6-4.5 12 0", INK, 1.8) +
      '<g transform="rotate(-32 166 63)">' + rect(155, 59.5, 24, 8, "#ffe0bd", 4) + rect(163, 59.5, 8, 8, "#f2c08c") + "</g>" +
      rect(200, 70, 34, 22, "#fff", 4) + rect(211, 65, 12, 6, "#dfe5ff", 2) + rect(214, 74, 6, 14, "#ff5a49", 1) + rect(210, 78, 14, 6, "#ff5a49", 1) +
      line("M238 92c6-14 14-14 18-6", "#2b2d42", 2.6) + circ(257, 88, 4.5, "#7d88a8") + mug(330, 81, "#8df5cd", true),
  };

  function room(place, fit) {
    const draw = ROOMS[place] || PLACES[place];
    if (!draw) return "";
    return '<svg class="room-art" viewBox="0 0 360 150" preserveAspectRatio="' + (fit || "xMidYMax slice") + '" aria-hidden="true">' + draw() + "</svg>";
  }

  // The place above a tower that isn't finished: a crane with the next floor. 220 x 74, the floors start at the bottom
  const roof = () => '<svg viewBox="0 0 220 74" class="roof-art" aria-hidden="true">' + rect(176, 14, 7, 60, "#ff8a4c") + times(5, (i) => line("M176 " + (18 + i * 12) + "l7 11", "#00000044", 1.2)) +
    rect(34, 14, 172, 5.5, "#ff8a4c", 1) + line("M179.500 3 66 14M179.500 3l24 11", "#ff8a4c", 1.5) + shape("M175 14l4.500-13 4.500 13z", "#ff8a4c") + rect(190, 19, 17, 12, "#5b6485", 2) + rect(168, 20, 13, 12, "#f7f1e6", 2) +
    line("M92 19v18M92 37 66 47M92 37l26 10", "#ffcfae", 1.2) + rect(60, 47, 64, 12, "#7b86ad", 1.5) + times(5, (i) => rect(65 + i * 11.5, 50, 8, 6, "#1b2340", 1)) + "</svg>";

  // ------------------------------------------------------------ the city, with Playline's tower
  // levels: [{id, name, unlocked, done, missions: [{status}]}]. One floor for each level, one window for each task.
  // The colours come from CSS (.city.morning, .day, .evening, .night), so the light changes with the real time.
  function skyline(seed, n, low, high, cls) {
    let x = -40, d = "";
    for (let i = 0; i < n; i++) {
      const w = 34 + noise(seed + i) * 46;
      const t = low + noise(seed * 3 + i) * (high - low);
      const y = (316 - t).toFixed(0);
      d += "M" + x.toFixed(0) + " 316V" + y + "h" + (w * (noise(seed + i * 5) > 0.7 ? 0.4 : 0)).toFixed(0) + "v-9h" + (w * (noise(seed + i * 5) > 0.7 ? 0.25 : 0)).toFixed(0) + "v9H" + (x + w).toFixed(0) + "V316z";
      x += w + (noise(seed + i * 11) > 0.6 ? 6 : 0);
    }
    return '<path class="' + cls + '" d="' + d + '"/>';
  }

  function city(levels) {
    const X = 846, W = 206, SIDE = 34, GROUND = 316, H = Math.min(25, Math.floor(253 / levels.length));   // the whole tower fits under the sky
    const done = levels.filter((l) => l.done).length;
    const all = done === levels.length;
    const built = all ? levels.length : Math.min(levels.length, done + 1);
    const top = GROUND - built * H;
    let s = "";

    // sky
    s += '<g class="stars">' + times(46, (i) => circ((noise(i) * 1200).toFixed(0), (noise(i + 70) * 170).toFixed(0), (0.6 + noise(i + 30) * 1.1).toFixed(1), "#fff", 'opacity="' + (0.35 + noise(i + 12) * 0.6).toFixed(2) + '"' + (i % 6 === 0 ? ' class="twinkle"' : ""))) + "</g>";
    s += '<g class="sun">' + circ(0, 0, 46, "#fff", 'opacity=".12"') + circ(0, 0, 34, "#fff", 'opacity=".16"') + circ(0, 0, 24, "currentColor") + "</g>";
    s += '<g class="moon">' + circ(0, 0, 38, "#fff", 'opacity=".07"') + circ(0, 0, 20, "#f3ecd2") + circ(-6, -4, 4, "#ddd3b0") + circ(6, 6, 3, "#ddd3b0") + circ(5, -8, 2, "#ddd3b0") + "</g>";
    const cloud = (x, y, k, cls) => '<g class="cloud ' + cls + '">' + group(x, y, k, shape("M0 20c-10 0-14-14-3-17C-2-8 14-12 20-3 28-12 46-8 45 3c12-1 15 17 2 17z", "currentColor")) + "</g>";
    s += cloud(742, 60, 1.1, "c1") + cloud(776, 156, 0.8, "c2") + cloud(1096, 58, 1.2, "c3");
    s += skyline(3, 30, 60, 150, "far") + skyline(9, 32, 26, 92, "mid");
    s += '<g class="citylights">' + times(40, (i) => rect((noise(i + 200) * 1200).toFixed(0), (270 + noise(i + 240) * 40).toFixed(0), 3, 4, GOLD, 0, 'opacity="' + (0.35 + noise(i) * 0.5).toFixed(2) + '"')) + "</g>";

    // street
    s += '<rect class="ground" x="-3000" y="' + GROUND + '" width="7200" height="600"/><rect class="kerb" x="-3000" y="' + GROUND + '" width="7200" height="5"/>' + times(24, (i) => rect(-60 + i * 56, 341, 26, 2.5, "#fff", 1, 'opacity=".28"'));

    // floors that don't exist yet: only a plan
    for (let i = built; i < levels.length; i++) s += '<rect class="plan" x="' + X + '" y="' + (GROUND - (i + 1) * H) + '" width="' + W + '" height="' + H + '"/>';

    // the crane, until everything is built
    if (!all) {
      const c = Math.max(26, top - 62), hook = X + 92;
      s += '<g class="crane">' + rect(1108, c, 8, GROUND - c, "currentColor") + times(Math.floor((GROUND - c) / 14), (i) => line("M1108 " + (c + i * 14) + "l8 14", "#00000055", 1.2)) +
        shape("M" + (X + 30) + " " + (c + 10) + "h320v6H" + (X + 30) + "z", "currentColor") + line("M1112 " + (c - 14) + "L" + (X + 60) + " " + (c + 10) + "M1112 " + (c - 14) + "l72 24", "currentColor", 1.6) + shape("M1108 " + c + "l4-16 4 16z", "currentColor") +
        rect(1160, c + 14, 24, 16, "#5b6485", 2) + rect(1100, c + 16, 15, 14, "#f7f1e6", 2) +
        '<g class="load">' + line("M" + hook + " " + (c + 16) + "V" + (top - 24), "currentColor", 1.3) + line("M" + hook + " " + (top - 24) + "l-26 9M" + hook + " " + (top - 24) + "l26 9", "currentColor", 1.1) + rect(hook - 30, top - 15, 60, 8, "#ff8a4c", 1.5) + "</g></g>";
    }

    // the tower
    s += '<path class="side" d="M' + (X + W) + " " + top + "l" + SIDE + " 9V" + GROUND + "h-" + SIDE + 'z"/>';
    for (let i = 0; i < built; i++) {
      const l = levels[i], ms = l.missions, n = Math.max(1, ms.length);
      const y = GROUND - (i + 1) * H, gap = n > 9 ? 4 : 6, w = (W - 18 - (n - 1) * gap) / n;
      let f = '<rect class="facade' + (l.done ? "" : " new") + '" x="' + X + '" y="' + y + '" width="' + W + '" height="' + H + '"/>';
      f += ms.map((m, k) => '<rect class="win ' + (m.status === "done" ? "on" : m.status === "open" ? "now" : "") + (m.type === "boss" ? " boss" : "") + '" style="--i:' + (i * 5 + k) + '" x="' + (X + 9 + k * (w + gap)).toFixed(1) + '" y="' + (y + 7) + '" width="' + w.toFixed(1) + '" height="13" rx="1.5"/>').join("");
      f += '<rect class="slab" x="' + (X - 3) + '" y="' + (y - 1.5) + '" width="' + (W + 6) + '" height="3"/>';
      f += '<path class="sideline" d="M' + (X + W) + " " + y + "l" + SIDE + ' 9"/><path class="sidewin' + (l.done ? " on" : "") + '" d="M' + (X + W + 8) + " " + (y + 9.5) + "l18 4.6v9l-18-4.6z" + '"/>';
      const tip = "Level " + l.id + ": " + l.name + " · " + ms.filter((m) => m.status === "done").length + " of " + ms.length + " tasks";
      s += '<a class="lvl-floor" href="#/level/' + l.id + '" aria-label="' + tip.replace(/"/g, "") + '"><title>' + tip.replace(/&/g, "&amp;").replace(/</g, "&lt;") + "</title>" + f + "</a>";
    }
    s += '<rect class="slab" x="' + (X - 5) + '" y="' + (top - 4) + '" width="' + (W + 10) + '" height="5" rx="1"/>';

    // the roof: a sign and flags when the tower is finished, and a small sign by the door before that
    if (all) {
      s += rect(X + 62, top - 9, 3, 7, "#8f98b8") + rect(X + 182, top - 9, 3, 7, "#8f98b8") + '<g class="sign"><rect x="' + (X + 48) + '" y="' + (top - 42) + '" width="152" height="34" rx="7" fill="#0b8a5f"/><use href="#pl-logo" x="' + (X + 54) + '" y="' + (top - 38) + '" width="26" height="26"/>' +
        '<text x="' + (X + 88) + '" y="' + (top - 18) + '" class="signtext" font-size="23">Playline</text></g>';
      s += '<g class="party">' + [[770, 66], [1136, 90], [720, 138]].map(([x, y], k) => times(12, (i) => line("M" + (x + Math.cos(i * 0.5236) * 11).toFixed(1) + " " + (y + Math.sin(i * 0.5236) * 11).toFixed(1) + "L" + (x + Math.cos(i * 0.5236) * 27).toFixed(1) + " " + (y + Math.sin(i * 0.5236) * 27).toFixed(1), [GOLD, "#ff7d6b", "#5ff0b4"][k], 2.6))).join("") + "</g>";
    } else {
      s += '<g class="streetsign">' + rect(782, 296, 4, 20, "#5b6485") + rect(816, 296, 4, 20, "#5b6485") + '<rect x="768" y="272" width="66" height="25" rx="5" fill="#0b8a5f"/><use href="#pl-logo" x="771" y="275" width="19" height="19"/><text x="794" y="288.5" class="signtext" font-size="10.5">Playline</text>' + "</g>";
    }

    // trees and street lamps
    const tree = (x, k) => group(x, GROUND, k, rect(-2.5, -22, 5, 22, "#5a4034") + '<circle class="leaf" cx="0" cy="-34" r="17"/><circle class="leaf2" cx="-9" cy="-26" r="10"/><circle class="leaf" cx="10" cy="-27" r="10"/>');
    const post = (x) => '<path class="beam" d="M' + (x - 5) + " " + (GROUND - 52) + "h10l20 52h-50z" + '"/>' + rect(x - 1.2, GROUND - 54, 2.4, 54, "#5b6485") + '<rect class="bulb" x="' + (x - 6) + '" y="' + (GROUND - 57) + '" width="12" height="5" rx="2"/>';
    s += tree(652, 1) + tree(690, 0.75) + tree(1146, 1.05) + tree(1178, 0.8) + tree(470, 0.85) + post(742) + post(560) + post(1098);
    return '<svg class="city-art" viewBox="0 0 1200 360" preserveAspectRatio="xMaxYMax slice" role="group" aria-label="Playline\'s office: every floor is a level, every window is a task">' + s + "</svg>";
  }

  function daytime(hour) {
    const h = hour == null ? new Date().getHours() : hour;
    return h >= 5 && h < 11 ? "morning" : h >= 11 && h < 17 ? "day" : h >= 17 && h < 21 ? "evening" : "night";
  }

  // The four parts of an interview, 320 x 150: a talk, a card with a question, an editor, and a board with a pipeline.
  const bubble = (x, y, w, fill, inner) => rect(x, y, w, 34, fill, 9) + shape("M" + (x + 14) + " " + (y + 32) + "h14l-14 12z", fill) + inner;
  const ROUNDS = {
    talk: () => rect(0, 0, 320, 150, "#4a5d80") + rect(0, 112, 320, 38, "#2a364d") + circ(262, 34, 62, "#fff", 'opacity=".06"') + circ(262, 34, 38, "#fff", 'opacity=".06"') +
      person("nora", 40, 58, 1.02) + person("you", 214, 58, 1.02) + rect(24, 116, 272, 9, "#ffe4b8", 4) + rect(36, 125, 248, 25, "#c98a45") + rect(36, 125, 248, 5, "#000", 0, 'opacity=".12"') +
      bubble(98, 16, 74, "#fff", times(3, (i) => rect(108, 24 + i * 7, [52, 40, 28][i], 3.4, "#a9b6d3", 1.7))) + rect(150, 62, 62, 32, "#5ff0b4", 9) + shape("M212 78v16l12 8z", "#5ff0b4") + times(2, (i) => rect(160, 72 + i * 8, [42, 30][i], 3.6, "#0f443b", 1.8)) +
      rect(150, 108, 11, 9, "#fff", 2) + line("M161 110c5 0 5 5 0 5", "#fff", 1.8),
    quiz: () => rect(0, 0, 320, 150, "#5b3c9d") + rect(0, 112, 320, 38, "#3b2670") + times(14, (i) => circ(noise(i) * 320, noise(i + 40) * 108, 1.3 + noise(i + 80) * 1.6, "#fff", 'opacity=".22"')) +
      rect(116, 26, 78, 104, "#8d70cf", 10, 'transform="rotate(-13 155 78)"') + rect(120, 22, 78, 104, "#cdbcf6", 10, 'transform="rotate(-4 159 74)"') + rect(126, 20, 78, 104, "#fff", 10, 'transform="rotate(6 165 72)"') +
      group(165, 72, 1, '<text x="0" y="20" text-anchor="middle" font-family="Gabarito, Trebuchet MS, sans-serif" font-weight="800" font-size="60" fill="#5b3c9d">?</text>', 'transform-origin="center"') +
      circ(252, 66, 30, "#fff") + circ(252, 66, 24, "#efe9ff") + shape("M252 66V42a24 24 0 0 1 24 24z", GOLD) + line("M252 66V48M252 66h13", "#3b2670", 3.4) + rect(247, 29, 10, 7, "#fff", 2) + rect(44, 52, 44, 9, "#ffc95c", 4.5) + rect(34, 70, 54, 9, "#b99bff", 4.5) + rect(50, 88, 38, 9, "#5ff0b4", 4.5),
    code: () => rect(0, 0, 320, 150, "#2c6199") + rect(0, 112, 320, 38, "#1b3f66") + rect(50, 16, 220, 118, "#0a0f1f", 10) + rect(50, 16, 220, 17, "#1c2542", 10) + rect(50, 26, 220, 7, "#1c2542") + times(3, (i) => circ(62 + i * 10, 24.5, 2.8, ["#ff7d6b", "#ffc95c", "#3ddc9b"][i])) +
      [[0, [[34, "#b79aff"], [46, "#dde4f6"]]], [0, [[24, "#b79aff"], [58, "#ffbe62"]]], [10, [[20, "#b79aff"], [40, "#dde4f6"], [16, "#3ddc9b"]]], [0, [[38, "#b79aff"], [28, "#dde4f6"]]], [0, [[30, "#7fabff"], [22, "#ff9c70"], [34, "#dde4f6"]]]].map(([left, parts], row) => {
        let x = 76 + left;
        return rect(60, 46 + row * 14, 6, 5, "#3a456b", 2) + parts.map(([w, c]) => { const bar = rect(x, 46 + row * 14, w, 5, c, 2.5); x += w + 7; return bar; }).join("");
      }).join("") + rect(158, 115, 2.4, 11, "#fff") + circ(262, 112, 25, "#fff") + circ(262, 112, 20, "#dcf5ea") + line("M253 112l6.500 7 12-14", "#148a5b", 5),
    design: () => rect(0, 0, 320, 150, "#1c6f60") + rect(0, 112, 320, 38, "#114a40") + rect(30, 12, 206, 100, "#d9b98a", 5) + rect(35, 17, 196, 90, "#fff", 3) +
      [[48, 30, "#8fd8ff"], [110, 30, "#ffc95c"], [172, 30, "#3ddc9b"], [110, 72, "#ff9c70"], [172, 72, "#b99bff"]].map(([x, y, c]) => rect(x, y, 38, 23, c, 5) + rect(x + 7, y + 8, 24, 3, "#241c33", 1.5, 'opacity=".45"') + rect(x + 7, y + 13, 15, 3, "#241c33", 1.5, 'opacity=".3"')).join("") +
      line("M88 41.500h17M150 41.500h17M129 55v13M150 83.500h17", "#3a456b", 2.4) + times(2, (i) => shape("M" + (104 + i * 62) + " 37l7 4.500-7 4.500z", "#3a456b")) + shape("M124.500 66l4.500 7 4.500-7zM166 79l7 4.500-7 4.500z", "#3a456b") + circ(67, 83, 9, "none", 'stroke="#e25c4a" stroke-width="2.400"') + line("M63 83l3 3.500 6-7", "#e25c4a", 2.4) +
      person("you", 236, 58, 1.02) + rect(222, 107, 22, 4, "#ff7d6b", 2),
  };
  const round = (name) => '<svg viewBox="0 0 320 150" preserveAspectRatio="xMidYMid slice" aria-hidden="true">' + ROUNDS[name]() + "</svg>";

  window.ART = { face, brand, room, round, roof, city, daytime, PEOPLE };
})();
