// Shared by both screens: logo, header (clock, speed, alarms), live stream, helpers.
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

export const fmt = (v, d = 2) => (v === null || v === undefined || !isFinite(v)) ? "—" : Number(v).toFixed(d);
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

// Local: the operator holds the pump and bath setpoints. Remote: an OPC UA client may write them.
// Closed loop only when that client is alive and says its controller is running.
export function loopState(s) {
  const r = s.remote || {}, who = r.client || "the OPC UA client";
  if (s.mode !== "remote") return { closed: false, remote: false, label: "Open loop",
    detail: "Open loop, Local: you hold the pump and bath setpoints. Switch Control mode to Remote to let an OPC UA client write them." };
  if (!r.active) return { closed: false, remote: true, label: "Remote, no client",
    detail: "Remote: waiting for an OPC UA client. Until one connects, nobody changes the setpoints." };
  if (r.closed_loop) return { closed: true, remote: true, label: "Closed loop",
    detail: `Closed loop: ${who} writes the pump and bath setpoints.` };
  return { closed: false, remote: true, label: "Remote, loop open",
    detail: `Remote: ${who} is connected and may write the setpoints, but no controller is running.` };
}

export function buildHeader(page) {
  const el = document.getElementById("top");
  el.innerHTML = `
    <a class="brand" href="/" title="Overview">${LOGO}<div><div class="name">R-101 flow reactor</div><div class="sub">Plant simulation</div></div></a>
    <span class="pill" title="Plant date and time"><span class="dot" id="h-live"></span><span class="k">Plant time</span><b class="num" id="h-clock">—</b></span>
    <div class="seg" role="group" aria-label="Simulation speed" id="h-speed"></div>
    <span class="pill loop" id="h-loop"><span class="dot" id="h-loop-dot"></span><b id="h-loop-t">Open loop</b></span>
    <button class="btn small" id="h-reset" title="Back to the starting steady state; the trend history is cleared">Reset plant</button>
    <button class="btn small" id="h-model" title="The equations and parameters the simulation solves">Model</button>
    <span class="spacer"></span>
    <button class="btn" id="h-alarms" aria-haspopup="true" aria-expanded="false">Alarms <b class="num" id="h-alarm-n">0</b></button>
    ${siteNav(page)}
    ${themeButton()}
    <div class="drawer" id="h-drawer" hidden>
      <header style="display:flex;align-items:center;padding:10px 14px;gap:8px"><b>Alarms</b>
        <span class="spacer"></span><button class="btn" id="h-ackall">Acknowledge all</button></header>
      <div id="h-list"></div>
    </div>`;
  wireTheme();
  const btn = document.getElementById("h-alarms"), drawer = document.getElementById("h-drawer");
  btn.onclick = () => { drawer.hidden = !drawer.hidden; btn.setAttribute("aria-expanded", String(!drawer.hidden)); };
  document.addEventListener("keydown", e => { if (e.key === "Escape") { drawer.hidden = true; btn.setAttribute("aria-expanded", "false"); } });
  document.addEventListener("click", e => { if (!drawer.hidden && !drawer.contains(e.target) && e.target !== btn && !btn.contains(e.target)) { drawer.hidden = true; btn.setAttribute("aria-expanded", "false"); } });
  document.getElementById("h-model").onclick = openModel;
  document.getElementById("h-ackall").onclick = () => post("/api/ack", {});
  document.getElementById("h-reset").onclick = async () => {
    if (!confirm("Reset the plant to its starting steady state? The trend history is cleared.")) return;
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
      s.speeds.map(v => `<button data-v="${v}" class="${!s.paused && v === s.speed ? "on" : ""}" title="Run ${v}× faster than real time">${v}×</button>`).join("");
    seg.querySelectorAll("button").forEach(b => b.onclick = async () => {
      if (b.dataset.p) await post("/api/pause", { paused: true });
      else { await post("/api/speed", { speed: +b.dataset.v }); await post("/api/pause", { paused: false }); }
    });
  }
  const lp = loopState(s), lpEl = document.getElementById("h-loop");
  document.getElementById("h-loop-t").textContent = lp.label;
  document.getElementById("h-loop-dot").className = "dot" + (lp.closed ? " ok" : lp.remote ? " warn" : "");
  lpEl.classList.toggle("closed", lp.closed);
  lpEl.title = lp.detail;
  const n = s.alarms.length, unacked = s.alarms.some(a => !a.acked);
  document.getElementById("h-alarm-n").textContent = n;
  const ab = document.getElementById("h-alarms");
  ab.classList.toggle("alarm", n > 0);
  ab.classList.toggle("unacked", unacked);
  const list = document.getElementById("h-list");
  list.innerHTML = n ? s.alarms.map(a => `
    <div class="item"><span class="dot ${a.severity === "high" ? "bad" : "warn"}" style="margin-top:6px"></span>
      <div style="flex:1"><div>${a.text}</div><div class="when">since ${dayTime(a.since)}${a.acked ? " · acknowledged" : ""}</div></div>
      ${a.acked ? "" : `<button class="btn" data-ack="${a.id}">Acknowledge</button>`}</div>`).join("")
    : `<div class="empty">No active alarms.</div>`;
  list.querySelectorAll("[data-ack]").forEach(b => b.onclick = () => post("/api/ack", { id: b.dataset.ack }));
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
