"""Forced-circulation evaporator: the published mechanistic model of Newell and Lee (1989).

A dilute feed (F1, concentration X1) enters a recirculating loop. The loop passes through a steam-heated
heat exchanger (the evaporator, steam at pressure P100), then into a separator, where the vapour (F4)
leaves overhead to a water-cooled condenser (cooling water F200) and the concentrated product (F2, X2)
is drawn off. The loop is pumped at F3.

States (time in minutes, as in the source):
  L2  separator level, m          rho*A * dL2/dt = F1 - F4 - F2
  X2  product concentration, %    M     * dX2/dt = F1*X1 - F2*X2
  P2  operating pressure, kPa     C     * dP2/dt = F4 - F5
Algebraic relations (all from the source):
  T2   = 0.5616 P2 + 0.3126 X2 + 48.43       product temperature (boiling point), degC
  T3   = 0.507 P2 + 55.0                     vapour temperature, degC
  T100 = 0.1538 P100 + 90.0                  steam temperature, degC
  Q100 = UA1 (T100 - T2),  UA1 = 0.16 (F1 + F3)
  F100 = Q100 / lambda_s                     steam flow
  F4   = (Q100 - F1 Cp (T2 - T1)) / lambda   vapour flow
  Q200 = UA2 (T3 - T200) / (1 + UA2 / (2 Cp F200)),  UA2 = 6.84
  T201 = T200 + Q200 / (F200 Cp)             cooling water outlet
  F5   = Q200 / lambda                       condensate flow
Units: flows kg/min, heat duties kW, pressures kPa, temperatures degC.
"""
import numpy as np

M_SOLUTE = 20.0      # kg, liquid holdup in the loop
RHO_A = 20.0         # kg/m, liquid density times separator cross-section
C_VAP = 4.0          # kg/kPa, converts vapour holdup to pressure
CP = 0.07            # kW/(K kg/min), heat capacity of the liquor and of the cooling water
LAMBDA = 38.5        # kW/(kg/min), latent heat of evaporation of the liquor
LAMBDA_S = 36.6      # kW/(kg/min), latent heat of the steam
UA1_PER_FLOW = 0.16  # kW/K per kg/min of feed plus circulation
UA2 = 6.84           # kW/K, condenser

# The published operating point (Newell & Lee 1989)
NOMINAL = {
    "F2": 2.0, "P100": 194.7, "F200": 208.0,               # manipulated
    "F1": 10.0, "X1": 5.0, "T1": 40.0, "T200": 25.0,       # disturbances
    "F3": 50.0,                                            # circulation, held constant
    "L2": 1.0, "X2": 25.0, "P2": 50.5,                     # states
}


def algebra(x, u, d):
    """Everything the states and inputs determine. x = (L2, X2, P2); u = (F2, P100, F200); d = (F1, X1, T1, T200, F3)."""
    _, X2, P2 = x
    _, P100, F200 = u
    F1, _, T1, T200, F3 = d
    T2 = 0.5616 * P2 + 0.3126 * X2 + 48.43
    T3 = 0.507 * P2 + 55.0
    T100 = 0.1538 * P100 + 90.0
    Q100 = UA1_PER_FLOW * (F1 + F3) * (T100 - T2)
    F100 = Q100 / LAMBDA_S
    F4 = (Q100 - F1 * CP * (T2 - T1)) / LAMBDA
    F200 = max(F200, 1e-6)
    Q200 = UA2 * (T3 - T200) / (1.0 + UA2 / (2.0 * CP * F200))
    T201 = T200 + Q200 / (F200 * CP)
    F5 = Q200 / LAMBDA
    return {"T2": T2, "T3": T3, "T100": T100, "Q100": Q100, "F100": F100, "F4": F4,
            "Q200": Q200, "T201": T201, "F5": F5}


def deriv(x, u, d):
    """dx/dt per minute."""
    a = algebra(x, u, d)
    F2 = u[0]
    F1, X1 = d[0], d[1]
    return np.array([(F1 - a["F4"] - F2) / RHO_A,
                     (F1 * X1 - F2 * x[1]) / M_SOLUTE,
                     (a["F4"] - a["F5"]) / C_VAP])


def rk4(x, h, u, d):
    """One fourth-order Runge-Kutta step of h minutes."""
    k1 = deriv(x, u, d)
    k2 = deriv(x + 0.5 * h * k1, u, d)
    k3 = deriv(x + 0.5 * h * k2, u, d)
    k4 = deriv(x + h * k3, u, d)
    return x + h / 6.0 * (k1 + 2 * k2 + 2 * k3 + k4)


def steady_state(u, d, L2=1.0, guess=(25.0, 50.5)):
    """X2 and P2 at steady state for inputs u and disturbances d, by Newton's method.

    The level integrates, so it has no steady state of its own: it holds only when F1 - F4 - F2 = 0.
    Returns (x, level_rate) with level_rate in m/min."""
    z = np.array(guess, float)
    for _ in range(50):
        f = deriv(np.array([L2, *z]), u, d)[1:]
        J = np.empty((2, 2))
        for j in range(2):
            dz = np.zeros(2)
            dz[j] = 1e-6 * max(1.0, abs(z[j]))
            J[:, j] = (deriv(np.array([L2, *(z + dz)]), u, d)[1:] - f) / dz[j]
        step = np.linalg.solve(J, -f)
        z += step
        if np.max(np.abs(step)) < 1e-12:
            break
    x = np.array([L2, *z])
    return x, deriv(x, u, d)[0]


def balanced_steam(F2, F200, d, L2=1.0):
    """The steam pressure P100 that holds the level still (F4 = F1 - F2) at steady state, by bisection."""
    lo, hi = 50.0, 400.0
    for _ in range(80):
        mid = 0.5 * (lo + hi)
        _, rate = steady_state((F2, mid, F200), d, L2)
        if rate > 0:          # level rising: too little evaporation, more steam
            lo = mid
        else:
            hi = mid
    return 0.5 * (lo + hi)
