"""Checks of the pendulum twin: physics, drive, instruments, determinism and the clock. Run: python tests/check_model.py"""
import math
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from sim import model as M  # noqa: E402
from sim.plant import Plant, COUNTS  # noqa: E402

results = []


def check(name, ok, detail=""):
    results.append(ok)
    print(f"{'PASS' if ok else 'FAIL'}  {name}" + (f"  ({detail})" if detail else ""))


def run(p, seconds, dt=M.H):
    for _ in range(round(seconds / dt)):
        p.step(dt)


# 1. Hanging at rest stays at rest, reading 180 degrees
p = Plant(noise=False)
run(p, 10)
check("hanging at rest stays there", abs(abs(p.truth()["theta"]) - 180) < 1e-9 and abs(p.measurements()["ZT401"] - 180) < 1e-9,
      f"after 10 s: true {p.truth()['theta']:.6f} deg, ZT-401 {p.measurements()['ZT401']:.3f} deg")

# 2. Small swings about hanging have the period 2 pi sqrt(L/g)
p = Plant(noise=False, theta=math.pi - math.radians(2), c_pivot=0.0)
crossings, last = [], None
for k in range(20000):
    p.step(M.H)
    d = M.wrap(p.th - math.pi)
    if last is not None and last < 0 <= d:
        crossings.append(p.t)
    last = d
period = (crossings[-1] - crossings[0]) / (len(crossings) - 1)
want = 2 * math.pi * math.sqrt(M.L / M.G)
check("small-swing period", abs(period - want) < 2e-3, f"{period:.4f} s against 2 pi sqrt(L/g) = {want:.4f} s")

# 3. Energy is conserved without damping, torque or force (RK4 at 1 ms)
p = Plant(noise=False, theta=math.radians(100), c_pivot=0.0)
e0 = p.truth()["E"]
run(p, 30)
drift = abs(p.truth()["E"] - e0)
check("energy conserved with no damping", drift < 1e-6, f"drift {drift:.2e} J over 30 s of large swings")

# 4. Upright falls away at sqrt(g/L): 3 deg becomes 3 cosh(3.13 t)
p = Plant(noise=False, theta=math.radians(3), c_pivot=0.0)
run(p, 0.5)
want = 3 * math.cosh(math.sqrt(M.G / M.L) * 0.5)
check("upright is unstable at sqrt(g/L)", abs(p.truth()["theta"] - want) / want < 0.01,
      f"after 0.5 s: {p.truth()['theta']:.3f} deg, linear theory {want:.3f} deg")

# 5. The drive: torque lag, limit, and no torque to speed up past top speed
p = Plant(noise=False, theta=0.0)                    # balanced: torque alone moves it at first
p.set("tau_sp", 10)
p.tau_sp = 10.0                                      # beyond the range on purpose: the drive clips it
run(p, M.TAU_E)
lag_ok = abs(p.tm - M.TAU_MAX * (1 - math.exp(-1))) < 0.02
cap = M.available(3.0, M.W_MAX * 0.5)
check("drive lag, limit and speed curve", lag_ok and abs(cap - 1.5) < 1e-12 and M.available(3.0, M.W_MAX * 1.1) == 0
      and M.available(-3.0, M.W_MAX * 1.1) == -3.0,
      f"after one time constant {p.tm:.3f} N m (63% of {M.TAU_MAX:g}); at half top speed {cap:g} N m; braking not limited")

# 6. Holding torque: a steady torque balances gravity at asin(tau / m g L)
p = Plant(noise=False, theta=math.radians(10), c_pivot=1.0)
p.set("tau_sp", -2.0)
run(p, 20)
want = 180 - math.degrees(math.asin(2.0 / (M.M_NOM * M.G * M.L)))   # tau + m g L sin(theta) = 0, the stable (hanging) side
check("static balance under torque", abs(p.truth()["theta"] - want) < 0.05,
      f"falls from 10 deg and rests at {p.truth()['theta']:.3f} deg; theory 180 - asin(tau / m g L) = {want:.3f} deg")

# 7. A push: impulse F dt at the bob changes the speed by F L dt / (m L^2) at upright
p = Plant(noise=False, theta=0.0, c_pivot=0.0)
p.set("pulse", (10.0, 0.1))
run(p, 0.1)
dw = p.w
check("push impulse", abs(dw - 10.0 * 0.1 / (M.M_NOM * M.L)) < 0.03, f"speed after a 10 N, 0.1 s push: {dw:.4f} rad/s, theory 1.0 (plus a little gravity)")
run(p, 0.5)
check("a push ends by itself", p.push_force() == 0.0 and p.pulses == [])

# 8. Encoder quantisation and speed filter
p = Plant(noise=False, theta=math.radians(90), c_pivot=0.0)
run(p, 0.3)
step = 360 / COUNTS
q_ok = abs(p.measurements()["ZT401"] - p.truth()["theta"]) <= step / 2 + 1e-9
sp_err = abs(p.measurements()["ST401"] - p.truth()["omega"])
check("encoder resolution and speed reading", q_ok and sp_err < 0.03 * abs(p.truth()["omega"]) + 3,
      f"angle within half a count ({step / 2:.3f} deg); speed {p.measurements()['ST401']:.1f} against true {p.truth()['omega']:.1f} deg/s")

# 9. Step size: 1 ms against 0.25 ms substeps
a = Plant(noise=False, theta=math.radians(150), c_pivot=0.01)
b = Plant(noise=False, theta=math.radians(150), c_pivot=0.01)
a.set("tau_sp", 1.0); b.set("tau_sp", 1.0)
run(a, 5)
for _ in range(20000):
    b.th, b.w, b.tm = M.rk4(b.th, b.w, b.tm, M.H / 4, b.tau_sp, 0.0, b.m_bob, b.c_pivot)
check("step-size independence (1 ms vs 0.25 ms)", abs(a.th - b.th) < 1e-6, f"angle difference {abs(a.th - b.th):.2e} rad after 5 s")

# 10. Same seed, same run (torque reading noise)
x, y = Plant(seed=4), Plant(seed=4)
run(x, 1); run(y, 1)
check("same seed, same run", x.measurements() == y.measurements())

# 11. Extreme inputs stay finite and the speed stays bounded
worst, bad = 0.0, 0
for tau in (-3, 3):
    for F in (-5, 5):
        for m in (0.25, 4):
            for c in (0, 1):
                p = Plant(noise=False, m_bob=m, c_pivot=c, F_side=F, tau_sp=tau)
                run(p, 20)
                v = list(p.truth().values()) + list(p.measurements().values())
                bad += not all(math.isfinite(z) for z in v)
                worst = max(worst, abs(p.w))
check("extreme inputs (16 corners, 20 s each)", bad == 0 and worst < M.W_MAX + 25, f"{bad} failed; fastest {worst:.1f} rad/s")

# 12. Controllable near upright, and fast enough to step a thousand times a second
A, B = M.linearised(True)
ctrb = [[B[0][0], A[0][0] * B[0][0] + A[0][1] * B[1][0]], [B[1][0], A[1][0] * B[0][0] + A[1][1] * B[1][0]]]
det = ctrb[0][0] * ctrb[1][1] - ctrb[0][1] * ctrb[1][0]
p = Plant()
t0 = time.perf_counter()
run(p, 10)
wall = time.perf_counter() - t0
check("controllable at upright; real time with room to spare", abs(det) > 1e-9 and wall < 2.0,
      f"controllability rank 2; 10 s of plant in {wall:.3f} s of computer time")

print(f"\n{sum(results)} of {len(results)} checks pass")
sys.exit(0 if all(results) else 1)
