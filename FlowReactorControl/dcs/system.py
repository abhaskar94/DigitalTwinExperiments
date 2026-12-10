"""Control-system layer around the plant: clock, operator inputs, alarms, historian. No control."""
import math
import threading
import time
from collections import deque

from sim import plant as plant_mod
from sim.plant import Plant

DEFAULTS = {"pump_sp": 53.5, "bath_sp": 130.0, "CA0": 5.1, "Tin": 25.0, "act": 1.0}
SPEEDS = (1, 10, 60, 300)
HIST_EVERY_S = 2.0
HIST_ROWS = 60000                    # about 33 h of plant time at 2 s
SHORT = {"pump_sp": "Flow SP", "bath_sp": "Bath SP", "CA0": "Feed A", "Tin": "Feed T", "act": "Activity"}

# Operator-writable values: (label, unit, low, high)
WRITABLE = {
    "pump_sp": ("Feed pump flow setpoint", "mL/min", 0.0, plant_mod.PUMP_MAX),
    "bath_sp": ("Bath temperature setpoint", "°C", plant_mod.BATH_MIN, plant_mod.BATH_MAX),
    "CA0": ("Feed concentration of A", "mol/L", 0.0, 8.0),
    "Tin": ("Feed temperature", "°C", 0.0, 60.0),
    "act": ("Reagent activity", "×", 0.3, 2.0),
}

# Critical quality attributes at the outlet, read by the FTIR analyser AT-101
CQAS = [
    {"key": "B", "tag": "AT-101B", "name": "Product B (assay)", "unit": "mol/L", "lo": 1.38, "hi": None, "target": 1.43},
    {"key": "A", "tag": "AT-101A", "name": "Residual A (starting material)", "unit": "mol/L", "lo": None, "hi": 1.60, "target": None},
    {"key": "C", "tag": "AT-101C", "name": "Impurity C (over-reaction)", "unit": "mol/L", "lo": None, "hi": 1.40, "target": None},
    {"key": "D", "tag": "AT-101D", "name": "Impurity D (dimer)", "unit": "mol/L", "lo": None, "hi": 0.60, "target": None},
]
NEAR = 0.03          # "near limit" band, fraction of the limit
TT102_HIGH = 145.0

HIST_COLS = ["t", "pump_sp", "bath_sp", "CA0", "Tin", "act", "flow", "bath", "T_out_meas",
             "A_meas", "B_meas", "C_meas", "D_meas", "A_true", "B_true", "C_true", "D_true", "T_out_true", "T_max"]


class System:
    def __init__(self, seed=0):
        self.lock = threading.RLock()
        self.seed = seed
        self.speed = 1
        self.paused = False
        self.events = []             # scheduled disturbance changes: (t, field, value, note)
        self.message = ""
        self._reset_plant()
        self._stop = False
        self._wall_rate = 0.0
        self.thread = threading.Thread(target=self._run, daemon=True)

    # ---- lifecycle ----------------------------------------------------
    def _reset_plant(self):
        self.plant = Plant(seed=self.seed, **DEFAULTS)
        self.hist = deque(maxlen=HIST_ROWS)
        self.alarms = {}             # id -> {id, text, severity, since, acked}
        self.events = []
        self.log = []                # (t, text): operator writes and scenario steps, drawn on the trends
        self._next_hist = 0.0
        self._meas = self.plant.measurements()
        self._record()

    def start(self):
        self.thread.start()

    def _run(self):
        owed = 0.0
        last = time.perf_counter()
        while not self._stop:
            time.sleep(0.05)
            now = time.perf_counter()
            wall = now - last
            last = now
            with self.lock:
                if self.paused:
                    owed = 0.0
                    continue
                owed = min(owed + wall * self.speed, 600.0)
                steps = int(owed)
                owed -= steps
                for _ in range(steps):
                    self._apply_events()
                    self.plant.step(1.0)
                    if self.plant.t >= self._next_hist:
                        self._meas = self.plant.measurements()
                        self._record()
                        self._update_alarms()
                if steps:
                    self._meas = self.plant.measurements()

    # ---- operator actions ---------------------------------------------
    def write(self, field, value):
        if field not in WRITABLE:
            raise ValueError(f"{field} can't be written")
        label, unit, lo, hi = WRITABLE[field]
        try:
            v = float(value)
        except (TypeError, ValueError):
            raise ValueError(f"Enter a number for {label.lower()}")
        if not math.isfinite(v) or v < lo or v > hi:
            raise ValueError(f"{label} must be between {lo:g} and {hi:g} {unit}")
        with self.lock:
            old = getattr(self.plant, field)
            if field in ("pump_sp", "bath_sp"):
                self.plant.set_inputs(**{field: v})
            else:
                self.plant.set_disturbances(**{field: v})
            self.log.append((self.plant.t, f"{SHORT[field]} {old:g} → {v:g}"))
        return v

    def set_speed(self, speed):
        if int(speed) not in SPEEDS:
            raise ValueError(f"Speed must be one of {SPEEDS}")
        with self.lock:
            self.speed = int(speed)

    def set_paused(self, paused):
        with self.lock:
            self.paused = bool(paused)

    def reset(self):
        with self.lock:
            self._reset_plant()

    def run_scenario(self, name):
        with self.lock:
            t = self.plant.t
            if name == "feed_dip":
                base = self.plant.CA0
                self.events += [(t, "CA0", round(base * 0.94, 3), "Feed dip starts (−6%)"),
                                (t + 7200, "CA0", base, "Feed dip ends")]
            elif name == "activity_drift":
                base = self.plant.act
                self.log.append((t, "Reagent activity drift starts"))
                for k in range(1, 61):
                    self.events.append((t + 60 * k, "act", round(base * (1 - 0.10 * k / 60), 4),
                                        "Reagent activity drifting down" if k < 60 else "Reagent activity drift ends (−10%)"))
            elif name == "cancel":
                self.events = []
            else:
                raise ValueError("Unknown scenario")
            self.events.sort(key=lambda e: e[0])

    def acknowledge(self, alarm_id=None):
        with self.lock:
            for a in self.alarms.values():
                if alarm_id is None or a["id"] == alarm_id:
                    a["acked"] = True

    # ---- internals ----------------------------------------------------
    def _apply_events(self):
        while self.events and self.events[0][0] <= self.plant.t:
            _, field, value, note = self.events.pop(0)
            self.plant.set_disturbances(**{field: value})
            self.message = note
            if "drifting" not in note:
                self.log.append((self.plant.t, note))

    def _record(self):
        p, m, tr = self.plant, self._meas, self.plant.truth()
        self.hist.append((p.t, p.pump_sp, p.bath_sp, p.CA0, p.Tin, p.act, m["FT101_flow"], m["TT101_bath"],
                          m["TT102_outlet"], m["AT101_A"], m["AT101_B"], m["AT101_C"], m["AT101_D"],
                          tr["A"], tr["B"], tr["C"], tr["D"], tr["T_out"], tr["T_max"]))
        self._next_hist = p.t + HIST_EVERY_S

    def _cqa_status(self, c, v):
        if c["lo"] is not None and v < c["lo"]:
            return "out"
        if c["hi"] is not None and v > c["hi"]:
            return "out"
        if c["lo"] is not None and v < c["lo"] * (1 + NEAR):
            return "near"
        if c["hi"] is not None and v > c["hi"] * (1 - NEAR):
            return "near"
        return "ok"

    def _update_alarms(self):
        m = self._meas
        active = {}
        for c in CQAS:
            v = m["AT101_" + c["key"]]
            if self._cqa_status(c, v) == "out":
                side = "low" if c["lo"] is not None and v < c["lo"] else "high"
                lim = c["lo"] if side == "low" else c["hi"]
                active[f"{c['tag']}-{side}"] = (f"{c['name']} {side}: {v:.3f} {c['unit']} (limit {lim:g})", "high")
        if m["TT102_outlet"] > TT102_HIGH:
            active["TT-102-high"] = (f"Reactor outlet temperature high: {m['TT102_outlet']:.1f} °C (limit {TT102_HIGH:g})", "high")
        if m["FT101_flow"] < 1.0:
            active["FT-101-low"] = ("Feed pump stopped: no flow through the reactor", "low")
        for k in list(self.alarms):
            if k not in active:
                del self.alarms[k]
        for k, (text, sev) in active.items():
            if k in self.alarms:
                self.alarms[k]["text"] = text
            else:
                self.alarms[k] = {"id": k, "text": text, "severity": sev, "since": self.plant.t, "acked": False}

    # ---- what the screens read ----------------------------------------
    def snapshot(self, spark_window=1800, spark_points=120):
        with self.lock:
            p, m, tr = self.plant, self._meas, self.plant.truth()
            rows = [r for r in self.hist if r[0] >= p.t - spark_window]
            step = max(1, math.ceil(len(rows) / spark_points))
            rows = rows[::step]
            idx = {c: i for i, c in enumerate(HIST_COLS)}
            cqas = []
            for c in CQAS:
                v = m["AT101_" + c["key"]]
                cqas.append({**c, "value": v, "true": tr[c["key"]], "status": self._cqa_status(c, v),
                             "spark": [round(r[idx[c["key"] + "_meas"]], 4) for r in rows],
                             "spark_t": [round(r[0], 1) for r in rows]})
            nxt = self.events[0] if self.events else None
            return {
                "t": p.t, "speed": self.speed, "speeds": SPEEDS, "paused": self.paused, "mode": "local",
                "inputs": {"pump_sp": p.pump_sp, "bath_sp": p.bath_sp, "CA0": p.CA0, "Tin": p.Tin, "act": p.act},
                "limits": {k: {"label": v[0], "unit": v[1], "lo": v[2], "hi": v[3]} for k, v in WRITABLE.items()},
                "meas": m, "truth": tr, "cqas": cqas,
                "alarms": sorted(self.alarms.values(), key=lambda a: a["since"]),
                "message": self.message,
                "next_event": {"t": nxt[0], "note": nxt[3]} if nxt else None,
                "events_pending": len(self.events),
                "ftir_delay_s": (plant_mod.FTIR_LINE_ML / p.flow * 60) if p.flow > 0.1 else None,
                "residence_s": (100.0 / p.flow * 60) if p.flow > 0.1 else None,
                "collected_ml": p.vol_out,
                # model view along the coil, cell 1 (inlet) to cell 10 (outlet)
                "profile": {k: [round(float(v), 4) for v in p.x[:, i]] for i, k in enumerate(("A", "B", "C", "D", "T"))},
            }

    def history(self, window=3600, max_points=1500):
        with self.lock:
            t_end = self.plant.t
            rows = [r for r in self.hist if window <= 0 or r[0] >= t_end - window]
            log = [e for e in self.log if window <= 0 or e[0] >= t_end - window]
        step = max(1, math.ceil(len(rows) / max_points))
        rows = rows[::step]
        return {"cols": HIST_COLS, "t_end": t_end, "events": log,
                "data": {c: [round(r[i], 5) for r in rows] for i, c in enumerate(HIST_COLS)}}
