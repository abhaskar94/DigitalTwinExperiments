// Setpoint rows shared by the overview and the trends page.
// opts.stack: two-line rows with one-click step buttons (trends sidebar).
import { post, fmt } from "/hmi/common.js";

export const FP = [
  { field: "pump_sp", group: "equip", tag: "P-101", title: "Feed pump flow", short: "Flow", pvlab: "FT-101", pv: s => s.meas.FT101_flow, d: 1, steps: [-10, -5, 5, 10] },
  { field: "bath_sp", group: "equip", tag: "TC-101", title: "Bath temperature", short: "Bath", pvlab: "TT-101", pv: s => s.meas.TT101_bath, d: 1, steps: [-5, -2, 2, 5] },
  { field: "CA0", group: "dist", tag: "Feed", title: "A concentration", short: "A conc.", d: 2, steps: [-0.25, 0.25], pct: 5.1 },
  { field: "act", group: "dist", tag: "Reagent", title: "Activity (1 = nominal)", short: "Activity", d: 2, steps: [-0.05, 0.05], pct: 1 },
  { field: "Tin", group: "dist", tag: "Feed", title: "Temperature", short: "Temp.", d: 1, steps: [-10, 10] },
];

export function faceplates(root, { stack = false, onWrite = () => {} } = {}) {
  root.innerHTML = `<div data-g="equip"></div><div class="group-title">Feed and reagent (disturbances)</div><div data-g="dist"></div>
    <div class="fp-status" role="status" aria-live="polite"></div>`;
  const status = root.querySelector(".fp-status");
  const rows = FP.map(f => ({ ...f }));
  let built = false, timer;
  const say = (text, kind) => {
    status.className = "fp-status " + (kind || ""); status.textContent = text;
    clearTimeout(timer);
    if (kind !== "err") timer = setTimeout(() => { status.textContent = ""; }, 5000);
  };
  async function write(f, value) {
    try {
      const r = await post("/api/write", { field: f.field, value });
      f.dirty = false; f.input.classList.remove("bad"); f.input.value = fmt(r.value, f.d);
      say(`${f.tag} ${f.title.toLowerCase()} set to ${fmt(r.value, f.d)} ${f.lim.unit}`, "ok");
      onWrite();
    } catch (err) { f.input.classList.add("bad"); say(err.message, "err"); }
  }
  function build(s) {
    for (const f of rows) {
      const lim = f.lim = s.limits[f.field];
      const el = f.el = document.createElement("form");
      el.className = "fpr" + (stack ? " stack" : "");
      const stepLabel = v => (v > 0 ? "+" : "−") + (f.pct ? `${Math.round(Math.abs(v) / f.pct * 100)}%` : Math.abs(v));
      el.innerHTML = `
        <span class="tag">${f.tag}</span>
        <label class="title" for="${stack ? "t" : "o"}-${f.field}" title="${f.title}"><span class="long">${f.title}</span><span class="short">${f.short}</span></label>
        <span class="pv num" title="${f.pv ? "Measured by " + f.pvlab : "Current value"}">${f.pv ? `<span class="pvlab">${f.pvlab}</span>` : ""}<b data-pv>—</b></span>
        ${stack ? '<span class="brk"></span>' : ""}
        <input id="${stack ? "t" : "o"}-${f.field}" inputmode="decimal" autocomplete="off" title="Range ${lim.lo}–${lim.hi} ${lim.unit}">
        <span class="unit">${lim.unit}</span>
        <button class="btn small" type="submit">Set</button>
        ${stack ? `<span class="steps">${f.steps.map(v => `<button type="button" class="btn small" data-step="${v}" title="Step ${f.title.toLowerCase()} by ${stepLabel(v)} from its current value">${stepLabel(v)}</button>`).join("")}</span>` : ""}`;
      root.querySelector(`[data-g="${f.group}"]`).appendChild(el);
      f.input = el.querySelector("input");
      f.input.addEventListener("input", () => { f.dirty = true; f.input.classList.remove("bad"); });
      f.input.addEventListener("focus", () => say(`${f.title}: range ${lim.lo}–${lim.hi} ${lim.unit}`));
      f.input.addEventListener("keydown", e => {
        if (e.key === "Escape") { f.dirty = false; f.input.classList.remove("bad"); f.input.blur(); say(""); }
      });
      el.addEventListener("submit", e => {
        e.preventDefault();
        const raw = f.input.value.trim().replace(",", ".");
        if (raw === "") { f.input.classList.add("bad"); say("Type a number first.", "err"); return; }
        write(f, raw);
      });
      el.querySelectorAll("[data-step]").forEach(b => b.addEventListener("click", () => {
        const v = +(f.current + Number(b.dataset.step)).toFixed(4);
        if (v < lim.lo || v > lim.hi) { say(`${f.title} can't go to ${fmt(v, f.d)} ${lim.unit}: the range is ${lim.lo}–${lim.hi}`, "err"); return; }
        write(f, v);
      }));
    }
    built = true;
  }
  return {
    rows,
    reset() { for (const f of rows) { f.dirty = false; f.input && f.input.classList.remove("bad"); } say(""); },
    update(s) {
      if (!built) build(s);
      const held = s.mode === "remote";
      for (const f of rows) {
        f.current = s.inputs[f.field];
        if (f.group === "equip") {
          const was = f.input.disabled;
          f.el.querySelectorAll("input, button").forEach(c => { c.disabled = held; });
          f.el.classList.toggle("held", held);
          f.input.title = held ? `Remote: ${(s.remote && s.remote.client) || "an OPC UA client"} holds this setpoint. Switch Control mode to Local to set it here.`
            : `Range ${f.lim.lo}–${f.lim.hi} ${f.lim.unit}`;
          if (held && !was) f.dirty = false;
        }
        f.el.querySelector("[data-pv]").textContent = fmt(f.pv ? f.pv(s) : s.inputs[f.field], f.d);
        if (!f.dirty && document.activeElement !== f.input) f.input.value = fmt(s.inputs[f.field], f.d);
      }
    },
  };
}
