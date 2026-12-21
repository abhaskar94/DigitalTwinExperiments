"""The simulation around the plant: clock, inputs, scenarios, OPC UA access, historian. No control.

Generic: everything about the process comes from sim/spec.py and the Plant class (inputs(), set(), step(),
measurements(), truth()).
"""
import math
import sys
import threading
import time
import traceback
from collections import deque

from sim import spec as S
from sim.plant import Plant

# Timing, from the spec's TIMING (defaults suit a process with time constants of minutes)
_T = getattr(S, "TIMING", {})
SPEEDS = tuple(_T.get("speeds", (1, 10, 60, 300)))   # times real time; below 1 is slow motion
STEP_S = float(_T.get("step_s", 1.0))                # plant seconds per Plant.step() call
HIST_EVERY_S = float(_T.get("hist_every_s", 2.0))    # historian sample interval, plant seconds
HIST_ROWS = int(_T.get("hist_rows", 60000))          # about 33 h of plant time at 2 s
LOOP_S = float(_T.get("loop_s", 0.05))               # how often the clock thread wakes, wall seconds
MAX_OWED_S = float(_T.get("max_owed_s", 600.0))      # plant time it may catch up in one go; more is dropped
SPARK_S = float(_T.get("spark_window_s", 1800))      # overview sparklines, plant seconds
STREAM_S = float(_T.get("stream_s", 0.5))            # screens' live stream interval, wall seconds
OPCUA_PUBLISH_S = float(_T.get("opcua_publish_s", 0.5))   # OPC UA values refreshed this often, wall seconds
LOG_ROWS = 20000                     # setpoint changes and notes kept for the trends (oldest dropped)
WATCHDOG_S = 15.0     # Remote falls back to Local when a client that was heartbeating stops for this long (wall seconds)

ITEMS = {i["field"]: i for i in S.MVS + S.DVS}        # every value the operator can write
SP_FIELDS = tuple(i["field"] for i in S.MVS)          # the ones an OPC UA client may write, in Remote
TRUTH_KEYS = list(dict.fromkeys([m["truth"] for m in S.MEAS] + [t["key"] for t in S.TRUTH_EXTRA]))
HIST_COLS = (["t"] + [i["field"] for i in S.MVS + S.DVS] + [m["key"] for m in S.MEAS]
             + ["true_" + k for k in TRUTH_KEYS])


def fine_timer():
    """On Windows, ask for 1 ms timer resolution if this twin's clock, OPC UA refresh or screen stream is faster than
    Windows' default 15.6 ms tick: asyncio's sleeps (unlike time.sleep) otherwise wake only on that tick, so a
    10 ms OPC UA refresh would really be 16 ms. Slow twins leave the timer alone. No effect on other systems."""
    if sys.platform != "win32" or min(LOOP_S, OPCUA_PUBLISH_S, STREAM_S) >= 0.0156:
        return False
    import ctypes
    return ctypes.windll.winmm.timeBeginPeriod(1) == 0


class System:
    def __init__(self, seed=0):
        self.lock = threading.RLock()
        self.seed = seed
        self.speed = SPEEDS[0] if 1 not in SPEEDS else 1
        self.paused = False
        self.events = []             # scheduled disturbance changes: (t, field, value, note)
        self.message = ""
        self.mode = "local"          # local: only the screens write the setpoints; remote: an OPC UA client does
        self.mode_note = ""
        self.client = {"name": "", "hb": None, "closed_loop": False}
        self.opcua_endpoint = None
        self.opcua_secure = False
        self.opcua_connections = 0
        self.hold_here = False       # True: the operator keeps the setpoints; a connecting client only reads
        self.on_disconnect = None    # set by the OPC UA server: closes every client connection
        self._reset_plant()
        self._stop = False
        self.thread = threading.Thread(target=self._run, daemon=True)

    # ---- lifecycle ----------------------------------------------------
    def _reset_plant(self):
        self.plant = Plant(seed=self.seed)
        self.epoch0 = float(math.floor(time.time()))   # plant clock: wall time at reset, then runs at sim speed
        self.hist = deque(maxlen=HIST_ROWS)
        self.events = []
        self.log = deque(maxlen=LOG_ROWS)
        self._last_note = ""
        self._next_hist = 0.0
        self._meas = self.plant.measurements()
        self._record()

    def start(self):
        self.thread.start()

    def _run(self):
        owed = 0.0
        last = time.perf_counter()
        while not self._stop:
            time.sleep(LOOP_S)
            now = time.perf_counter()
            wall = now - last
            last = now
            with self.lock:
                self._watchdog()
                if self.paused:
                    owed = 0.0
                    continue
                owed = min(owed + wall * self.speed, MAX_OWED_S)
                steps = int(owed / STEP_S + 1e-9)
                owed -= steps * STEP_S
                try:
                    for _ in range(steps):
                        self._apply_events()
                        before = self.plant.state_note
                        self.plant.step(STEP_S)
                        if self.plant.state_note != before:
                            self.log.append((self.plant.t, self.plant.state_note or "Back within the equipment's range"))
                        if self.plant.t >= self._next_hist:
                            self._meas = self.plant.measurements()
                            self._record()
                    if steps:
                        self._meas = self.plant.measurements()
                except Exception as e:
                    # the plant must keep running unattended: restart it from the starting steady state
                    traceback.print_exc()
                    self._reset_plant()
                    self.message = f"The simulation failed ({e}) and restarted from the starting state."
                    self.log.append((self.plant.t, "Simulation restarted after an error"))
                    owed = 0.0

    # ---- operator and client writes -------------------------------------
    def write(self, field, value, source="hmi"):
        """source: "hmi" (the operator) or "opcua" (an external client: setpoints only, and only in Remote)."""
        if field not in ITEMS:
            raise ValueError(f"{field} can't be written")
        it = ITEMS[field]
        if source == "opcua" and field not in SP_FIELDS:
            raise PermissionError(f"{it['title']} is set on the simulation's screen only")
        try:
            v = float(value)
        except (TypeError, ValueError):
            raise ValueError(f"Enter a number for {it['title'].lower()}")
        if not math.isfinite(v) or v < it["lo"] or v > it["hi"]:
            raise ValueError(f"{it['title']} must be between {it['lo']:g} and {it['hi']:g} {it['unit']}")
        with self.lock:
            if field in SP_FIELDS and source == "opcua" and self.mode != "remote":
                raise PermissionError("The setpoints are set on the simulation's screen (Local)")
            if field in SP_FIELDS and source == "hmi" and self.mode == "remote":
                who = self.client["name"] or "an OPC UA client"
                raise ValueError(f"{who} sets the {S.TWIN['sp_owner_text']}. "
                                 f"Disconnect the client to set {S.TWIN.get('sp_pronoun', 'them')} here.")
            old = self.plant.inputs()[field]
            self.plant.set(field, v)
            by = f" ({self.client['name'] or 'OPC UA'})" if source == "opcua" else ""
            short = it.get("short", it["title"])
            self.log.append((self.plant.t, f"{short}{' SP' if field in SP_FIELDS else ''} {old:g} → {v:g}{by}"))
        return v

    # ---- Local / Remote -----------------------------------------------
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
            p = self.plant
            return {"t": p.t, "epoch0": self.epoch0, "speed": self.speed, "paused": self.paused, "mode": self.mode,
                    "inputs": p.inputs(), "meas": dict(self._meas), "truth": p.truth(),
                    "client_active": self.client_active(), "connections": self.opcua_connections,
                    "closed_loop": self.remote_state()["closed_loop"]}

    def set_speed(self, speed):
        try:
            v = float(speed)
        except (TypeError, ValueError):
            v = None
        match = [s for s in SPEEDS if v is not None and abs(s - v) < 1e-9]
        if not match:
            raise ValueError(f"Speed must be one of {SPEEDS}")
        with self.lock:
            self.speed = match[0]

    def set_paused(self, paused):
        with self.lock:
            self.paused = bool(paused)

    def reset(self):
        with self.lock:
            self._reset_plant()

    def run_scenario(self, name):
        with self.lock:
            if name == "cancel":
                self.events = []
                return
            self.events += S.scenarios(name, self.plant.t, self.plant)
            self.events.sort(key=lambda e: e[0])

    # ---- internals ----------------------------------------------------
    def _apply_events(self):
        while self.events and self.events[0][0] <= self.plant.t:
            _, field, value, note = self.events.pop(0)
            self.plant.set(field, value)
            self.message = note
            if note != self._last_note:          # a drift logs its start and end, not every step
                self.log.append((self.plant.t, note))
                self._last_note = note

    def _record(self):
        p, m, tr = self.plant, self._meas, self.plant.truth()
        inp = p.inputs()
        self.hist.append(tuple([p.t] + [inp[i["field"]] for i in S.MVS + S.DVS] + [m[x["key"]] for x in S.MEAS]
                               + [tr[k] for k in TRUTH_KEYS]))
        self._next_hist = p.t + HIST_EVERY_S

    # ---- what the screens read ----------------------------------------
    def snapshot(self, spark_window=SPARK_S, spark_points=120):
        with self.lock:
            p, m, tr = self.plant, self._meas, self.plant.truth()
            rows = []
            for r in reversed(self.hist):
                if r[0] < p.t - spark_window:
                    break
                rows.append(r)
            rows.reverse()
            step = max(1, math.ceil(len(rows) / spark_points))
            rows = rows[::step]
            idx = {c: i for i, c in enumerate(HIST_COLS)}
            spark = {x["key"]: [round(r[idx[x["key"]]], 4) for r in rows] for x in S.MEAS if x.get("panel")}
            nxt = self.events[0] if self.events else None
            return {
                "t": p.t, "epoch0": self.epoch0, "speed": self.speed, "speeds": SPEEDS, "paused": self.paused,
                "mode": self.mode, "remote": self.remote_state(),
                "inputs": p.inputs(), "meas": m, "truth": tr, "spark": spark,
                "message": self.message, "state_note": p.state_note,
                "next_event": {"t": nxt[0], "note": nxt[3]} if nxt else None,
                "events_pending": len(self.events),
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
        return {"cols": HIST_COLS, "t_end": t_end, "view_end": hi, "t_first": t_first, "epoch0": self.epoch0,
                "every_s": HIST_EVERY_S * step, "events": log,
                "data": {c: [round(r[i], 5) for r in rows] for i, c in enumerate(HIST_COLS)}}


def public_spec():
    """The process description the screens build themselves from (/api/spec)."""
    return {"twin": S.TWIN, "mvs": S.MVS, "dvs": S.DVS, "meas": S.MEAS, "truth_extra": S.TRUTH_EXTRA,
            "scenarios": S.SCENARIOS, "trend_defaults": S.TREND_DEFAULTS, "truth_keys": TRUTH_KEYS,
            "speeds": SPEEDS, "hist_every_s": HIST_EVERY_S, "keys": getattr(S, "KEYS", []),
            "timing": {"step_s": STEP_S, "hist_every_s": HIST_EVERY_S, "spark_window_s": SPARK_S, "stream_s": STREAM_S,
                       "opcua_publish_s": OPCUA_PUBLISH_S, **{k: v for k, v in _T.items() if k.startswith("trend_")}}}
