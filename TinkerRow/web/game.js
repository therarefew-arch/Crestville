/* Tinker Row: a cozy sci-fi droid repair shop.
 *
 * Loop per customer: counter (they explain) -> bench: scan, unscrew the hatch, pull the
 * burnt part, seat the right replacement, close up, screw down, power on -> counter (pay).
 * Three customers a day; seven story days, then the shop stays open.
 *
 * Plain canvas 2D. Logical width is 720; height follows the screen's aspect.
 */
(() => {
"use strict";

// ------------------------------------------------------------------ constants
const W = 720;
let H = 1400;
const FONT_UI = '"Chakra Petch", "Trebuchet MS", sans-serif';
const FONT_TALK = '"Nunito", "Segoe UI", sans-serif';
const C = {
  ink: "#e9f1ee", dim: "#9fb3b0", faint: "rgba(233,241,238,0.55)",
  panel: "rgba(10,16,22,0.86)", panelEdge: "rgba(120,220,230,0.35)",
  cyan: "#6fe6ef", amber: "#ffb45a", red: "#ff6a4d", green: "#7dff9e", gold: "#ffd27a",
};
const PARTS = ["gear","tube","spring","bolt","capacitor","resistor","chip","lens","battery","toroid","fuse","servo","led","crystal","piston","magnet"];
const CURIOS = ["watch","key","compass","medal"];
const DROIDS = ["pim","gus","volta","tick","rook"];
const UPGRADES = [
  { id: "driver",  name: "Power Driver",    cost: 40, text: "Screws come out in half the turns." },
  { id: "scanner", name: "Long-range Probe", cost: 35, text: "Locks on faster, from farther away." },
  { id: "sorter",  name: "Parts Sorter",    cost: 50, text: "One fewer wrong part in your tray." },
  { id: "jar",     name: "Polished Tip Jar", cost: 60, text: "Tips are 25% bigger. Very shiny." },
];

// ------------------------------------------------------------------ save
const DEFAULT_SAVE = () => ({
  day: 0, visit: 0, credits: 0, served: 0, stars: 0,
  upgrades: {}, curios: [], notes: [], dayEarned: 0, storyDone: false,
  settings: { master: 0.9, music: 0.45, rain: 0.5, sfx: 1.0, tap: "thock", haptics: true },
});
let save = DEFAULT_SAVE();
function loadSave() {
  try {
    const raw = localStorage.getItem("tinkerrow.save.v1");
    if (raw) save = Object.assign(DEFAULT_SAVE(), JSON.parse(raw));
    save.settings = Object.assign(DEFAULT_SAVE().settings, save.settings || {});
  } catch (e) { /* storage blocked: play without saving */ }
}
function writeSave() {
  try { localStorage.setItem("tinkerrow.save.v1", JSON.stringify(save)); } catch (e) {}
}

// ------------------------------------------------------------------ assets
const IMG = {};
const DATA = {};
const SFX_NAMES = [];
["thock","clack","ceramic"].forEach(s => { for (let k = 0; k < 5; k++) SFX_NAMES.push(`tap_${s}_${k}`, `rel_${s}_${k}`); });
for (let k = 0; k < 8; k++) SFX_NAMES.push(`chime_${k}`);
for (let k = 0; k < 6; k++) SFX_NAMES.push(`tick_${k}`);
for (let k = 0; k < 3; k++) SFX_NAMES.push(`clink_${k}`, `drop_${k}`, `seat_${k}`);
SFX_NAMES.push("whoosh","invalid","ratchet","powerup","doorbell","coins","fanfare","page",
  "pop","hatch_lift","hatch_place","pull","static","lock","toggle","spark","rain","music");

function imageList() {
  const l = { front: "assets/shop/front.jpg", counter: "assets/shop/counter.png", bench: "assets/shop/bench.jpg",
    screw: "assets/props/screw.png", driver: "assets/props/screwdriver.png", toggleOff: "assets/props/toggle_off.png",
    toggleOn: "assets/props/toggle_on.png", scanner: "assets/props/scanner.png", coin: "assets/props/coin.png", tray: "assets/props/tray.png" };
  for (const d of DROIDS) {
    l["d_" + d] = `assets/droids/${d}.png`; l["dh_" + d] = `assets/droids/${d}_happy.png`;
    l["ch_" + d] = `assets/props/chassis_${d}.png`; l["ha_" + d] = `assets/props/hatch_${d}.png`;
  }
  for (const p of PARTS) { l["p_" + p] = `assets/parts/${p}.png`; l["b_" + p] = `assets/parts/${p}_burnt.png`; }
  for (const c of CURIOS) l["p_" + c] = `assets/parts/${c}.png`;
  return l;
}

function loadImage(src) {
  return new Promise((res) => { const i = new Image(); i.onload = () => res(i); i.onerror = () => res(null); i.src = src; });
}

// ------------------------------------------------------------------ audio
const AU = {
  ctx: null, buf: {}, master: null, sfx: null, music: null, rain: null, stat: null, statGain: null,
  last: {}, started: false,
  init() {
    const AC = window.AudioContext || window.webkitAudioContext;
    if (!AC) return;
    this.ctx = new AC();
    const c = this.ctx;
    this.master = c.createGain(); this.master.connect(c.destination);
    // gentle bus compression so stacked clicks stay punchy, never harsh
    const comp = c.createDynamicsCompressor();
    comp.threshold.value = -14; comp.ratio.value = 3; comp.attack.value = 0.003; comp.release.value = 0.15;
    comp.connect(this.master);
    this.sfx = c.createGain(); this.sfx.connect(comp);
    this.music = c.createGain(); this.music.connect(this.master);
    this.rain = c.createGain(); this.rain.connect(this.master);
    this.statGain = c.createGain(); this.statGain.gain.value = 0; this.statGain.connect(this.sfx);
    this.apply();
  },
  async load(name) {
    if (!this.ctx) return;
    try {
      const r = await fetch(`assets/sfx/${name}.wav`);
      const ab = await r.arrayBuffer();
      this.buf[name] = await new Promise((res, rej) => this.ctx.decodeAudioData(ab, res, rej));
    } catch (e) { /* missing sound: stay silent */ }
  },
  apply() {
    if (!this.ctx) return;
    const s = save.settings;
    const t = this.ctx.currentTime;
    this.master.gain.setTargetAtTime(s.master, t, 0.05);
    this.sfx.gain.setTargetAtTime(s.sfx, t, 0.05);
    this.music.gain.setTargetAtTime(s.music * 0.55, t, 0.3);
    this.rain.gain.setTargetAtTime(s.rain * (save.storyDone ? 0.25 : 0.6), t, 0.5);
  },
  start() {
    if (!this.ctx || this.started) { this.ctx && this.ctx.resume(); return; }
    this.started = true;
    this.ctx.resume();
    this.loop("music", this.music);
    this.loop("rain", this.rain);
    const b = this.buf.static;
    if (b) { const s = this.ctx.createBufferSource(); s.buffer = b; s.loop = true; s.connect(this.statGain); s.start(); }
  },
  loop(name, dest) {
    const b = this.buf[name]; if (!b) return;
    const s = this.ctx.createBufferSource(); s.buffer = b; s.loop = true; s.connect(dest); s.start();
  },
  // play with tiny random pitch/level variation so no two hits sound identical
  play(name, vol = 1, rate = 1, jitter = 0.03) {
    if (!this.ctx || !this.started) return;
    const b = this.buf[name]; if (!b) return;
    const s = this.ctx.createBufferSource();
    s.buffer = b;
    s.playbackRate.value = rate * (1 + (Math.random() * 2 - 1) * jitter);
    const g = this.ctx.createGain();
    g.gain.value = vol * (0.88 + Math.random() * 0.12);
    s.connect(g); g.connect(this.sfx); s.start();
  },
  // round-robin pick of variants, never the same take twice in a row
  pick(prefix, n, vol = 1, rate = 1) {
    let k; do { k = Math.floor(Math.random() * n); } while (n > 1 && k === this.last[prefix]);
    this.last[prefix] = k;
    this.play(`${prefix}_${k}`, vol, rate);
  },
  press() { this.pick(`tap_${save.settings.tap}`, 5, 0.9); haptic(8); },
  release() { this.pick(`rel_${save.settings.tap}`, 5, 0.7); },
  setStatic(v) {
    if (!this.ctx) return;
    this.statGain.gain.setTargetAtTime(v, this.ctx.currentTime, 0.04);
  },
  voice(d, n = 1) {
    if (!this.ctx || !this.started) return;
    const v = STORY.droids[d].voice;
    const c = this.ctx, t = c.currentTime;
    const o = c.createOscillator(), g = c.createGain(), f = c.createBiquadFilter();
    o.type = v.type;
    const f0 = v.lo + Math.random() * (v.hi - v.lo);
    const len = v.fast ? 0.045 : 0.075;
    o.frequency.setValueAtTime(f0, t);
    o.frequency.exponentialRampToValueAtTime(f0 * (0.85 + Math.random() * 0.35), t + len);
    if (v.vib) { const l = c.createOscillator(), lg = c.createGain(); l.frequency.value = v.vib; lg.gain.value = f0 * 0.03; l.connect(lg); lg.connect(o.frequency); l.start(t); l.stop(t + len + 0.02); }
    f.type = "lowpass"; f.frequency.value = v.lp;
    g.gain.setValueAtTime(0, t);
    g.gain.linearRampToValueAtTime(0.09, t + 0.006);
    g.gain.exponentialRampToValueAtTime(0.0008, t + len);
    o.connect(f); f.connect(g); g.connect(this.sfx);
    o.start(t); o.stop(t + len + 0.02);
  },
};
function haptic(ms) { if (save.settings.haptics && navigator.vibrate) { try { navigator.vibrate(ms); } catch (e) {} } }

// ------------------------------------------------------------------ canvas
const canvas = document.getElementById("game");
const ctx = canvas.getContext("2d");
let scale = 1, dpr = 1;
function resize() {
  // layout-viewport size: innerWidth can grow on mobile if anything overflows, which feeds back
  const de = document.documentElement;
  const vw = de.clientWidth || window.innerWidth, vh = de.clientHeight || window.innerHeight;
  const cssW = Math.min(vw, vh * 720 / 1180);
  H = Math.round(720 * vh / cssW);
  dpr = Math.min(window.devicePixelRatio || 1, 2.5);
  canvas.style.width = cssW + "px";
  canvas.style.height = vh + "px";
  canvas.width = Math.round(cssW * dpr);
  canvas.height = Math.round(vh * dpr);
  scale = canvas.width / W;
  layout();
}

// ------------------------------------------------------------------ helpers
const rnd = (a, b) => a + Math.random() * (b - a);
const clamp = (v, a, b) => Math.max(a, Math.min(b, v));
const lerp = (a, b, t) => a + (b - a) * t;
const ease = t => 1 - Math.pow(1 - clamp(t, 0, 1), 3);
const easeIO = t => { t = clamp(t, 0, 1); return t < 0.5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2; };
const dist = (ax, ay, bx, by) => Math.hypot(ax - bx, ay - by);
function shuffle(a) { for (let i = a.length - 1; i > 0; i--) { const j = Math.floor(Math.random() * (i + 1)); [a[i], a[j]] = [a[j], a[i]]; } return a; }

function img(key, x, y, w, h, alpha = 1) {
  const im = IMG[key]; if (!im) return;
  if (alpha !== 1) { ctx.globalAlpha = alpha; ctx.drawImage(im, x, y, w, h); ctx.globalAlpha = 1; }
  else ctx.drawImage(im, x, y, w, h);
}
function imgC(key, cx, cy, w, h, rot = 0, alpha = 1) {
  const im = IMG[key]; if (!im) return;
  ctx.save(); ctx.translate(cx, cy); if (rot) ctx.rotate(rot); ctx.globalAlpha = alpha;
  ctx.drawImage(im, -w / 2, -h / 2, w, h); ctx.restore();
}
function cover(key, x, y, w, h, align = 0.5) {
  const im = IMG[key]; if (!im) return;
  const s = Math.max(w / im.width, h / im.height);
  const iw = im.width * s, ih = im.height * s;
  ctx.drawImage(im, x + (w - iw) / 2, y + (h - ih) * align, iw, ih);
}
function rrect(x, y, w, h, r) {
  ctx.beginPath(); ctx.moveTo(x + r, y); ctx.arcTo(x + w, y, x + w, y + h, r); ctx.arcTo(x + w, y + h, x, y + h, r);
  ctx.arcTo(x, y + h, x, y, r); ctx.arcTo(x, y, x + w, y, r); ctx.closePath();
}
function text(s, x, y, size, color = C.ink, align = "left", font = FONT_UI, weight = 600) {
  ctx.font = `${weight} ${size}px ${font}`; ctx.fillStyle = color; ctx.textAlign = align; ctx.textBaseline = "alphabetic";
  ctx.fillText(s, x, y);
}
function wrap(s, maxW, size, font = FONT_TALK, weight = 600) {
  ctx.font = `${weight} ${size}px ${font}`;
  const words = s.split(" "), lines = []; let line = "";
  for (const w of words) {
    const t = line ? line + " " + w : w;
    if (ctx.measureText(t).width > maxW && line) { lines.push(line); line = w; } else line = t;
  }
  if (line) lines.push(line);
  return lines;
}
function panel(x, y, w, h, r = 22, fill = C.panel, edge = C.panelEdge) {
  ctx.save();
  ctx.shadowColor = "rgba(0,0,0,0.45)"; ctx.shadowBlur = 24; ctx.shadowOffsetY = 8;
  rrect(x, y, w, h, r); ctx.fillStyle = fill; ctx.fill(); ctx.restore();
  rrect(x + 0.5, y + 0.5, w - 1, h - 1, r); ctx.strokeStyle = edge; ctx.lineWidth = 1.5; ctx.stroke();
}

// ------------------------------------------------------------------ buttons (keyboard-feel: press and release are separate clicks)
let buttons = [];
let pressedBtn = null;
function button(id, x, y, w, h, label, onTap, opts = {}) {
  const down = pressedBtn && pressedBtn.id === id;
  const depth = opts.small ? 5 : 8;
  const top = down ? y + depth - 2 : y;
  const col = opts.color || "#2fb7c4";
  const shade = opts.shade || "#16646c";
  ctx.save();
  // keycap: a sidewall, then a face that sinks when pressed
  rrect(x, y + depth, w, h - depth, 16); ctx.fillStyle = shade; ctx.fill();
  rrect(x, top, w, h - depth, 16);
  const g = ctx.createLinearGradient(0, top, 0, top + h - depth);
  g.addColorStop(0, opts.light || "#7ef0f6"); g.addColorStop(0.08, col); g.addColorStop(1, shade);
  ctx.fillStyle = g; ctx.fill();
  rrect(x + 5, top + 4, w - 10, (h - depth) * 0.45, 12); ctx.fillStyle = "rgba(255,255,255,0.12)"; ctx.fill();
  if (opts.disabled) { rrect(x, y, w, h, 16); ctx.fillStyle = "rgba(10,14,18,0.6)"; ctx.fill(); }
  ctx.restore();
  text(label, x + w / 2, top + (h - depth) / 2 + (opts.small ? 8 : 11), opts.small ? 22 : 30, opts.textColor || "#06262a", "center", FONT_UI, 700);
  buttons.push({ id, x, y, w, h, onTap, disabled: opts.disabled });
}

// ------------------------------------------------------------------ particles
const fx = [];
function smoke(x, y, n = 1, big = 1) {
  for (let i = 0; i < n; i++) fx.push({ k: "smoke", x: x + rnd(-14, 14), y, vx: rnd(-8, 8), vy: rnd(-38, -22), r: rnd(10, 18) * big, life: 0, max: rnd(1.6, 2.6) });
}
function sparks(x, y, n = 14) {
  for (let i = 0; i < n; i++) { const a = rnd(0, Math.PI * 2), s = rnd(120, 420); fx.push({ k: "spark", x, y, vx: Math.cos(a) * s, vy: Math.sin(a) * s - 120, life: 0, max: rnd(0.25, 0.6) }); }
}
function ring(x, y, color = C.cyan, r0 = 30, r1 = 120) { fx.push({ k: "ring", x, y, r0, r1, color, life: 0, max: 0.55 }); }
function floatText(s, x, y, color = C.gold) { fx.push({ k: "text", s, x, y, color, life: 0, max: 1.3 }); }
function updateFx(dt) {
  for (let i = fx.length - 1; i >= 0; i--) {
    const p = fx[i]; p.life += dt;
    if (p.life > p.max) { fx.splice(i, 1); continue; }
    if (p.k === "smoke") { p.x += p.vx * dt; p.y += p.vy * dt; p.r += 14 * dt; p.vx += rnd(-20, 20) * dt; }
    if (p.k === "spark") { p.x += p.vx * dt; p.y += p.vy * dt; p.vy += 900 * dt; }
    if (p.k === "text") p.y -= 40 * dt;
  }
}
function drawFx() {
  for (const p of fx) {
    const t = p.life / p.max;
    if (p.k === "smoke") {
      const g = ctx.createRadialGradient(p.x, p.y, 0, p.x, p.y, p.r);
      g.addColorStop(0, `rgba(165,162,158,${0.32 * (1 - t)})`); g.addColorStop(1, "rgba(165,162,158,0)");
      ctx.fillStyle = g; ctx.beginPath(); ctx.arc(p.x, p.y, p.r, 0, 7); ctx.fill();
    } else if (p.k === "spark") {
      ctx.strokeStyle = `rgba(255,${180 - 100 * t | 0},80,${1 - t})`; ctx.lineWidth = 2.5;
      ctx.beginPath(); ctx.moveTo(p.x, p.y); ctx.lineTo(p.x - p.vx * 0.03, p.y - p.vy * 0.03); ctx.stroke();
    } else if (p.k === "ring") {
      ctx.strokeStyle = p.color; ctx.globalAlpha = 1 - t; ctx.lineWidth = 6 * (1 - t) + 1;
      ctx.beginPath(); ctx.arc(p.x, p.y, lerp(p.r0, p.r1, ease(t)), 0, 7); ctx.stroke(); ctx.globalAlpha = 1;
    } else if (p.k === "text") {
      ctx.globalAlpha = 1 - t * t; text(p.s, p.x, p.y, 34, p.color, "center", FONT_UI, 700); ctx.globalAlpha = 1;
    }
  }
}

// ------------------------------------------------------------------ game state
const G = {
  scene: "loading", t: 0, sceneT: 0,
  job: null, step: "", stepT: 0, hint: "",
  shake: 0, rain: [],
  dlg: null,       // counter dialogue: {full, shown, done}
  pay: null, coinsFx: [],
};

function setScene(s) { G.scene = s; G.sceneT = 0; pressedBtn = null; }

// layout rects for the bench (recomputed on resize)
const L = {};
function layout() {
  const extra = Math.max(0, H - 1180);
  L.ticketY = 18;
  L.chW = 500;
  const ch = DATA.props ? DATA.props.chassis : { image: [760, 880] };
  L.chS = L.chW / ch.image[0];
  L.chH = ch.image[1] * L.chS;
  L.chX = (W - L.chW) / 2;
  L.chY = 170 + extra * 0.32;
  L.partS = L.chS * 200 / 220;     // parts are rendered at 220 px/unit, chassis at 200
  L.hintY = L.chY + L.chH + 46;
  const tr = DATA.props ? DATA.props.tray : { image: [590, 195] };
  L.trS = 610 / tr.image[0];
  L.trW = tr.image[0] * L.trS; L.trH = tr.image[1] * L.trS;
  L.trX = (W - L.trW) / 2;
  L.trY = H - L.trH - 40 - extra * 0.18;
  L.trPartS = L.trS * 100 / 220;
  L.dish = { x: 92, y: L.chY + L.chH + 20 };
  L.bin = { x: W - 92, y: L.chY + L.chH + 20 };
  L.frontH = 480;
}
function socketPos(i) {
  const s = DATA.props.chassis.sockets[i];
  return { x: L.chX + s[0] * L.chS, y: L.chY + s[1] * L.chS };
}
function screwPos(i) {
  const s = DATA.props.chassis.screws[i];
  return { x: L.chX + s[0] * L.chS, y: L.chY + s[1] * L.chS };
}
function traySlot(i) {
  const s = DATA.props.tray.slots[i];
  return { x: L.trX + s[0] * L.trS, y: L.trY + s[1] * L.trS };
}

// ------------------------------------------------------------------ jobs
function currentVisit() {
  if (save.day < STORY.days.length) return STORY.days[save.day].visits[save.visit];
  // endless: pick a regular and lines from the pool
  const d = DROIDS[Math.floor(Math.random() * DROIDS.length)];
  const pool = STORY.endless[d];
  const k = Math.floor(Math.random() * pool.intros.length);
  return { d, faults: Math.random() < 0.5 ? 1 : 2, intro: pool.intros[k], ticket: pool.tickets[k], outro: pool.outros[Math.floor(Math.random() * pool.outros.length)] };
}

function newJob() {
  const v = currentVisit();
  const parts = shuffle(PARTS.slice()).slice(0, 4);
  const faultIdx = shuffle([0, 1, 2, 3]).slice(0, v.faults);
  const sockets = parts.map((p, i) => ({ part: p, burnt: faultIdx.includes(i), state: "in", pull: 0, found: false, glow: 0 }));
  G.job = {
    v, d: v.d, sockets, faults: faultIdx, curio: v.curio || null, curioSocket: v.curio ? faultIdx[0] : -1, curioState: v.curio ? "hidden" : "none",
    screws: [0, 1, 2, 3].map(i => ({ state: "in", turn: 0, rot: rnd(0, 6), lift: 0, fly: 0, from: null })),
    hatch: { x: 0, y: 0, state: "on", drag: false },
    tray: [], scan: { x: W / 2, y: H * 0.5, active: false, lock: 0, locks: [] },
    mistakes: 0, startT: G.t, chime: 0, toggle: 0, tutorial: !!v.tutorial,
  };
  // tray: the right parts plus decoys
  const need = faultIdx.map(i => parts[i]);
  const slots = save.upgrades.sorter ? 3 : 4;
  const decoys = shuffle(PARTS.filter(p => !need.includes(p))).slice(0, slots - need.length);
  G.job.tray = shuffle(need.concat(decoys)).map(p => ({ part: p, used: false }));
}

// ------------------------------------------------------------------ scenes: title
function drawTitle() {
  drawFront(0, null);
  const y0 = L.frontH;
  cover("bench", 0, y0, W, H - y0, 0.2);
  ctx.fillStyle = "rgba(6,10,14,0.55)"; ctx.fillRect(0, y0, W, H - y0);
  const cy = y0 + 70;
  text("TINKER ROW", W / 2, cy + 40, 78, C.cyan, "center", FONT_UI, 700);
  text("droid repairs · Crestville", W / 2, cy + 84, 26, C.amber, "center", FONT_UI, 500);
  const lines = wrap("Aunt Maren left you her repair shop, a toolbelt, and a note: “Keep the lamp on.” The regulars will be by soon.", 560, 26);
  lines.forEach((l, i) => text(l, W / 2, cy + 150 + i * 36, 26, C.ink, "center", FONT_TALK, 600));
  const by = cy + 170 + lines.length * 36 + 30;
  const label = save.served ? `Open shop · Day ${save.day + 1}` : "Open the shop";
  button("open", W / 2 - 190, by, 380, 96, label, () => { AU.start(); startVisit(); });
  if (save.served) text(`${save.credits} credits · ${save.served} droids repaired`, W / 2, by + 140, 22, C.dim, "center");
  text("Sound on for the full click-clack.", W / 2, H - 40, 20, C.faint, "center", FONT_UI, 500);
}

// ------------------------------------------------------------------ the shopfront (shared)
function drawFront(droidSlide, droid, happy = false) {
  img("front", 0, 0, W, L.frontH);
  // live rain on the window glass
  if (!save.storyDone) {
    ctx.save();
    ctx.beginPath(); ctx.rect(160, 150, 250, 160); ctx.clip();
    ctx.strokeStyle = "rgba(190,220,255,0.22)"; ctx.lineWidth = 1.2;
    for (const r of G.rain) { ctx.beginPath(); ctx.moveTo(r.x, r.y); ctx.lineTo(r.x - 1, r.y + r.l); ctx.stroke(); }
    ctx.restore();
  }
  // lamp glow breathing
  const gl = 0.08 + 0.03 * Math.sin(G.t * 1.7);
  const g = ctx.createRadialGradient(385, 60, 10, 385, 60, 300);
  g.addColorStop(0, `rgba(255,200,130,${gl})`); g.addColorStop(1, "rgba(255,200,130,0)");
  ctx.fillStyle = g; ctx.fillRect(0, 0, W, L.frontH);
  if (droid) {
    // portraits share one camera; Gus used a 40mm lens instead of 56mm, so scale him by 56/40
    const size = droid === "tick" ? 330 : droid === "gus" ? 616 : 440;
    const baseY = droid === "tick" ? 175 : droid === "gus" ? -25 : 63;
    const bob = Math.sin(G.t * (droid === "tick" ? 5 : 1.6)) * (droid === "tick" ? 7 : 3);
    const x = W / 2 + 6 + droidSlide * 520;
    img((happy ? "dh_" : "d_") + droid, x - size / 2, baseY + bob - 20, size, size);
  }
  img("counter", 0, 0, W, L.frontH);
  // HUD
  panel(14, 14, 250, 58, 16);
  imgC("coin", 46, 43, 38, 38);
  text(`${save.credits}`, 74, 54, 30, C.gold, "left", FONT_UI, 700);
  text(`Day ${save.day + 1}`, 250, 54, 22, C.dim, "right", FONT_UI, 600);
}

// ------------------------------------------------------------------ scenes: counter
function startVisit() {
  newJob();
  G.dlg = { full: G.job.v.intro, shown: 0, done: false, acc: 0 };
  G.arrive = 0;
  AU.play("doorbell", 0.8, 1, 0.01);
  setScene("counter");
}
function updateCounter(dt) {
  G.arrive = Math.min(1, G.arrive + dt * 1.4);
  const dl = G.dlg;
  if (dl && !dl.done && G.arrive > 0.85) {
    const speed = STORY.droids[G.job.d].voice.fast ? 62 : 44;
    dl.acc += dt * speed;
    while (dl.acc >= 1 && dl.shown < dl.full.length) {
      dl.acc -= 1; dl.shown++;
      const ch = dl.full[dl.shown - 1];
      if (dl.shown % 3 === 0 && /[a-z]/i.test(ch)) AU.voice(G.job.d);
    }
    if (dl.shown >= dl.full.length) dl.done = true;
  }
}
function drawDialogue(name, role, body, y) {
  const x = 26, w = W - 52;
  const lines = wrap(body, w - 60, 29);
  const h = 118 + lines.length * 40;
  panel(x, y, w, h, 24);
  text(name, x + 30, y + 50, 32, C.cyan, "left", FONT_UI, 700);
  text(role, x + w - 30, y + 50, 20, C.dim, "right", FONT_UI, 500);
  ctx.fillStyle = "rgba(120,220,230,0.25)"; ctx.fillRect(x + 30, y + 66, w - 60, 1.5);
  lines.forEach((l, i) => text(l, x + 30, y + 112 + i * 40, 29, C.ink, "left", FONT_TALK, 600));
  return h;
}
function drawCounter() {
  const j = G.job;
  drawFront(1 - ease(G.arrive), j.d, false);
  const y0 = L.frontH;
  cover("bench", 0, y0, W, H - y0, 0.2);
  ctx.fillStyle = "rgba(6,10,14,0.5)"; ctx.fillRect(0, y0, W, H - y0);
  const info = STORY.droids[j.d];
  const dl = G.dlg;
  const h = drawDialogue(info.name, info.role, dl.full.slice(0, dl.shown), y0 + 30);
  // the repair ticket
  const ty = y0 + 30 + h + 24;
  panel(26, ty, W - 52, 92, 18, "rgba(240,232,210,0.95)", "rgba(80,60,40,0.4)");
  text("REPAIR TICKET", 54, ty + 36, 18, "#7a5a3a", "left", FONT_UI, 700);
  text(dl.done ? j.v.ticket : "…", 54, ty + 72, 28, "#2a2018", "left", FONT_TALK, 800);
  text(j.faults.length > 1 ? `${j.faults.length} faults` : "1 fault", W - 54, ty + 36, 18, "#a0442a", "right", FONT_UI, 700);
  const by = Math.min(H - 150, ty + 92 + 40);
  if (dl.done) button("bench", W / 2 - 200, by, 400, 96, "Take it to the bench", () => goBench());
  else button("skip", W / 2 - 120, by + 20, 240, 70, "Skip", () => { dl.shown = dl.full.length; dl.done = true; }, { small: true, color: "#3a4a56", shade: "#1c252c", light: "#6a7a86", textColor: C.ink });
}

// ------------------------------------------------------------------ scenes: bench
function goBench() {
  G.job.startT = G.t;
  setScene("bench");
  setStep("scan");
  AU.play("whoosh", 0.6);
}
function setStep(s) {
  const j = G.job;
  G.step = s; G.stepT = 0;
  const T = {
    scan: "Drag the probe over the hatch. Follow the crackle to the fault.",
    unscrew: "Twist each screw out, or press and hold on it.",
    lift: "Swipe the hatch off.",
    swap: "Pull out the burnt part.",
    seat: "Drag the matching new part into the empty socket.",
    curio: "Something's tucked in there. Tap it.",
    close: "Drag the hatch back on.",
    screwin: "Tap a hole to drop a screw in, then twist it down.",
    power: "Flip the switch.",
    done: "",
  };
  G.hint = T[s] || "";
  if (s === "scan") { j.scan.x = W * 0.78; j.scan.y = L.chY + L.chH * 0.55; }
}
function faultsLeftToScan() { return G.job.faults.filter(i => !G.job.sockets[i].found); }

function updateBench(dt) {
  const j = G.job;
  G.stepT += dt;
  // smoking burnt parts
  for (let i = 0; i < 4; i++) {
    const s = j.sockets[i];
    if (s.burnt && s.state === "in" && Math.random() < dt * (j.hatch.state === "on" ? 1.2 : 4)) {
      const p = socketPos(i);
      smoke(p.x + rnd(-30, 30), p.y + rnd(-30, 20), 1, j.hatch.state === "on" ? 0.7 : 1);
    }
    s.glow = Math.max(0, s.glow - dt * 1.5);
  }
  if (G.step === "scan") {
    const sc = j.scan;
    const left = faultsLeftToScan();
    const tipX = sc.x, tipY = sc.y - 95;
    let best = 1e9, bi = -1;
    for (const i of left) { const p = socketPos(i); const d = dist(tipX, tipY, p.x, p.y); if (d < best) { best = d; bi = i; } }
    const range = save.upgrades.scanner ? 320 : 240;
    const sig = sc.active ? clamp(1 - best / range, 0, 1) : 0;
    sc.sig = lerp(sc.sig || 0, sig, 0.25);
    AU.setStatic(sc.active ? 0.05 + sc.sig * sc.sig * 0.75 : 0);
    if (sc.active && best < (save.upgrades.scanner ? 90 : 70)) {
      sc.lock += dt * (save.upgrades.scanner ? 1.8 : 1.2);
      if (Math.random() < dt * 20) AU.pick("tick", 6, 0.25, 1.6);
      if (sc.lock >= 0.7) {
        j.sockets[bi].found = true; sc.lock = 0;
        AU.play("lock", 0.8); haptic(25);
        const p = socketPos(bi); ring(p.x, p.y, C.amber, 20, 110);
        chime();
        if (!faultsLeftToScan().length) { AU.setStatic(0); sc.active = false; setTimeout(() => setStep("unscrew"), 500); }
      }
    } else sc.lock = Math.max(0, sc.lock - dt);
  }
  // screws: hold-to-turn and flight animations
  for (let i = 0; i < 4; i++) {
    const s = j.screws[i];
    if (s.state === "turning" && s.hold) {
      s.holdT += dt;
      if (s.holdT > 0.22) turnScrew(i, dt * (save.upgrades.driver ? 1100 : 620));
    }
    if (s.state === "flying") {
      s.fly += dt * 2.4;
      if (s.fly >= 1) { s.state = s.out ? "dish" : "in"; AU.pick("drop", 3, 0.7); }
    }
  }
  // hatch slide animations
  const h = j.hatch;
  if (h.state === "leaving") { h.x = lerp(h.x, W * 1.05, 0.18); if (h.x > W) { h.state = "off"; } }
  if (h.state === "returning") { h.x = lerp(h.x, 0, 0.2); h.y = lerp(h.y, 0, 0.2); if (Math.abs(h.x) < 1.5) { h.x = h.y = 0; h.state = "on"; } }
  if (h.state === "snapping") { h.x = lerp(h.x, 0, 0.35); h.y = lerp(h.y, 0, 0.35); if (Math.abs(h.x) + Math.abs(h.y) < 1.5) { h.x = h.y = 0; h.state = "on"; afterClose(); } }
  // tray parts flying back
  for (const t of j.tray) if (t.back) { t.bx = lerp(t.bx, 0, 0.25); t.by = lerp(t.by, 0, 0.25); if (Math.abs(t.bx) + Math.abs(t.by) < 1) t.back = false; }
  if (G.step === "power" && j.toggle === 1) {
    j.powerT = (j.powerT || 0) + dt;
    if (j.powerT > 1.6) finishJob();
  }
  G.shake = Math.max(0, G.shake - dt * 30);
}

function chime() {
  const j = G.job;
  AU.play(`chime_${Math.min(7, j.chime)}`, 0.55, 1, 0.003);
  j.chime++;
}

function turnScrew(i, deg) {
  const j = G.job, s = j.screws[i];
  const need = (save.upgrades.driver ? 360 : 720) * (s.out ? 0.5 : 1);
  const before = Math.floor(s.turn / 40);
  s.turn += deg;
  s.rot += (s.out ? 1 : -1) * deg * Math.PI / 180;
  const after = Math.floor(s.turn / 40);
  for (let k = before; k < after; k++) { AU.pick("tick", 6, 0.75, s.out ? 0.9 : 1.05); haptic(4); }
  if (!s.out) s.lift = clamp(s.turn / need, 0, 1);
  else s.lift = 1 - clamp(s.turn / need, 0, 1);
  if (s.turn >= need) {
    s.state = "done"; s.hold = false; G.drag = null;
    if (!s.out) {
      // popped free: fly to the dish
      AU.play("pop", 0.8); haptic(15);
      s.out = true; s.state = "flying"; s.fly = 0; s.from = screwPos(i); s.turn = 0;
      if (j.screws.every(x => x.out)) setTimeout(() => setStep("lift"), 600);
    } else {
      // driven home: deep final click
      s.state = "in"; s.out = false; s.lift = 0;
      AU.pick("seat", 3, 0.6, 1.3); G.shake = 3; haptic(20);
      const p = screwPos(i); ring(p.x, p.y, C.cyan, 10, 50);
      if (j.screws.every(x => x.state === "in" && x.lift === 0)) { chime(); setTimeout(() => setStep("power"), 450); }
    }
  }
}

function afterClose() {
  AU.play("hatch_place", 0.9); G.shake = 6; haptic(30);
  setStep("screwin");
}

function finishJob() {
  const j = G.job;
  const secs = G.t - j.startT;
  const tipBase = Math.round(clamp(22 - (secs - 35) * 0.25, 4, 22));
  const care = j.mistakes === 0 ? 10 : 0;
  let tip = Math.max(0, tipBase - j.mistakes * 3);
  if (save.upgrades.jar) tip = Math.round(tip * 1.25);
  const fee = 20 + 10 * (j.faults.length - 1);
  const stars = 1 + (j.mistakes === 0 ? 1 : 0) + (secs < 60 ? 1 : 0);
  G.pay = { fee, tip, care, total: fee + tip + care, stars, secs, t: 0, coins: 0, counted: 0 };
  AU.setStatic(0);
  setScene("payout");
  G.dlg = { full: j.v.outro, shown: 0, done: false, acc: 0 };
}

// --------------------------------------------------- bench drawing
function partSprite(key, cx, cy, s, alpha = 1, rot = 0) {
  const im = IMG[key]; if (!im) return;
  imgC(key, cx, cy, im.width * s, im.height * s, rot, alpha);
}
function drawBench() {
  const j = G.job;
  ctx.save();
  if (G.shake > 0) ctx.translate(rnd(-G.shake, G.shake), rnd(-G.shake, G.shake));
  cover("bench", 0, 0, W, H, 0.5);
  // ticket strip with droid portrait
  panel(18, L.ticketY, W - 36 - 92, 120, 20);
  ctx.save(); rrect(30, L.ticketY + 12, 96, 96, 48); ctx.clip();
  ctx.fillStyle = "#1c2a30"; ctx.fillRect(30, L.ticketY + 12, 96, 96);
  img("d_" + j.d, 30 - 30, L.ticketY + 8, 156, 156);
  ctx.restore();
  text(STORY.droids[j.d].name, 146, L.ticketY + 50, 28, C.cyan, "left", FONT_UI, 700);
  text(j.v.ticket, 146, L.ticketY + 88, 24, C.ink, "left", FONT_TALK, 700);
  const secs = Math.floor(G.t - j.startT);
  text(`${Math.floor(secs / 60)}:${String(secs % 60).padStart(2, "0")}`, W - 36 - 92 - 22, L.ticketY + 50, 24, C.dim, "right", FONT_UI, 600);
  // settings + journal buttons drawn by HUD elsewhere
  // chassis
  img("ch_" + j.d, L.chX, L.chY, L.chW, L.chH);
  // sockets content
  for (let i = 0; i < 4; i++) {
    const s = j.sockets[i];
    const p = socketPos(i);
    if (s.state === "in" || s.state === "pulling") {
      const off = s.state === "pulling" ? s.pull : { x: 0, y: 0 };
      if (s.burnt) {
        // scorch on the socket floor, then a flickering ember glow
        ctx.save(); rrect(p.x - 52, p.y - 64, 104, 128, 10); ctx.clip();
        const sc = ctx.createRadialGradient(p.x, p.y + 6, 6, p.x, p.y + 6, 80);
        sc.addColorStop(0, "rgba(8,5,3,0.9)"); sc.addColorStop(1, "rgba(8,5,3,0.15)");
        ctx.fillStyle = sc; ctx.fillRect(p.x - 60, p.y - 70, 120, 140); ctx.restore();
        const fl = 0.42 + 0.14 * Math.sin(G.t * 6 + i) + 0.08 * Math.sin(G.t * 17 + i * 3);
        const g = ctx.createRadialGradient(p.x, p.y, 12, p.x, p.y, 96);
        g.addColorStop(0, `rgba(255,96,30,${fl})`); g.addColorStop(0.6, `rgba(255,60,20,${fl * 0.35})`); g.addColorStop(1, "rgba(255,60,20,0)");
        ctx.globalCompositeOperation = "lighter";
        ctx.fillStyle = g; ctx.fillRect(p.x - 96, p.y - 96, 192, 192);
        ctx.globalCompositeOperation = "source-over";
      }
      partSprite((s.burnt ? "b_" : "p_") + s.part, p.x + off.x, p.y + off.y, L.partS);
    } else if (s.state === "empty") {
      // empty socket: the curio may be lying in it
      if (j.curioSocket === i && j.curioState === "visible") {
        const pulse = 1 + 0.04 * Math.sin(G.t * 4);
        const g = ctx.createRadialGradient(p.x, p.y, 10, p.x, p.y, 80);
        g.addColorStop(0, "rgba(255,210,120,0.35)"); g.addColorStop(1, "rgba(255,210,120,0)");
        ctx.fillStyle = g; ctx.fillRect(p.x - 80, p.y - 80, 160, 160);
        partSprite("p_" + j.curio, p.x, p.y, L.partS * 0.8 * pulse);
      } else if (G.step === "seat") {
        ctx.strokeStyle = `rgba(111,230,239,${0.4 + 0.3 * Math.sin(G.t * 4)})`; ctx.lineWidth = 3; ctx.setLineDash([10, 8]);
        rrect(p.x - 58, p.y - 70, 116, 140, 12); ctx.stroke(); ctx.setLineDash([]);
      }
    } else if (s.state === "new") {
      partSprite("p_" + s.part, p.x, p.y, L.partS);
      if (s.glow > 0) { ctx.globalAlpha = s.glow; ctx.fillStyle = "rgba(111,230,239,0.3)"; rrect(p.x - 60, p.y - 72, 120, 144, 12); ctx.fill(); ctx.globalAlpha = 1; }
    }
  }
  // hatch
  const h = j.hatch;
  if (h.state !== "off") {
    img("ha_" + j.d, L.chX + h.x, L.chY + h.y, L.chW, L.chH);
    // fault markers from the scan
    if (h.state === "on" || h.drag) {
      for (const i of j.faults) if (j.sockets[i].found) {
        const p = socketPos(i);
        const r = 26 + 4 * Math.sin(G.t * 5);
        ctx.strokeStyle = C.amber; ctx.lineWidth = 4;
        ctx.beginPath(); ctx.arc(p.x + h.x, p.y + h.y, r, 0, 7); ctx.stroke();
        ctx.beginPath(); ctx.moveTo(p.x + h.x - r - 10, p.y + h.y); ctx.lineTo(p.x + h.x + r + 10, p.y + h.y);
        ctx.moveTo(p.x + h.x, p.y + h.y - r - 10); ctx.lineTo(p.x + h.x, p.y + h.y + r + 10); ctx.stroke();
      }
    }
  } else if (G.step === "close") {
    // the hatch waits at the right edge
    img("ha_" + j.d, W - 120 + Math.sin(G.t * 3) * 6, L.chY, L.chW, L.chH, 0.95);
  }
  // screws
  const dish = L.dish;
  for (let i = 0; i < 4; i++) {
    const s = j.screws[i];
    const p = screwPos(i);
    const ss = L.chS * 200 / 133.3;
    const size = 120 * ss * 0.72;
    if (s.state === "in" || s.state === "turning" || s.state === "done") {
      if (h.state !== "on") continue;
      const lift = 1 + s.lift * 0.28;
      ctx.save();
      ctx.shadowColor = "rgba(0,0,0,0.5)"; ctx.shadowBlur = 6 + s.lift * 14; ctx.shadowOffsetX = 2 + s.lift * 8; ctx.shadowOffsetY = 3 + s.lift * 10;
      imgC("screw", p.x - s.lift * 4, p.y - s.lift * 6, size * lift, size * lift, s.rot);
      ctx.restore();
    } else if (s.state === "flying") {
      const t = easeIO(s.fly);
      const a = s.out ? s.from : dishSpot(i), b = s.out ? dishSpot(i) : screwPos(i);
      const x = lerp(a.x, b.x, t), y = lerp(a.y, b.y, t) - Math.sin(t * Math.PI) * 140;
      imgC("screw", x, y, size * (1.2 - 0.2 * t), size * (1.2 - 0.2 * t), s.rot + t * 8);
    } else if (s.state === "dish") {
      const d = dishSpot(i);
      imgC("screw", d.x, d.y, size * 0.85, size * 0.85, s.rot);
    }
  }
  // screwdriver at the active screw
  if (G.drag && G.drag.k === "screw") {
    const p = screwPos(G.drag.i);
    const im = IMG.driver;
    if (im) {
      const s = L.chS * 1.0;
      ctx.save(); ctx.translate(p.x, p.y); ctx.rotate(-2.35);
      ctx.shadowColor = "rgba(0,0,0,0.5)"; ctx.shadowBlur = 16; ctx.shadowOffsetY = 12;
      const wob = Math.sin(G.t * 40) * 1.5;
      ctx.drawImage(im, -538 * s + wob, -60 * s, im.width * s, im.height * s);
      ctx.restore();
    }
  }
  // magnetic screw dish
  drawDish();
  // tray with new parts
  if (["seat", "swap", "curio"].includes(G.step) || (G.step === "lift")) {
    img("tray", L.trX, L.trY, L.trW, L.trH);
    j.tray.forEach((t, i) => {
      if (t.used) return;
      const sp = traySlot(i);
      if (G.drag && G.drag.k === "tray" && G.drag.i === i) return;
      partSprite("p_" + t.part, sp.x + (t.bx || 0), sp.y + (t.by || 0), L.trPartS, G.step === "seat" ? 1 : 0.6);
    });
  }
  // dragged things on top
  if (G.drag && G.drag.k === "tray") {
    const t = j.tray[G.drag.i];
    ctx.save(); ctx.shadowColor = "rgba(0,0,0,0.5)"; ctx.shadowBlur = 20; ctx.shadowOffsetY = 18;
    partSprite("p_" + t.part, G.drag.x, G.drag.y - 40, L.partS * 1.08);
    ctx.restore();
  }
  if (G.drag && G.drag.k === "scrap") {
    ctx.save(); ctx.shadowColor = "rgba(0,0,0,0.5)"; ctx.shadowBlur = 20; ctx.shadowOffsetY = 18;
    partSprite("b_" + G.drag.part, G.drag.x, G.drag.y - 30, L.partS * 1.08);
    ctx.restore();
  }
  for (const f of G.flying || []) {
    const t = easeIO(f.t);
    partSprite(f.key, lerp(f.x0, f.x1, t), lerp(f.y0, f.y1, t) - Math.sin(t * Math.PI) * 120, f.s * (1 - 0.5 * t), 1 - 0.6 * t, t * 3);
  }
  // power toggle
  if (G.step === "power") {
    const tx = W / 2, ty = L.trY + L.trH / 2;
    imgC(j.toggle ? "toggleOn" : "toggleOff", tx, ty, 220, 220);
    if (!j.toggle) {
      const a = 0.5 + 0.5 * Math.sin(G.t * 4);
      ctx.strokeStyle = `rgba(125,255,158,${a})`; ctx.lineWidth = 4;
      ctx.beginPath(); ctx.arc(tx, ty - 30, 90, 0, 7); ctx.stroke();
    }
  }
  // scanner
  if (G.step === "scan") {
    const sc = j.scan;
    const sig = sc.sig || 0;
    imgC("scanner", sc.x, sc.y, 150, 240, -0.12);
    // live screen readout
    ctx.save(); ctx.translate(sc.x, sc.y); ctx.rotate(-0.12);
    ctx.strokeStyle = sig > 0.75 ? C.amber : "#bfffee"; ctx.lineWidth = 2.5; ctx.beginPath();
    for (let k = 0; k <= 40; k++) {
      const x = -34 + k * 1.7;
      const y = -38 + Math.sin(k * 0.7 + G.t * 20) * (2 + sig * 14) * (Math.random() * sig + (1 - sig) * 0.4);
      k ? ctx.lineTo(x, y) : ctx.moveTo(x, y);
    }
    ctx.stroke();
    if (sc.lock > 0) { ctx.fillStyle = C.amber; ctx.fillRect(-34, -14, 68 * clamp(sc.lock / 0.7, 0, 1), 5); }
    ctx.restore();
    const tipX = sc.x + Math.sin(0.12) * 95 * -1, tipY = sc.y - 95;
    const g = ctx.createRadialGradient(tipX, tipY, 2, tipX, tipY, 40 + sig * 30);
    g.addColorStop(0, `rgba(255,170,80,${0.25 + sig * 0.5})`); g.addColorStop(1, "rgba(255,170,80,0)");
    ctx.fillStyle = g; ctx.beginPath(); ctx.arc(tipX, tipY, 70, 0, 7); ctx.fill();
  }
  drawFx();
  ctx.restore();
  // hint line
  if (G.hint) {
    const y = G.step === "power" ? L.trY - 30 : L.hintY + 20;
    const lines = wrap(G.hint, G.step === "power" ? W - 200 : 370, 25, FONT_TALK, 700);
    lines.forEach((l, i) => {
      ctx.save(); ctx.shadowColor = "rgba(0,0,0,0.9)"; ctx.shadowBlur = 8;
      text(l, W / 2, y + i * 32, 25, C.ink, "center", FONT_TALK, 800); ctx.restore();
    });
  }
  // power glow on finish
  if (G.step === "power" && j.toggle) {
    const t = clamp(j.powerT / 1.6, 0, 1);
    ctx.fillStyle = `rgba(150,255,230,${Math.sin(t * Math.PI) * 0.3})`; ctx.fillRect(0, 0, W, H);
  }
}
function dishSpot(i) { return { x: L.dish.x - 22 + (i % 2) * 44, y: L.dish.y - 14 + Math.floor(i / 2) * 30 }; }
function drawDish() {
  const d = L.dish;
  ctx.save();
  ctx.shadowColor = "rgba(0,0,0,0.5)"; ctx.shadowBlur = 14; ctx.shadowOffsetY = 6;
  ctx.beginPath(); ctx.ellipse(d.x, d.y, 70, 56, 0, 0, 7);
  const g = ctx.createRadialGradient(d.x - 20, d.y - 20, 10, d.x, d.y, 80);
  g.addColorStop(0, "#5a636c"); g.addColorStop(1, "#1d2328");
  ctx.fillStyle = g; ctx.fill(); ctx.restore();
  ctx.beginPath(); ctx.ellipse(d.x, d.y, 56, 42, 0, 0, 7); ctx.fillStyle = "#14191d"; ctx.fill();
  text("SCREWS", d.x, d.y + 76, 15, C.faint, "center", FONT_UI, 700);
  // scrap bin
  const b = L.bin;
  ctx.save(); ctx.shadowColor = "rgba(0,0,0,0.5)"; ctx.shadowBlur = 14; ctx.shadowOffsetY = 6;
  rrect(b.x - 70, b.y - 52, 140, 104, 16); ctx.fillStyle = "#2a2522"; ctx.fill(); ctx.restore();
  rrect(b.x - 58, b.y - 40, 116, 80, 10); ctx.fillStyle = "#120f0d"; ctx.fill();
  for (let k = 0; k < (G.job ? G.job.scrapped || 0 : 0); k++) partSprite("b_" + G.job.scrapList[k], b.x - 20 + k * 30, b.y + 4, L.partS * 0.45, 0.9, k * 0.7);
  text("SCRAP", b.x, b.y + 76, 15, C.faint, "center", FONT_UI, 700);
}

// ------------------------------------------------------------------ scenes: payout
function updatePayout(dt) {
  const p = G.pay;
  p.t += dt;
  const dl = G.dlg;
  if (!dl.done && p.t > 0.4) {
    dl.acc += dt * 46;
    while (dl.acc >= 1 && dl.shown < dl.full.length) { dl.acc -= 1; dl.shown++; if (dl.shown % 3 === 0) AU.voice(G.job.d); }
    if (dl.shown >= dl.full.length) dl.done = true;
  }
  // coins arc from the droid into the tip jar
  const total = Math.min(14, Math.ceil(p.total / 4));
  if (p.t > 0.9 && p.coins < total && p.t > 0.9 + p.coins * 0.09) {
    p.coins++;
    G.coinsFx.push({ t: 0, x0: W / 2 + rnd(-40, 40), y0: 220, x1: 668 + rnd(-8, 8), y1: 336 });
    if (p.coins === 1) AU.play("coins", 0.8);
    else if (p.coins % 3 === 0) AU.pick("clink", 3, 0.35, 1.3);
  }
  for (let i = G.coinsFx.length - 1; i >= 0; i--) { const c = G.coinsFx[i]; c.t += dt * 1.6; if (c.t >= 1) G.coinsFx.splice(i, 1); }
  if (p.t > 0.9 && p.counted < p.total) p.counted = Math.min(p.total, p.counted + dt * p.total * 0.9);
  if (!p.banked && p.t > 0.9) {
    p.banked = true;
    save.credits += p.total; save.dayEarned += p.total; save.served++; save.stars += p.stars;
    if (save.day < STORY.days.length) save.visit++;
    writeSave();
    if (p.stars === 3) setTimeout(() => AU.play("fanfare", 0.5), 250);
  }
}
function drawPayout() {
  const j = G.job, p = G.pay;
  drawFront(0, j.d, true);
  for (const c of G.coinsFx) {
    const t = easeIO(c.t);
    imgC("coin", lerp(c.x0, c.x1, t), lerp(c.y0, c.y1, t) - Math.sin(t * Math.PI) * 160, 40, 40, t * 9);
  }
  const y0 = L.frontH;
  cover("bench", 0, y0, W, H - y0, 0.2);
  ctx.fillStyle = "rgba(6,10,14,0.5)"; ctx.fillRect(0, y0, W, H - y0);
  const info = STORY.droids[j.d];
  const h = drawDialogue(info.name, info.role, G.dlg.full.slice(0, G.dlg.shown), y0 + 30);
  // receipt
  const ry = y0 + 30 + h + 24, rw = W - 52;
  const rows = [["Repair fee", p.fee], ["Speed tip", p.tip], ["Careful hands", p.care]];
  const rh = 96 + rows.length * 40 + 60;
  panel(26, ry, rw, rh, 18, "rgba(240,232,210,0.96)", "rgba(80,60,40,0.4)");
  text("RECEIPT", 54, ry + 40, 18, "#7a5a3a", "left", FONT_UI, 700);
  for (let s = 0; s < 3; s++) drawStar(W - 140 + s * 40, ry + 32, 16, s < p.stars && p.t > 1.2 + s * 0.3);
  rows.forEach(([k, v], i) => {
    text(k, 54, ry + 86 + i * 40, 26, "#3a2c20", "left", FONT_TALK, 700);
    text(v ? `+${v}` : "—", W - 54, ry + 86 + i * 40, 26, "#3a2c20", "right", FONT_UI, 700);
  });
  ctx.fillStyle = "rgba(60,40,20,0.3)"; ctx.fillRect(54, ry + rh - 66, rw - 56, 2);
  text("Total", 54, ry + rh - 24, 30, "#2a2018", "left", FONT_UI, 700);
  text(`${Math.round(p.counted)} cr`, W - 54, ry + rh - 24, 30, "#a0442a", "right", FONT_UI, 700);
  const secs = Math.round(p.secs);
  text(`Repaired in ${Math.floor(secs / 60)}:${String(secs % 60).padStart(2, "0")}${j.mistakes ? ` · ${j.mistakes} slip${j.mistakes > 1 ? "s" : ""}` : ""}`, W / 2, ry + rh + 36, 20, C.dim, "center", FONT_UI, 500);
  const by = Math.min(H - 130, ry + rh + 70);
  if (p.t > 1.6) {
    const dayDone = save.day < STORY.days.length ? save.visit >= STORY.days[save.day].visits.length : save.served % 3 === 0;
    button("next", W / 2 - 200, by, 400, 96, dayDone ? "Close up for the night" : "Next customer", () => dayDone ? endDay() : startVisit());
  }
}
function drawStar(cx, cy, r, on) {
  ctx.beginPath();
  for (let i = 0; i < 10; i++) { const a = -Math.PI / 2 + i * Math.PI / 5, rr = i % 2 ? r * 0.45 : r; ctx.lineTo(cx + Math.cos(a) * rr, cy + Math.sin(a) * rr); }
  ctx.closePath(); ctx.fillStyle = on ? "#e8a020" : "rgba(60,40,20,0.18)"; ctx.fill();
}

// ------------------------------------------------------------------ scenes: day end + upgrades
function endDay() {
  const d = save.day;
  G.dayNote = d < STORY.days.length ? STORY.days[d].note : null;
  G.dayEarned = save.dayEarned;
  if (G.dayNote && !save.notes.includes(d)) save.notes.push(d);
  if (d === STORY.days.length - 1) { save.storyDone = true; AU.apply(); }
  save.day++; save.visit = 0; save.dayEarned = 0;
  writeSave();
  AU.play("page", 0.8);
  setScene("dayend");
}
function drawDayEnd() {
  cover("bench", 0, 0, W, H, 0.5);
  ctx.fillStyle = "rgba(6,10,14,0.72)"; ctx.fillRect(0, 0, W, H);
  let y = 60;
  text(`Day ${save.day} · closed`, W / 2, y + 30, 44, C.cyan, "center", FONT_UI, 700);
  text(`Earned today: ${G.dayEarned} cr   ·   In the till: ${save.credits} cr`, W / 2, y + 74, 22, C.gold, "center", FONT_UI, 600);
  y += 110;
  if (G.dayNote) {
    const lines = wrap(G.dayNote, W - 140, 26, FONT_TALK, 600);
    const h = 80 + lines.length * 36;
    panel(36, y, W - 72, h, 18, "rgba(240,232,210,0.96)", "rgba(80,60,40,0.4)");
    text("SHOP LOG", 66, y + 40, 18, "#7a5a3a", "left", FONT_UI, 700);
    lines.forEach((l, i) => text(l, 66, y + 82 + i * 36, 26, "#2a2018", "left", FONT_TALK, 600));
    y += h + 30;
  }
  text("UPGRADES", 46, y + 24, 20, C.dim, "left", FONT_UI, 700);
  y += 40;
  for (const u of UPGRADES) {
    const owned = !!save.upgrades[u.id];
    panel(36, y, W - 72, 104, 16);
    text(u.name, 62, y + 42, 26, owned ? C.green : C.ink, "left", FONT_UI, 700);
    text(u.text, 62, y + 78, 20, C.dim, "left", FONT_TALK, 600);
    if (owned) text("Installed", W - 62, y + 60, 22, C.green, "right", FONT_UI, 700);
    else button("buy_" + u.id, W - 214, y + 20, 160, 70, `${u.cost} cr`, () => {
      if (save.credits >= u.cost) { save.credits -= u.cost; save.upgrades[u.id] = true; writeSave(); AU.play("coins", 0.7); AU.play("ratchet", 0.5); }
      else { AU.play("invalid", 0.6); }
    }, { small: true, disabled: save.credits < u.cost, color: "#e0a040", shade: "#7a4e14", light: "#ffd890" });
    y += 118;
  }
  const by = Math.max(y + 20, H - 150);
  const nextLabel = `Open Day ${save.day + 1}`;
  button("nextday", W / 2 - 200, Math.min(by, H - 130), 400, 96, nextLabel, () => { G.dawn = 0; startVisit(); });
}

// ------------------------------------------------------------------ input
G.drag = null;
function toLogical(e) {
  const r = canvas.getBoundingClientRect();
  return { x: (e.clientX - r.left) * W / r.width, y: (e.clientY - r.top) * H / r.height };
}
function hitButton(p) {
  for (let i = buttons.length - 1; i >= 0; i--) { const b = buttons[i]; if (p.x >= b.x && p.x <= b.x + b.w && p.y >= b.y && p.y <= b.y + b.h) return b; }
  return null;
}
canvas.addEventListener("pointerdown", (e) => {
  e.preventDefault();
  canvas.setPointerCapture && canvas.setPointerCapture(e.pointerId);
  if (AU.ctx && AU.ctx.state === "suspended" && AU.started) AU.ctx.resume();
  const p = toLogical(e);
  const b = hitButton(p);
  if (b && !b.disabled) { pressedBtn = b; AU.press(); return; }
  if (b && b.disabled) { AU.play("invalid", 0.4); return; }
  if (G.scene === "bench") benchDown(p);
  else if (G.scene === "counter" && G.dlg && !G.dlg.done) { G.dlg.shown = G.dlg.full.length; G.dlg.done = true; }
});
canvas.addEventListener("pointermove", (e) => {
  const p = toLogical(e);
  if (G.scene === "bench") benchMove(p);
});
function up(e) {
  const p = toLogical(e);
  if (pressedBtn) {
    const b = pressedBtn; pressedBtn = null; AU.release();
    const hit = hitButton(p);
    if (hit && hit.id === b.id) b.onTap();
    return;
  }
  if (G.scene === "bench") benchUp(p);
}
canvas.addEventListener("pointerup", up);
canvas.addEventListener("pointercancel", up);

function benchDown(p) {
  const j = G.job;
  if (G.step === "scan") {
    j.scan.active = true; j.scan.x = p.x; j.scan.y = p.y; G.drag = { k: "scan" }; return;
  }
  if (G.step === "unscrew" || G.step === "screwin") {
    for (let i = 0; i < 4; i++) {
      const s = j.screws[i], sp = screwPos(i);
      if (dist(p.x, p.y, sp.x, sp.y) > 62) continue;
      if (G.step === "unscrew" && s.state === "in") {
        s.state = "turning"; s.hold = true; s.holdT = 0; s.turn = s.turn || 0;
        G.drag = { k: "screw", i, a: Math.atan2(p.y - sp.y, p.x - sp.x), x: p.x, y: p.y };
        AU.pick("tick", 6, 0.6); haptic(6);
        return;
      }
      if (G.step === "screwin") {
        if (s.state === "dish") {
          // drop a screw from the dish into this hole
          s.state = "flying"; s.out = false; s.fly = 0; s.lift = 1; s.turn = 0; AU.play("whoosh", 0.3, 1.4);
          return;
        }
        if (s.state === "in" && s.lift > 0) {
          if (!s.out) { s.out = true; s.turn = 0; }
          s.state = "turning"; s.hold = true; s.holdT = 0;
          G.drag = { k: "screw", i, a: Math.atan2(p.y - sp.y, p.x - sp.x), x: p.x, y: p.y };
          AU.pick("tick", 6, 0.6); haptic(6);
          return;
        }
      }
    }
    return;
  }
  if (G.step === "lift" && j.hatch.state === "on" && inChassis(p)) {
    G.drag = { k: "hatch", ox: p.x, oy: p.y }; j.hatch.drag = true; AU.play("hatch_lift", 0.7); haptic(10); return;
  }
  if (G.step === "close" && j.hatch.state === "off" && p.x > W - 180 && p.y > L.chY && p.y < L.chY + L.chH) {
    j.hatch.state = "dragging"; j.hatch.x = W - 120 - L.chX; j.hatch.y = 0;
    G.drag = { k: "hatchback", ox: p.x, oy: p.y, hx: W - 120 - L.chX, hy: 0 }; AU.play("hatch_lift", 0.6); return;
  }
  if (G.step === "swap" || G.step === "seat") {
    // grab a part in a socket
    for (let i = 0; i < 4; i++) {
      const s = j.sockets[i], sp = socketPos(i);
      if (s.state !== "in") continue;
      if (Math.abs(p.x - sp.x) < 62 && Math.abs(p.y - sp.y) < 74) {
        s.state = "pulling"; s.pull = { x: 0, y: 0 };
        G.drag = { k: "pull", i, ox: p.x, oy: p.y, failed: false };
        AU.pick("tick", 6, 0.4, 0.7);
        return;
      }
    }
    // grab a tray part
    if (G.step === "seat") {
      for (let i = 0; i < j.tray.length; i++) {
        const t = j.tray[i]; if (t.used) continue;
        const sp = traySlot(i);
        if (Math.abs(p.x - sp.x) < 66 && Math.abs(p.y - sp.y) < 76) {
          G.drag = { k: "tray", i, x: p.x, y: p.y }; t.back = false; t.bx = t.by = 0;
          AU.press(); return;
        }
      }
    }
  }
  if (G.step === "curio") {
    const sp = socketPos(j.curioSocket);
    if (dist(p.x, p.y, sp.x, sp.y) < 90) pocketCurio();
    return;
  }
  if (G.step === "power" && !j.toggle) {
    const tx = W / 2, ty = L.trY + L.trH / 2;
    if (dist(p.x, p.y, tx, ty) < 130) { G.drag = { k: "toggle", oy: p.y }; }
  }
}
function inChassis(p) { return p.x > L.chX && p.x < L.chX + L.chW && p.y > L.chY && p.y < L.chY + L.chH; }

function benchMove(p) {
  const j = G.job, d = G.drag;
  if (!d) return;
  if (d.k === "scan") { j.scan.x = p.x; j.scan.y = p.y; return; }
  if (d.k === "screw") {
    const sp = screwPos(d.i), s = j.screws[d.i];
    const a = Math.atan2(p.y - sp.y, p.x - sp.x);
    let da = a - d.a; if (da > Math.PI) da -= 2 * Math.PI; if (da < -Math.PI) da += 2 * Math.PI;
    d.a = a;
    if (dist(p.x, p.y, d.x, d.y) > 6) { s.hold = false; }
    if (dist(p.x, p.y, sp.x, sp.y) > 8) turnScrew(d.i, Math.abs(da) * 180 / Math.PI);
    return;
  }
  if (d.k === "hatch") { j.hatch.x = (p.x - d.ox); j.hatch.y = (p.y - d.oy) * 0.6; return; }
  if (d.k === "hatchback") { j.hatch.x = d.hx + (p.x - d.ox); j.hatch.y = (p.y - d.oy) * 0.5; return; }
  if (d.k === "pull") {
    const s = j.sockets[d.i];
    const dx = p.x - d.ox, dy = p.y - d.oy, m = Math.hypot(dx, dy);
    if (s.burnt) {
      // resistance, then it comes free
      if (m < 80) { s.pull = { x: dx * 0.3, y: dy * 0.3 }; if (Math.random() < 0.15) AU.pick("tick", 6, 0.2, 0.6); }
      else freePart(d.i, p);
    } else {
      s.pull = { x: dx * 0.12, y: dy * 0.12 };
      if (m > 80 && !d.failed) {
        d.failed = true; j.mistakes++; AU.play("invalid", 0.7); G.shake = 5; haptic(40);
        floatText("That one's fine", socketPos(d.i).x, socketPos(d.i).y - 70, C.red);
      }
    }
    return;
  }
  if (d.k === "scrap" || d.k === "tray") { d.x = p.x; d.y = p.y; return; }
  if (d.k === "toggle") { if (d.oy - p.y > 40) flipToggle(); }
}
function freePart(i, p) {
  const j = G.job, s = j.sockets[i], sp = socketPos(i);
  s.state = "empty";
  AU.play("pull", 0.9); AU.play("spark", 0.5); haptic(30);
  sparks(sp.x, sp.y, 18); smoke(sp.x, sp.y, 6, 1.4); G.shake = 4;
  G.drag = { k: "scrap", i, part: s.part, x: p.x, y: p.y };
}
function flipToggle() {
  const j = G.job;
  j.toggle = 1; j.powerT = 0; G.drag = null;
  AU.play("toggle", 1); haptic(40); G.shake = 5;
  setTimeout(() => AU.play("powerup", 0.85), 120);
  ring(W / 2, L.trY + L.trH / 2 - 30, C.green, 30, 200);
  ring(L.chX + L.chW / 2, L.chY + L.chH / 2, C.cyan, 60, 360);
}
function benchUp(p) {
  const j = G.job, d = G.drag;
  if (!d) return;
  G.drag = null;
  if (d.k === "scan") { j.scan.active = false; AU.setStatic(0); return; }
  if (d.k === "screw") { const s = j.screws[d.i]; if (s.state === "turning") { s.state = "in"; s.hold = false; } return; }
  if (d.k === "hatch") {
    j.hatch.drag = false;
    if (Math.hypot(j.hatch.x, j.hatch.y) > 150) { j.hatch.state = "leaving"; AU.play("whoosh", 0.5); setTimeout(() => AU.play("hatch_place", 0.45, 1.2), 260); setTimeout(() => setStep("swap"), 300); }
    else { j.hatch.state = "returning"; AU.play("hatch_place", 0.4, 1.3); }
    return;
  }
  if (d.k === "hatchback") {
    if (Math.abs(j.hatch.x) < 200 && Math.abs(j.hatch.y) < 140) j.hatch.state = "snapping";
    else { j.hatch.state = "off"; j.hatch.x = 0; }
    return;
  }
  if (d.k === "pull") { const s = j.sockets[d.i]; if (s.state === "pulling") { s.state = "in"; s.pull = { x: 0, y: 0 }; AU.pick("seat", 3, 0.25, 1.4); } return; }
  if (d.k === "scrap") {
    // toss the burnt part in the scrap bin
    G.flying = G.flying || [];
    G.flying.push({ key: "b_" + d.part, x0: d.x, y0: d.y - 30, x1: L.bin.x, y1: L.bin.y, s: L.partS * 1.08, t: 0, onDone: () => {
      AU.pick("clink", 3, 0.6, 0.8);
      j.scrapped = (j.scrapped || 0) + 1; (j.scrapList = j.scrapList || []).push(d.part);
    } });
    AU.play("whoosh", 0.35, 1.2);
    chime();
    if (j.curioSocket === d.i && j.curioState === "hidden") {
      j.curioState = "visible"; setTimeout(() => { AU.play("chime_6", 0.4); setStep("curio"); }, 350);
    } else afterPull();
    return;
  }
  if (d.k === "tray") {
    const t = j.tray[d.i];
    // which empty socket is it over?
    let target = -1;
    for (let i = 0; i < 4; i++) { const s = j.sockets[i], sp = socketPos(i); if (s.state === "empty" && dist(p.x, p.y - 40, sp.x, sp.y) < 110) target = i; }
    if (target >= 0 && j.sockets[target].part === t.part) {
      const s = j.sockets[target]; s.state = "new"; s.glow = 1; t.used = true;
      AU.pick("seat", 3, 1.0); haptic(35); G.shake = 5;
      const sp = socketPos(target); ring(sp.x, sp.y, C.cyan, 30, 130);
      chime();
      floatText(PART_NAME(t.part), sp.x, sp.y - 80, C.cyan);
      if (j.sockets.every(x => x.state === "new" || (!x.burnt && x.state === "in"))) setTimeout(() => setStep("close"), 500);
    } else {
      if (target >= 0) { j.mistakes++; AU.play("invalid", 0.8); G.shake = 6; haptic(40); floatText("Doesn't fit", p.x, p.y - 90, C.red); }
      else AU.pick("seat", 3, 0.25, 1.5);
      const sp = traySlot(d.i); t.back = true; t.bx = p.x - sp.x; t.by = p.y - 40 - sp.y;
    }
    return;
  }
}
function afterPull() {
  const j = G.job;
  if (j.sockets.some(s => s.burnt && (s.state === "in" || s.state === "pulling"))) { G.hint = "Pull the next burnt part."; return; }
  setTimeout(() => setStep("seat"), 250);
}
function pocketCurio() {
  const j = G.job;
  j.curioState = "taken";
  if (!save.curios.includes(j.curio)) save.curios.push(j.curio);
  writeSave();
  AU.play("page", 0.8); AU.play("chime_7", 0.5);
  const sp = socketPos(j.curioSocket);
  ring(sp.x, sp.y, C.gold, 20, 140);
  G.curioCard = { id: j.curio, t: 0 };
  setStep("swap");
  afterPull();
}
const PART_NAME = (p) => (DATA.parts && DATA.parts.names && DATA.parts.names[p]) || p;

// ------------------------------------------------------------------ curio card + settings + journal (HTML overlays)
function drawCurioCard() {
  const c = G.curioCard; if (!c) return;
  c.t += 1 / 60;
  const a = clamp(c.t * 3, 0, 1) * clamp((5 - c.t) * 2, 0, 1);
  if (a <= 0) { G.curioCard = null; return; }
  ctx.globalAlpha = a;
  const info = STORY.curios[c.id];
  const lines = wrap(info.text, W - 220, 24);
  const h = 150 + lines.length * 34;
  const y = 150;
  panel(40, y, W - 80, h, 20, "rgba(32,24,14,0.95)", "rgba(255,210,120,0.6)");
  partSprite("p_" + c.id, 110, y + h / 2, 0.42);
  text("FOUND: " + info.name.toUpperCase(), 180, y + 52, 22, C.gold, "left", FONT_UI, 700);
  lines.forEach((l, i) => text(l, 180, y + 96 + i * 34, 24, C.ink, "left", FONT_TALK, 600));
  ctx.globalAlpha = 1;
}

// ------------------------------------------------------------------ main loop
let lastT = performance.now();
function frame(now) {
  const dt = Math.min(0.05, (now - lastT) / 1000); lastT = now;
  G.t += dt; G.sceneT += dt;
  // window rain
  if (G.rain.length < 46) G.rain.push({ x: rnd(160, 420), y: rnd(130, 320), l: rnd(6, 16), v: rnd(140, 260) });
  for (const r of G.rain) { r.y += r.v * dt; if (r.y > 330) { r.y = 140; r.x = rnd(160, 420); } }
  updateFx(dt);
  if (G.flying) for (let i = G.flying.length - 1; i >= 0; i--) { const f = G.flying[i]; f.t += dt * 2.2; if (f.t >= 1) { G.flying.splice(i, 1); f.onDone && f.onDone(); } }
  if (G.scene === "counter") updateCounter(dt);
  if (G.scene === "bench") updateBench(dt);
  if (G.scene === "payout") updatePayout(dt);

  ctx.setTransform(scale, 0, 0, scale, 0, 0);
  ctx.imageSmoothingEnabled = true; ctx.imageSmoothingQuality = "high";
  ctx.fillStyle = "#0b1014"; ctx.fillRect(0, 0, W, H);
  buttons = [];
  if (G.scene === "loading") drawLoading();
  else if (G.scene === "title") drawTitle();
  else if (G.scene === "counter") drawCounter();
  else if (G.scene === "bench") drawBench();
  else if (G.scene === "payout") drawPayout();
  else if (G.scene === "dayend") drawDayEnd();
  if (G.scene === "bench") drawCurioCard();
  // scene fade-in
  if (G.sceneT < 0.35 && G.scene !== "loading") { ctx.fillStyle = `rgba(11,16,20,${1 - G.sceneT / 0.35})`; ctx.fillRect(0, 0, W, H); }
  requestAnimationFrame(frame);
}

let loadProgress = 0;
function drawLoading() {
  text("TINKER ROW", W / 2, H / 2 - 30, 64, C.cyan, "center", FONT_UI, 700);
  rrect(W / 2 - 200, H / 2 + 10, 400, 14, 7); ctx.fillStyle = "rgba(255,255,255,0.12)"; ctx.fill();
  rrect(W / 2 - 200, H / 2 + 10, 400 * loadProgress, 14, 7); ctx.fillStyle = C.cyan; ctx.fill();
  text("warming up the soldering iron…", W / 2, H / 2 + 64, 22, C.dim, "center", FONT_UI, 500);
}

// ------------------------------------------------------------------ boot
async function boot() {
  loadSave();
  resize();
  window.addEventListener("resize", resize);
  requestAnimationFrame(frame);
  AU.init();
  const [props, parts] = await Promise.all([
    fetch("assets/props/props.json").then(r => r.json()).catch(() => null),
    fetch("assets/parts/parts.json").then(r => r.json()).catch(() => null),
  ]);
  DATA.props = props; DATA.parts = parts;
  layout();
  const imgs = Object.entries(imageList());
  const total = imgs.length + SFX_NAMES.length;
  let done = 0;
  const tick = () => { done++; loadProgress = done / total; };
  try { await document.fonts.load(`700 30px "Chakra Petch"`); await document.fonts.load(`600 30px "Nunito"`); } catch (e) {}
  await Promise.all([
    ...imgs.map(([k, src]) => loadImage(src).then(im => { IMG[k] = im; tick(); })),
    ...SFX_NAMES.map(n => AU.load(n).then(tick)),
  ]);
  for (const p of PARTS) IMG["b_" + p] = charSprite(IMG["b_" + p]);
  setScene("title");
  initSettings();
}

// Burnt parts: darken everything except the glowing cracks so they read as broken at phone size.
function charSprite(im) {
  if (!im) return im;
  try {
    const c = document.createElement("canvas"); c.width = im.width; c.height = im.height;
    const x = c.getContext("2d"); x.drawImage(im, 0, 0);
    const d = x.getImageData(0, 0, c.width, c.height), a = d.data;
    for (let i = 0; i < a.length; i += 4) {
      const r = a[i], g = a[i + 1], b = a[i + 2];
      if (r > 170 && r > g * 1.25 && r > b * 1.6) continue;   // ember crack: keep
      a[i] = r * 0.5 + 8; a[i + 1] = g * 0.4 + 4; a[i + 2] = b * 0.36 + 2;
    }
    x.putImageData(d, 0, 0);
    return c;
  } catch (e) { return im; }
}

// ------------------------------------------------------------------ settings + journal sheet (HTML)
function initSettings() {
  const $ = (id) => document.getElementById(id);
  const sheet = $("sheet");
  const open = (tab) => { sheet.hidden = false; showTab(tab); AU.press(); };
  $("btnSettings").hidden = false; $("btnJournal").hidden = false;
  $("btnSettings").onclick = () => open("sound");
  $("btnJournal").onclick = () => open("journal");
  $("closeSheet").onclick = () => { sheet.hidden = true; AU.release(); };
  function showTab(t) {
    $("tabSound").hidden = t !== "sound"; $("tabJournal").hidden = t !== "journal";
    if (t === "journal") renderJournal();
  }
  for (const k of ["master", "music", "rain", "sfx"]) {
    const el = $("vol_" + k);
    el.value = save.settings[k];
    el.oninput = () => { save.settings[k] = parseFloat(el.value); AU.apply(); writeSave(); };
  }
  document.querySelectorAll('input[name="tapstyle"]').forEach(r => {
    r.checked = r.value === save.settings.tap;
    r.onchange = () => { save.settings.tap = r.value; writeSave(); AU.start(); AU.press(); setTimeout(() => AU.release(), 90); };
  });
  const hp = $("haptics"); hp.checked = save.settings.haptics; hp.onchange = () => { save.settings.haptics = hp.checked; writeSave(); haptic(20); };
  const tests = [["Button", () => { AU.press(); setTimeout(() => AU.release(), 95); }], ["Screw ticks", () => { for (let i = 0; i < 6; i++) setTimeout(() => AU.pick("tick", 6, 0.75), i * 70); }],
    ["Screw pops", () => AU.play("pop")], ["Screw drops", () => AU.pick("drop", 3)], ["Hatch off", () => AU.play("hatch_lift")], ["Hatch on", () => AU.play("hatch_place")],
    ["Part pull", () => { AU.play("pull"); AU.play("spark", 0.5); }], ["Part seats", () => AU.pick("seat", 3)], ["Chime", () => AU.play("chime_" + Math.floor(Math.random() * 8))],
    ["Power switch", () => { AU.play("toggle"); setTimeout(() => AU.play("powerup"), 120); }], ["Coins", () => AU.play("coins")], ["Door bell", () => AU.play("doorbell")]];
  const box = $("soundTests"); box.innerHTML = "";
  for (const [label, fn] of tests) { const b = document.createElement("button"); b.type = "button"; b.textContent = label; b.onclick = () => { AU.start(); fn(); }; box.appendChild(b); }
  const rs = $("resetBtn"), rc = $("resetConfirm");
  rs.onclick = () => { rc.hidden = false; };
  $("resetNo").onclick = () => { rc.hidden = true; };
  $("resetYes").onclick = () => { const st = save.settings; save = DEFAULT_SAVE(); save.settings = st; writeSave(); rc.hidden = true; sheet.hidden = true; setScene("title"); };
}
function renderJournal() {
  const el = document.getElementById("journalBody");
  el.innerHTML = "";
  const h = (tag, cls, txt) => { const e = document.createElement(tag); if (cls) e.className = cls; e.textContent = txt; return e; };
  el.appendChild(h("h3", "", "Relics found"));
  const grid = h("div", "relics", "");
  for (const c of CURIOS) {
    const found = save.curios.includes(c);
    const card = h("div", "relic" + (found ? "" : " missing"), "");
    const im = document.createElement("img"); im.src = `assets/parts/${c}.png`; im.alt = STORY.curios[c].name; card.appendChild(im);
    card.appendChild(h("b", "", found ? STORY.curios[c].name : "Not found yet"));
    if (found) card.appendChild(h("p", "", STORY.curios[c].text));
    grid.appendChild(card);
  }
  el.appendChild(grid);
  el.appendChild(h("h3", "", "Shop log"));
  if (!save.notes.length) el.appendChild(h("p", "muted", "Finish your first day to start the log."));
  for (const d of save.notes) { const n = h("div", "note", ""); n.appendChild(h("b", "", `Day ${d + 1}`)); n.appendChild(h("p", "", STORY.days[d].note)); el.appendChild(n); }
  el.appendChild(h("p", "muted", `${save.served} droids repaired · ${save.stars} stars · ${save.credits} credits`));
}

// hot-reload friendly boot (artifact viewer)
const hot = window.claude && window.claude.hot;
if (hot && hot.snapshot) { try { hot.snapshot(() => ({ save })); } catch (e) {} }
boot();
window.__tinker = { G, save: () => save, AU, L, buttons: () => buttons, socketPos, screwPos, traySlot };
})();
