"""Checks that the simulation is right and robust. Run: python tests/check_model.py"""
import math
import os
import sys
import time

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from sim import model                      # noqa: E402
from sim.plant import Plant, ml_min_to_l_h  # noqa: E402

results = []


def check(name, ok, detail):
    results.append((name, ok, detail))
    print(f"[{'PASS' if ok else 'FAIL'}] {name}: {detail}")


# 1. Literature benchmark: the original 4-state Klatt & Engell CSTR (tank + cooling jacket).
def cstr_rhs(s, F, Q, CA0=5.1, T0=104.9):
    CA, CB, T, TK = s
    k1, k2, k3 = model.rates(T)
    kw, AR, VR, mK, cpK = 4032.0, 0.215, 10.01, 5.0, 2.0
    return np.array([
        F * (CA0 - CA) - k1 * CA - k3 * CA ** 2,
        -F * CB + k1 * CA - k2 * CB,
        F * (T0 - T) + kw * AR / (model.RHO * model.CP * VR) * (TK - T)
        - (k1 * CA * model.H["ab"] + k2 * CB * model.H["bc"] + k3 * CA ** 2 * model.H["ad"]) / (model.RHO * model.CP),
        (Q + kw * AR * (T - TK)) / (mK * cpK),
    ])


s = np.array([2.0, 1.0, 110.0, 110.0])
h = 1e-4
for _ in range(int(5 / h)):
    a = cstr_rhs(s, 14.19, -1113.5)
    b = cstr_rhs(s + h / 2 * a, 14.19, -1113.5)
    c = cstr_rhs(s + h / 2 * b, 14.19, -1113.5)
    d = cstr_rhs(s + h * c, 14.19, -1113.5)
    s = s + h / 6 * (a + 2 * b + 2 * c + d)
pub = np.array([2.1402, 1.0903, 114.19, 112.91])
err = np.abs(s - pub) / np.abs(pub)
check("Published benchmark operating point (Klatt & Engell CSTR)", err.max() < 0.01,
      f"cA {s[0]:.4f} (2.1402), cB {s[1]:.4f} (1.0903), T {s[2]:.2f} (114.19), TK {s[3]:.2f} (112.91); worst error {100*err.max():.2f}%")

# 2. Steady-state map of the coil reactor reproduces the design numbers.
Fs = np.linspace(1, 12, 1101)
cb = np.array([model.steady_state(F, 130)[-1, 1] for F in Fs])
Fp = Fs[cb.argmax()]
check("Peak B at 130 C", abs(cb.max() - 1.450) < 0.002 and abs(Fp / 0.06 - 63) < 2,
      f"{cb.max():.3f} mol/L at {Fp/0.06:.1f} mL/min (expected 1.450 at about 63)")
lo, hi = model.steady_state(Fp * 0.7, 130)[-1, 1], model.steady_state(Fp * 0.71, 130)[-1, 1]
lo2, hi2 = model.steady_state(Fp * 1.5, 130)[-1, 1], model.steady_state(Fp * 1.51, 130)[-1, 1]
check("Gain of B to flow changes sign at the peak", (hi - lo) > 0 and (hi2 - lo2) < 0,
      f"below the peak {(hi-lo)/(0.01*Fp):+.3f}, above {(hi2-lo2)/(0.01*Fp):+.3f} (mol/L per L/h)")

# 3. Atom balance on A at steady state: CA + CB + CC + 2 CD = CA0 in every cell.
worst = 0.0
for F in (0.2, 1, 3.2, 6, 9):
    for Tb in (20, 80, 130, 150):
        ss = model.steady_state(F, Tb)
        worst = max(worst, np.max(np.abs(ss[:, 0] + ss[:, 1] + ss[:, 2] + 2 * ss[:, 3] - 5.1)))
check("A-atom balance at steady state", worst < 1e-8, f"worst error {worst:.1e} mol/L over 20 operating points")

# 4. The dynamic model holds its own steady state.
p = Plant(noise=False)
x0 = p.x.copy()
for _ in range(1800):
    p.step(1.0)
drift = np.max(np.abs(p.x - x0))
check("Dynamic model holds the steady state (30 min)", drift < 1e-6, f"largest drift {drift:.1e}")

# 5. Starting far away (reactor full of feed) the plant settles on the computed steady state.
p = Plant(noise=False)
p.x[:] = [5.1, 0, 0, 0, 25.0]
for _ in range(3600):
    p.step(1.0)
ss = model.steady_state(ml_min_to_l_h(p.flow), p.bath)
gap = np.max(np.abs(p.x - ss))
check("Converges to the steady state from a cold start", gap < 1e-5, f"gap after 1 h {gap:.1e}")

# 6. Dynamic A-atom balance: accumulation = in - out over a transient.
p = Plant(noise=False)
Vc = model.V_REACTOR / model.N_CELLS
hold0 = Vc * np.sum(p.x[:, 0] + p.x[:, 1] + p.x[:, 2] + 2 * p.x[:, 3])
inflow = outflow = 0.0
p.set_inputs(pump_sp=90, bath_sp=140)
p.set_disturbances(CA0=4.6)
for _ in range(1200):
    o = p.x[-1]
    Fo = ml_min_to_l_h(p.flow)
    p.step(1.0)
    o2 = p.x[-1]
    Fn = ml_min_to_l_h(p.flow)
    inflow += 0.5 * (Fo + Fn) * p.CA0 / 3600
    outflow += 0.5 * (Fo * (o[0] + o[1] + o[2] + 2 * o[3]) + Fn * (o2[0] + o2[1] + o2[2] + 2 * o2[3])) / 3600
hold1 = Vc * np.sum(p.x[:, 0] + p.x[:, 1] + p.x[:, 2] + 2 * p.x[:, 3])
rel = abs((hold1 - hold0) - (inflow - outflow)) / inflow
check("A-atom balance through a transient", rel < 1e-3, f"relative error {rel:.1e} (trapezoid bookkeeping)")


# 7. Step-size convergence: same transient at 1 s and 0.1 s steps.
def run(dt):
    q = Plant(noise=False)
    q.set_inputs(pump_sp=100, bath_sp=145)
    q.set_disturbances(CA0=4.8, act=0.9)
    for _ in range(int(600 / dt)):
        q.step(dt)
    return q.x.copy()


d = np.max(np.abs(run(1.0) - run(0.1)))
check("Step-size independence (1 s against 0.1 s)", d < 1e-5, f"largest difference {d:.1e}")

# 8. Envelope sweep: extreme inputs stay finite, non-negative and physically bounded.
bad = []
for flow in (0, 1, 10, 53.5, 100, 150):
    for bath in (20, 80, 130, 150):
        for CA0 in (0.0, 5.1, 6.5):
            for act in (0.5, 1.0, 1.5):
                q = Plant(noise=False)
                q.set_inputs(pump_sp=flow, bath_sp=bath)
                q.set_disturbances(CA0=CA0, act=act)
                try:
                    for _ in range(900):
                        q.step(1.0)
                except FloatingPointError as e:
                    bad.append(f"{flow},{bath},{CA0},{act}: {e}")
                    continue
                Tmax = q.x[:, 4].max()
                if q.x[:, :4].min() < 0 or Tmax > 175 or q.x[:, 4].min() < 15:
                    bad.append(f"flow {flow}, bath {bath}, CA0 {CA0}, act {act}: Tmax {Tmax:.1f}")
check("Envelope sweep (216 runs, 15 min each)", not bad, f"{len(bad)} problems" + (": " + "; ".join(bad[:3]) if bad else ""))

# 9. Pump stop and restart: analyser holds its last sample, no blow-up.
q = Plant(seed=1)
for _ in range(300):
    q.step(1.0)
q.set_inputs(pump_sp=0)
for _ in range(900):
    q.step(1.0)
held = q.measurements()["AT101_B"]
q.set_inputs(pump_sp=53.5)
for _ in range(1800):
    q.step(1.0)
ok = np.all(np.isfinite(q.x)) and abs(q.truth()["B"] - model.steady_state(ml_min_to_l_h(53.5), 130)[-1, 1]) < 1e-3
check("Pump stop for 15 min, then restart", ok, f"FTIR reading while stopped {held:.3f}; back to steady state after restart: {ok}")

# 10. Determinism: the same seed gives the same instrument readings.
def trace(seed):
    q = Plant(seed=seed)
    q.set_inputs(pump_sp=70)
    out = []
    for _ in range(300):
        q.step(1.0)
        out.append(q.measurements()["AT101_B"])
    return np.array(out)


check("Same seed, same readings", np.array_equal(trace(7), trace(7)) and not np.array_equal(trace(7), trace(8)),
      "seed 7 twice identical; seed 8 differs")

# 11. FTIR transport delay matches the line volume.
q = Plant(noise=False)
q.set_disturbances(CA0=4.0)
t_truth = t_meas = None
B0 = q.truth()["B"]
for k in range(1, 400):
    q.step(1.0)
    if t_truth is None and abs(q.truth()["B"] - B0) > 0.01:
        t_truth = k
    if t_meas is None and abs(q.ftir[1] - B0) > 0.01:
        t_meas = k
expect = 60 * 5.0 / 53.5
check("FTIR sees outlet changes after the line delay", t_meas is not None and 0 < t_meas - t_truth <= expect + 15 + 1,
      f"outlet changed at {t_truth} s, FTIR at {t_meas} s (line delay {expect:.1f} s plus up to 15 s scan)")

# 12. Speed.
q = Plant()
t0 = time.perf_counter()
for _ in range(3600):
    q.step(1.0)
rate = 3600 / (time.perf_counter() - t0)
check("Runs faster than real time", rate > 100, f"{rate:.0f}x real time (one hour of plant time in {3600/rate:.1f} s)")

print()
n_fail = sum(1 for r in results if not r[1])
print(f"{len(results) - n_fail} passed, {n_fail} failed")
sys.exit(1 if n_fail else 0)
