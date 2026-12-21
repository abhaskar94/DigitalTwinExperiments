// Small canvas charts: sparklines for the overview, line charts with a hover crosshair for trends.
import { clock, plantEpoch, tod } from "/hmi/common.js";
import { cssVar } from "/hmi/theme.js";

export const SERIES = ["#338ced", "#e76624", "#00a888", "#9887ef"];   // fixed order, validated dark steps
// grid, axis and marker colours follow the light/dark view
let GRID, AXIS, LIMIT, TARGET, CROSS, DOT, EVENT, ACCENT;
function colours() {
  GRID = cssVar("--grid"); AXIS = cssVar("--axis"); LIMIT = cssVar("--bad"); TARGET = cssVar("--axis");
  CROSS = cssVar("--cross"); DOT = cssVar("--panel"); EVENT = cssVar("--event"); ACCENT = cssVar("--accent-text");
}

function fit(canvas) {
  const r = canvas.getBoundingClientRect(), dpr = window.devicePixelRatio || 1;
  if (canvas.width !== Math.round(r.width * dpr) || canvas.height !== Math.round(r.height * dpr)) {
    canvas.width = Math.round(r.width * dpr); canvas.height = Math.round(r.height * dpr);
  }
  const ctx = canvas.getContext("2d");
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  return [ctx, r.width, r.height];
}

// A wrapping value (an angle, wrap = 360): move each value by whole turns to lie within half a turn of the middle of
// where the series spends its time (to the nearest quarter turn), so it draws as one line. Returns [values, centre].
export function aroundCentre(ys, W) {
  let sx = 0, sy = 0;
  for (const v of ys) if (isFinite(v)) { sx += Math.cos(v / W * 2 * Math.PI); sy += Math.sin(v / W * 2 * Math.PI); }
  const q = W / 4, c = Math.round(Math.atan2(sy, sx) / (2 * Math.PI) * W / q) * q;
  return [ys.map(v => isFinite(v) ? c + ((((v - c + W / 2) % W) + W) % W) - W / 2 : v), c];
}

export function sparkline(canvas, ys, { lo = null, hi = null, target = null, status = "ok" } = {}) {
  colours();
  const [ctx, w, h] = fit(canvas);
  ctx.clearRect(0, 0, w, h);
  if (!ys.length) return;
  let mn = Math.min(...ys), mx = Math.max(...ys);
  for (const v of [lo, hi, target]) if (v !== null) { mn = Math.min(mn, v); mx = Math.max(mx, v); }
  const pad = (mx - mn) * 0.12 || 0.05; mn -= pad; mx += pad;
  const X = i => 2 + (i / Math.max(1, ys.length - 1)) * (w - 8), Y = v => h - 3 - ((v - mn) / (mx - mn)) * (h - 6);
  ctx.lineWidth = 1; ctx.setLineDash([3, 3]);
  for (const [v, c] of [[lo, LIMIT], [hi, LIMIT], [target, TARGET]]) {
    if (v === null) continue;
    ctx.strokeStyle = c; ctx.beginPath(); ctx.moveTo(0, Y(v)); ctx.lineTo(w, Y(v)); ctx.stroke();
  }
  ctx.setLineDash([]); ctx.lineWidth = 2; ctx.lineJoin = "round";
  ctx.strokeStyle = status === "out" ? cssVar("--bad") : status === "near" ? cssVar("--warn") : SERIES[0];
  ctx.beginPath(); ys.forEach((v, i) => i ? ctx.lineTo(X(i), Y(v)) : ctx.moveTo(X(i), Y(v))); ctx.stroke();
  ctx.fillStyle = ctx.strokeStyle; ctx.beginPath(); ctx.arc(X(ys.length - 1), Y(ys.at(-1)), 3, 0, 7); ctx.fill();
}

function niceTicks(mn, mx, n = 5) {
  const span = mx - mn || 1, raw = span / n, mag = 10 ** Math.floor(Math.log10(raw));
  const step = [1, 2, 2.5, 5, 10].map(k => k * mag).find(s => s >= raw);
  const out = [];
  for (let v = Math.ceil(mn / step) * step; v <= mx + 1e-9; v += step) out.push(+v.toFixed(10));
  return { ticks: out, step };
}

// opts: {t:[], series:[{label, y:[], color, dash}], limits:[{y, label}], unit, decimals, hoverT}
export function lineChart(canvas, opts) {
  colours();
  const [ctx, w, h] = fit(canvas);
  ctx.clearRect(0, 0, w, h);
  const t = opts.t;
  const xLabels = opts.xLabels !== false;
  const L = 52, R = 12, T = 8, B = xLabels ? 22 : 6, pw = w - L - R, ph = h - T - B;
  if (t.length < 2) { ctx.fillStyle = AXIS; ctx.font = "13px Segoe UI"; ctx.fillText("Collecting data…", L + 10, T + 24); return null; }
  // A wrapping value (an angle): draw it round the middle of where it spends the window, so a pendulum hanging at
  // about ±180° shows as one line near 180°, not as dots at both edges. The axis labels are wrapped back.
  const W = (opts.series.find(s => s.wrap) || {}).wrap;
  let label = v => v;
  if (W) {
    const [, c] = aroundCentre(opts.series.filter(s => s.wrap).flatMap(s => s.y), W);
    const near = v => c + ((((v - c + W / 2) % W) + W) % W) - W / 2;
    opts = { ...opts, series: opts.series.map(s => s.wrap ? { ...s, y: s.y.map(v => isFinite(v) ? near(v) : v) } : s) };
    label = v => { const r = ((((v + W / 2) % W) + W) % W) - W / 2; return Math.abs(r + W / 2) < 1e-9 ? W / 2 : r; };
  }
  let mn = Infinity, mx = -Infinity;
  for (const s of opts.series) for (const v of s.y) if (isFinite(v)) { mn = Math.min(mn, v); mx = Math.max(mx, v); }
  for (const l of opts.limits || []) { mn = Math.min(mn, l.y); mx = Math.max(mx, l.y); }
  if (mx - mn < (opts.minSpan || 0.01)) { const c = (mx + mn) / 2, s = (opts.minSpan || 0.01) / 2; mn = c - s; mx = c + s; }
  const pad = (mx - mn) * 0.08; mn -= pad; mx += pad;
  const t0 = opts.x0 !== undefined && opts.x0 !== null ? Math.min(opts.x0, t[0]) : t[0], t1 = opts.x1 ?? t.at(-1);
  const X = v => L + ((v - t0) / (t1 - t0 || 1)) * pw, Y = v => T + ph - ((v - mn) / (mx - mn)) * ph;
  ctx.font = "12px Segoe UI"; ctx.lineWidth = 1;
  const yt = niceTicks(mn, mx, 4);
  const dec = Math.max(0, -Math.floor(Math.log10(yt.step)) + (yt.step % 1 && (yt.step * 10 ** -Math.floor(Math.log10(yt.step))) % 1 ? 1 : 0));
  for (const v of yt.ticks) {
    ctx.strokeStyle = GRID; ctx.beginPath(); ctx.moveTo(L, Y(v)); ctx.lineTo(L + pw, Y(v)); ctx.stroke();
    ctx.fillStyle = AXIS; ctx.textAlign = "right"; ctx.fillText(label(v).toFixed(dec), L - 8, Y(v) + 4);
  }
  const xs = niceTicks(t0, t1, Math.max(2, Math.floor(pw / 110)));
  const steps = [0.5, 1, 2, 5, 10, 15, 30, 60, 120, 300, 600, 900, 1800, 3600, 7200, 14400, 21600, 43200];
  const xstep = steps.find(s => s >= (t1 - t0) / Math.max(2, Math.floor(pw / 80))) || 86400;
  ctx.textAlign = "center";
  // ticks fall on round times of day of the plant clock (local time); midnight ticks show the date
  const e0 = plantEpoch(), off = e0 === null ? 0 : e0 - new Date(e0 * 1000).getTimezoneOffset() * 60;
  for (let v = Math.ceil((t0 + off) / xstep) * xstep - off; v <= t1; v += xstep) {
    ctx.strokeStyle = GRID; ctx.beginPath(); ctx.moveTo(X(v), T); ctx.lineTo(X(v), T + ph); ctx.stroke();
    if (!xLabels) continue;
    let lab = e0 === null ? clock(v).slice(0, xstep < 60 ? 8 : 5) : tod(v, xstep < 60);
    if (xstep < 1) lab += "." + String(Math.round(((v + off) % 1 + 1) % 1 * 10));
    if (e0 !== null && lab === "00:00") { const d = new Date((e0 + v) * 1000); lab = d.toLocaleDateString("en-GB", { day: "numeric", month: "short" }); }
    ctx.fillStyle = AXIS; ctx.fillText(lab, X(v), h - 5);
  }
  void xs;
  ctx.setLineDash([5, 4]);
  for (const l of opts.limits || []) {
    ctx.strokeStyle = l.color || LIMIT; ctx.beginPath(); ctx.moveTo(L, Y(l.y)); ctx.lineTo(L + pw, Y(l.y)); ctx.stroke();
    ctx.fillStyle = AXIS; ctx.textAlign = "right"; const ly = Y(l.y) - 5 < T + 10 ? Y(l.y) + 13 : Y(l.y) - 5;   // below the line when it is at the top edge
    ctx.fillText(l.label, L + pw - 6, ly);
  }
  // step changes and scenario steps: a yellow tick line, labelled where there is room
  ctx.setLineDash([2, 3]); ctx.lineWidth = 1; ctx.textAlign = "left"; ctx.font = "11.5px Segoe UI";
  let lastLabel = -Infinity;
  for (const [et, text] of opts.events || []) {
    if (et < t0 || et > t1) continue;
    const x = X(et);
    ctx.strokeStyle = EVENT; ctx.beginPath(); ctx.moveTo(x, T); ctx.lineTo(x, T + ph); ctx.stroke();
    if (opts.eventLabels && x - lastLabel > 120 && x < L + pw - 40) {
      ctx.fillStyle = ACCENT; ctx.fillText(text, x + 4, T + 11); lastLabel = x;
    }
  }
  ctx.font = "12px Segoe UI";
  ctx.lineJoin = "round";
  for (const s of opts.series) {
    ctx.setLineDash(s.dash || []); ctx.strokeStyle = s.color; ctx.lineWidth = s.width || 2;
    ctx.beginPath(); let on = false, prev = null;
    s.y.forEach((v, i) => {
      if (!isFinite(v)) { on = false; return; }
      if (s.wrap && prev !== null && Math.abs(v - prev) > s.wrap / 2) on = false;   // an angle wrapping round: no line across
      on ? ctx.lineTo(X(t[i]), Y(v)) : ctx.moveTo(X(t[i]), Y(v)); on = true; prev = v;
    });
    ctx.stroke();
  }
  ctx.setLineDash([]);
  let idx = null;
  if (opts.hoverT !== null && opts.hoverT !== undefined && opts.hoverT >= t0 && opts.hoverT <= t1) {
    idx = t.findIndex(v => v >= opts.hoverT); if (idx < 0) idx = t.length - 1;
    ctx.strokeStyle = CROSS; ctx.lineWidth = 1; ctx.beginPath(); ctx.moveTo(X(t[idx]), T); ctx.lineTo(X(t[idx]), T + ph); ctx.stroke();
    for (const s of opts.series) {
      const v = s.y[idx]; if (!isFinite(v)) continue;
      ctx.fillStyle = DOT; ctx.beginPath(); ctx.arc(X(t[idx]), Y(v), 5, 0, 7); ctx.fill();
      ctx.fillStyle = s.color; ctx.beginPath(); ctx.arc(X(t[idx]), Y(v), 3.5, 0, 7); ctx.fill();
    }
  }
  return { idx, toT: px => t0 + ((px - L) / pw) * (t1 - t0), inPlot: px => px >= L && px <= L + pw };
}
