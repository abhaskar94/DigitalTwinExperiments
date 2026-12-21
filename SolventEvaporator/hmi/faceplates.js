// Setpoint rows shared by the overview and the trends page, built from the twin's spec (/api/spec).
// opts.stack: two-line rows with one-click step buttons (trends sidebar).
import { post, fmt } from "/hmi/common.js";

export function faceplates(root, spec, { stack = false, onWrite = () => {} } = {}) {
  const FP = [
    ...spec.mvs.map(m => ({ ...m, group: "equip", pv: s => s.meas[m.pv] })),
    ...spec.dvs.map(x => ({ ...x, group: "dist" })),
  ];
  const what = spec.twin.sp_owner_text;
  root.innerHTML = `<div class="fp-held${stack ? " stack" : ""}" hidden><span class="who"></span>
      <button class="btn small" type="button" title="Disconnect the OPC UA client and set the ${what} here">Disconnect client</button></div>
    <div data-g="equip"></div><div class="group-title">${spec.twin.dist_group_text || "Feed and utilities (disturbances)"}</div><div data-g="dist"></div>
    <div class="fp-status" role="status" aria-live="polite"></div>`;
  const status = root.querySelector(".fp-status"), heldBar = root.querySelector(".fp-held");
  heldBar.querySelector("button").onclick = async () => {
    try { await post("/api/take-back"); say(`Client disconnected. The ${what} ${spec.twin.sp_pronoun === "it" ? "is" : "are"} set here.`, "ok"); }
    catch (err) { say(err.message, "err"); }
  };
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
      say(`${f.tag} ${f.title.toLowerCase()} set to ${fmt(r.value, f.d)} ${f.unit}`, "ok");
      onWrite();
    } catch (err) { f.input.classList.add("bad"); say(err.message, "err"); }
  }
  function build() {
    for (const f of rows) {
      const el = f.el = document.createElement("form");
      el.className = "fpr" + (stack ? " stack" : "");
      const stepLabel = v => (v > 0 ? "+" : "−") + (f.pct ? `${Math.round(Math.abs(v) / f.pct * 100)}%` : Math.abs(v));
      el.innerHTML = `
        <span class="tag">${f.tag}</span>
        <label class="title" for="${stack ? "t" : "o"}-${f.field}" title="${f.title}"><span class="long">${f.title}</span><span class="short">${f.short}</span></label>
        <span class="pv num" title="${f.pv ? "Measured by " + f.pvlab : "Current value"}">${f.pv ? `<span class="pvlab">${f.pvlab}</span>` : ""}<b data-pv>—</b></span>
        ${stack ? '<span class="brk"></span>' : ""}
        <input id="${stack ? "t" : "o"}-${f.field}" inputmode="decimal" autocomplete="off" title="Range ${f.lo}–${f.hi} ${f.unit}">
        <span class="unit">${f.unit}</span>
        <button class="btn small" type="submit">Set</button>
        ${stack ? `<span class="steps">${f.steps.map(v => `<button type="button" class="btn small" data-step="${v}" title="Step ${f.title.toLowerCase()} by ${stepLabel(v)} from its current value">${stepLabel(v)}</button>`).join("")}</span>` : ""}`;
      root.querySelector(`[data-g="${f.group}"]`).appendChild(el);
      f.input = el.querySelector("input");
      f.input.addEventListener("input", () => { f.dirty = true; f.input.classList.remove("bad"); });
      f.input.addEventListener("focus", () => say(`${f.title}: range ${f.lo}–${f.hi} ${f.unit}`));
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
        if (v < f.lo || v > f.hi) { say(`${f.title} can't go to ${fmt(v, f.d)} ${f.unit}: the range is ${f.lo}–${f.hi}`, "err"); return; }
        write(f, v);
      }));
    }
    built = true;
  }
  return {
    rows,
    reset() { for (const f of rows) { f.dirty = false; f.input && f.input.classList.remove("bad"); } say(""); },
    update(s) {
      if (!built) build();
      const held = s.mode === "remote", who = (s.remote && s.remote.client) || "An OPC UA client";
      heldBar.hidden = !held;
      if (held) heldBar.querySelector(".who").innerHTML = stack ? `Set by <b></b> over OPC UA` : `Set by <b></b> over OPC UA`;
      if (held) heldBar.querySelector(".who b").textContent = who;
      for (const f of rows) {
        f.current = s.inputs[f.field];
        if (f.group === "equip") {
          const was = f.input.disabled;
          f.el.querySelectorAll("input, button").forEach(c => { c.disabled = held; });
          f.el.classList.toggle("held", held);
          f.input.title = held ? `Set by ${who} over OPC UA. Disconnect the client to set it here.` : `Range ${f.lo}–${f.hi} ${f.unit}`;
          if (held && !was) f.dirty = false;
        }
        f.el.querySelector("[data-pv]").textContent = fmt(f.pv ? f.pv(s) : s.inputs[f.field], f.d);
        if (!f.dirty && document.activeElement !== f.input) f.input.value = fmt(s.inputs[f.field], f.d);
      }
    },
  };
}
