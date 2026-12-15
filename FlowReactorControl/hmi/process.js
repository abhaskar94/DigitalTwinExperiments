// The 3-D process graphic: feed tank, pump, coil reactor in its bath, circulator,
// back-pressure regulator, inline FTIR analyser and product tank. Shaded SVG.
import { fmt } from "/hmi/common.js";

const W = 1400, H = 440;
const CX = 590, COIL_RX = 110, COIL_RY = 15, TURN0 = 112, PITCH = 19, N = 10;

function cylinder(x, y, w, h, ry, fill = "url(#g-steel)", top = "url(#g-top)") {
  return `<path d="M${x},${y} v${h} a${w / 2},${ry} 0 0 0 ${w},0 v${-h} Z" fill="${fill}"/>
    <ellipse cx="${x + w / 2}" cy="${y}" rx="${w / 2}" ry="${ry}" fill="${top}" stroke="#e8eef5" stroke-opacity=".35"/>`;
}
function box3d(x, y, w, h, d, front, top = "#5d6b7f", side = "#1f2836") {
  const dy = d * 0.6;
  return `<polygon points="${x},${y} ${x + d},${y - dy} ${x + w + d},${y - dy} ${x + w},${y}" fill="${top}"/>
    <polygon points="${x + w},${y} ${x + w + d},${y - dy} ${x + w + d},${y + h - dy} ${x + w},${y + h}" fill="${side}"/>
    <rect x="${x}" y="${y}" width="${w}" height="${h}" fill="${front}"/>`;
}
function pipe(d, id = "") {
  return `<path d="${d}" stroke="#1a2230" stroke-width="11" fill="none" stroke-linejoin="round"/>
    <path d="${d}" stroke="#7d8a9c" stroke-width="7" fill="none" stroke-linejoin="round"/>
    <path d="${d}" stroke="#c7d0dc" stroke-width="1.6" stroke-opacity=".7" fill="none" stroke-linejoin="round"/>
    <path d="${d}" class="flow" ${id ? `data-flow="${id}"` : "data-flow"} stroke="#ffd84d" stroke-width="2.4" fill="none" stroke-linejoin="round"/>`;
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

function coil() {
  // each turn = one model cell; back half first, then the bath, then the front half
  let back = "", front = "";
  for (let i = 0; i < N; i++) {
    const y = TURN0 + i * PITCH, l = CX - COIL_RX, r = CX + COIL_RX;
    back += `<path d="M${l},${y} A${COIL_RX},${COIL_RY} 0 0 1 ${r},${y + PITCH / 2}" stroke="#0b1220" stroke-width="9" fill="none"/>
      <path d="M${l},${y} A${COIL_RX},${COIL_RY} 0 0 1 ${r},${y + PITCH / 2}" data-cell-back="${i}" stroke="#6f7c8f" stroke-width="5.5" fill="none" opacity=".55"/>`;
    const yn = y + PITCH;
    front += `<g data-cell="${i}" class="cell"><title>Cell ${i + 1}</title>
      <path d="M${r},${y + PITCH / 2} A${COIL_RX},${COIL_RY} 0 0 1 ${l},${yn}" stroke="#0b1220" stroke-width="10" fill="none"/>
      <path d="M${r},${y + PITCH / 2} A${COIL_RX},${COIL_RY} 0 0 1 ${l},${yn}" data-cell-front="${i}" stroke="#5aa9ff" stroke-width="6.5" fill="none"/>
      <path d="M${r},${y + PITCH / 2} A${COIL_RX},${COIL_RY} 0 0 1 ${l},${yn}" stroke="#ffffff" stroke-opacity=".35" stroke-width="1.4" fill="none" transform="translate(0,-1.6)"/>
      <path d="M${r},${y + PITCH / 2} A${COIL_RX},${COIL_RY} 0 0 1 ${l},${yn}" stroke="transparent" stroke-width="16" fill="none"/></g>`;
  }
  return { back, front };
}

export function processSVG() {
  const c = coil();
  const vx = 440, vw = 300, vy = 74, vh = 252, lastY = TURN0 + N * PITCH;
  return `<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="Process graphic: feed tank, feed pump, coil reactor in a thermostated bath, circulator, back-pressure regulator, inline FTIR analyser and product tank">
  <defs>
    <linearGradient id="g-steel" x1="0" x2="1"><stop offset="0" stop-color="#2a3442"/><stop offset=".28" stop-color="#9eabbb"/><stop offset=".42" stop-color="#eef3f8"/><stop offset=".62" stop-color="#7f8c9e"/><stop offset="1" stop-color="#232c38"/></linearGradient>
    <linearGradient id="g-steel-h" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#2a3442"/><stop offset=".3" stop-color="#dfe6ee"/><stop offset=".6" stop-color="#7f8c9e"/><stop offset="1" stop-color="#232c38"/></linearGradient>
    <radialGradient id="g-top" cx=".4" cy=".35" r=".8"><stop offset="0" stop-color="#e9eef4"/><stop offset="1" stop-color="#6b7889"/></radialGradient>
    <linearGradient id="g-paint" x1="0" x2="1"><stop offset="0" stop-color="#123456"/><stop offset=".35" stop-color="#3f86c6"/><stop offset=".55" stop-color="#7fb6e6"/><stop offset="1" stop-color="#0f2a47"/></linearGradient>
    <radialGradient id="g-volute" cx=".38" cy=".35" r=".75"><stop offset="0" stop-color="#8cc2f0"/><stop offset=".5" stop-color="#2f6fa8"/><stop offset="1" stop-color="#0f2a47"/></radialGradient>
    <linearGradient id="g-glass" x1="0" x2="1"><stop offset="0" stop-color="#fff" stop-opacity=".16"/><stop offset=".18" stop-color="#fff" stop-opacity=".04"/><stop offset=".8" stop-color="#fff" stop-opacity=".02"/><stop offset=".93" stop-color="#fff" stop-opacity=".18"/><stop offset="1" stop-color="#fff" stop-opacity=".05"/></linearGradient>
    <linearGradient id="g-unit" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#3a4658"/><stop offset="1" stop-color="#1c2533"/></linearGradient>
    <linearGradient id="g-instr" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#d5dce6"/><stop offset="1" stop-color="#8b97a8"/></linearGradient>
    <linearGradient id="g-coilkey" x1="0" x2="1"><stop offset="0" stop-color="#5aa9ff"/><stop offset="1" stop-color="#ffd84d"/></linearGradient>
    <radialGradient id="g-floor" cx=".5" cy=".5" r=".5"><stop offset="0" stop-color="#2a4a7a" stop-opacity=".45"/><stop offset="1" stop-color="#2a4a7a" stop-opacity="0"/></radialGradient>
    <filter id="f-shadow" x="-20%" y="-20%" width="140%" height="150%"><feDropShadow dx="0" dy="8" stdDeviation="7" flood-color="#000" flood-opacity=".55"/></filter>
    <filter id="f-glow" x="-50%" y="-50%" width="200%" height="200%"><feGaussianBlur stdDeviation="3"/></filter>
  </defs>
  <rect width="${W}" height="${H}" fill="#081020" class="scene-bg"/>
  <g stroke="#1a2a44" stroke-width="1">
    ${[320, 338, 360, 390, 432].map(y => `<line x1="0" y1="${y}" x2="${W}" y2="${y}"/>`).join("")}
    ${Array.from({ length: 29 }, (_, i) => { const x = i * 50; return `<line x1="${x}" y1="320" x2="${700 + (x - 700) * 1.7}" y2="${H}"/>`; }).join("")}
  </g>
  <ellipse cx="700" cy="330" rx="680" ry="40" fill="url(#g-floor)"/>

  <!-- pipes, drawn first so equipment sits on top -->
  ${pipe("M125,296 V318 H274", "feed")}
  ${pipe(`M300,274 V40 H${CX - COIL_RX} V${TURN0}`, "feed")}
  ${pipe(`M${CX + 130},${lastY - PITCH / 2} V40 H1300 V168`, "prod")}
  <path d="M${CX + COIL_RX},${lastY - PITCH / 2} H${CX + 130}" stroke="#7d8a9c" stroke-width="6" fill="none"/>

  <!-- T-100 feed tank -->
  <g filter="url(#f-shadow)">
    <rect x="82" y="282" width="8" height="40" fill="#3a4658"/><rect x="160" y="282" width="8" height="40" fill="#3a4658"/>
    ${cylinder(70, 92, 110, 196, 14)}
    <rect x="150" y="122" width="9" height="140" rx="4" fill="#0b1220" stroke="#556378"/>
    <rect x="152" y="158" width="5" height="102" rx="2.5" fill="#ffd84d" opacity=".85"/>
  </g>
  ${title(70, 54, "T-100", "Feed tank")}
  <text x="70" y="74" class="svg-s" id="p-feed">—</text>

  <!-- P-101 feed pump -->
  <g filter="url(#f-shadow)" data-focus="pump_sp" style="cursor:pointer"><title>Feed pump P-101: click to set its flow</title>
    ${box3d(258, 326, 150, 10, 14, "#2b3442", "#4a5668", "#1a212c")}
    <rect x="322" y="284" width="74" height="36" rx="5" fill="url(#g-steel-h)"/>
    <ellipse cx="396" cy="302" rx="7" ry="18" fill="#9aa7b8"/>
    ${Array.from({ length: 6 }, (_, i) => `<line x1="${330 + i * 10}" y1="286" x2="${330 + i * 10}" y2="318" stroke="#2a3442" stroke-opacity=".5"/>`).join("")}
    <circle cx="300" cy="302" r="28" fill="url(#g-volute)" stroke="#0f2a47"/>
    <circle cx="300" cy="302" r="10" fill="#0f2a47" stroke="#8cc2f0" stroke-opacity=".5"/>
    <circle cx="384" cy="278" r="5" id="p-pumplamp" fill="#4fc58a"/>
  </g>
  ${title(254, 254, "P-101", "Feed pump")}

  <!-- B-101 bath with R-101 coil -->
  <g filter="url(#f-shadow)">
    <ellipse cx="${CX}" cy="${vy + vh}" rx="${vw / 2 + 8}" ry="20" fill="#3a4658"/>
    <path d="M${vx},${vy} v${vh} a${vw / 2},18 0 0 0 ${vw},0 v${-vh} Z" fill="#0c1a2e"/>
  </g>
  ${c.back}
  <path id="p-liquid" d="M${vx + 3},${vy + 22} v${vh - 22} a${vw / 2 - 3},17 0 0 0 ${vw - 6},0 v${-vh + 22} Z" fill="#c86a2a" fill-opacity=".26"/>
  <path d="M${CX + 130},${lastY - PITCH / 2} V${vy}" stroke="#0b1220" stroke-width="9" fill="none"/>
  <path d="M${CX + 130},${lastY - PITCH / 2} V${vy}" stroke="#8d9aab" stroke-width="5.5" fill="none"/>
  ${c.front}
  <path d="M${vx},${vy} v${vh} a${vw / 2},18 0 0 0 ${vw},0 v${-vh} Z" fill="url(#g-glass)" stroke="#9fb3cc" stroke-opacity=".35" pointer-events="none"/>
  <g>
    <path d="M${vx - 6},${vy} v12 a${vw / 2 + 6},20 0 0 0 ${vw + 12},0 v-12 Z" fill="url(#g-steel)"/>
    <ellipse cx="${CX}" cy="${vy}" rx="${vw / 2 + 6}" ry="20" fill="url(#g-top)" stroke="#e8eef5" stroke-opacity=".35"/>
    <circle cx="${CX - COIL_RX}" cy="${vy}" r="7" fill="#3a4658"/><circle cx="${CX + 130}" cy="${vy}" r="7" fill="#3a4658"/>
  </g>
  ${title(vx - 6, 22, "R-101", "Coil reactor, 100 mL")}
  <text x="${vx - 6}" y="${vy - 30}" class="svg-s" id="p-res" style="display:none"></text>
  <g transform="translate(${vx - 4},${vy + vh + 30})">
    <text class="svg-s" x="0" y="4">Coil colour = product B (model view), inlet at top:</text>
    <text class="svg-s" x="300" y="4">0</text>
    <rect x="312" y="-4" width="110" height="8" rx="4" fill="url(#g-coilkey)"/>
    <text class="svg-s" x="428" y="4">1.5 mol/L</text>
  </g>

  <!-- TC-101 circulator and its hoses -->
  <path id="p-hose1" d="M792,206 C772,206 768,214 742,214" stroke="#151b25" stroke-width="10" fill="none"/>
  <path id="p-hose2" d="M792,262 C772,262 768,270 742,270" stroke="#151b25" stroke-width="10" fill="none"/>
  <g filter="url(#f-shadow)" data-focus="bath_sp" style="cursor:pointer"><title>Circulator TC-101: click to set the bath temperature</title>
    ${box3d(790, 178, 118, 130, 30, "url(#g-unit)")}
    <rect x="802" y="192" width="94" height="44" rx="4" fill="#06101d" stroke="#2f4366"/>
    <text x="849" y="210" text-anchor="middle" class="svg-s">SETPOINT</text>
    <text x="849" y="230" text-anchor="middle" id="p-tcsp" style="fill:#ffd84d;font:600 17px var(--mono)">—</text>
    <circle cx="812" cy="256" r="5" id="p-heat" fill="#3a4658"/><text x="822" y="260" class="svg-s" id="p-heattxt">—</text>
    ${Array.from({ length: 4 }, (_, i) => `<rect x="806" y="${274 + i * 7}" width="86" height="3" rx="1.5" fill="#0d1420"/>`).join("")}
  </g>
  ${title(790, 140, "TC-101", "Circulator")}

  <!-- PCV-101 back-pressure regulator -->
  <g filter="url(#f-shadow)">
    <rect x="920" y="30" width="48" height="22" rx="4" fill="url(#g-steel-h)"/>
    ${cylinder(932, 8, 24, 22, 5)}
    <rect x="938" y="0" width="12" height="9" rx="2" fill="#9aa7b8"/>
  </g>
  ${title(944, 76, "PCV-101", "Back-pressure regulator", "middle")}

  <!-- AT-101 FTIR: flow cell in the line, fibre to the analyser -->
  <g filter="url(#f-shadow)">
    <rect x="1066" y="28" width="46" height="24" rx="4" fill="#5d6b7f" stroke="#c7d0dc" stroke-opacity=".4"/>
    <circle cx="1089" cy="40" r="6" fill="#06101d" stroke="#29d3d9" stroke-opacity=".8"/>
  </g>
  <path d="M1089,52 C1089,96 1100,100 1100,128" stroke="#29d3d9" stroke-width="2" fill="none" stroke-opacity=".8"/>
  <g filter="url(#f-shadow)">
    ${box3d(1036, 134, 150, 112, 32, "url(#g-instr)", "#e6ebf1", "#6d7889")}
    <rect x="1048" y="146" width="126" height="64" rx="4" fill="#06101d"/>
    <polyline id="p-spec" points="" fill="none" stroke="#29d3d9" stroke-width="1.6"/>
    <circle cx="1166" cy="228" r="5" id="p-scan" fill="#29d3d9"/>
    <text x="1050" y="232" style="fill:#3a4658;font-size:11px;font-weight:600">FTIR</text>
  </g>
  ${title(1036, 96, "AT-101", "Inline FTIR")}

  <!-- T-200 product tank -->
  <g filter="url(#f-shadow)">
    <rect x="1262" y="300" width="7" height="24" fill="#3a4658"/><rect x="1331" y="300" width="7" height="24" fill="#3a4658"/>
    ${cylinder(1250, 168, 100, 136, 13)}
  </g>
  ${title(1250, 130, "T-200", "Product")}
  <text x="1250" y="150" class="svg-s" id="p-coll">—</text>

  <!-- live values -->
  ${card(234, 374, 176, "FT-101", "Feed flow", "v-flow", "mL/min", "v-flowsp")}
  ${card(446, 374, 150, "TT-101", "Bath", "v-bath", "°C")}
  ${card(606, 374, 170, "TT-102", "Outlet", "v-tout", "°C", "v-tmax")}
  ${card(796, 374, 150, "τ", "Residence time", "v-tau", "min")}
  ${card(1000, 268, 230, "AT-101", "Product B", "v-b", "mol/L", "v-delay")}
  </svg>`;
}

function mix(a, b, f) {
  f = Math.max(0, Math.min(1, f));
  const pa = a.match(/\w\w/g).map(h => parseInt(h, 16)), pb = b.match(/\w\w/g).map(h => parseInt(h, 16));
  return "#" + pa.map((v, i) => Math.round(v + (pb[i] - v) * f).toString(16).padStart(2, "0")).join("");
}

let specPhase = 0;
export function updateProcess(s) {
  const m = s.meas, run = m.FT101_flow > 1 && !s.paused;
  document.querySelectorAll("[data-flow]").forEach(p => {
    p.classList.toggle("stopped", !run);
    p.style.animationDuration = run ? `${Math.max(0.25, Math.min(3, 40 / m.FT101_flow))}s` : "";
  });
  const set = (id, v) => { const e = document.getElementById(id); if (e) e.textContent = v; };
  set("p-feed", `A ${fmt(s.inputs.CA0)} mol/L · ${fmt(s.inputs.Tin, 1)} °C · activity ${fmt(s.inputs.act)}×`);
  set("v-flow", fmt(m.FT101_flow, 1));
  set("v-flowsp", `SP ${fmt(s.inputs.pump_sp, 1)}`);
  set("v-bath", fmt(m.TT101_bath, 1));
  set("v-tout", fmt(m.TT102_outlet, 1));
  set("v-tmax", `peak ${fmt(s.truth.T_max, 1)}`);
  set("v-tau", s.residence_s ? fmt(s.residence_s / 60, 2) : "—");
  set("v-b", fmt(m.AT101_B, 3));
  set("v-delay", s.ftir_delay_s ? `line delay ${fmt(s.ftir_delay_s, 0)} s` : "no flow");
  set("p-tcsp", `${fmt(s.inputs.bath_sp, 1)} °C`);
  set("p-coll", `Collected ${fmt(s.collected_ml / 1000, 2)} L`);
  document.getElementById("p-pumplamp").setAttribute("fill", run ? "#4fc58a" : "#6b7a93");
  const dT = s.inputs.bath_sp - s.truth.bath;
  const heat = dT > 0.3 ? "Heating" : dT < -0.3 ? "Cooling" : "At setpoint";
  set("p-heattxt", heat);
  document.getElementById("p-heat").setAttribute("fill", heat === "Heating" ? "#f2645f" : heat === "Cooling" ? "#5aa9ff" : "#4fc58a");
  const tcol = mix("2a6db0", "e0662a", (s.truth.bath - 20) / 130);
  document.getElementById("p-liquid").setAttribute("fill", tcol);
  ["p-hose1", "p-hose2"].forEach(id => document.getElementById(id).setAttribute("stroke", mix("151b25", tcol.slice(1), 0.35)));
  const P = s.profile;
  for (let i = 0; i < P.B.length; i++) {
    const col = mix("5aa9ff", "ffd84d", P.B[i] / 1.5);
    document.querySelector(`[data-cell-front="${i}"]`).setAttribute("stroke", col);
    document.querySelector(`[data-cell-back="${i}"]`).setAttribute("stroke", col);
    document.querySelector(`[data-cell="${i}"] title`).textContent =
      `Cell ${i + 1} of ${P.B.length}${i === 0 ? " (inlet)" : i === P.B.length - 1 ? " (outlet)" : ""}: ` +
      `A ${fmt(P.A[i], 3)}, B ${fmt(P.B[i], 3)}, C ${fmt(P.C[i], 3)}, D ${fmt(P.D[i], 3)} mol/L, ${fmt(P.T[i], 1)} °C`;
  }
  // FTIR screen: a stylised spectrum whose peaks follow the four readings
  specPhase += 1;
  const peaks = [[0.18, m.AT101_A], [0.42, m.AT101_B], [0.63, m.AT101_C], [0.84, m.AT101_D]];
  const pts = [];
  for (let k = 0; k <= 60; k++) {
    const u = k / 60;
    let y = 0.04 + 0.01 * Math.sin(k * 1.7 + specPhase);
    for (const [c, h] of peaks) y += (h / 2.5) * Math.exp(-((u - c) ** 2) / 0.0012);
    pts.push(`${(1052 + u * 118).toFixed(1)},${(206 - Math.min(1, y) * 56).toFixed(1)}`);
  }
  document.getElementById("p-spec").setAttribute("points", pts.join(" "));
}
