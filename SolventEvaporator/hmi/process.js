// The 3-D process graphic: feed tank, circulation pump, steam-heated evaporator, separator, condenser,
// recovered-solvent receiver, product pump and product tank. Shaded SVG. This file is the twin's own.
import { fmt } from "/hmi/common.js";

const W = 1400, H = 440;
const SEP = { x: 470, y: 112, w: 120, h: 196 };      // separator S-201 (liquid drawn inside)

function cylinder(x, y, w, h, ry, fill = "url(#g-steel)", top = "url(#g-top)") {
  return `<path d="M${x},${y} v${h} a${w / 2},${ry} 0 0 0 ${w},0 v${-h} Z" fill="${fill}"/>
    <ellipse cx="${x + w / 2}" cy="${y}" rx="${w / 2}" ry="${ry}" fill="${top}" stroke="#e8eef5" stroke-opacity=".35"/>`;
}
function hcylinder(x, y, w, h) {       // lying vessel: shell with dished ends
  return `<rect x="${x}" y="${y}" width="${w}" height="${h}" fill="url(#g-steel-h)"/>
    <ellipse cx="${x}" cy="${y + h / 2}" rx="${h * 0.28}" ry="${h / 2}" fill="url(#g-steel-h)"/>
    <ellipse cx="${x + w}" cy="${y + h / 2}" rx="${h * 0.28}" ry="${h / 2}" fill="url(#g-top)" stroke="#e8eef5" stroke-opacity=".35"/>`;
}
function box3d(x, y, w, h, d, front, top = "#5d6b7f", side = "#1f2836") {
  const dy = d * 0.6;
  return `<polygon points="${x},${y} ${x + d},${y - dy} ${x + w + d},${y - dy} ${x + w},${y}" fill="${top}"/>
    <polygon points="${x + w},${y} ${x + w + d},${y - dy} ${x + w + d},${y + h - dy} ${x + w},${y + h}" fill="${side}"/>
    <rect x="${x}" y="${y}" width="${w}" height="${h}" fill="${front}"/>`;
}
function pipe(d, id, colour = "#ffd84d") {
  return `<path d="${d}" stroke="#1a2230" stroke-width="11" fill="none" stroke-linejoin="round"/>
    <path d="${d}" stroke="#7d8a9c" stroke-width="7" fill="none" stroke-linejoin="round"/>
    <path d="${d}" stroke="#c7d0dc" stroke-width="1.6" stroke-opacity=".7" fill="none" stroke-linejoin="round"/>
    <path d="${d}" class="flow" data-flow="${id}" stroke="${colour}" stroke-width="2.4" fill="none" stroke-linejoin="round"/>`;
}
function pump(cx, cy, tag, field, what, flip = false) {
  const m = flip ? -1 : 1;
  return `<g filter="url(#f-shadow)" ${field ? `data-focus="${field}" style="cursor:pointer"` : ""}><title>${what}</title>
    ${box3d(flip ? cx - 82 : cx - 28, cy + 24, 110, 8, 10, "#2b3442", "#4a5668", "#1a212c")}
    <rect x="${flip ? cx - 78 : cx + 16}" y="${cy - 14}" width="62" height="28" rx="5" fill="url(#g-steel-h)"/>
    ${Array.from({ length: 5 }, (_, i) => `<line x1="${(flip ? cx - 72 : cx + 22) + i * 10}" y1="${cy - 12}" x2="${(flip ? cx - 72 : cx + 22) + i * 10}" y2="${cy + 12}" stroke="#2a3442" stroke-opacity=".5"/>`).join("")}
    <circle cx="${cx}" cy="${cy}" r="22" fill="url(#g-volute)" stroke="#0f2a47"/>
    <circle cx="${cx}" cy="${cy}" r="8" fill="#0f2a47" stroke="#8cc2f0" stroke-opacity=".5"/>
    <circle cx="${cx + m * 66}" cy="${cy - 20}" r="4.5" data-lamp="${tag}" fill="#4fc58a"/>
  </g>`;
}
function valve(cx, cy, tag, field, what) {
  return `<g filter="url(#f-shadow)" data-focus="${field}" style="cursor:pointer"><title>${what}: click to set it</title>
    <polygon points="${cx - 15},${cy - 10} ${cx},${cy} ${cx - 15},${cy + 10}" fill="url(#g-steel-h)" stroke="#1a2230"/>
    <polygon points="${cx + 15},${cy - 10} ${cx},${cy} ${cx + 15},${cy + 10}" fill="url(#g-steel-h)" stroke="#1a2230"/>
    <line x1="${cx}" y1="${cy}" x2="${cx}" y2="${cy - 16}" stroke="#9aa7b8" stroke-width="3"/>
    <path d="M${cx - 13},${cy - 16} a13,10 0 0 1 26,0 Z" fill="url(#g-paint)" stroke="#0f2a47"/>
    <circle cx="${cx + 18}" cy="${cy - 20}" r="4" data-vlamp="${field}" fill="#4fc58a"/>
  </g>`;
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

export function processSVG() {
  const { x: sx, y: sy, w: sw, h: sh } = SEP;
  const scx = sx + sw / 2, sb = sy + sh;          // separator centre and bottom
  return `<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="Process graphic: feed tank, circulation pump, steam-heated evaporator, separator, condenser, recovered solvent receiver, product pump and product tank">
  <defs>
    <linearGradient id="g-steel" x1="0" x2="1"><stop offset="0" stop-color="#2a3442"/><stop offset=".28" stop-color="#9eabbb"/><stop offset=".42" stop-color="#eef3f8"/><stop offset=".62" stop-color="#7f8c9e"/><stop offset="1" stop-color="#232c38"/></linearGradient>
    <linearGradient id="g-steel-h" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#2a3442"/><stop offset=".3" stop-color="#dfe6ee"/><stop offset=".6" stop-color="#7f8c9e"/><stop offset="1" stop-color="#232c38"/></linearGradient>
    <radialGradient id="g-top" cx=".4" cy=".35" r=".8"><stop offset="0" stop-color="#e9eef4"/><stop offset="1" stop-color="#6b7889"/></radialGradient>
    <linearGradient id="g-paint" x1="0" x2="1"><stop offset="0" stop-color="#123456"/><stop offset=".35" stop-color="#3f86c6"/><stop offset=".55" stop-color="#7fb6e6"/><stop offset="1" stop-color="#0f2a47"/></linearGradient>
    <radialGradient id="g-volute" cx=".38" cy=".35" r=".75"><stop offset="0" stop-color="#8cc2f0"/><stop offset=".5" stop-color="#2f6fa8"/><stop offset="1" stop-color="#0f2a47"/></radialGradient>
    <linearGradient id="g-glass" x1="0" x2="1"><stop offset="0" stop-color="#fff" stop-opacity=".16"/><stop offset=".18" stop-color="#fff" stop-opacity=".04"/><stop offset=".8" stop-color="#fff" stop-opacity=".02"/><stop offset=".93" stop-color="#fff" stop-opacity=".18"/><stop offset="1" stop-color="#fff" stop-opacity=".05"/></linearGradient>
    <linearGradient id="g-liquor" x1="0" x2="1"><stop offset="0" stop-color="#7a4a12"/><stop offset=".45" stop-color="#d49a3a"/><stop offset="1" stop-color="#6a3e0e"/></linearGradient>
    <radialGradient id="g-floor" cx=".5" cy=".5" r=".5"><stop offset="0" stop-color="#2a4a7a" stop-opacity=".45"/><stop offset="1" stop-color="#2a4a7a" stop-opacity="0"/></radialGradient>
    <clipPath id="c-sep"><path d="M${sx + 4},${sy + 6} v${sh - 6} a${sw / 2 - 4},12 0 0 0 ${sw - 8},0 v${-sh + 6} Z"/></clipPath>
    <filter id="f-shadow" x="-20%" y="-20%" width="140%" height="150%"><feDropShadow dx="0" dy="8" stdDeviation="7" flood-color="#000" flood-opacity=".55"/></filter>
  </defs>
  <rect width="${W}" height="${H}" fill="#081020" class="scene-bg"/>
  <g stroke="#1a2a44" stroke-width="1">
    ${[320, 338, 360, 390, 432].map(y => `<line x1="0" y1="${y}" x2="${W}" y2="${y}"/>`).join("")}
    ${Array.from({ length: 29 }, (_, i) => { const x = i * 50; return `<line x1="${x}" y1="320" x2="${700 + (x - 700) * 1.7}" y2="${H}"/>`; }).join("")}
  </g>
  <ellipse cx="700" cy="330" rx="680" ry="40" fill="url(#g-floor)"/>

  <!-- pipes first, equipment on top -->
  ${pipe("M140,286 H200 V340 H335 V324", "feed")}
  ${pipe(`M335,104 V80 H440 V160 H${sx}`, "loop")}
  ${pipe(`M${scx},${sb + 12} V340 H452`, "loop")}
  ${pipe("M408,340 H335", "loop")}
  ${pipe(`M${scx},340 H676`, "prod")}
  ${pipe("M724,340 H1290 V316", "prod")}
  ${pipe(`M${scx},${sy - 12} V40 H850 V70`, "vap", "#e8eef5")}
  ${pipe("M160,62 H272 V140 H300", "steam", "#f2645f")}
  ${pipe("M872,122 V214", "solv", "#e8eef5")}
  ${pipe("M1000,300 V122", "cw", "#5aa9ff")}
  ${pipe("M1020,66 V40 H1150", "cw", "#5aa9ff")}

  <!-- T-201 feed tank -->
  <g filter="url(#f-shadow)">
    <rect x="52" y="292" width="8" height="30" fill="#3a4658"/><rect x="122" y="292" width="8" height="30" fill="#3a4658"/>
    ${cylinder(40, 140, 100, 156, 13)}
  </g>
  ${title(40, 104, "T-201", "Feed")}
  <text x="40" y="124" class="svg-s" id="p-feed">—</text>

  <!-- steam supply and PIC-202 -->
  <text x="154" y="66" class="svg-s" text-anchor="end">Steam</text>
  ${valve(214, 62, "PIC-202", "P100_sp", "Steam valve PIC-202 (steam pressure)")}
  <text x="160" y="88" class="svg-s" id="p-steam">—</text>

  <!-- E-201 evaporator: vertical shell and tube -->
  <g filter="url(#f-shadow)">
    ${cylinder(300, 112, 70, 200, 10)}
    ${Array.from({ length: 6 }, (_, i) => `<line x1="${309 + i * 10.5}" y1="126" x2="${309 + i * 10.5}" y2="298" stroke="#2a3442" stroke-opacity=".35"/>`).join("")}
    <rect x="296" y="122" width="78" height="6" fill="#5d6b7f"/><rect x="296" y="296" width="78" height="6" fill="#5d6b7f"/>
    <rect x="300" y="140" width="70" height="150" id="p-hot" fill="#f2645f" opacity=".0"/>
  </g>
  ${title(300, 22, "E-201", "Evaporator")}
  <text x="381" y="200" class="svg-s" id="p-duty">—</text>

  <!-- S-201 separator, with its liquid level -->
  <g filter="url(#f-shadow)">
    <path d="M${sx},${sy} v${sh} a${sw / 2},14 0 0 0 ${sw},0 v${-sh} Z" fill="#0c1a2e"/>
  </g>
  <g clip-path="url(#c-sep)"><rect id="p-liq" x="${sx}" y="${sb}" width="${sw}" height="0" fill="url(#g-liquor)" opacity=".85"/>
    <rect id="p-surf" x="${sx}" y="${sb}" width="${sw}" height="2" fill="#ffd84d" opacity=".7"/></g>
  <path d="M${sx},${sy} v${sh} a${sw / 2},14 0 0 0 ${sw},0 v${-sh} Z" fill="url(#g-glass)" stroke="#9fb3cc" stroke-opacity=".35" pointer-events="none"/>
  <ellipse cx="${scx}" cy="${sy}" rx="${sw / 2}" ry="14" fill="url(#g-top)" stroke="#e8eef5" stroke-opacity=".35"/>
  ${Array.from({ length: 5 }, (_, i) => `<line x1="${sx + sw}" y1="${sb - i * sh / 4}" x2="${sx + sw + 8}" y2="${sb - i * sh / 4}" stroke="#7d8a9c"/><text x="${sx + sw + 11}" y="${sb - i * sh / 4 + 4}" class="svg-s" style="font-size:10px">${(i * 0.5).toFixed(1)}</text>`).join("")}
  ${title(sx - 10, 22, "S-201", "Separator")}
  <text x="${scx}" y="${sy + 30}" class="svg-s" text-anchor="middle" id="p-vac">—</text>
  <text x="${scx}" y="${sy + 48}" class="svg-s" text-anchor="middle" id="p-state" style="fill:var(--accent-text)"></text>

  <!-- pumps -->
  ${pump(430, 340, "P-202", null, "Circulation pump P-202 (constant flow)", true)}
  <text x="392" y="312" class="svg-tag">P-202</text>
  ${pump(700, 340, "P-201", "F2_sp", "Product pump P-201: click to set the product flow")}
  ${title(676, 298, "P-201", "Product pump")}

  <!-- E-202 condenser and FIC-203 cooling water -->
  <g filter="url(#f-shadow)">${hcylinder(842, 70, 168, 52)}
    ${Array.from({ length: 4 }, (_, i) => `<line x1="850" y1="${80 + i * 11}" x2="1004" y2="${80 + i * 11}" stroke="#2a3442" stroke-opacity=".35"/>`).join("")}</g>
  ${title(842, 22, "E-202", "Condenser")}
  ${valve(1000, 240, "FIC-203", "F200_sp", "Cooling water valve FIC-203")}
  <text x="1016" y="312" class="svg-s">Cooling water in</text>
  <text x="1060" y="58" class="svg-s" id="p-cwout">—</text>
  <text x="${scx + 70}" y="58" class="svg-s" id="p-vap">—</text>

  <!-- T-203 recovered solvent -->
  <g filter="url(#f-shadow)">${cylinder(828, 214, 88, 82, 11)}</g>
  ${title(828, 160, "T-203", "Recovered solvent")}
  <text x="828" y="180" class="svg-s" id="p-solv">—</text>

  <!-- T-202 product -->
  <g filter="url(#f-shadow)">
    <rect x="1252" y="296" width="7" height="24" fill="#3a4658"/><rect x="1321" y="296" width="7" height="24" fill="#3a4658"/>
    ${cylinder(1240, 168, 100, 132, 13)}
  </g>
  ${title(1240, 130, "T-202", "Product")}
  <text x="1240" y="150" class="svg-s" id="p-prod">—</text>

  <!-- live values -->
  ${card(20, 374, 182, "LT-201", "Level", "v-lt", "m")}
  ${card(212, 374, 182, "AT-201", "Product", "v-at", "%", "v-atd")}
  ${card(404, 374, 182, "PT-202", "Pressure", "v-pt", "kPa")}
  ${card(596, 374, 182, "TT-201", "Product", "v-tt", "°C")}
  ${card(788, 374, 190, "FT-201", "Product", "v-f2", "kg/min", "v-f2sp")}
  ${card(988, 374, 190, "PT-203", "Steam", "v-p100", "kPa", "v-p100sp")}
  ${card(1188, 374, 192, "FT-203", "CW flow", "v-f200", "kg/min", "v-f200sp")}
  </svg>`;
}

export function updateProcess(s, spec) {
  const m = s.meas, i = s.inputs, tr = s.truth, run = !s.paused;
  const speed = (id, f, ref) => document.querySelectorAll(`[data-flow="${id}"]`).forEach(p => {
    const on = run && f > 0.02 * ref;
    p.classList.toggle("stopped", !on);
    p.style.animationDuration = on ? `${Math.max(0.3, Math.min(3, ref / f))}s` : "";
  });
  speed("feed", i.F1, 10); speed("loop", 50, 50); speed("prod", tr.F2, 2); speed("vap", tr.F4, 8); speed("solv", tr.F5, 8);
  speed("steam", tr.F100, 9); speed("cw", tr.F200, 200);
  const set = (id, v) => { const e = document.getElementById(id); if (e) e.textContent = v; };
  set("p-feed", `${fmt(i.F1, 2)} kg/min · ${fmt(i.X1, 2)}% · ${fmt(i.T1, 1)} °C`);
  set("p-steam", `FT-202 ${fmt(m.FT202, 2)} kg/min`);
  set("p-duty", `${fmt(tr.Q100, 0)} kW`);
  set("p-vac", `${fmt(m.PT202, 1)} kPa · ${fmt(m.TT201, 1)} °C`);
  set("p-state", s.state_note || "");
  set("p-vap", `vapour ${fmt(tr.F4, 2)} kg/min (model)`);
  set("p-cwout", `TT-204 ${fmt(m.TT204, 1)} °C · in ${fmt(i.T200, 1)} °C`);
  set("p-solv", `${fmt(tr.F5, 2)} kg/min condensate`);
  set("p-prod", `${fmt(m.FT201, 2)} kg/min at ${fmt(m.AT201, 1)}%`);
  set("v-lt", fmt(m.LT201, 3)); set("v-at", fmt(m.AT201, 2)); set("v-atd", "60 s line");
  set("v-pt", fmt(m.PT202, 2)); set("v-tt", fmt(m.TT201, 2));
  set("v-f2", fmt(m.FT201, 2)); set("v-f2sp", `SP ${fmt(i.F2_sp, 2)}`);
  set("v-p100", fmt(m.PT203, 1)); set("v-p100sp", `SP ${fmt(i.P100_sp, 1)}`);
  set("v-f200", fmt(m.FT203, 1)); set("v-f200sp", `SP ${fmt(i.F200_sp, 1)}`);
  // separator liquid, from the true level (the graphic shows the vessel, the card shows the transmitter)
  const frac = Math.max(0, Math.min(1, tr.L2 / 2.0)), hpx = frac * SEP.h, top = SEP.y + SEP.h - hpx;
  const liq = document.getElementById("p-liq");
  liq.setAttribute("y", top); liq.setAttribute("height", hpx + 16);
  document.getElementById("p-surf").setAttribute("y", top);
  document.getElementById("p-hot").setAttribute("opacity", Math.max(0, Math.min(0.45, (tr.Q100 - 150) / 900)).toFixed(3));
  const lamp = (sel, on) => document.querySelectorAll(sel).forEach(e => e.setAttribute("fill", on ? "#4fc58a" : "#6b7a93"));
  lamp('[data-lamp="P-201"]', tr.F2 > 0.01 && run); lamp('[data-lamp="P-202"]', run);
  lamp('[data-vlamp="P100_sp"]', run); lamp('[data-vlamp="F200_sp"]', tr.F200 > 1 && run);
}
