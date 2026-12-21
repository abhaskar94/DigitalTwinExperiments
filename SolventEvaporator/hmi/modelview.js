// "Model" panel: the equations the simulation solves. The sections are written by sim/describe.py with the
// numbers read from the code that runs, so this file is the same in every twin.
let dlg, loaded = false;

export async function openModel() {
  if (!dlg) {
    dlg = document.createElement("dialog");
    dlg.className = "model";
    dlg.setAttribute("aria-labelledby", "mv-title");
    dlg.innerHTML = `<header><b id="mv-title">The model behind the simulation</b><span class="spacer"></span>
      <button class="btn" id="mv-close">Close</button></header><div class="mv-body"><p class="muted">Loading…</p></div>`;
    document.body.appendChild(dlg);
    dlg.querySelector("#mv-close").onclick = () => dlg.close();
    dlg.addEventListener("click", ev => { if (ev.target === dlg) dlg.close(); });   // click outside the panel
  }
  dlg.showModal();
  if (!loaded) {
    try {
      const info = await fetch("/api/model").then(r => { if (!r.ok) throw new Error(r.status); return r.json(); });
      dlg.querySelector("#mv-title").textContent = info.title;
      dlg.querySelector(".mv-body").innerHTML = info.sections.map(s => `<section><h3>${s.h}</h3>${s.html}</section>`).join("");
      loaded = true;
    } catch (err) {
      dlg.querySelector(".mv-body").innerHTML = `<p>Could not load the model (${err.message}). Is the simulation server running?</p>`;
    }
  }
}
