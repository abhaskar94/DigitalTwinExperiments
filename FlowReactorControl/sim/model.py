"""Van de Vusse kinetics in a coil reactor modelled as N mixed cells in series.

Units: concentrations mol/L, temperature degC, flow L/h, time in hours inside the
rate equations. Parameters: Klatt & Engell non-isothermal set (do-mpc CSTR example).
Reactions: A -> B (k1), B -> C (k2), 2A -> D (k3, rate in A units).
"""
import numpy as np

K0 = {"ab": 1.287e12, "bc": 1.287e12, "ad": 9.043e9}   # 1/h, 1/h, L/(mol h)
E = {"ab": 9758.3, "bc": 9758.3, "ad": 8560.0}          # activation energy / R, K
H = {"ab": 4.2, "bc": -11.0, "ad": -41.85}              # reaction enthalpy, kJ/mol
RHO, CP = 0.9342, 3.01                                  # kg/L, kJ/(kg K)

V_REACTOR = 0.1          # L (100 mL coil)
N_CELLS = 10
D_TUBE = 0.004           # m
U_WALL = 1800.0          # kJ/(h m2 K), about 500 W/m2K
UA_PER_L = U_WALL * (4 / D_TUBE) / 1000.0   # kJ/(h L K)
SPECIES = ("A", "B", "C", "D")


def rates(T, act=1.0):
    TK = np.asarray(T) + 273.15
    k1 = act * K0["ab"] * np.exp(-E["ab"] / TK)
    k2 = K0["bc"] * np.exp(-E["bc"] / TK)
    k3 = K0["ad"] * np.exp(-E["ad"] / TK)
    return k1, k2, k3


def deriv(x, F, Tb, CA0, Tin, act):
    """x: (N, 5) array [CA, CB, CC, CD, T] per cell. F in L/h. Returns dx/dt per hour."""
    q = F / (V_REACTOR / N_CELLS)
    CA, CB, CC, CD, T = x.T
    inA = np.concatenate(([CA0], CA[:-1]))
    inB = np.concatenate(([0.0], CB[:-1]))
    inC = np.concatenate(([0.0], CC[:-1]))
    inD = np.concatenate(([0.0], CD[:-1]))
    inT = np.concatenate(([Tin], T[:-1]))
    k1, k2, k3 = rates(T, act)
    r1, r2, r3 = k1 * CA, k2 * CB, k3 * CA ** 2
    heat = -(r1 * H["ab"] + r2 * H["bc"] + r3 * H["ad"]) / (RHO * CP)
    return np.column_stack((
        q * (inA - CA) - r1 - r3,
        q * (inB - CB) + r1 - r2,
        q * (inC - CC) + r2,
        q * (inD - CD) + 0.5 * r3,
        q * (inT - T) + heat + UA_PER_L / (RHO * CP) * (Tb - T),
    ))


def rk4(x, dt_h, *args):
    k1 = deriv(x, *args)
    k2 = deriv(x + 0.5 * dt_h * k1, *args)
    k3 = deriv(x + 0.5 * dt_h * k2, *args)
    k4 = deriv(x + dt_h * k3, *args)
    return x + dt_h / 6.0 * (k1 + 2 * k2 + 2 * k3 + k4)


def _cell_steady(q, inlet, Tb, act):
    CAi, CBi, CCi, CDi, Ti = inlet

    def solve(T):
        k1, k2, k3 = rates(T, act)
        CA = (-(q + k1) + np.sqrt((q + k1) ** 2 + 4 * k3 * q * CAi)) / (2 * k3)
        CB = (q * CBi + k1 * CA) / (q + k2)
        CC = (q * CCi + k2 * CB) / q
        CD = (q * CDi + 0.5 * k3 * CA ** 2) / q
        heat = -(k1 * CA * H["ab"] + k2 * CB * H["bc"] + k3 * CA ** 2 * H["ad"]) / (RHO * CP)
        return q * (Ti - T) + heat + UA_PER_L / (RHO * CP) * (Tb - T), (CA, CB, CC, CD, T)

    lo, hi = -50.0, 400.0
    for _ in range(80):
        mid = 0.5 * (lo + hi)
        if solve(mid)[0] > 0:
            lo = mid
        else:
            hi = mid
    return solve(0.5 * (lo + hi))[1]


def steady_state(F, Tb, CA0=5.1, Tin=25.0, act=1.0):
    """Steady state of every cell for flow F (L/h) and bath temperature Tb (degC)."""
    q = F / (V_REACTOR / N_CELLS)
    s = (CA0, 0.0, 0.0, 0.0, Tin)
    cells = []
    for _ in range(N_CELLS):
        s = _cell_steady(q, s, Tb, act)
        cells.append(s)
    return np.array(cells)
