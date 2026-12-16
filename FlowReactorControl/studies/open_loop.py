"""Open-loop scenarios: setpoints fixed at the design point, realistic disturbances, instrument noise on.

Run: python studies/open_loop.py   -> studies/out/open_loop.json and a summary on screen
"""
import json
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from sim.plant import Plant          # noqa: E402

# The quality limits this study checks against: one way to pose the control problem, not part of the simulation
SPECS = [
    {"key": "B", "name": "Product B", "lo": 1.38, "hi": None},
    {"key": "A", "name": "Residual A", "lo": None, "hi": 1.60},
    {"key": "C", "name": "Impurity C", "lo": None, "hi": 1.40},
    {"key": "D", "name": "Impurity D", "lo": None, "hi": 0.60},
]

PUMP, BATH = 53.5, 130.0
H = 3600.0


def lot_change(t):           # feed lot at the low end of its spec arrives at 0.5 h
    return {"CA0": 5.1 * (0.95 if t >= 0.5 * H else 1.0)}


def activity_decay(t):       # reagent solution degrades 2 %/h from 0.5 h
    return {"act": 1.0 - 0.02 * max(0.0, t / H - 0.5)}


def feed_temp(t):            # feed cools from 25 to 15 C (lab overnight), back at 2 h
    return {"Tin": 15.0 if 0.5 * H <= t < 2.0 * H else 25.0}


def shift(t):                # a 12 h shift: all of it together
    h = t / H
    return {"act": 1.0 - 0.015 * h,
            "CA0": 5.1 * (0.97 if 4 <= h < 8 else 1.02 if h >= 8 else 1.0),
            "Tin": 24.0 + 4.0 * math.sin(2 * math.pi * h / 12)}


SCENARIOS = [
    ("lot", "Feed lot change: feed A 5% low from 0.5 h", lot_change, 3),
    ("decay", "Reagent activity decays 2% per hour from 0.5 h", activity_decay, 8),
    ("tin", "Feed temperature drops 10 °C from 0.5 h to 2 h", feed_temp, 3),
    ("shift", "12-hour shift: activity −1.5%/h, feed lot −3% at 4 h and +2% at 8 h, feed temperature 20–28 °C", shift, 12),
]


def run(fn, hours, seed=1, every=30):
    p = Plant(pump_sp=PUMP, bath_sp=BATH, seed=seed)
    rec = {k: [] for k in ("t", "A", "B", "C", "D", "A_true", "B_true", "C_true", "D_true", "T_out", "CA0", "act", "Tin")}
    for k in range(int(hours * H)):
        p.set_disturbances(**fn(p.t))
        p.step(1.0)
        if k % every == 0:
            m, tr = p.measurements(), p.truth()
            rec["t"].append(round(p.t / H, 4))
            for s in "ABCD":
                rec[s].append(round(m["AT101_" + s], 4))
                rec[s + "_true"].append(round(tr[s], 4))
            rec["T_out"].append(round(m["TT102_outlet"], 2))
            rec["CA0"].append(round(p.CA0, 4)); rec["act"].append(round(p.act, 4)); rec["Tin"].append(round(p.Tin, 2))
    return rec


def out_of_spec(rec):
    res = {}
    for c in SPECS:
        ys = rec[c["key"] + "_true"]
        bad = [(c["lo"] is not None and y < c["lo"]) or (c["hi"] is not None and y > c["hi"]) for y in ys]
        first = next((rec["t"][i] for i, b in enumerate(bad) if b), None)
        res[c["key"]] = {"pct": round(100 * sum(bad) / len(bad), 1), "first_h": first}
    return res


if __name__ == "__main__":
    out = {"specs": SPECS, "pump_sp": PUMP, "bath_sp": BATH, "scenarios": []}
    for key, title, fn, hours in SCENARIOS:
        rec = run(fn, hours)
        oos = out_of_spec(rec)
        out["scenarios"].append({"key": key, "title": title, "hours": hours, "data": rec, "oos": oos})
        print(f"{title}\n   end: B {rec['B_true'][-1]:.3f}  A {rec['A_true'][-1]:.3f}  C {rec['C_true'][-1]:.3f}  D {rec['D_true'][-1]:.3f}")
        print("   out of spec: " + ", ".join(f"{k} {v['pct']}% (first at {v['first_h']} h)" for k, v in oos.items() if v["pct"]))
    os.makedirs(os.path.join(os.path.dirname(__file__), "out"), exist_ok=True)
    with open(os.path.join(os.path.dirname(__file__), "out", "open_loop.json"), "w") as f:
        json.dump(out, f)
