"""Model checks for the evaporator twin. Run: python tests/check_model.py"""
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from sim import model as M, plant as P   # noqa: E402

N = M.NOMINAL
D0 = (N["F1"], N["X1"], N["T1"], N["T200"], N["F3"])
U0 = (N["F2"], N["P100"], N["F200"])
results = []


def check(name, ok, detail=""):
    results.append(ok)
    print(f"{'PASS' if ok else 'FAIL'}  {name}{'  (' + detail + ')' if detail else ''}")


# 1. The published operating point (Newell & Lee 1989): X2 25%, P2 50.5 kPa, F4 = F5 = 8 kg/min, T2 84.6 C
x, rate = M.steady_state(U0, D0)
a = M.algebra(x, U0, D0)
check("published operating point", abs(x[1] - 25.0) < 1e-6 and abs(x[2] - 50.5) < 0.02 and abs(a["F4"] - 8.0) < 1e-3
      and abs(a["T2"] - 84.6) < 0.05 and abs(rate) < 1e-5,
      f"X2 {x[1]:.4f}%, P2 {x[2]:.3f} kPa, F4 {a['F4']:.4f}, T2 {a['T2']:.2f} C, F100 {a['F100']:.3f}, T201 {a['T201']:.2f} C")

# 2. Balances at steady state: solute in = solute out, vapour made = vapour condensed
check("solute and vapour balances", abs(N["F1"] * N["X1"] - U0[0] * x[1]) < 1e-9 and abs(a["F4"] - a["F5"]) < 1e-9)

# 3. The trimmed start holds still for 4 h with no noise
p = P.Plant(noise=False)
x0 = p.x.copy()
for _ in range(4 * 3600):
    p.step(1.0)
drift = np.abs(p.x - x0)
check("start point holds for 4 h", drift.max() < 1e-6, f"P100 trimmed to {p.P100_sp:.4f} kPa; drift {drift}")

# 4. Level integrates: after a product flow step the level keeps falling at the rate the liquid balance gives
p = P.Plant(noise=False)
p.set("F2_sp", N["F2"] + 0.1)
for _ in range(120):
    p.step(1.0)
l0 = p.x[0]
tr = p.truth()
want = (p.F1 - tr["F4"] - tr["F2"]) / M.RHO_A          # m/min, from the balance at this moment
for _ in range(10):
    p.step(1.0)
slope = (p.x[0] - l0) * 6        # m/min
check("level integrates", want < -0.004 and abs(slope / want - 1) < 0.02, f"{slope * 1000:.2f} mm/min, balance {want * 1000:.2f} mm/min")

# 5. Step-size independence
def run(dt, minutes=30):
    p = P.Plant(noise=False)
    p.set("P100_sp", 210.0)
    p.set("F200_sp", 190.0)
    for _ in range(int(minutes * 60 / dt)):
        p.step(dt)
    return p.x
P.MAX_SUBSTEP_S = 0.25
xb = run(1.0)
P.MAX_SUBSTEP_S = 1.0
xa = run(1.0)
check("step-size independence (1 s vs 0.25 s substeps)", np.abs(xa - xb).max() < 1e-4, f"max difference {np.abs(xa - xb).max():.2e}")

# 6. Determinism: the same seed gives the same readings
def readings(seed):
    p = P.Plant(seed=seed)
    out = []
    for _ in range(300):
        p.step(1.0)
        out.append(list(p.measurements().values()))
    return np.array(out)
check("same seed, same run", np.array_equal(readings(3), readings(3)) and not np.array_equal(readings(3), readings(4)))

# 7. Analyser delay: a concentration change shows on AT-201 only after the sample line delay
p = P.Plant(noise=False)
p.set("F2_sp", 1.5)
seen = None
x2_start = p.x[1]
for k in range(1, 200):
    p.step(1.0)
    if seen is None and abs(p.measurements()["AT201"] - x2_start) > 1e-3:
        seen = k
check("AT-201 sample delay", seen is not None and P.AT_DELAY_S <= seen <= P.AT_DELAY_S + P.AT_SCAN_S + 1, f"first change seen after {seen} s")

# 8. Extreme inputs: every corner of the input ranges for 2 h stays finite and inside the separator
bad = 0
for f2 in P.RANGES["F2_sp"]:
    for p100 in P.RANGES["P100_sp"]:
        for f200 in P.RANGES["F200_sp"]:
            for f1 in P.RANGES["F1"]:
                p = P.Plant(noise=False)
                for k, v in (("F2_sp", f2), ("P100_sp", p100), ("F200_sp", f200), ("F1", f1)):
                    p.set(k, v)
                try:
                    for _ in range(7200 // 10):
                        p.step(10.0)
                    ok = np.all(np.isfinite(p.x)) and 0 <= p.x[0] <= P.L2_MAX and p.x[2] >= 1.0
                except FloatingPointError:
                    ok = False
                bad += not ok
check("extreme inputs (16 corners, 2 h each)", bad == 0, f"{bad} failed")

# 9. Empty separator: the product pump loses suction and the reading shows no flow
p = P.Plant(noise=False)
p.set("F2_sp", 5.0)
for _ in range(3 * 3600):
    p.step(1.0)
tr = p.truth()
check("empty separator: the pump takes only what arrives", p.x[0] <= P.L2_EMPTY and abs(tr["F2"] / (p.F1 - tr["F4"]) - 1) < 0.01
      and "empty" in p.state_note, f"product flow {tr['F2']:.3f} kg/min against a 5 kg/min setpoint")

# 10. A linear baseline: controllable, and gains change little over +/-10% input moves with no sign change
def gains(u, d=D0):
    K = np.zeros((3, 3))
    for j in range(3):
        h = np.zeros(3)
        h[j] = 1e-3 * u[j]
        xp, rp = M.steady_state(tuple(np.add(u, h)), d)
        xm, rm = M.steady_state(tuple(np.subtract(u, h)), d)
        K[:, j] = np.r_[rp - rm, xp[1:] - xm[1:]] / (2 * h[j])     # level rate, X2, P2
    return K
u0 = np.array([N["F2"], N["P100"], N["F200"]])
K0 = gains(u0)
worst, flips = 0.0, False
for j in range(3):
    for s in (-0.1, 0.1):
        u = u0.copy()
        u[j] *= 1 + s
        K = gains(u)
        m = np.abs(K0) > 1e-6
        r = K[m] / K0[m]
        worst, flips = max(worst, np.abs(r - 1).max()), flips or (r < 0).any()
xl = np.array([1.0, *M.steady_state(tuple(u0), D0)[0][1:]])
eps = 1e-6
A = np.column_stack([(M.deriv(xl + eps * e, tuple(u0), D0) - M.deriv(xl - eps * e, tuple(u0), D0)) / (2 * eps) for e in np.eye(3)])
B = np.column_stack([(M.deriv(xl, tuple(u0 + eps * e), D0) - M.deriv(xl, tuple(u0 - eps * e), D0)) / (2 * eps) for e in np.eye(3)])
rank = np.linalg.matrix_rank(np.hstack([B, A @ B, A @ A @ B]))
check("controllable and near-linear", rank == 3 and worst < 0.25 and not flips,
      f"controllability rank {rank}; worst gain change {worst * 100:.0f}% over +/-10% moves; sign flips {flips}; poles {np.round(np.linalg.eigvals(A), 4)} 1/min")

print(f"\n{sum(results)} of {len(results)} checks pass")
sys.exit(0 if all(results) else 1)
