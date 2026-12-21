"""The Model panel: the equations, equipment and parameters, with the numbers read from the code that runs."""
import html

from . import model as M, plant as P

# Where the model comes from. Everything else (the equipment lags and limits, the instruments, the noise,
# the empty and full separator, the disturbance scenarios and the pharmaceutical setting) is this twin's own design.
REFERENCES = [
    {"use": "The evaporator model: balances, temperature and heat-transfer relations, parameters and operating point",
     "cite": "Newell, R. B., & Lee, P. L. (1989). Applied Process Control: A Case Study. Prentice Hall, Sydney.",
     "doi": None},
    {"use": "The equations as reproduced for a control benchmark (used to check this code)",
     "cite": "US Patent 7,546,170 (2009). Easily tuned and robust control algorithm for single or multiple variable systems.",
     "doi": None},
]


def _v(s, sub=None):
    return f"<i>{s}</i>" + (f"<sub>{sub}</sub>" if sub else "")


def _g(x, p=4):
    t = f"{x:.{p}g}"
    return t


def sections():
    v, g = _v, _g
    N = M.NOMINAL
    rows = lambda items: "".join(f"<tr><td>{a}</td><td>{b}</td><td>{c}</td></tr>" for a, b, c in items)
    params = [
        (v("M"), g(M.M_SOLUTE), "kg", "liquid holdup in the loop"),
        (v("ρA"), g(M.RHO_A), "kg/m", "liquid density times separator cross-section"),
        (v("C"), g(M.C_VAP), "kg/kPa", "converts vapour held in the separator to pressure"),
        (v("C", "p"), g(M.CP), "kW/(K·kg/min)", "heat capacity of the liquor and the cooling water"),
        (v("λ"), g(M.LAMBDA), "kW/(kg/min)", "latent heat of the liquor (about 2,310 kJ/kg)"),
        (v("λ", "s"), g(M.LAMBDA_S), "kW/(kg/min)", "latent heat of the steam"),
        (v("UA", "1"), f"{g(M.UA1_PER_FLOW)} ({v('F', '1')} + {v('F', '3')})", "kW/K", "evaporator heat transfer, grows with flow through the tubes"),
        (v("UA", "2"), g(M.UA2), "kW/K", "condenser heat transfer"),
        (v("F", "3"), g(N["F3"]), "kg/min", "circulation flow, held constant"),
    ]
    ptab = "".join(f"<tr><td>{a}</td><td class='num'>{b}</td><td>{c}</td><td>{d}</td></tr>" for a, b, c, d in params)
    refs = "".join(f"<li><b>{html.escape(r['use'])}.</b> {html.escape(r['cite'])}"
                   + (f" <a href='https://doi.org/{r['doi']}' target='_blank' rel='noopener'>doi:{r['doi']}</a>" if r["doi"] else "")
                   + "</li>" for r in REFERENCES)
    return [
        ("1. What is simulated", f"""
<p>A forced-circulation evaporator concentrates a dilute aqueous solution, here pictured as an active pharmaceutical
ingredient (API) solution concentrated from about {g(N['X1'])}% to {g(N['X2'])}% before crystallisation. It runs under
vacuum (about {g(N['P2'])} kPa) so the liquor boils at about 85 °C, gentler on a heat-sensitive product. Feed joins a loop
that a pump circulates through a steam-heated heat exchanger into a separator. Vapour leaves the separator to a
water-cooled condenser; the recovered solvent leaves as condensate. Concentrated product is drawn off the loop.</p>
<p>Three states: separator level {v('L', '2')}, product concentration {v('X', '2')} and operating pressure {v('P', '2')}.
The model is mechanistic: mass balances for the liquid, the solute and the vapour, with heat-transfer relations for the
evaporator and the condenser.</p>"""),
        ("2. Balances", f"""
<table class="eqt">{rows([
            ("Liquid in the separator", f"{v('ρA')} · d{v('L', '2')}/d{v('t')} = {v('F', '1')} − {v('F', '4')} − {v('F', '2')}",
             "feed in, vapour and product out. Nothing else holds the level, so it integrates: any imbalance makes it rise or fall steadily."),
            ("Solute", f"{v('M')} · d{v('X', '2')}/d{v('t')} = {v('F', '1')}{v('X', '1')} − {v('F', '2')}{v('X', '2')}",
             "the solute does not evaporate, so it leaves only with the product"),
            ("Vapour", f"{v('C')} · d{v('P', '2')}/d{v('t')} = {v('F', '4')} − {v('F', '5')}",
             "vapour made in the evaporator against vapour condensed: the difference changes the pressure"),
        ])}</table>
<p class="muted">Time is in minutes, flows in kg/min, concentrations in % by mass.</p>"""),
        ("3. Heat transfer and temperatures", f"""
<table class="eqt">{rows([
            ("Boiling liquor", f"{v('T', '2')} = 0.5616 {v('P', '2')} + 0.3126 {v('X', '2')} + 48.43", "boils hotter at higher pressure and higher concentration"),
            ("Vapour", f"{v('T', '3')} = 0.507 {v('P', '2')} + 55.0", "saturation temperature of the solvent"),
            ("Steam", f"{v('T', '100')} = 0.1538 {v('P', '100')} + 90.0", "saturation temperature of the steam"),
            ("Evaporator duty", f"{v('Q', '100')} = {v('UA', '1')} ({v('T', '100')} − {v('T', '2')})", "kW"),
            ("Steam used", f"{v('F', '100')} = {v('Q', '100')} / {v('λ', 's')}", ""),
            ("Vapour made", f"{v('F', '4')} = ({v('Q', '100')} − {v('F', '1')}{v('C', 'p')}({v('T', '2')} − {v('T', '1')})) / {v('λ')}",
             "the duty left after warming the feed to the boiling point"),
            ("Condenser duty", f"{v('Q', '200')} = {v('UA', '2')}({v('T', '3')} − {v('T', '200')}) / (1 + {v('UA', '2')} / (2{v('C', 'p')}{v('F', '200')}))",
             "less cooling water warms up more and removes less heat"),
            ("Cooling water out", f"{v('T', '201')} = {v('T', '200')} + {v('Q', '200')} / ({v('F', '200')}{v('C', 'p')})", ""),
            ("Condensate", f"{v('F', '5')} = {v('Q', '200')} / {v('λ')}", ""),
        ])}</table>"""),
        ("4. Equipment and instruments", f"""
<table class="eqt">{rows([
            ("FIC-201, product pump P-201", f"first-order lag {g(P.F2_TAU_S)} s", f"{g(P.RANGES['F2_sp'][0])}–{g(P.RANGES['F2_sp'][1])} kg/min; with the separator empty it takes only what arrives"),
            ("PIC-202, steam valve", f"first-order lag {g(P.P100_TAU_S)} s, at most {g(P.P100_RATE * 60)} kPa/min", f"{g(P.RANGES['P100_sp'][0])}–{g(P.RANGES['P100_sp'][1])} kPa"),
            ("FIC-203, cooling water valve", f"first-order lag {g(P.F200_TAU_S)} s", f"{g(P.RANGES['F200_sp'][0])}–{g(P.RANGES['F200_sp'][1])} kg/min"),
            ("Separator", f"0–{g(P.L2_MAX)} m", "above the top the liquor overflows to the drain"),
            ("LT-201 level, PT-202 pressure", f"lags {g(P.LT_TAU_S)} s and {g(P.PT_TAU_S)} s", f"noise σ {g(P.NOISE['level'])} m and {g(P.NOISE['press'])} kPa"),
            ("AT-201 refractometer", f"reads the product {g(P.AT_DELAY_S)} s after it leaves the loop", f"new reading every {g(P.AT_SCAN_S)} s; noise σ {g(P.NOISE['conc'])}%"),
            ("TT-201, TT-204, FT-201..203", f"TT-201 lag {g(P.TT_TAU_S)} s", f"noise σ {g(P.NOISE['temp'])} K, flows {g(P.NOISE['flow'] * 100)}%"),
        ])}</table>
<p class="muted">The source model takes the product flow, steam pressure and cooling water flow as instant inputs. The lags,
limits, instruments and noise are this twin's own design, so a controller sees what it would on a real plant.</p>"""),
        ("5. How it is solved", f"""
<p>Fourth-order Runge–Kutta (RK4) integration in substeps of at most {g(P.MAX_SUBSTEP_S)} s. The equipment moves inside each
substep and the balances see its midpoint values. At start and reset the plant sits at the published operating point,
with the steam pressure trimmed (by bisection) so the level holds exactly still.</p>
<p class="muted">Code: <code>sim/model.py</code> (balances and relations), <code>sim/plant.py</code> (equipment, instruments,
disturbances). The numbers here are read from that code.</p>"""),
        ("6. Parameters", f"""<table class="pt"><thead><tr><th>Symbol</th><th>Value</th><th>Unit</th><th>Meaning</th></tr></thead>
<tbody>{ptab}</tbody></table>
<p class="muted">Published operating point: {v('F', '1')} {g(N['F1'])} kg/min at {g(N['X1'])}% and {g(N['T1'])} °C;
{v('F', '2')} {g(N['F2'])} kg/min; {v('P', '100')} {g(N['P100'])} kPa; {v('F', '200')} {g(N['F200'])} kg/min at {g(N['T200'])} °C;
giving {v('X', '2')} {g(N['X2'])}%, {v('P', '2')} {g(N['P2'])} kPa and {v('L', '2')} {g(N['L2'])} m.</p>"""),
        ("7. Sources", f"""<ol class="refs">{refs}</ol>
<p class="muted">The pharmaceutical setting, the equipment, instruments, noise, separator limits and scenarios are this twin's own design.</p>"""),
    ]


def model_info():
    return {"title": "The model behind the simulation", "sections": [{"h": h, "html": b} for h, b in sections()],
            "references": REFERENCES}
