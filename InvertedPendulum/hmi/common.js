// Shared by both screens: logo, header (plant time, speed, reset, model), live stream, helpers.
// The process description comes from /api/spec (sim/spec.py), so this file is the same in every twin.
import { openModel } from "./modelview.js";
import { siteNav, themeButton, wireTheme } from "./theme.js";
export const LOGO = `
<svg viewBox="0 0 48 40" role="img" aria-label="Three lamps logo">
  <defs>
    <radialGradient id="lg-halo"><stop offset="0" stop-color="#FFE44D" stop-opacity=".55"/><stop offset="1" stop-color="#FFE44D" stop-opacity="0"/></radialGradient>
    <linearGradient id="lg-stem" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#FFE44D"/><stop offset="1" stop-color="#8B5424"/></linearGradient>
  </defs>
  <path d="M6.6 34 Q24 30.8 41.4 34 Q24 34.8 6.6 34 Z" fill="#8B5424"/>
  <g stroke="url(#lg-stem)" stroke-width="0.9" fill="none" stroke-linecap="round" stroke-linejoin="round">
    <path d="M15.7 26.8 V33"/><path d="M14.8 26.8 V30.2 L14.1 30.9 V33"/><path d="M16.6 26.8 V30 L17.3 30.7 V33"/>
    <path d="M24 21.4 V33"/><path d="M22.7 21.4 V28.4 L21.7 29.4 V33"/><path d="M25.3 21.4 V28 L26.3 29 V33"/>
    <path d="M32.3 25.7 V33"/><path d="M31.3 25.7 V29.8 L30.6 30.5 V33"/><path d="M33.3 25.7 V29.6 L34 30.3 V33"/>
  </g>
  <g fill="#FFE44D"><circle cx="14.8" cy="29.8" r=".75"/><circle cx="16.6" cy="29.3" r=".75"/><circle cx="22.7" cy="27.4" r=".85"/>
    <circle cx="25.3" cy="26.6" r=".85"/><circle cx="31.3" cy="29" r=".75"/><circle cx="33.3" cy="28.6" r=".75"/></g>
  <circle cx="15.7" cy="24.4" r="5.2" fill="url(#lg-halo)"/><circle cx="24" cy="18" r="7.3" fill="url(#lg-halo)"/><circle cx="32.3" cy="23.1" r="5.4" fill="url(#lg-halo)"/>
  <g fill="#FFE44D" stroke="#FFF6B0" stroke-width=".35">
    <circle cx="15.7" cy="24.4" r="3"/><circle cx="24" cy="18" r="4.3"/><circle cx="32.3" cy="23.1" r="3.2"/>
  </g>
  <circle cx="35.4" cy="23.1" r="1" fill="#101a2c"/>
</svg>`;

/** "30 s", "10 min", "4 h": a span of plant time */
export const spanText = s => s < 60 ? `${+s.toFixed(s < 10 ? 1 : 0)} s` : s < 3600 ? `${+(s / 60).toFixed(s < 600 ? 1 : 0)} min`
  : `${+(s / 3600).toFixed(s < 36000 ? 1 : 0)} h`;
export const fmt = (v, d = 2) => (v === null || v === undefined || !isFinite(v)) ? "—"
  : Number(v).toFixed(d).replace(/^-(0\.?0*)$/, "$1");          // no "-0.00" from a value that rounds to zero
export function clock(t) {
  t = Math.max(0, Math.floor(t));
  const h = Math.floor(t / 3600), m = Math.floor(t / 60) % 60, s = t % 60;
  return `${String(h).padStart(2, "0")}:${String(m).padStart(2, "0")}:${String(s).padStart(2, "0")}`;
}
// Plant date and time: the plant clock starts at the wall time of the last reset and runs at the simulation speed.
let EPOCH0 = null;
export const setEpoch = e => { if (e !== undefined && e !== null) EPOCH0 = e; };
export const plantEpoch = () => EPOCH0;
const MON = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
const p2 = n => String(n).padStart(2, "0");
const at = t => new Date((EPOCH0 + t) * 1000);
/** "14:32:05" (plant time of day) */
export function tod(t, secs = true) {
  if (EPOCH0 === null) return clock(t);
  const d = at(t); return `${p2(d.getHours())}:${p2(d.getMinutes())}${secs ? ":" + p2(d.getSeconds()) : ""}`;
}
/** "15 Dec 14:32:05" */
export function dayTime(t, secs = true) {
  if (EPOCH0 === null) return clock(t);
  const d = at(t); return `${d.getDate()} ${MON[d.getMonth()]} ${tod(t, secs)}`;
}
/** "2026-12-15 14:32:05" for files */
export function isoStamp(t) {
  if (EPOCH0 === null) return clock(t);
  const d = at(t); return `${d.getFullYear()}-${p2(d.getMonth() + 1)}-${p2(d.getDate())} ${tod(t)}`;
}

export async function post(path, body) {
  const r = await fetch(path, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body || {}) });
  let j = {};
  try { j = await r.json(); } catch (e) { /* empty */ }
  if (!r.ok) throw new Error(j.error || `Request failed (${r.status})`);
  return j;
}

let SPEC = null;
/** The twin's description (sim/spec.py), fetched once. */
export async function loadSpec() {
  if (!SPEC) SPEC = await fetch("/api/spec").then(r => r.json());
  return SPEC;
}

export function buildHeader(page, spec) {
  const el = document.getElementById("top");
  el.innerHTML = `
    <a class="brand" href="/" title="Overview">${LOGO}<div><div class="name">${spec.twin.title}</div></div></a>
    <span class="pill" title="Plant date and time"><span class="dot" id="h-live"></span><span class="k">Plant time</span><b class="num" id="h-clock">—</b></span>
    <div class="seg" role="group" aria-label="Simulation speed" id="h-speed"></div>
    <button class="btn small" id="h-reset" title="Back to the starting state; the trend history is cleared">Reset plant</button>
    <button class="btn small" id="h-model" title="The equations and parameters the simulation solves">Model</button>
    <span class="spacer"></span>
    ${siteNav(page)}
    ${themeButton()}
`;
  wireTheme();
  document.getElementById("h-model").onclick = openModel;
  document.getElementById("h-reset").onclick = async () => {
    if (!confirm("Reset the plant to its starting state? The trend history is cleared.")) return;
    await post("/api/reset", {});
    document.dispatchEvent(new Event("plant-reset"));
  };
}

let speedKey = "";
function renderHeader(s) {
  setEpoch(s.epoch0);
  const hc = document.getElementById("h-clock");
  hc.textContent = dayTime(s.t);
  hc.parentElement.title = `Plant date and time. The plant clock starts at the moment of the last reset and runs at the simulation speed (${clock(s.t)} since reset).`;
  const live = document.getElementById("h-live");
  live.className = "dot " + (s.paused ? "warn" : "ok");
  const key = s.speeds.join() + s.speed + s.paused;
  if (key !== speedKey) {
    speedKey = key;
    const seg = document.getElementById("h-speed");
    seg.innerHTML = `<button data-p="1" class="${s.paused ? "on" : ""}" title="Pause the simulation">Pause</button>` +
      s.speeds.map(v => `<button data-v="${v}" class="${!s.paused && v === s.speed ? "on" : ""}" title="${v < 1 ? `Run at ${v}× real time (slow motion)` : (v === 1 ? "Run at real time" : `Run ${v}× faster than real time`)}">${v}×</button>`).join("");
    seg.querySelectorAll("button").forEach(b => b.onclick = async () => {
      if (b.dataset.p) await post("/api/pause", { paused: true });
      else { await post("/api/speed", { speed: +b.dataset.v }); await post("/api/pause", { paused: false }); }
    });
  }
}

export function connect(onState) {
  let es;
  const open = () => {
    es = new EventSource("/api/stream");
    es.onmessage = ev => { const s = JSON.parse(ev.data); renderHeader(s); onState(s); };
    es.onerror = () => { document.getElementById("h-live").className = "dot bad"; es.close(); setTimeout(open, 2000); };
  };
  open();
}
