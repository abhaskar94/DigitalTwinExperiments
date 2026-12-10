"""The plant: coil reactor plus its equipment, sensors and disturbances. No control.

Inputs are setpoints of real equipment:
  pump_sp   feed pump flow setpoint, mL/min (0-150)
  bath_sp   thermostat bath temperature setpoint, degC (20-150)
Disturbances:
  CA0       feed concentration of A from the upstream step, mol/L
  Tin       feed temperature, degC
  act       reagent activity, multiplier on the A -> B rate constant
Time inside the plant is in seconds; the model's rate equations use hours.
"""
import math
from collections import deque

import numpy as np

from . import model

PUMP_MAX, BATH_MIN, BATH_MAX = 150.0, 20.0, 150.0
PUMP_TAU_S = 3.0                 # pump flow lag
BATH_TAU_S = 60.0                # thermostat bath lag
BATH_HEAT_K_PER_S = 3.0 / 60     # heating rate limit, 3 K/min
BATH_COOL_K_PER_S = 1.5 / 60     # cooling rate limit, 1.5 K/min
TC_TAU_S = 5.0                   # outlet thermocouple lag
FTIR_LINE_ML = 5.0               # outlet line + back-pressure regulator to FTIR cell
FTIR_SCAN_S = 15.0               # FTIR spectrum interval
FTIR_NOISE_REL, FTIR_NOISE_ABS = 0.005, 0.002
TC_NOISE, BATH_NOISE, FLOW_NOISE_REL = 0.05, 0.02, 0.002
MAX_SUBSTEP_S = 1.0


def ml_min_to_l_h(f):
    return f * 0.06


class Plant:
    def __init__(self, pump_sp=53.5, bath_sp=130.0, CA0=5.1, Tin=25.0, act=1.0, seed=0, noise=True):
        self.pump_sp, self.bath_sp = float(pump_sp), float(bath_sp)
        self.CA0, self.Tin, self.act = float(CA0), float(Tin), float(act)
        self.rng = np.random.default_rng(seed)
        self.noise = noise
        self.t = 0.0
        self.flow = self.pump_sp                      # actual pump flow, mL/min
        self.bath = self.bath_sp                      # actual bath temperature
        self.x = model.steady_state(ml_min_to_l_h(self.flow), self.bath, self.CA0, self.Tin, self.act)
        self.tc = self.x[-1, 4]                        # thermocouple reading state
        self.vol_out = 0.0                             # cumulative volume through the outlet, mL
        self._outlet_log = deque([(-1e9, self.x[-1, :4].copy())])   # (cumulative mL, [A,B,C,D])
        self._next_scan = 0.0
        self.ftir = self._read_ftir()
        self.substeps_used = 0

    # ---- inputs -------------------------------------------------------
    def set_inputs(self, pump_sp=None, bath_sp=None):
        if pump_sp is not None:
            self.pump_sp = min(PUMP_MAX, max(0.0, float(pump_sp)))
        if bath_sp is not None:
            self.bath_sp = min(BATH_MAX, max(BATH_MIN, float(bath_sp)))

    def set_disturbances(self, CA0=None, Tin=None, act=None):
        if CA0 is not None:
            self.CA0 = max(0.0, float(CA0))
        if Tin is not None:
            self.Tin = float(Tin)
        if act is not None:
            self.act = max(0.0, float(act))

    # ---- simulation ---------------------------------------------------
    def _stiffness(self, F_lh):
        """Largest rate (1/h) in the model, used to pick a stable substep."""
        q = F_lh / (model.V_REACTOR / model.N_CELLS)
        T = self.x[:, 4]
        k1, k2, k3 = model.rates(T, self.act)
        chem = np.max(k1 + k2 + 4 * k3 * np.maximum(self.x[:, 0], 0))
        return q + chem + model.UA_PER_L / (model.RHO * model.CP)

    def step(self, dt=1.0):
        """Advance the plant by dt seconds."""
        if dt <= 0:
            return
        # substeps: at most 1 s, and short enough for RK4 to be stable (largest rate x step <= 1)
        lam = self._stiffness(ml_min_to_l_h(max(self.flow, self.pump_sp)))
        n = max(1, math.ceil(dt / MAX_SUBSTEP_S), math.ceil(lam * dt / 3600.0))
        hs = dt / n
        for _ in range(n):
            # equipment moves toward its setpoint over the substep (exact for the lag) ...
            f0, b0 = self.flow, self.bath
            self.flow += (self.pump_sp - self.flow) * (1 - math.exp(-hs / PUMP_TAU_S))
            want = (self.bath_sp - self.bath) * (1 - math.exp(-hs / BATH_TAU_S))
            self.bath += min(BATH_HEAT_K_PER_S * hs, max(-BATH_COOL_K_PER_S * hs, want))
            # ... and the reactor sees the substep's midpoint values (second-order coupling)
            F = ml_min_to_l_h(0.5 * (f0 + self.flow))
            self.x = model.rk4(self.x, hs / 3600.0, F, 0.5 * (b0 + self.bath), self.CA0, self.Tin, self.act)
        self.substeps_used = n
        if not np.all(np.isfinite(self.x)):
            raise FloatingPointError(f"plant state is not finite at t={self.t:.1f} s")
        self.x[:, :4] = np.maximum(self.x[:, :4], 0.0)
        self.t += dt
        # outlet record for the FTIR transport delay (by volume, so it holds when the pump stops)
        self.vol_out += self.flow * dt / 60.0
        self._outlet_log.append((self.vol_out, self.x[-1, :4].copy()))
        while len(self._outlet_log) > 2 and self._outlet_log[1][0] < self.vol_out - FTIR_LINE_ML - 1.0:
            self._outlet_log.popleft()
        # sensors
        self.tc += (self.x[-1, 4] - self.tc) * (1 - math.exp(-dt / TC_TAU_S))
        if self.t >= self._next_scan:
            self.ftir = self._read_ftir()
            self._next_scan = self.t + FTIR_SCAN_S

    def _read_ftir(self):
        target = self.vol_out - FTIR_LINE_ML
        sample = self._outlet_log[0][1]
        for v, c in self._outlet_log:
            if v <= target:
                sample = c
            else:
                break
        out = sample.copy()
        if self.noise:
            out = out + self.rng.normal(0, 1, 4) * (FTIR_NOISE_REL * np.abs(out) + FTIR_NOISE_ABS)
        return np.maximum(out, 0.0)

    # ---- what the instruments show -----------------------------------
    def measurements(self):
        n = self.noise
        r = self.rng
        return {
            "t": self.t,
            "FT101_flow": self.flow * (1 + (r.normal(0, FLOW_NOISE_REL) if n else 0)),
            "TT101_bath": self.bath + (r.normal(0, BATH_NOISE) if n else 0),
            "TT102_outlet": self.tc + (r.normal(0, TC_NOISE) if n else 0),
            "AT101_A": self.ftir[0], "AT101_B": self.ftir[1],
            "AT101_C": self.ftir[2], "AT101_D": self.ftir[3],
        }

    def truth(self):
        """The real outlet state, without sensor delay or noise."""
        A, B, C, D, T = self.x[-1]
        return {"A": A, "B": B, "C": C, "D": D, "T_out": T, "T_max": float(self.x[:, 4].max()),
                "flow": self.flow, "bath": self.bath}
