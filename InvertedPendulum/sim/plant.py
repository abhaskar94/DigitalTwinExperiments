"""The plant: the pendulum on its torque motor, with the drive and the encoder. No control.

Input (a setpoint of real equipment):
  tau_sp   drive torque setpoint, MC-401, N m (positive turns the bob to the right)
Disturbances, set on the screens: F_side, a steady horizontal force on the bob (N, positive to the right);
m_bob, the bob's mass (kg); c_pivot, the pivot's viscous damping (1/s). Pushes and gusts are short force pulses
scheduled by the scenarios; each ends by itself and adds to F_side.
Inside the plant, angles are radians; the screens and OPC UA show degrees. It starts hanging at rest.
"""
import math
import random

from . import model

# Instruments (this twin's own design)
COUNTS = 4096            # ZT-401 incremental encoder, counts per turn (0.088 deg per count)
SPEED_TAU_S = 0.01       # ST-401: speed from the encoder's count difference each millisecond, filtered over 10 ms
TORQUE_NOISE = 0.01      # MC-401 torque reading (from the motor current), N m standard deviation
TO_DEG = 180.0 / math.pi

MV_FIELDS = ("tau_sp",)
DV_FIELDS = ("F_side", "m_bob", "c_pivot")
RANGES = {"tau_sp": (-model.TAU_MAX, model.TAU_MAX), "F_side": (-5.0, 5.0), "m_bob": (0.25, 4.0), "c_pivot": (0.0, 1.0)}


class Plant:
    def __init__(self, seed=0, noise=True, theta=math.pi, omega=0.0, **kw):
        self.tau_sp = float(kw.get("tau_sp", 0.0))
        self.F_side = float(kw.get("F_side", 0.0))
        self.m_bob = float(kw.get("m_bob", model.M_NOM))
        self.c_pivot = float(kw.get("c_pivot", model.C_NOM))
        self.pulses = []                                               # (end time, force): pushes and gusts
        self.th, self.w, self.tm = float(theta), float(omega), 0.0     # th is not wrapped: the encoder counts turns
        self.rng = random.Random(seed)
        self.noise = noise
        self.t = 0.0
        self.state_note = ""
        self._place()

    def _place(self):
        """Instruments in step with the state (start, or the state set by a scenario)."""
        self.count = round(self.th / (2 * math.pi) * COUNTS)
        self.speed = self.w
        self.torque_read = self.tm

    def inputs(self):
        return {"tau_sp": self.tau_sp, "F_side": self.F_side, "m_bob": self.m_bob, "c_pivot": self.c_pivot}

    def push_force(self):
        return sum(f for end, f in self.pulses if end > self.t)

    def set(self, field, value):
        if field == "pulse":                       # (force N, duration s): a push or a gust that ends by itself
            f, dur = value
            self.pulses.append((self.t + float(dur), float(f)))
            return
        v = float(value)
        if field in RANGES:
            setattr(self, field, v)
        elif field == "theta_deg":                 # a scenario places the pendulum (at rest unless omega follows)
            self.th, self.w = v / TO_DEG, 0.0
            self._place()
        elif field == "omega_degs":
            self.w = v / TO_DEG
            self._place()
        else:
            raise ValueError(f"{field} is not a plant input")

    def step(self, dt=model.H):
        n = max(1, round(dt / model.H))
        h = dt / n
        self.pulses = [p for p in self.pulses if p[0] > self.t]
        F = self.F_side + self.push_force()
        for _ in range(n):
            self.th, self.w, self.tm = model.rk4(self.th, self.w, self.tm, h, self.tau_sp, F, self.m_bob, self.c_pivot)
            self.t += h
            self._sample(h)
        cmd = max(-model.TAU_MAX, min(model.TAU_MAX, self.tau_sp))
        self.state_note = ("Drive torque limited: the motor is near its top speed"
                           if abs(model.available(cmd, self.w)) < abs(cmd) - 1e-9 else "")

    def _sample(self, h):
        """The encoder and the drive, once a millisecond."""
        c = round(self.th / (2 * math.pi) * COUNTS)
        raw = (c - self.count) * (2 * math.pi / COUNTS) / h
        self.count = c
        self.speed += (raw - self.speed) * min(1.0, h / SPEED_TAU_S)
        self.torque_read = self.tm + (self.rng.gauss(0.0, TORQUE_NOISE) if self.noise else 0.0)

    def measurements(self):
        return {"ZT401": model.wrap(self.count * 2 * math.pi / COUNTS) * TO_DEG,
                "ST401": self.speed * TO_DEG,
                "TQ401": self.torque_read}

    def truth(self):
        return {"theta": model.wrap(self.th) * TO_DEG, "omega": self.w * TO_DEG, "tau": self.tm,
                "E": model.energy(self.th, self.w, self.m_bob), "F": self.F_side + self.push_force()}
