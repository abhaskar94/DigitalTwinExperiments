// The process graphic: the pendulum on its torque motor, drawn from the true angle, with the motor torque and the
// side force as arrows and an energy gauge for swing-up. Shaded SVG. This file is the twin's own.
import { fmt } from "/hmi/common.js";

const W = 1400, H = 440;
const PX = 640, PY = 170, LPX = 124;     // pivot and rod length on screen (1 m)
const G = 9.81, LM = 1.0;                // for the energy gauge's scale (2 m g L)
const GX = 1080, GY = 58, GH = 236;      // energy gauge
const rad = d => d * Math.PI / 180;

function box3d(x, y, w, h, d, front, top = "#5d6b7f", side = "#1f2836") {
  const dy = d * 0.6;
  return `<polygon points="${x},${y} ${x + d},${y - dy} ${x + w + d},${y - dy} ${x + w},${y}" fill="${top}"/>
    <polygon points="${x + w},${y} ${x + w + d},${y - dy} ${x + w + d},${y + h - dy} ${x + w},${y + h}" fill="${side}"/>
    <rect x="${x}" y="${y}" width="${w}" height="${h}" fill="${front}"/>`;
}
function card(x, y, w, tag, label, id, unit, extraId) {
  return `<g transform="translate(${x},${y})">
    <rect width="${w}" height="58" rx="8" fill="#0d1626" fill-opacity=".92" stroke="#2f4366" class="svg-card"/>
    <text x="10" y="17" class="svg-tag">${tag}</text><text x="${10 + tag.length * 7.6 + 6}" y="17" class="svg-s">${label}</text>
    <text x="10" y="44" class="svg-v" id="${id}">—</text><text x="${w - 10}" y="44" class="svg-u" text-anchor="end">${unit}</text>
    ${extraId ? `<text x="${w - 10}" y="17" class="svg-s" text-anchor="end" id="${extraId}"></text>` : ""}
  </g>`;
}
function title(x, y, tag, name, anchor = "start") {
  return `<text x="${x}" y="${y}" text-anchor="${anchor}"><tspan class="svg-tag">${tag}</tspan><tspan class="svg-t" dx="8">${name}</tspan></text>`;
}
// an arc of radius r about the pivot from angle a0 to a1 (degrees from upright, clockwise positive)
function arc(r, a0, a1) {
  const p = a => [PX + r * Math.sin(rad(a)), PY - r * Math.cos(rad(a))];
  const [x0, y0] = p(a0), [x1, y1] = p(a1);
  return `M${x0.toFixed(1)},${y0.toFixed(1)} A${r},${r} 0 ${Math.abs(a1 - a0) > 180 ? 1 : 0} ${a1 > a0 ? 1 : 0} ${x1.toFixed(1)},${y1.toFixed(1)}`;
}

export function processSVG() {
  return `<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="Process graphic: a pendulum on a torque motor, with the motor torque, the side force on the bob and the pendulum's energy">
  <defs>
    <linearGradient id="g-steel" x1="0" x2="1"><stop offset="0" stop-color="#2a3442"/><stop offset=".28" stop-color="#9eabbb"/><stop offset=".42" stop-color="#eef3f8"/><stop offset=".62" stop-color="#7f8c9e"/><stop offset="1" stop-color="#232c38"/></linearGradient>
    <linearGradient id="g-steel-h" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#2a3442"/><stop offset=".3" stop-color="#dfe6ee"/><stop offset=".6" stop-color="#7f8c9e"/><stop offset="1" stop-color="#232c38"/></linearGradient>
    <radialGradient id="g-volute" cx=".38" cy=".35" r=".75"><stop offset="0" stop-color="#8cc2f0"/><stop offset=".5" stop-color="#2f6fa8"/><stop offset="1" stop-color="#0f2a47"/></radialGradient>
    <radialGradient id="g-bob" cx=".35" cy=".3" r=".8"><stop offset="0" stop-color="#ffe9a0"/><stop offset=".45" stop-color="#e0a530"/><stop offset="1" stop-color="#6a4410"/></radialGradient>
    <linearGradient id="g-post" x1="0" x2="1"><stop offset="0" stop-color="#151c27"/><stop offset=".4" stop-color="#2e3a4c"/><stop offset="1" stop-color="#121822"/></linearGradient>
    <linearGradient id="g-energy" x1="0" y1="1" x2="0" y2="0"><stop offset="0" stop-color="#2f6fa8"/><stop offset="1" stop-color="#ffd84d"/></linearGradient>
    <marker id="m-arrow" viewBox="0 0 10 10" refX="7" refY="5" markerWidth="5" markerHeight="5" orient="auto-start-reverse">
      <path d="M0,0 L10,5 L0,10 Z" fill="#ffd84d"/></marker>
    <marker id="m-arrow-f" viewBox="0 0 10 10" refX="7" refY="5" markerWidth="5" markerHeight="5" orient="auto-start-reverse">
      <path d="M0,0 L10,5 L0,10 Z" fill="#7fd1ff"/></marker>
    <filter id="f-shadow" x="-20%" y="-20%" width="140%" height="150%"><feDropShadow dx="0" dy="8" stdDeviation="7" flood-color="#000" flood-opacity=".55"/></filter>
  </defs>
  <rect width="${W}" height="${H}" fill="#081020" class="scene-bg"/>
  <g stroke="#1a2a44" stroke-width="1">
    ${[320, 338, 360, 390, 432].map(y => `<line x1="0" y1="${y}" x2="${W}" y2="${y}"/>`).join("")}
    ${Array.from({ length: 29 }, (_, i) => { const x = i * 50; return `<line x1="${x}" y1="320" x2="${700 + (x - 700) * 1.7}" y2="${H}"/>`; }).join("")}
  </g>

  ${title(40, 44, "P-401", "Inverted pendulum")}
  <text x="40" y="66" class="svg-s">0° is upright, ±180° hanging; positive is the bob to the right</text>
  <text x="40" y="86" class="svg-s">Hold ← / → for drive torque · Shift+← / → pushes the bob</text>
  <text x="40" y="300" class="svg-s" id="p-state"></text>

  <!-- pedestal and motor -->
  <g filter="url(#f-shadow)">
    ${box3d(PX - 80, 336, 160, 10, 14, "#2b3442", "#4a5668", "#1a212c")}
    ${box3d(PX - 11, PY + 10, 22, 336 - PY - 10, 12, "url(#g-post)", "#2c3646", "#121822")}
  </g>
  <circle cx="${PX}" cy="${PY}" r="${LPX}" fill="none" stroke="#2f4366" stroke-dasharray="3 6"/>
  <line x1="${PX}" y1="${PY}" x2="${PX}" y2="${PY - LPX - 22}" stroke="#5d6b7f" stroke-dasharray="5 5"/>
  <text x="${PX}" y="${PY - LPX - 28}" class="svg-s" text-anchor="middle">0° upright</text>
  <path id="p-arc" fill="none" stroke="#7fd1ff" stroke-width="2"/>
  <text id="p-arc-t" class="svg-s" text-anchor="middle"></text>

  <line x1="${PX + 30}" y1="${PY}" x2="${PX + LPX + 38}" y2="${PY - 12}" stroke="#5d6b7f" stroke-dasharray="2 4"/>   <!-- motor label leader, behind the rod -->
  <g id="p-rod" filter="url(#f-shadow)" data-focus="F_side" style="cursor:pointer"><title>The bob: click to set the side force on it</title>
    <line x1="${PX}" y1="${PY}" x2="${PX}" y2="${PY - LPX}" stroke="#1a2230" stroke-width="11" stroke-linecap="round"/>
    <line x1="${PX}" y1="${PY}" x2="${PX}" y2="${PY - LPX}" stroke="#c9d3df" stroke-width="7" stroke-linecap="round"/>
    <circle cx="${PX}" cy="${PY - LPX}" r="22" fill="url(#g-bob)" stroke="#3a2608"/>
  </g>
  <path id="p-force" fill="none" stroke="#7fd1ff" stroke-width="4" marker-end="url(#m-arrow-f)"/>

  <g data-focus="tau_sp" style="cursor:pointer"><title>MC-401 torque motor: click to set the drive torque</title>
    <circle cx="${PX}" cy="${PY}" r="27" fill="url(#g-volute)" stroke="#0f2a47" stroke-width="2"/>
    <circle cx="${PX}" cy="${PY}" r="7" fill="#0f2a47" stroke="#8cc2f0" stroke-opacity=".6"/>
    <circle cx="${PX + 30}" cy="${PY - 30}" r="4.5" id="p-lamp" fill="#4fc58a"/>
  </g>
  <path id="p-torque" fill="none" stroke="#ffd84d" stroke-width="4" marker-end="url(#m-arrow)"/>
  ${title(PX + LPX + 46, PY - 8, "MC-401", "Torque motor")}
  <text x="${PX + LPX + 46}" y="${PY + 12}" class="svg-s" id="p-tq">—</text>
  <text x="${PX + LPX + 46}" y="${PY + 30}" class="svg-s">ZT-401 encoder on the shaft</text>

  <!-- energy gauge: 0 at the bottom is hanging at rest, the line is enough energy to reach upright -->
  ${title(GX - 6, GY - 22, "", "Energy")}
  <rect x="${GX}" y="${GY}" width="22" height="${GH}" rx="4" fill="#0d1626" stroke="#2f4366" class="svg-card"/>
  <rect id="p-en" x="${GX + 3}" y="${GY + GH}" width="16" height="0" rx="2" fill="url(#g-energy)"/>
  <line x1="${GX - 8}" y1="${GY + GH * 0.2}" x2="${GX + 30}" y2="${GY + GH * 0.2}" stroke="#ffd84d" stroke-dasharray="4 3"/>
  <text x="${GX + 36}" y="${GY + GH * 0.2 + 4}" class="svg-s">enough to reach upright</text>
  <text x="${GX + 36}" y="${GY + GH - 2}" class="svg-s">hanging at rest</text>
  <text x="${GX + 36}" y="${GY + GH * 0.6}" class="svg-s" id="p-en-v">—</text>

  <!-- live values -->
  ${card(20, 374, 214, "ZT-401", "Angle", "v-ang", "°")}
  ${card(244, 374, 214, "ST-401", "Speed", "v-spd", "°/s")}
  ${card(468, 374, 214, "MC-401", "Torque", "v-tq", "N·m", "v-tqsp")}
  ${card(692, 374, 214, "Bob", "Side force", "v-f", "N", "v-fpush")}
  ${card(916, 374, 214, "Bob", "Mass", "v-m", "kg")}
  ${card(1140, 374, 240, "Model", "Energy from upright", "v-e", "J")}
  </svg>`;
}

export function updateProcess(s) {
  const m = s.meas, i = s.inputs, tr = s.truth, run = !s.paused;
  const set = (id, v) => { const e = document.getElementById(id); if (e) e.textContent = v; };
  const th = tr.theta;                                              // true angle from upright, degrees
  document.getElementById("p-rod").setAttribute("transform", `rotate(${th.toFixed(2)} ${PX} ${PY})`);
  // the angle from upright, as an arc (shown once it is more than a degree)
  const arcEl = document.getElementById("p-arc"), at = document.getElementById("p-arc-t");
  if (Math.abs(th) > 1) {
    arcEl.setAttribute("d", arc(58, 0, th));
    const mid = th / 2, r = 74;
    at.setAttribute("x", (PX + r * Math.sin(rad(mid))).toFixed(1)); at.setAttribute("y", (PY - r * Math.cos(rad(mid)) + 4).toFixed(1));
    at.textContent = `${fmt(th, 0)}°`;
  } else { arcEl.setAttribute("d", ""); at.textContent = ""; }
  // motor torque: an arc arrow round the motor, its length the share of the drive's limit
  const tq = tr.tau, share = Math.max(-1, Math.min(1, tq / 3));
  document.getElementById("p-torque").setAttribute("d", Math.abs(share) > 0.02 ? arc(38, -20 * Math.sign(share), -20 * Math.sign(share) + 140 * share) : "");
  // force on the bob (steady side force plus pushes): a horizontal arrow from the bob
  const bx = PX + LPX * Math.sin(rad(th)), by = PY - LPX * Math.cos(rad(th)), F = tr.F;
  const len = Math.sign(F) * Math.min(150, 8 * Math.abs(F) + 14);
  document.getElementById("p-force").setAttribute("d", Math.abs(F) > 0.01
    ? `M${(bx + Math.sign(F) * 22).toFixed(1)},${by.toFixed(1)} h${len.toFixed(1)}` : "");
  // energy gauge
  const mg2 = 2 * i.m_bob * G * LM, frac = Math.max(0, Math.min(1.25, 1 + tr.E / mg2));
  const hpx = frac / 1.25 * (GH - 6), en = document.getElementById("p-en");
  en.setAttribute("y", (GY + GH - 3 - hpx).toFixed(1)); en.setAttribute("height", hpx.toFixed(1));
  set("p-en-v", `${fmt(tr.E, 1)} J`);
  set("p-tq", `MC-401 ${fmt(m.TQ401, 2)} N·m, setpoint ${fmt(i.tau_sp, 2)}`);
  set("p-state", s.state_note || "");
  document.getElementById("p-lamp").setAttribute("fill", run ? "#4fc58a" : "#6b7a93");
  set("v-ang", fmt(m.ZT401, 1)); set("v-spd", fmt(m.ST401, 1));
  set("v-tq", fmt(m.TQ401, 2)); set("v-tqsp", `SP ${fmt(i.tau_sp, 2)}`);
  set("v-f", fmt(i.F_side, 2)); set("v-fpush", Math.abs(tr.F - i.F_side) > 0.01 ? `push ${fmt(tr.F - i.F_side, 1)}` : "");
  set("v-m", fmt(i.m_bob, 2)); set("v-e", fmt(tr.E, 2));
}
