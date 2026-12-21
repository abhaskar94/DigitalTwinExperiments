"""Everything the clock, the OPC UA server and the screens need to know about this twin, in one place.

dcs/ and hmi/ (except hmi/process.js) read this file and nothing else about the process, so a new twin
changes sim/ and hmi/process.js only.
"""
from . import plant as P

TWIN = {
    "key": "evaporator",                      # namespace urn:digitaltwin:<key>, endpoint path /<key>/
    "title": "Evaporator simulation",         # header and page titles
    "unit": "E201",                           # the OPC UA object under Objects
    "unit_desc": "E-201 forced-circulation evaporator",
    "http_port": 8830, "opcua_port": 4850,
    "hist_prefix": "e201",                    # CSV file names and browser storage keys
    "sp_owner_text": "product, steam and cooling water setpoints",
}

# Manipulated variables: setpoints of equipment. "pv" is the measurement that shows the equipment's response.
MVS = [
    {"field": "F2_sp", "opc": "FIC201_ProductFlowSP", "tag": "FIC-201", "title": "Product flow", "short": "Product",
     "unit": "kg/min", "lo": P.RANGES["F2_sp"][0], "hi": P.RANGES["F2_sp"][1], "pv": "FT201", "pvlab": "FT-201",
     "d": 2, "steps": [-0.2, -0.1, 0.1, 0.2], "desc": "P-201 product pump flow"},
    {"field": "P100_sp", "opc": "PIC202_SteamPressureSP", "tag": "PIC-202", "title": "Steam pressure", "short": "Steam",
     "unit": "kPa", "lo": P.RANGES["P100_sp"][0], "hi": P.RANGES["P100_sp"][1], "pv": "PT203", "pvlab": "PT-203",
     "d": 1, "steps": [-10, -5, 5, 10], "desc": "steam pressure to the evaporator's heat exchanger"},
    {"field": "F200_sp", "opc": "FIC203_CoolingWaterSP", "tag": "FIC-203", "title": "Cooling water flow", "short": "CW flow",
     "unit": "kg/min", "lo": P.RANGES["F200_sp"][0], "hi": P.RANGES["F200_sp"][1], "pv": "FT203", "pvlab": "FT-203",
     "d": 1, "steps": [-20, -10, 10, 20], "desc": "cooling water flow to the condenser"},
]

# Disturbances: set on the screens (and by scenarios), read only over OPC UA.
DVS = [
    {"field": "F1", "opc": "FeedFlow", "tag": "Feed", "title": "Feed flow", "short": "Feed flow", "unit": "kg/min",
     "lo": P.RANGES["F1"][0], "hi": P.RANGES["F1"][1], "d": 2, "steps": [-0.5, 0.5], "pct": 10.0},
    {"field": "X1", "opc": "FeedConc", "tag": "Feed", "title": "Feed concentration", "short": "Feed conc.", "unit": "%",
     "lo": P.RANGES["X1"][0], "hi": P.RANGES["X1"][1], "d": 2, "steps": [-0.25, 0.25], "pct": 5.0},
    {"field": "T1", "opc": "FeedTemp", "tag": "Feed", "title": "Feed temperature", "short": "Feed T", "unit": "°C",
     "lo": P.RANGES["T1"][0], "hi": P.RANGES["T1"][1], "d": 1, "steps": [-5, 5]},
    {"field": "T200", "opc": "CoolingWaterTemp", "tag": "Utility", "title": "Cooling water temperature",
     "short": "CW temp.", "unit": "°C", "lo": P.RANGES["T200"][0], "hi": P.RANGES["T200"][1], "d": 1, "steps": [-5, 5]},
]

# Instrument readings. "truth" names the true value in Plant.truth() that the reading follows.
# "panel": shown with a sparkline on the overview's measurements card.
MEAS = [
    {"key": "LT201", "opc": "LT201_Level", "tag": "LT-201", "title": "Separator level", "unit": "m", "lo": 0.0, "hi": P.L2_MAX,
     "d": 3, "truth": "L2", "panel": True},
    {"key": "AT201", "opc": "AT201_ProductConc", "tag": "AT-201", "title": "Product concentration", "unit": "%", "lo": 0.0, "hi": 60.0,
     "d": 2, "truth": "X2", "panel": True},
    {"key": "PT202", "opc": "PT202_Pressure", "tag": "PT-202", "title": "Operating pressure", "unit": "kPa", "lo": 0.0, "hi": 120.0,
     "d": 2, "truth": "P2", "panel": True},
    {"key": "TT201", "opc": "TT201_ProductTemp", "tag": "TT-201", "title": "Product temperature", "unit": "°C", "lo": 0.0, "hi": 150.0,
     "d": 2, "truth": "T2"},
    {"key": "FT202", "opc": "FT202_SteamFlow", "tag": "FT-202", "title": "Steam flow", "unit": "kg/min", "lo": 0.0, "hi": 30.0,
     "d": 2, "truth": "F100"},
    {"key": "TT204", "opc": "TT204_CoolingWaterOut", "tag": "TT-204", "title": "Cooling water outlet", "unit": "°C", "lo": 0.0, "hi": 100.0,
     "d": 1, "truth": "T201"},
    {"key": "FT201", "opc": "FT201_ProductFlow", "tag": "FT-201", "title": "Product flow", "unit": "kg/min", "lo": 0.0, "hi": 5.0,
     "d": 2, "truth": "F2", "mv": True},
    {"key": "PT203", "opc": "PT203_SteamPressure", "tag": "PT-203", "title": "Steam pressure", "unit": "kPa", "lo": 0.0, "hi": 400.0,
     "d": 1, "truth": "P100", "mv": True},
    {"key": "FT203", "opc": "FT203_CoolingWater", "tag": "FT-203", "title": "Cooling water flow", "unit": "kg/min", "lo": 0.0, "hi": 400.0,
     "d": 1, "truth": "F200", "mv": True},
]

# True values with no instrument of their own, published under Simulation (and shown on the trends).
TRUTH_EXTRA = [
    {"key": "F4", "opc": "True_VapourFlow", "title": "Vapour flow (true)", "unit": "kg/min", "lo": 0.0, "hi": 30.0, "d": 2},
    {"key": "Q100", "opc": "True_SteamDuty", "title": "Steam duty (true)", "unit": "kW", "lo": 0.0, "hi": 1000.0, "d": 1},
]

# Overview trends shown by default (trends page columns). Keys of MVS fields, DVS fields and MEAS keys.
TREND_DEFAULTS = {"in": ["F2_sp", "P100_sp", "F200_sp", "F1"], "out": ["LT201", "AT201", "PT202", "TT201"]}


def scenarios(name, t, plant):
    """Scheduled disturbance changes: a list of (plant time s, field, value, note)."""
    if name == "feed_up":
        base = plant.F1
        return [(t, "F1", round(base * 1.1, 3), "Feed flow up 10%"), (t + 7200, "F1", base, "Feed flow back to normal")]
    if name == "conc_drift":
        base, ev = plant.X1, []
        for k in range(1, 61):
            ev.append((t + 60 * k, "X1", round(base * (1 - 0.10 * k / 60), 4),
                       "Feed concentration drifting down" if k < 60 else "Feed concentration drift ends (−10%)"))
        return [(t, "X1", base, "Feed concentration drift starts")] + ev
    if name == "cw_warm":
        base, ev = plant.T200, []
        for k in range(1, 31):
            ev.append((t + 60 * k, "T200", round(base + 5.0 * k / 30, 3),
                       "Cooling water warming" if k < 30 else "Cooling water warming ends (+5 °C)"))
        return [(t, "T200", base, "Cooling water starts warming")] + ev
    raise ValueError("Unknown scenario")


SCENARIOS = [
    {"name": "feed_up", "label": "Feed +10%, 2 h", "title": "Feed flow rises 10% now and returns after 2 hours of plant time"},
    {"name": "conc_drift", "label": "Feed conc. −10%", "title": "Feed concentration falls 10% over one hour of plant time and stays there"},
    {"name": "cw_warm", "label": "Cooling water +5 °C", "title": "Cooling water inlet warms 5 °C over 30 minutes of plant time and stays there"},
]
