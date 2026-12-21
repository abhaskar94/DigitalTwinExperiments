"""The plant: the Newell and Lee evaporator plus its equipment, instruments and disturbances. No control.

Inputs are setpoints of real equipment:
  F2_sp    product flow setpoint, FIC-201 on product pump P-201, kg/min
  P100_sp  steam pressure setpoint, PIC-202 on the steam valve, kPa
  F200_sp  cooling water flow setpoint, FIC-203 on the condenser water valve, kg/min
Disturbances: F1 feed flow, X1 feed concentration, T1 feed temperature, T200 cooling water inlet temperature.
Time inside the plant is in seconds; the model's balances use minutes.
"""
import math
from collections import deque

import numpy as np

from . import model

# Equipment (this twin's own design; the source model takes F2, P100 and F200 as instant inputs)
F2_TAU_S = 10.0          # product pump and its flow loop
P100_TAU_S = 30.0        # steam valve, steam chest and pressure loop
P100_RATE = 30.0 / 60    # steam pressure moves at most 30 kPa/min
F200_TAU_S = 10.0        # cooling water valve and its flow loop
L2_MAX = 2.0             # separator height, m: above it the liquor overflows to the drain
L2_EMPTY = 1e-4          # m: below this the separator counts as empty
# Instruments (own design)
LT_TAU_S, PT_TAU_S, TT_TAU_S = 2.0, 2.0, 10.0
AT_DELAY_S = 60.0        # sample line from the product pump to the refractometer
AT_SCAN_S = 10.0         # new concentration reading every 10 s
NOISE = {"flow": 0.005, "level": 0.004, "press": 0.08, "temp": 0.05, "conc": 0.06}   # flow relative, others absolute
MAX_SUBSTEP_S = 1.0

MV_FIELDS = ("F2_sp", "P100_sp", "F200_sp")
DV_FIELDS = ("F1", "X1", "T1", "T200")
RANGES = {"F2_sp": (0.0, 5.0), "P100_sp": (100.0, 400.0), "F200_sp": (0.0, 400.0),
          "F1": (5.0, 15.0), "X1": (2.0, 8.0), "T1": (20.0, 60.0), "T200": (10.0, 40.0)}


def start_point(F2=model.NOMINAL["F2"], F200=model.NOMINAL["F200"], d=None):
    """The published operating point, with the steam pressure trimmed so the level holds still exactly."""
    N = model.NOMINAL
    d = d or (N["F1"], N["X1"], N["T1"], N["T200"], N["F3"])
    P100 = model.balanced_steam(F2, F200, d, N["L2"])
    x, _ = model.steady_state((F2, P100, F200), d, N["L2"])
    return P100, x


class Plant:
    def __init__(self, seed=0, noise=True, **kw):
        N = model.NOMINAL
        self.F1, self.X1, self.T1, self.T200 = (float(kw.get(k, N[k])) for k in DV_FIELDS)
        self.F3 = N["F3"]
        self.F2_sp = float(kw.get("F2_sp", N["F2"]))
        self.F200_sp = float(kw.get("F200_sp", N["F200"]))
        P100, x = start_point(self.F2_sp, self.F200_sp, self.d())
        self.P100_sp = float(kw.get("P100_sp", P100))
        self.x = x if "P100_sp" not in kw else model.steady_state(self.u_sp(), self.d(), N["L2"])[0]
        self.F2, self.P100, self.F200 = self.F2_sp, self.P100_sp, self.F200_sp     # actual equipment values
        self.F2_out = self.F2                                                       # product actually leaving
        self.rng = np.random.default_rng(seed)
        self.noise = noise
        self.t = 0.0
        self.state_note = ""
        a = self.alg()
        self.lt, self.pt, self.tt = self.x[0], self.x[2], a["T2"]
        self._x2_log = deque([(-1e9, self.x[1])])
        self._next_scan = 0.0
        self.at = self._read_at()

    # ---- inputs -------------------------------------------------------
    def d(self):
        return (self.F1, self.X1, self.T1, self.T200, self.F3)

    def u_sp(self):
        return (self.F2_sp, self.P100_sp, self.F200_sp)

    def inputs(self):
        return {k: getattr(self, k) for k in MV_FIELDS + DV_FIELDS}

    def set(self, field, value):
        lo, hi = RANGES[field]
        setattr(self, field, min(hi, max(lo, float(value))))

    def alg(self):
        return model.algebra(self.x, (self.F2, self.P100, self.F200), self.d())

    # ---- simulation ---------------------------------------------------
    def step(self, dt=1.0):
        """Advance the plant by dt seconds."""
        if dt <= 0:
            return
        n = max(1, math.ceil(dt / MAX_SUBSTEP_S))
        hs = dt / n
        for _ in range(n):
            u0 = np.array([self.F2, self.P100, self.F200])
            self.F2 += (self.F2_sp - self.F2) * (1 - math.exp(-hs / F2_TAU_S))
            want = (self.P100_sp - self.P100) * (1 - math.exp(-hs / P100_TAU_S))
            self.P100 += max(-P100_RATE * hs, min(P100_RATE * hs, want))
            self.F200 += (self.F200_sp - self.F200) * (1 - math.exp(-hs / F200_TAU_S))
            u = 0.5 * (u0 + np.array([self.F2, self.P100, self.F200]))
            if self.x[0] <= L2_EMPTY:                 # empty separator: the pump can take only what arrives
                a = model.algebra(self.x, tuple(u), self.d())
                u[0] = min(u[0], max(0.0, self.F1 - a["F4"]))
            self.F2_out = u[0]
            self.x = model.rk4(self.x, hs / 60.0, tuple(u), self.d())
            self.x[0] = min(max(self.x[0], 0.0), L2_MAX)   # overflow at the top, nothing below empty
            self.x[2] = max(self.x[2], 1.0)
        if not np.all(np.isfinite(self.x)):
            raise FloatingPointError(f"plant state is not finite at t={self.t:.1f} s")
        self.state_note = ("Separator empty: the product pump takes only what arrives" if self.x[0] <= L2_EMPTY
                           else "Separator full: liquor overflowing to the drain" if self.x[0] >= L2_MAX else "")
        self.t += dt
        self._x2_log.append((self.t, self.x[1]))
        while len(self._x2_log) > 2 and self._x2_log[1][0] < self.t - AT_DELAY_S - 5:
            self._x2_log.popleft()
        a = self.alg()
        self.lt += (self.x[0] - self.lt) * (1 - math.exp(-dt / LT_TAU_S))
        self.pt += (self.x[2] - self.pt) * (1 - math.exp(-dt / PT_TAU_S))
        self.tt += (a["T2"] - self.tt) * (1 - math.exp(-dt / TT_TAU_S))
        if self.t >= self._next_scan:
            self.at = self._read_at()
            self._next_scan = self.t + AT_SCAN_S

    def _read_at(self):
        target = self.t - AT_DELAY_S
        sample = self._x2_log[0][1]
        for t, v in self._x2_log:
            if t <= target:
                sample = v
            else:
                break
        return sample + (self.rng.normal(0, NOISE["conc"]) if self.noise else 0.0)

    # ---- what the instruments show -----------------------------------
    def measurements(self):
        r, n = self.rng, self.noise
        z = (lambda s: r.normal(0, s)) if n else (lambda s: 0.0)
        a = self.alg()
        f2 = self.F2_out
        return {
            "FT201": f2 * (1 + z(NOISE["flow"])),
            "PT203": self.P100 + z(NOISE["press"] * 2),
            "FT203": self.F200 * (1 + z(NOISE["flow"])),
            "LT201": self.lt + z(NOISE["level"]),
            "AT201": self.at,
            "PT202": self.pt + z(NOISE["press"]),
            "TT201": self.tt + z(NOISE["temp"]),
            "TT204": a["T201"] + z(NOISE["temp"]),
            "FT202": a["F100"] * (1 + z(NOISE["flow"])),
        }

    def truth(self):
        """The real process state, without instrument lags, delays or noise."""
        a = self.alg()
        return {"L2": self.x[0], "X2": self.x[1], "P2": self.x[2], "T2": a["T2"], "T3": a["T3"],
                "F4": a["F4"], "F5": a["F5"], "F100": a["F100"], "Q100": a["Q100"], "Q200": a["Q200"],
                "T100": a["T100"], "T201": a["T201"], "F2": self.F2_out,
                "P100": self.P100, "F200": self.F200}
