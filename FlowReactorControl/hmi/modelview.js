// "Model" panel: the equations the simulation solves, with the constants read live from the code (/api/model).
const v = (s, sub) => `<i>${s}</i>${sub ? `<sub>${sub}</sub>` : ""}`;
const fr = (a, b) => `<span class="frac"><span>${a}</span><span>${b}</span></span>`;
const d = (x, sub) => fr(`d${v(x, sub)}`, `d${v("t")}`);
const e = n => { const [m, p] = Number(n).toExponential(3).split("e"); return `${m} × 10<sup>${+p}</sup>`; };
const esc = t => String(t).replace(/[&<>"]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[c]);
const g = (n, p = 4) => { const t = Number(n).toPrecision(p); return t.includes(".") && !t.includes("e") ? t.replace(/0+$/, "").replace(/\.$/, "") : t; };

let dlg, info;

function kAt(T) {
  const TK = T + 273.15, k = {};
  for (const r of ["ab", "bc", "ad"]) k[r] = info.k0[r] * Math.exp(-info.E_R[r] / TK);
  return k;
}

function calc() {
  const T = parseFloat(dlg.querySelector("#mv-T").value);
  const out = dlg.querySelector("#mv-k");
  if (!isFinite(T) || T < 20 || T > 200) { out.innerHTML = `<span class="muted">Enter a temperature between 20 and 200 °C.</span>`; return; }
  const k = kAt(T), k0 = kAt(130);
  out.innerHTML = `
    <tr><td>${v("k", "1")} (A → B)</td><td class="num">${g(k.ab)}</td><td>1/h</td><td class="num">${g(k.ab / k0.ab, 3)}×</td></tr>
    <tr><td>${v("k", "2")} (B → C)</td><td class="num">${g(k.bc)}</td><td>1/h</td><td class="num">${g(k.bc / k0.bc, 3)}×</td></tr>
    <tr><td>${v("k", "3")} (2A → D)</td><td class="num">${g(k.ad)}</td><td>L/(mol·h)</td><td class="num">${g(k.ad / k0.ad, 3)}×</td></tr>
    <tr><td>${v("k", "1")} / ${v("k", "2")}</td><td class="num">${g(k.ab / k.bc)}</td><td></td><td class="muted">the same at every temperature</td></tr>
    <tr><td>${v("k", "1")} / ${v("k", "3")}</td><td class="num">${g(k.ab / k.ad)}</td><td>mol/L</td><td class="num">${g((k.ab / k.ad) / (k0.ab / k0.ad), 3)}×</td></tr>`;
}

function body() {
  const m = info, Vc = m.V_L / m.N * 1000;
  const bal = (s, rhs) => `<div class="eq">${d("C", `${s},<i>j</i>`)} = ${v("q")}(${v("C", `${s},<i>j</i>−1`)} − ${v("C", `${s},<i>j</i>`)}) ${rhs}</div>`;
  return `
  <section>
    <h3>1. What is simulated</h3>
    <p>A ${g(m.V_L * 1000)} mL coil of ${g(m.d_m * 1000)} mm tube sits in a heated bath. The coil is modelled as
    ${m.N} well-mixed cells in series, each ${g(Vc)} mL. Ten cells behave close to plug flow, with a little back-mixing.
    Each cell has five states: the concentrations of A, B, C and D, and its temperature. That makes ${m.N * 5} states for the reactor.</p>
  </section>
  <section>
    <h3>2. The three reactions and their rate laws</h3>
    <table class="eqt">
      <tr><td>A → B</td><td>${v("r", "1")} = ${v("a")} · ${v("k", "1")}(${v("T")}) · ${v("C", "A")}</td><td>the wanted product; ${v("a")} is the reagent activity (1 = nominal)</td></tr>
      <tr><td>B → C</td><td>${v("r", "2")} = ${v("k", "2")}(${v("T")}) · ${v("C", "B")}</td><td>over-reaction: B left too long turns into C</td></tr>
      <tr><td>2A → D</td><td>${v("r", "3")} = ${v("k", "3")}(${v("T")}) · ${v("C", "A")}<sup>2</sup></td><td>side reaction, second order, so it grows with the square of A</td></tr>
    </table>
    <p>Rates are in mol/(L·h). ${v("r", "3")} counts moles of A used, so it makes ${v("r", "3")}/2 of D.
    Each rate constant follows Arrhenius:</p>
    <div class="eq">${v("k", "i")}(${v("T")}) = ${v("k", "0,i")} · exp(− ${fr(`${v("E", "i")}/${v("R")}`, `${v("T")} + 273.15`)})</div>
    <div class="calc">
      <label>Rate constants at <input id="mv-T" type="number" value="130" step="1" min="20" max="200" aria-label="Temperature for the rate constants"> °C</label>
      <table class="kt"><thead><tr><th></th><th>value</th><th>unit</th><th>against 130 °C</th></tr></thead><tbody id="mv-k"></tbody></table>
      <p class="muted">A → B and B → C have the same activation energy, so temperature alone cannot change the ratio of B made to B lost:
      it only changes how fast both happen. The side reaction 2A → D has a lower activation energy, so heating favours A → B over it.</p>
    </div>
  </section>
  <section>
    <h3>3. Mass balance for each cell</h3>
    <p>For cell ${v("j")} = 1 … ${m.N}, with ${v("q")} = ${v("F")} / ${v("V", "cell")} (flow divided by cell volume, in 1/h).
    Cell 0 is the feed: ${v("C", "A0")}, no B, C or D, at ${v("T", "in")}.</p>
    ${bal("A", `− ${v("r", "1")} − ${v("r", "3")}`)}
    ${bal("B", `+ ${v("r", "1")} − ${v("r", "2")}`)}
    ${bal("C", `+ ${v("r", "2")}`)}
    ${bal("D", `+ ½ ${v("r", "3")}`)}
    <p class="muted">The first term carries material in from the cell before and out to the next. The rates are evaluated at the cell's own concentrations and temperature.</p>
  </section>
  <section>
    <h3>4. Energy balance for each cell</h3>
    <div class="eq">${d("T", "<i>j</i>")} = ${v("q")}(${v("T", "<i>j</i>−1")} − ${v("T", "<i>j</i>")})
      − ${fr(`${v("r", "1")}Δ${v("H", "AB")} + ${v("r", "2")}Δ${v("H", "BC")} + ${v("r", "3")}Δ${v("H", "AD")}`, `${v("ρ")} ${v("c", "p")}`)}
      + ${fr(`${v("U")} · 4/${v("d")}`, `${v("ρ")} ${v("c", "p")}`)}(${v("T", "bath")} − ${v("T", "<i>j</i>")})</div>
    <p>Three terms: heat carried by the flow, heat released by the reactions (negative Δ${v("H")} releases heat), and heat exchanged with the bath through the tube wall.
    4/${v("d")} is the wall area per volume of a tube, so the thin ${g(m.d_m * 1000)} mm tube gives
    ${v("U")} · 4/${v("d")} = ${g(m.UA_per_L)} kJ/(h·L·K). That is why the fluid follows the bath closely: the outlet is usually within about 1 °C of it.</p>
  </section>
  <section>
    <h3>5. Equipment and instruments</h3>
    <table class="eqt">
      <tr><td>P-101 feed pump</td><td>${d("F")} = (${v("F", "SP")} − ${v("F")}) / ${v("τ", "pump")}</td><td>${v("τ", "pump")} = ${g(m.pump_tau)} s; 0–${g(m.pump_max)} mL/min</td></tr>
      <tr><td>TC-101 bath</td><td>${d("T", "bath")} = (${v("T", "SP")} − ${v("T", "bath")}) / ${v("τ", "bath")}</td><td>${v("τ", "bath")} = ${g(m.bath_tau)} s; heats at most ${g(m.bath_heat)} K/min, cools at most ${g(m.bath_cool)} K/min; ${g(m.bath_min)}–${g(m.bath_max)} °C</td></tr>
      <tr><td>TT-102 outlet thermocouple</td><td>${d("T", "m")} = (${v("T", m.N)} − ${v("T", "m")}) / ${v("τ", "TC")}</td><td>${v("τ", "TC")} = ${g(m.tc_tau)} s; noise σ = ${g(m.tc_noise)} K</td></tr>
      <tr><td>AT-101 FTIR analyser</td><td class="plain">reads the outlet that left ${g(m.ftir_line)} mL of flow earlier</td><td>delay = ${g(m.ftir_line)} mL / flow (6 s at 50 mL/min); new reading every ${g(m.ftir_scan)} s; noise σ = ${g(m.ftir_rel * 100)}% of the value + ${g(m.ftir_abs)} mol/L</td></tr>
      <tr><td>FT-101, TT-101</td><td class="plain">flow and bath readings</td><td>noise σ = ${g(m.flow_noise * 100)}% of flow, ${g(m.bath_noise)} K</td></tr>
    </table>
    <p class="muted">FTIR is Fourier-transform infrared spectroscopy. The delay is counted in volume, so it stretches when the pump slows and stops when the pump stops.</p>
  </section>
  <section>
    <h3>6. How it is solved</h3>
    <p>Fourth-order Runge–Kutta (RK4) integration. Each step is split into substeps of at most ${g(m.max_substep)} s, and short enough that the
    fastest rate times the step stays at or below 1. The pump and bath move inside each substep, and the reactor sees their midpoint values.
    The steady state used at start and reset is solved cell by cell: ${v("C", "A")} from a quadratic, then the cell temperature by bisection.</p>
    <p class="muted">Code: <code>sim/model.py</code> (reactions and balances), <code>sim/plant.py</code> (equipment, instruments, disturbances).
    The numbers on this page are read from that code, so they always match what runs.</p>
  </section>
  <section>
    <h3>7. Parameters</h3>
    <table class="pt">
      <thead><tr><th>Symbol</th><th>Value</th><th>Unit</th><th>Meaning</th></tr></thead>
      <tbody>
        <tr><td>${v("k", "0,1")}, ${v("k", "0,2")}</td><td class="num">${e(m.k0.ab)}</td><td>1/h</td><td>pre-exponential factors, A → B and B → C</td></tr>
        <tr><td>${v("k", "0,3")}</td><td class="num">${e(m.k0.ad)}</td><td>L/(mol·h)</td><td>pre-exponential factor, 2A → D</td></tr>
        <tr><td>${v("E", "1")}/${v("R")}, ${v("E", "2")}/${v("R")}</td><td class="num">${g(m.E_R.ab, 5)}</td><td>K</td><td>activation energy over the gas constant</td></tr>
        <tr><td>${v("E", "3")}/${v("R")}</td><td class="num">${g(m.E_R.ad, 5)}</td><td>K</td><td>activation energy over the gas constant, side reaction</td></tr>
        <tr><td>Δ${v("H", "AB")}</td><td class="num">${g(m.dH.ab)}</td><td>kJ/mol</td><td>reaction enthalpy (positive: takes heat)</td></tr>
        <tr><td>Δ${v("H", "BC")}</td><td class="num">${g(m.dH.bc)}</td><td>kJ/mol</td><td>reaction enthalpy (releases heat)</td></tr>
        <tr><td>Δ${v("H", "AD")}</td><td class="num">${g(m.dH.ad)}</td><td>kJ/mol</td><td>reaction enthalpy (releases heat)</td></tr>
        <tr><td>${v("ρ")}</td><td class="num">${g(m.rho)}</td><td>kg/L</td><td>density</td></tr>
        <tr><td>${v("c", "p")}</td><td class="num">${g(m.cp)}</td><td>kJ/(kg·K)</td><td>heat capacity</td></tr>
        <tr><td>${v("U")}</td><td class="num">${g(m.U)}</td><td>kJ/(h·m²·K)</td><td>wall heat-transfer coefficient (about ${g(m.U / 3.6, 3)} W/(m²·K))</td></tr>
        <tr><td>${v("V")}, ${v("N")}, ${v("d")}</td><td class="num">${g(m.V_L * 1000)} mL, ${m.N}, ${g(m.d_m * 1000)} mm</td><td></td><td>coil volume, number of cells, tube inner diameter</td></tr>
        <tr><td>${v("C", "A0")}, ${v("T", "in")}, ${v("a")}</td><td class="num">5.1, 25, 1</td><td>mol/L, °C, –</td><td>nominal feed concentration, feed temperature and reagent activity (disturbances)</td></tr>
      </tbody>
    </table>
    <p class="muted">Kinetics: the Van de Vusse reaction scheme with the Klatt and Engell parameter set, a standard benchmark for nonlinear reactor control.</p>
  </section>
  <section>
    <h3>8. Sources</h3>
    <ol class="refs">${(m.references || []).map(r => `<li><b>${esc(r.use)}.</b> ${esc(r.cite)}${r.doi
      ? ` <a href="https://doi.org/${encodeURI(r.doi)}" target="_blank" rel="noopener">doi:${esc(r.doi)}</a>` : ""}</li>`).join("")}</ol>
    <p class="muted">The coil as ${m.N} cells in a bath, the wall heat transfer, the pump, bath, instruments, noise and disturbances are this simulation's own design.</p>
  </section>`;
}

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
  if (!info) {
    try {
      info = await fetch("/api/model").then(r => { if (!r.ok) throw new Error(r.status); return r.json(); });
      dlg.querySelector(".mv-body").innerHTML = body();
      dlg.querySelector("#mv-T").addEventListener("input", calc);
      calc();
    } catch (err) {
      dlg.querySelector(".mv-body").innerHTML = `<p>Could not load the model constants (${err.message}). Is the simulation server running?</p>`;
    }
  }
}
