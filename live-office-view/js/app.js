(function () {
  "use strict";
  var NS = "http://www.w3.org/2000/svg";
  var W = 1200, H = 560;
  var TEAL = "#0F5257", TEALD = "#0B3A3E", GOLD = "#E8A33D", PAPER = "#F7F3EC", INK = "#0B3336";
  var SKIN = ["#C98F68", "#8D5A3B", "#F0C4A0", "#6B4430", "#E3AE86", "#A8714C"];
  var SHIRT = ["#1B7A80", "#0F5257", "#3E9AA0", "#5B6F73", "#2C8A7A", "#0B3A3E"];
  var HAIR = ["#2B1B12", "#1A1A1A", "#5A3A22", "#111", "#7A4B2A", "#2B1B12"];
  var COLX = [50, 275, 500], ROWY = [70, 316], CORR = 291, DOORX = 760;
  var ROOM = { x: 760, y: 150, w: 190, h: 290 };
  var WALL = { x: 985, y: 110, w: 190, h: 370 };
  var STATE_LABEL = { working: "Working", waiting: "Waiting", need: "Needs you", done: "Done" };

  var officeEl = document.getElementById("office");
  var deskListEl = document.getElementById("desk-list");
  var feedEl = document.getElementById("feed");
  var clockEl = document.getElementById("clock");
  var doneEl = document.getElementById("done-count");
  var waitEl = document.getElementById("wait-count");
  var toggleBtn = document.getElementById("toggle");
  var reduce = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  var paused = reduce, stopped = false;
  var data, svg, cardLayer, desks = {}, queue = [], doneCount = 0, doneSlot = 0, clockMin = 0, wallSlots = [], activeAnims = [];

  function el(name, attrs, parent, text) {
    var n = document.createElementNS(NS, name);
    for (var k in attrs) n.setAttribute(k, attrs[k]);
    if (text != null) n.textContent = text;
    if (parent) parent.appendChild(n);
    return n;
  }
  function sleep(ms) {
    return new Promise(function (res) {
      var left = ms;
      (function step() {
        if (stopped) return res();
        if (!paused) left -= 50;
        if (left <= 0) return res();
        setTimeout(step, 50);
      })();
    });
  }
  function fmtClock(startStr, addMin) {
    var m = /^(\d+):(\d+) (AM|PM)$/.exec(startStr) || [0, "9", "00", "AM"];
    var h = parseInt(m[1], 10) % 12 + (m[3] === "PM" ? 12 : 0), mi = parseInt(m[2], 10) + addMin;
    h = (h + Math.floor(mi / 60)) % 24; mi = mi % 60;
    var ap = h >= 12 ? "PM" : "AM", h12 = h % 12 === 0 ? 12 : h % 12;
    return h12 + ":" + (mi < 10 ? "0" : "") + mi + " " + ap;
  }

  function drawBackground() {
    var defs = el("defs", {}, svg);
    var g = el("linearGradient", { id: "glass", x1: "0", y1: "0", x2: "1", y2: "1" }, defs);
    el("stop", { offset: "0", "stop-color": "#FFFFFF", "stop-opacity": ".75" }, g);
    el("stop", { offset: "1", "stop-color": "#9FD3D6", "stop-opacity": ".35" }, g);
    el("rect", { x: 0, y: 0, width: W, height: H, rx: 18, fill: PAPER }, svg);
    for (var i = 0; i < 30; i++) el("line", { x1: 40 * i, y1: 62, x2: 40 * i, y2: H, stroke: "#E8E1D0", "stroke-width": 1 }, svg);
    for (var j = 0; j < 13; j++) el("line", { x1: 0, y1: 62 + 40 * j, x2: W, y2: 62 + 40 * j, stroke: "#E8E1D0", "stroke-width": 1 }, svg);
    el("rect", { x: 0, y: 0, width: W, height: 62, rx: 18, fill: TEAL }, svg);
    el("rect", { x: 0, y: 40, width: W, height: 22, fill: TEAL }, svg);
    el("text", { x: 24, y: 38, fill: PAPER, "font-size": 22, "font-weight": 700 }, svg, "Our office (sample demo)");
    el("text", { x: W - 24, y: 38, fill: GOLD, "font-size": 16, "font-weight": 700, "text-anchor": "end" }, svg, "SAMPLE DEMO \u00B7 READ-ONLY \u00B7 NOT REAL ACTIVITY");
    el("text", { x: 50, y: 92, fill: TEAL, "font-size": 14, "font-weight": 700 }, svg, "Desks");
    // lane (marigold path) from desks to the approval room and on to the done wall
    el("line", { x1: 40, y1: CORR, x2: DOORX, y2: CORR, stroke: GOLD, "stroke-width": 20, "stroke-linecap": "round", opacity: ".35" }, svg);
    el("line", { x1: 40, y1: CORR, x2: DOORX, y2: CORR, stroke: GOLD, "stroke-width": 3, "stroke-dasharray": "2 12", "stroke-linecap": "round" }, svg);
    el("line", { x1: ROOM.x + ROOM.w, y1: CORR, x2: WALL.x, y2: CORR, stroke: GOLD, "stroke-width": 3, "stroke-dasharray": "2 10", "stroke-linecap": "round" }, svg);
    el("text", { x: 60, y: CORR - 14, fill: "#8A5A10", "font-size": 12, "font-weight": 700 }, svg, "Requests move along the path \u2192");
    // approval room
    var r = el("g", { id: "room" }, svg);
    el("rect", { x: ROOM.x, y: ROOM.y, width: ROOM.w, height: ROOM.h, rx: 20, fill: "url(#glass)", stroke: TEAL, "stroke-width": 4 }, r);
    el("rect", { x: ROOM.x + 10, y: ROOM.y + 10, width: 40, height: ROOM.h - 20, rx: 12, fill: "#fff", opacity: ".35", class: "sheen" }, r);
    el("rect", { x: ROOM.x - 3, y: CORR - 26, width: 8, height: 52, fill: PAPER }, r);
    el("text", { x: ROOM.x + ROOM.w / 2, y: ROOM.y - 12, fill: TEAL, "font-size": 16, "font-weight": 700, "text-anchor": "middle" }, svg, "Approval room");
    el("rect", { x: ROOM.x + 20, y: ROOM.y + 214, width: 150, height: 14, rx: 6, fill: "#C9B58A" }, r);
    person(r, ROOM.x + 95, ROOM.y + 196, "#E8A33D", SKIN[4], HAIR[2], false, "Owner");
    el("text", { x: ROOM.x + ROOM.w / 2, y: ROOM.y + 258, fill: TEAL, "font-size": 12.5, "font-weight": 700, "text-anchor": "middle" }, r, "Owner reviews (view only)");
    el("text", { x: ROOM.x + ROOM.w / 2, y: ROOM.y + 276, fill: "#37595C", "font-size": 12, "text-anchor": "middle" }, r, "Sample approvals only");
    // done wall
    var w = el("g", { id: "wall" }, svg);
    el("rect", { x: WALL.x, y: WALL.y, width: WALL.w, height: WALL.h, rx: 14, fill: TEAL }, w);
    el("text", { x: WALL.x + WALL.w / 2, y: WALL.y + 30, fill: PAPER, "font-size": 18, "font-weight": 700, "text-anchor": "middle" }, w, "Done wall");
    wallSlots = [];
    for (var s = 0; s < 10; s++) {
      var sx = WALL.x + 8 + (s % 2) * 90, sy = WALL.y + 48 + Math.floor(s / 2) * 52;
      el("rect", { x: sx, y: sy, width: 86, height: 44, rx: 7, fill: "none", stroke: "#4E8C90", "stroke-dasharray": "4 4" }, w);
      var g2 = el("g", { opacity: 0 }, w);
      el("rect", { x: sx, y: sy, width: 86, height: 44, rx: 7, fill: PAPER }, g2);
      el("text", { x: sx + 7, y: sy + 19, fill: "#1B7A80", "font-size": 14, "font-weight": 700 }, g2, "\u2713");
      var t = el("text", { x: sx + 7, y: sy + 36, fill: INK, "font-size": 11.5, "font-weight": 600 }, g2, "");
      wallSlots.push({ g: g2, t: t, x: sx, y: sy });
    }
    el("text", { x: WALL.x + WALL.w / 2, y: WALL.y + 346, fill: GOLD, "font-size": 34, "font-weight": 800, "text-anchor": "middle", id: "wall-num" }, w, "0");
    el("text", { x: WALL.x + WALL.w / 2, y: WALL.y + 364, fill: PAPER, "font-size": 12, "text-anchor": "middle" }, w, "done today (sample)");
  }

  function person(parent, cx, cy, shirt, skin, hair, typing, label) {
    var g = el("g", { class: "person-wrap" }, parent);
    var p = el("g", { class: "person", role: "img", "aria-label": label + " (illustration)" }, g);
    el("ellipse", { cx: cx, cy: cy + 24, rx: 30, ry: 8, fill: "#000", opacity: ".08" }, p);
    el("rect", { x: cx - 26, y: cy - 2, width: 52, height: 44, rx: 18, fill: shirt }, p);
    el("circle", { cx: cx, cy: cy - 18, r: 15, fill: skin }, p);
    el("path", { d: "M" + (cx - 15) + "," + (cy - 20) + " a15,13 0 0 1 30,0 q-15,-7 -30,0z", fill: hair }, p);
    el("circle", { cx: cx - 5, cy: cy - 17, r: 1.8, fill: INK }, p);
    el("circle", { cx: cx + 5, cy: cy - 17, r: 1.8, fill: INK }, p);
    el("path", { d: "M" + (cx - 4) + "," + (cy - 10) + " q4,3 8,0", stroke: INK, "stroke-width": 1.6, fill: "none", "stroke-linecap": "round" }, p);
    if (typing) {
      el("circle", { class: "hand", cx: cx - 18, cy: cy + 40, r: 6, fill: skin }, g);
      el("circle", { class: "hand", cx: cx + 18, cy: cy + 40, r: 6, fill: skin }, g);
    }
    return g;
  }

  function drawDesks() {
    data.desks.forEach(function (d, i) {
      var dx = COLX[i % 3], dy = ROWY[Math.floor(i / 3)];
      var g = el("g", { class: "desk", transform: "translate(" + dx + "," + dy + ")" }, svg);
      el("rect", { x: 8, y: 20, width: 184, height: 112, rx: 14, fill: "#fff", opacity: 0 }, g);
      var glow = el("rect", { class: "glow", x: 0, y: 8, width: 200, height: 196, rx: 16, fill: GOLD, opacity: 0 }, g);
      glow.setAttribute("fill-opacity", ".22");
      var pw = el("g", { class: "pw" }, g);
      person(pw, 100, 36, SHIRT[i], SKIN[i], HAIR[i], true, d.role + " desk worker");
      el("rect", { x: 10, y: 74, width: 180, height: 36, rx: 8, fill: "#E9DFCB", stroke: TEAL, "stroke-width": 2 }, g);
      el("rect", { x: 78, y: 56, width: 44, height: 28, rx: 4, fill: TEALD }, g);
      el("rect", { x: 82, y: 60, width: 36, height: 18, rx: 2, fill: "#9FD3D6" }, g);
      el("rect", { x: 96, y: 84, width: 8, height: 4, fill: TEALD }, g);
      var card = el("g", {}, g);
      el("rect", { x: 10, y: 120, width: 180, height: 76, rx: 10, fill: "#fff", stroke: TEAL, "stroke-width": 2 }, card);
      el("text", { x: 22, y: 142, fill: TEAL, "font-size": 15, "font-weight": 700 }, card, d.role);
      var chipRect = el("rect", { x: 22, y: 150, width: 92, height: 22, rx: 11, stroke: TEAL, "stroke-width": 2 }, card);
      var chipText = el("text", { x: 68, y: 165.5, "font-size": 12.5, "font-weight": 700, "text-anchor": "middle" }, card, "");
      var line = el("text", { x: 22, y: 189, fill: "#37595C", "font-size": 12 }, card, "");
      desks[d.id] = { g: g, def: d, i: i, dx: dx, dy: dy, chipRect: chipRect, chipText: chipText, line: line, state: "waiting", li: null, listState: null };
    });
  }

  function setState(id, state, line) {
    var d = desks[id]; d.state = state;
    var fills = { working: [TEAL, "#fff"], waiting: ["#E5E0D4", "#2C4A4D"], need: [GOLD, TEALD], done: ["#1B7A80", "#fff"] };
    var f = fills[state];
    d.chipRect.setAttribute("fill", f[0]);
    d.chipText.setAttribute("fill", f[1]);
    d.chipText.textContent = (state === "done" ? "\u2713 " : state === "need" ? "! " : "") + STATE_LABEL[state];
    if (line != null) d.line.textContent = line;
    d.g.setAttribute("class", "desk " + state);
    if (d.li) {
      d.li.querySelector(".line").textContent = d.line.textContent;
      var c = d.li.querySelector(".chip");
      c.className = "chip " + state; c.textContent = (state === "done" ? "\u2713 " : state === "need" ? "! " : "") + STATE_LABEL[state];
    }
  }

  function buildList() {
    deskListEl.innerHTML = "";
    data.desks.forEach(function (d) {
      var li = document.createElement("li");
      li.innerHTML = '<div><span class="role"></span><span class="line"></span></div><span class="chip"></span>';
      li.querySelector(".role").textContent = d.role;
      deskListEl.appendChild(li);
      desks[d.id].li = li;
    });
  }

  function feed(msg) {
    var li = document.createElement("li");
    var t = document.createElement("time"); t.textContent = fmtClock(data.startClock, clockMin);
    li.appendChild(t); li.appendChild(document.createTextNode(msg));
    feedEl.insertBefore(li, feedEl.firstChild);
    while (feedEl.children.length > 6) feedEl.removeChild(feedEl.lastChild);
    clockEl.textContent = fmtClock(data.startClock, clockMin);
  }
  function counts() {
    doneEl.textContent = String(doneCount);
    waitEl.textContent = String(queue.length);
    document.getElementById("wall-num").textContent = String(doneCount);
  }

  function makeCard(text, x, y) {
    var g = el("g", { class: "mover" }, cardLayer);
    el("rect", { x: 0, y: 0, width: 150, height: 28, rx: 7, fill: GOLD, stroke: TEALD, "stroke-width": 1.5 }, g);
    el("text", { x: 9, y: 18.5, fill: TEALD, "font-size": 12, "font-weight": 700 }, g, text);
    place(g, x, y);
    return g;
  }
  function place(g, x, y) {
    g.style.setProperty("--tx", (x - 75) + "px");
    g.style.setProperty("--ty", (y - 14) + "px");
    g._pos = [x, y];
  }
  function fly(g, pts, speed) {
    var lens = [0], tot = 0, i;
    for (i = 1; i < pts.length; i++) { tot += Math.hypot(pts[i][0] - pts[i - 1][0], pts[i][1] - pts[i - 1][1]); lens.push(tot); }
    var frames = pts.map(function (p, k) { return { transform: "translate(" + (p[0] - 75) + "px," + (p[1] - 14) + "px)", offset: tot ? lens[k] / tot : k / (pts.length - 1) }; });
    var a = g.animate(frames, { duration: Math.max(500, tot / speed), easing: "ease-in-out", fill: "forwards" });
    activeAnims.push(a);
    if (paused) a.pause();
    return a.finished.then(function () {
      place(g, pts[pts.length - 1][0], pts[pts.length - 1][1]);
      a.cancel();
      activeAnims.splice(activeAnims.indexOf(a), 1);
    });
  }
  function slotPos(idx) { return [ROOM.x + 95, ROOM.y + 30 + idx * 34]; }
  function relayoutQueue() {
    queue.forEach(function (q, idx) {
      var p = slotPos(idx); q.card.classList.add("glide"); place(q.card, p[0], p[1]);
    });
  }
  function fillWall(slot, text) {
    var s = wallSlots[slot % wallSlots.length];
    s.t.textContent = text; s.g.setAttribute("opacity", 1);
  }

  function runEvent(ev) {
    var d = desks[ev.desk];
    var sx = d.dx + 100, sy = d.i < 3 ? d.dy + 196 : d.dy + 6;
    setState(ev.desk, "working", ev.work);
    feed(d.def.role + " is working: " + ev.work.toLowerCase());
    clockMin += 1;
    return sleep(1400).then(function () {
      var card = makeCard(ev.request, sx, sy);
      var slot = slotPos(Math.min(queue.length, 2));
      return fly(card, [[sx, sy], [sx, CORR], [DOORX - 10, CORR], [slot[0], slot[1]]], 0.22).then(function () {
        queue.push({ card: card, ev: ev });
        card.classList.remove("glide");
        setState(ev.desk, "need", "Waiting for the owner");
        feed(d.def.role + " " + ev.verb + " and sent it to the approval room");
        clockMin += 1; counts(); relayoutQueue();
        return sleep(2600);
      });
    }).then(function () {
      var q = queue.shift(); relayoutQueue(); counts();
      var target = wallSlots[doneSlot % wallSlots.length];
      var tx = target.x + 43, ty = target.y + 22;
      feed("Approved (sample): " + ev.request + ". " + ev.done);
      clockMin += 1;
      return fly(q.card, [[q.card._pos[0], q.card._pos[1]], [ROOM.x + ROOM.w - 10, CORR], [WALL.x - 6, CORR], [tx, ty]], 0.22).then(function () {
        fillWall(doneSlot++, ev.done);
        q.card.remove();
        doneCount += 1; counts();
        setState(ev.desk, "done", ev.done);
        return sleep(1800);
      }).then(function () { setState(ev.desk, "waiting", "Waiting for a request"); });
    });
  }

  function loop() {
    var k = 0;
    (async function go() {
      while (!stopped) {
        if (paused) { await sleep(200); continue; }
        var ev = data.events[k++ % data.events.length];
        runEvent(ev);
        await sleep(4300);
      }
    })();
  }

  function snapshot() {
    data.desks.forEach(function (d) { setState(d.id, d.state, d.line); });
    doneCount = data.doneToday;
    data.snapshotDone.forEach(function (t, i) { fillWall(i, t); doneSlot = i + 1; });
    data.snapshotQueue.forEach(function (t) {
      var inbox = desks["inbox"]; setState("inbox", "need", "Waiting for the owner");
      var c = makeCard(t, 0, 0); queue.push({ card: c, ev: {} });
    });
    relayoutQueue(); counts(); clockEl.textContent = data.startClock;
    feed("Start of the sample day. Nothing here is real.");
  }

  function setPaused(p) {
    paused = p;
    activeAnims.forEach(function (a) { p ? a.pause() : a.play(); });
    svg.setAttribute("class", p ? "paused" : "");
    toggleBtn.textContent = p ? "Play" : "Pause";
    toggleBtn.setAttribute("aria-pressed", p ? "true" : "false");
  }

  function init() {
    svg = el("svg", { viewBox: "0 0 " + W + " " + H, role: "group", "aria-label": "Sample office: six desks, an approval room and a done wall. All data is made up." }, officeEl);
    drawBackground(); drawDesks(); cardLayer = el("g", {}, svg); buildList(); snapshot();
    toggleBtn.addEventListener("click", function () { setPaused(!paused); });
    document.addEventListener("visibilitychange", function () { if (document.hidden && !paused) setPaused(true); });
    setPaused(paused);
    loop();
  }

  fetch("data/activity.json", { method: "GET", credentials: "omit", cache: "no-store" })
    .then(function (r) { if (!r.ok) throw new Error("HTTP " + r.status); return r.json(); })
    .then(function (j) { data = j; init(); })
    .catch(function (e) { officeEl.textContent = "Could not load the sample data (" + e.message + ")."; });
})();
