"""Everything the clock, the OPC UA server and the screens need to know about this twin, in one place.

dcs/ and hmi/ (except hmi/process.js) read this file and nothing else about the process, so a new twin
changes sim/ and hmi/process.js only.
"""
from . import model as M, plant as P

TWIN = {
    "key": "pendulum",                        # namespace urn:digitaltwin:<key>, endpoint path /<key>/
    "title": "Pendulum simulation",           # header and page titles
    "unit": "P401",                           # the OPC UA object under Objects
    "unit_desc": "P-401 inverted pendulum on a torque motor",
    "http_port": 8840, "opcua_port": 4860,
    "hist_prefix": "p401",                    # CSV file names and browser storage keys
    "sp_owner_text": "drive torque", "sp_pronoun": "it",
    "dist_group_text": "Bob and pivot (disturbances)",
    "dist_folder_desc": "Side force on the bob, bob mass and pivot damping, set on the simulation's screen. Read only.",
}

# A mechanical system, so the clock runs in milliseconds, not seconds (see README, "Timing").
TIMING = {
    "step_s": M.H,                 # one 1 ms RK4 step per plant step; the encoder and drive sample every step
    "hist_every_s": 0.02,          # historian: 50 samples a second
    "hist_rows": 60000,            # 20 min
    "speeds": (0.1, 0.25, 0.5, 1),
    "loop_s": 0.002,               # the clock thread wakes every 2 ms and runs the steps that are due
    "max_owed_s": 0.25,            # if it falls further behind, the backlog is dropped (the plant slows, never jumps)
    "spark_window_s": 20,
    "stream_s": 0.04,              # screens update 25 times a second
    "opcua_publish_s": 0.002,      # OPC UA values refreshed every 2 ms (measured: notifications 2.7 ms apart, see README)
    "trend_windows": [[10, "10 s"], [30, "30 s"], [60, "1 min"], [300, "5 min"], [1200, "20 min"], [0, "All"]],
    "trend_default_s": 30, "trend_min_span_s": 2, "trend_refresh_s": 0.25,
}

# Manipulated variable: the drive's torque setpoint. "pv" is the drive's own torque reading.
MVS = [
    {"field": "tau_sp", "opc": "MC401_TorqueSP", "tag": "MC-401", "title": "Drive torque", "short": "Torque",
     "unit": "N·m", "lo": P.RANGES["tau_sp"][0], "hi": P.RANGES["tau_sp"][1], "pv": "TQ401", "pvlab": "MC-401",
     "d": 2, "steps": [-0.5, -0.1, 0.1, 0.5], "desc": "torque motor drive at the pivot (positive turns the bob right)"},
]

# Disturbances: set on the screens (and by scenarios), read only over OPC UA.
DVS = [
    {"field": "F_side", "opc": "SideForce", "tag": "Bob", "title": "Side force on the bob", "short": "Side force", "unit": "N",
     "lo": P.RANGES["F_side"][0], "hi": P.RANGES["F_side"][1], "d": 2, "steps": [-0.5, 0.5]},
    {"field": "m_bob", "opc": "BobMass", "tag": "Bob", "title": "Bob mass", "short": "Mass", "unit": "kg",
     "lo": P.RANGES["m_bob"][0], "hi": P.RANGES["m_bob"][1], "d": 2, "steps": [-0.25, 0.25]},
    {"field": "c_pivot", "opc": "PivotDamping", "tag": "Pivot", "title": "Pivot damping", "short": "Damping", "unit": "1/s",
     "lo": P.RANGES["c_pivot"][0], "hi": P.RANGES["c_pivot"][1], "d": 3, "steps": [-0.05, 0.05]},
]

# Instrument readings. "truth" names the true value in Plant.truth() that the reading follows.
# "panel": shown with a sparkline on the overview. "wrap": the reading wraps round (an angle), so trends break the line.
MEAS = [
    {"key": "ZT401", "opc": "ZT401_Angle", "tag": "ZT-401", "title": "Angle from upright", "unit": "°", "lo": -180.0, "hi": 180.0,
     "d": 1, "truth": "theta", "panel": True, "wrap": 360},
    {"key": "ST401", "opc": "ST401_Speed", "tag": "ST-401", "title": "Angular speed", "unit": "°/s", "lo": -900.0, "hi": 900.0,
     "d": 1, "truth": "omega", "panel": True},
    {"key": "TQ401", "opc": "MC401_Torque", "tag": "MC-401", "title": "Drive torque", "unit": "N·m",
     "lo": -M.TAU_MAX, "hi": M.TAU_MAX, "d": 2, "truth": "tau", "mv": True, "panel": True},
]

# True values with no instrument of their own, published under Simulation (and shown on the trends).
TRUTH_EXTRA = [
    {"key": "E", "opc": "True_Energy", "title": "Energy relative to upright (true)", "unit": "J", "lo": -80.0, "hi": 80.0, "d": 2},
    {"key": "F", "opc": "True_ForceOnBob", "title": "Side force with pushes (true)", "unit": "N", "lo": -20.0, "hi": 20.0, "d": 2},
]

# Trends shown by default (trends page columns). Keys of MVS fields, DVS fields and MEAS keys.
TREND_DEFAULTS = {"in": ["tau_sp", "F_side"], "out": ["ZT401", "ST401", "true_E"]}

# Hand controls on the overview, each with a keyboard key. "hold": the field takes "down" while held and "up" on
# release (the setpoint, so Local only). "scenario": a one-off action (works in Local and Remote).
KEY_TORQUE = 1.5               # rl-control's open-loop torque for the arrow keys
PUSH_N, PUSH_S = 10.0, 0.1     # a push: 10 N for 0.1 s, an impulse of 1 N s
KEYS = [
    {"id": "tq-l", "key": "ArrowLeft", "hint": "←", "label": "◀ Torque", "kind": "hold", "field": "tau_sp",
     "down": -KEY_TORQUE, "up": 0.0, "title": f"Hold for −{KEY_TORQUE:g} N·m of drive torque; release sets it back to 0 (Local only)"},
    {"id": "tq-r", "key": "ArrowRight", "hint": "→", "label": "Torque ▶", "kind": "hold", "field": "tau_sp",
     "down": KEY_TORQUE, "up": 0.0, "title": f"Hold for +{KEY_TORQUE:g} N·m of drive torque; release sets it back to 0 (Local only)"},
    {"id": "push-l", "key": "ArrowLeft", "shift": True, "hint": "←", "label": "◀ Push", "kind": "scenario", "name": "push_left",
     "title": f"Push the bob left: {PUSH_N:g} N for {PUSH_S:g} s (works with a client in control too)"},
    {"id": "push-r", "key": "ArrowRight", "shift": True, "hint": "→", "label": "Push ▶", "kind": "scenario", "name": "push_right",
     "title": f"Push the bob right: {PUSH_N:g} N for {PUSH_S:g} s (works with a client in control too)"},
]


def scenarios(name, t, plant):
    """Scheduled changes: a list of (plant time s, field, value, note)."""
    if name == "upright":
        return [(t, "theta_deg", 3.0, "Placed 3° right of upright, at rest")]
    if name == "gust":
        return [(t, "pulse", (2.0, 2.0), "Gust: 2 N to the right for 2 s")]
    if name == "heavier":
        return [(t, "m_bob", min(P.RANGES["m_bob"][1], round(plant.m_bob * 1.5, 3)), "Bob mass +50%")]
    if name in ("push_left", "push_right"):
        f = -PUSH_N if name == "push_left" else PUSH_N
        return [(t, "pulse", (f, PUSH_S), "Push " + name.split("_")[1])]
    raise ValueError("Unknown scenario")


SCENARIOS = [
    {"name": "upright", "label": "Start near upright", "title": "Place the pendulum 3° right of upright, at rest: a balance test"},
    {"name": "gust", "label": "Gust 2 N, 2 s", "title": "A 2 N push to the right on the bob for 2 seconds of plant time"},
    {"name": "heavier", "label": "Bob mass +50%", "title": "The bob gets 50% heavier, as with a payload, and stays so"},
]
