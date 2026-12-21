"""The Model panel: the equations, equipment and parameters, with the numbers read from the code that runs."""
import html
import math

from . import model as M, plant as P, spec as S

# Where the model comes from. The torque motor's lag, limit and speed curve, the encoder, the torque reading, the
# disturbances and the scenarios are this twin's own design.
REFERENCES = [
    {"use": "The plant this twin reproduces: equation, convention (0 = upright) and the values of g, L, m, c and the torque limit",
     "cite": "rl-control, inverted-pendulum/env/pendulum.py. https://github.com/abhaskar94/rl-control",
     "doi": None},
    {"use": "The pendulum's energy relative to upright, the quantity energy-based swing-up controllers drive to zero",
     "cite": "Åström, K. J., & Furuta, K. (2000). Swinging up a pendulum by energy control. Automatica, 36(2), 287–295.",
     "doi": None},
]


def _v(s, sub=None):
    return f"<i>{s}</i>" + (f"<sub>{sub}</sub>" if sub else "")


def _g(x, p=4):
    return f"{x:.{p}g}"


def sections():
    v, g = _v, _g
    T = S.TIMING
    rows = lambda items: "".join(f"<tr><td>{a}</td><td>{b}</td><td>{c}</td></tr>" for a, b, c in items)
    w0 = math.sqrt(M.G / M.L)
    params = [
        (v("g"), g(M.G), "m/s²", "gravity"),
        (v("L"), g(M.L), "m", "pivot to bob"),
        (v("m"), g(M.M_NOM), "kg", "bob mass (point mass on a light rod); a disturbance on the screens"),
        (v("c"), g(M.C_NOM), "1/s", "pivot viscous damping; a disturbance on the screens"),
        (v("τ", "max"), g(M.TAU_MAX), "N·m", "drive torque limit"),
        (v("ω", "max"), g(M.W_MAX), "rad/s", "motor top speed: no torque left to speed up beyond it"),
        (v("T", "e"), g(M.TAU_E * 1000), "ms", "drive current-loop time constant"),
    ]
    ptab = "".join(f"<tr><td>{a}</td><td class='num'>{b}</td><td>{c}</td><td>{d}</td></tr>" for a, b, c, d in params)
    refs = "".join(f"<li><b>{html.escape(r['use'])}.</b> {html.escape(r['cite'])}"
                   + (f" <a href='https://doi.org/{r['doi']}' target='_blank' rel='noopener'>doi:{r['doi']}</a>" if r["doi"] else "")
                   + "</li>" for r in REFERENCES)
    hold = math.degrees(math.asin(min(1.0, M.TAU_MAX / (M.M_NOM * M.G * M.L))))
    return [
        ("1. What is simulated", f"""
<p>A pendulum, a bob on a light rod, turned at its pivot by a torque motor. Its angle {v('θ')} is measured from upright:
0° is balanced straight up, ±180° is hanging down, and positive is the bob to the right. It starts hanging at rest.
The task a controller faces is to swing it up and balance it, or to balance it after a push.</p>
<p>This is not a process like the other twins: a mechanical system whose time scale is a fraction of a second.
Near upright it falls away with a time constant of 1/√({v('g')}/{v('L')}) = {g(1 / w0, 3)} s; hanging it swings with a period of
2π√({v('L')}/{v('g')}) = {g(2 * math.pi / w0, 4)} s.</p>"""),
        ("2. Equation of motion", f"""
<table class="eqt">{rows([
            ("Angle", f"d{v('θ')}/d{v('t')} = {v('ω')}", ""),
            ("Speed", f"d{v('ω')}/d{v('t')} = ({v('g')}/{v('L')}) sin {v('θ')} + ({v('τ', 'm')} + {v('F')} {v('L')} cos {v('θ')}) / ({v('m')}{v('L')}²) − {v('c')} {v('ω')}",
             f"gravity pulls it away from upright; the motor torque {v('τ', 'm')} and a side force {v('F')} on the bob turn it"),
            ("Energy (from upright)", f"{v('E')} = ½ {v('m')}{v('L')}² {v('ω')}² + {v('m')}{v('g')}{v('L')} (cos {v('θ')} − 1)",
             f"0 balanced at rest; −2{v('m')}{v('g')}{v('L')} = {g(-2 * M.M_NOM * M.G * M.L)} J hanging at rest"),
        ])}</table>
<p class="muted">Near upright, linearised: d{v('ω')}/d{v('t')} ≈ ({v('g')}/{v('L')}) {v('θ')} + {v('τ', 'm')}/({v('m')}{v('L')}²): one unstable pole at
+{g(w0, 3)} /s. With the {g(M.TAU_MAX)} N·m limit the drive can hold the bob up only within about ±{g(hold, 3)}° of upright;
from further out, or from hanging, it has to pump energy in over several swings.</p>"""),
        ("3. Equipment and instruments", f"""
<table class="eqt">{rows([
            ("MC-401 drive and torque motor", f"torque follows the setpoint with a {g(M.TAU_E * 1000)} ms lag, clipped to ±{g(M.TAU_MAX)} N·m",
             f"torque in the direction of motion falls linearly to zero at {g(M.W_MAX)} rad/s ({g(math.degrees(M.W_MAX), 3)} °/s); braking is not limited"),
            ("MC-401 torque reading", "from the motor current, every millisecond", f"noise σ {g(P.TORQUE_NOISE)} N·m"),
            ("ZT-401 encoder", f"{P.COUNTS} counts per turn ({g(360 / P.COUNTS, 3)}° per count), read every millisecond",
             "angle from upright, wrapped to ±180°"),
            ("ST-401 speed", "count difference each millisecond", f"filtered with a {g(P.SPEED_TAU_S * 1000)} ms first-order filter"),
            ("Side force, pushes and gusts", "a horizontal force on the bob", f"pushes: {g(S.PUSH_N)} N for {g(S.PUSH_S)} s"),
        ])}</table>
<p class="muted">rl-control's plant takes the torque as an instant input. The drive's lag and speed curve, the encoder and
the torque reading are this twin's own design, so a controller sees what it would on a real rig.</p>"""),
        ("4. How it is solved", f"""
<p>Fourth-order Runge–Kutta (RK4) in steps of {g(M.H * 1000)} ms (rl-control uses semi-implicit Euler at 20 ms). The drive's
speed limit is evaluated at the start of each step. The clock thread wakes every {g(T['loop_s'] * 1000)} ms and runs the steps
that are due; if it falls more than {g(T['max_owed_s'] * 1000)} ms behind, the backlog is dropped, so the plant slows down rather
than jumps. Speeds below 1× run it in slow motion. The historian keeps a sample every {g(T['hist_every_s'] * 1000)} ms, the OPC UA
values are refreshed every {g(T['opcua_publish_s'] * 1000)} ms, and the screens every {g(T['stream_s'] * 1000)} ms.</p>
<p class="muted">Code: <code>sim/model.py</code> (equation and drive), <code>sim/plant.py</code> (encoder, torque reading,
disturbances). The numbers here are read from that code.</p>"""),
        ("5. Parameters", f"""<table class="pt"><thead><tr><th>Symbol</th><th>Value</th><th>Unit</th><th>Meaning</th></tr></thead>
<tbody>{ptab}</tbody></table>"""),
        ("6. Sources", f"""<ol class="refs">{refs}</ol>
<p class="muted">The drive, the encoder, the torque reading, the disturbances and the scenarios are this twin's own design.</p>"""),
    ]


def model_info():
    return {"title": "The model behind the simulation", "sections": [{"h": h, "html": b} for h, b in sections()],
            "references": REFERENCES}
