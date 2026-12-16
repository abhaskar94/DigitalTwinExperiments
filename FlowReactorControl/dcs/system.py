"""The simulation around the plant: clock, inputs, scenarios, OPC UA access, historian. No control."""
import math
import threading
import time
import traceback
from collections import deque

from sim import plant as plant_mod
from sim.plant import Plant

DEFAULTS = {"pump_sp": 53.5, "bath_sp": 130.0, "CA0": 5.1, "Tin": 25.0, "act": 1.0}
SPEEDS = (1, 10, 60, 300)
HIST_EVERY_S = 2.0
HIST_ROWS = 60000                    # about 33 h of plant time at 2 s
LOG_ROWS = 20000                     # setpoint changes and notes kept for the trends (oldest dropped)
SHORT = {"pump_sp": "Flow SP", "bath_sp": "Bath SP", "CA0": "Feed A", "Tin": "Feed T", "act": "Activity"}

# Operator-writable values: (label, unit, low, high)
WRITABLE = {
    "pump_sp": ("Feed pump flow setpoint", "mL/min", 0.0, plant_mod.PUMP_MAX),
    "bath_sp": ("Bath temperature setpoint", "°C", plant_mod.BATH_MIN, plant_mod.BATH_MAX),
    "CA0": ("Feed concentration of A", "mol/L", 0.0, 8.0),
    "Tin": ("Feed temperature", "°C", 0.0, 60.0),
    "act": ("Reagent activity", "×", 0.3, 2.0),
}

# What the FTIR analyser AT-101 reads at the outlet
ANALYTES = [
    {"key": "B", "tag": "AT-101B", "name": "Product B", "unit": "mol/L"},
    {"key": "A", "tag": "AT-101A", "name": "Residual A (starting material)", "unit": "mol/L"},
    {"key": "C", "tag": "AT-101C", "name": "Impurity C (over-reaction)", "unit": "mol/L"},
    {"key": "D", "tag": "AT-101D", "name": "Impurity D (dimer)", "unit": "mol/L"},
]

WATCHDOG_S = 15.0     # Remote falls back to Local when a client that was heartbeating stops for this long (wall seconds)
SP_FIELDS = ("pump_sp", "bath_sp")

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
        self.mode = "local"          # local: only the HMI writes the setpoints; remote: an OPC UA client does
        self.mode_note = ""
        self.client = {"name": "", "hb": None, "closed_loop": False}
        self.opcua_endpoint = None
        self.opcua_secure = False
        self.opcua_connections = 0   # open OPC UA connections, set by the OPC UA server
        self.hold_here = False       # True: the operator keeps the setpoints; a connecting client only reads
        self.on_disconnect = None    # set by the OPC UA server: closes every client connection
        self._reset_plant()
        self._stop = False
        self._wall_rate = 0.0
        self.thread = threading.Thread(target=self._run, daemon=True)

    # ---- lifecycle ----------------------------------------------------
    def _reset_plant(self):
        self.plant = Plant(seed=self.seed, **DEFAULTS)
        self.epoch0 = float(math.floor(time.time()))   # plant clock: wall time at reset, then runs at sim speed
        self.hist = deque(maxlen=HIST_ROWS)
        self.events = []
        self.log = deque(maxlen=LOG_ROWS)   # (t, text): operator writes and scenario steps, drawn on the trends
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
                self._watchdog()
                if self.paused:
                    owed = 0.0
                    continue
                owed = min(owed + wall * self.speed, 600.0)
                steps = int(owed)
                owed -= steps
                try:
                    for _ in range(steps):
                        self._apply_events()
                        self.plant.step(1.0)
                        if self.plant.t >= self._next_hist:
                            self._meas = self.plant.measurements()
                            self._record()
                    if steps:
                        self._meas = self.plant.measurements()
                except Exception as e:
                    # the plant must keep running unattended: restart it from the starting steady state
                    traceback.print_exc()
                    self._reset_plant()
                    self.message = f"The simulation failed ({e}) and restarted from the starting steady state."
                    self.log.append((self.plant.t, "Simulation restarted after an error"))
                    owed = 0.0

    # ---- operator actions ---------------------------------------------
    def write(self, field, value, source="hmi"):
        """source: "hmi" (the operator) or "opcua" (an external client: setpoints only, and only in Remote)."""
        if field not in WRITABLE:
            raise ValueError(f"{field} can't be written")
        if source == "opcua" and field not in SP_FIELDS:
            raise PermissionError(f"{WRITABLE[field][0]} is set on the HMI only")
        label, unit, lo, hi = WRITABLE[field]
        try:
            v = float(value)
        except (TypeError, ValueError):
            raise ValueError(f"Enter a number for {label.lower()}")
        if not math.isfinite(v) or v < lo or v > hi:
            raise ValueError(f"{label} must be between {lo:g} and {hi:g} {unit}")
        with self.lock:
            if field in SP_FIELDS and source == "opcua" and self.mode != "remote":
                raise PermissionError("The setpoints are set on the simulation's screen (Local)")
            if field in SP_FIELDS and source == "hmi" and self.mode == "remote":
                who = self.client["name"] or "an OPC UA client"
                raise ValueError(f"{who} sets the pump and bath setpoints. Disconnect the client to set them here.")
            old = getattr(self.plant, field)
            if field in ("pump_sp", "bath_sp"):
                self.plant.set_inputs(**{field: v})
            else:
                self.plant.set_disturbances(**{field: v})
            by = f" ({self.client['name'] or 'OPC UA'})" if source == "opcua" else ""
            self.log.append((self.plant.t, f"{SHORT[field]} {old:g} → {v:g}{by}"))
        return v

    # ---- Local / Remote -----------------------------------------------
    # Who sets the pump and bath setpoints. A client that connects and heartbeats takes them (mode "remote"),
    # unless the operator keeps them here. The operator can always take them back: the client is disconnected and,
    # when it reconnects, it can only read until the operator lets a client take them again.
    def set_mode(self, mode):
        """Kept for the API: "local" = take the setpoints back here, "remote" = let a client take them."""
        if mode not in ("local", "remote"):
            raise ValueError("Mode must be local or remote")
        if mode == "local":
            self.take_back()
        else:
            self.release()

    def take_back(self):
        """The operator takes the setpoints: any OPC UA client is disconnected and may then only read."""
        with self.lock:
            who = self.client["name"] or "The OPC UA client"
            had = self.mode == "remote"
            self.mode, self.hold_here = "local", True
            self.client.update(hb=None, closed_loop=False)
            self.mode_note = f"{who} was disconnected." if had else ""
            self.log.append((self.plant.t, f"{who} disconnected: setpoints set here" if had else "Setpoints kept here"))
            drop = self.on_disconnect if had else None
        if drop:
            drop()

    def release(self):
        """Let a client take the setpoints: the next client heartbeat hands them over."""
        with self.lock:
            if self.hold_here:
                self.hold_here = False
                self.mode_note = ""
                self.log.append((self.plant.t, "A client may take the setpoints"))
            if self.client_active():
                self._hand_to_client()

    def _hand_to_client(self):
        if self.mode != "remote":
            self.mode, self.mode_note = "remote", ""
            self.log.append((self.plant.t, f"{self.client['name'] or 'OPC UA client'} took the setpoints"))

    def client_update(self, name=None, heartbeat=False, closed_loop=None):
        with self.lock:
            if name is not None:
                self.client["name"] = str(name)[:60]
            if heartbeat:
                self.client["hb"] = time.monotonic()
                if self.mode == "local" and not self.hold_here:
                    self._hand_to_client()
            if closed_loop is not None:
                self.client["closed_loop"] = bool(closed_loop)

    def client_active(self):
        hb = self.client["hb"]
        return hb is not None and time.monotonic() - hb < WATCHDOG_S

    def _watchdog(self):
        if self.mode == "remote" and self.client["hb"] is not None and not self.client_active():
            who = self.client["name"] or "The OPC UA client"
            self.mode = "local"
            self.client["hb"] = None
            self.client["closed_loop"] = False
            self.mode_note = f"{who} stopped responding, so the setpoints came back here. They stay where they were."
            self.log.append((self.plant.t, f"{who} lost: setpoints set here"))

    def remote_state(self):
        active = self.client_active()
        return {"client": self.client["name"], "active": active,
                "closed_loop": bool(self.mode == "remote" and active and self.client["closed_loop"]),
                "note": self.mode_note, "endpoint": self.opcua_endpoint, "secure": self.opcua_secure,
                "hold_here": self.hold_here, "connections": self.opcua_connections}

    def opc_values(self):
        """Everything the OPC UA server publishes, read under the lock in one go."""
        with self.lock:
            p, m, tr = self.plant, self._meas, self.plant.truth()
            return {"t": p.t, "epoch0": self.epoch0, "speed": self.speed, "paused": self.paused, "mode": self.mode,
                    "inputs": {"pump_sp": p.pump_sp, "bath_sp": p.bath_sp, "CA0": p.CA0, "Tin": p.Tin, "act": p.act},
                    "meas": dict(m), "truth": dict(tr), "client_active": self.client_active(),
                    "connections": self.opcua_connections,
                    "closed_loop": self.remote_state()["closed_loop"]}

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

    # ---- what the screens read ----------------------------------------
    def snapshot(self, spark_window=1800, spark_points=120):
        with self.lock:
            p, m, tr = self.plant, self._meas, self.plant.truth()
            rows = []
            for r in reversed(self.hist):          # newest first, stop at the window's start
                if r[0] < p.t - spark_window:
                    break
                rows.append(r)
            rows.reverse()
            step = max(1, math.ceil(len(rows) / spark_points))
            rows = rows[::step]
            idx = {c: i for i, c in enumerate(HIST_COLS)}
            analyser = []
            for c in ANALYTES:
                analyser.append({**c, "value": m["AT101_" + c["key"]], "true": tr[c["key"]],
                                 "spark": [round(r[idx[c["key"] + "_meas"]], 4) for r in rows],
                                 "spark_t": [round(r[0], 1) for r in rows]})
            nxt = self.events[0] if self.events else None
            return {
                "t": p.t, "epoch0": self.epoch0, "speed": self.speed, "speeds": SPEEDS, "paused": self.paused, "mode": self.mode, "remote": self.remote_state(),
                "inputs": {"pump_sp": p.pump_sp, "bath_sp": p.bath_sp, "CA0": p.CA0, "Tin": p.Tin, "act": p.act},
                "limits": {k: {"label": v[0], "unit": v[1], "lo": v[2], "hi": v[3]} for k, v in WRITABLE.items()},
                "meas": m, "truth": tr, "analyser": analyser,
                "message": self.message,
                "next_event": {"t": nxt[0], "note": nxt[3]} if nxt else None,
                "events_pending": len(self.events),
                "ftir_delay_s": (plant_mod.FTIR_LINE_ML / p.flow * 60) if p.flow > 0.1 else None,
                "residence_s": (100.0 / p.flow * 60) if p.flow > 0.1 else None,
                "collected_ml": p.vol_out,
                # model view along the coil, cell 1 (inlet) to cell 10 (outlet)
                "profile": {k: [round(float(v), 4) for v in p.x[:, i]] for i, k in enumerate(("A", "B", "C", "D", "T"))},
            }

    def history(self, window=3600, max_points=1500, end=None):
        """Rows in [end - window, end]; end defaults to now (live), window 0 means everything."""
        with self.lock:
            t_end = self.plant.t
            t_first = self.hist[0][0] if self.hist else 0.0
            hi = t_end if end is None else min(float(end), t_end)
            lo = -1e18 if window <= 0 else hi - window
            rows = [r for r in self.hist if lo <= r[0] <= hi]
            log = [e for e in self.log if lo <= e[0] <= hi]
        step = max(1, math.ceil(len(rows) / max_points)) if max_points else 1
        rows = rows[::step]
        return {"cols": HIST_COLS, "t_end": t_end, "view_end": hi, "t_first": t_first, "epoch0": self.epoch0, "every_s": HIST_EVERY_S * step, "events": log,
                "data": {c: [round(r[i], 5) for r in rows] for i, c in enumerate(HIST_COLS)}}
