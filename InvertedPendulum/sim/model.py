"""The pendulum's equations: a point mass on a light rod, driven by a torque motor at the pivot.

Angle convention (as in rl-control's inverted-pendulum, env/pendulum.py): theta is measured from upright,
positive with the bob moving right; theta = 0 is balanced straight up and theta = +-pi is hanging down.

    theta'' = (g/L) sin(theta) + (tau_m + F L cos(theta)) / (m L^2) - c theta'

g, L, m and c (the pivot's viscous damping, per second) have the same nominal values as rl-control's plant.
F is a horizontal force on the bob (wind, a hand), positive to the right. tau_m is the motor's torque: it follows
the drive's torque command with a first-order lag (the drive's current loop), the command is clipped to the
drive's limit, and, as for any motor, the torque available to speed the pendulum up falls to zero at the motor's
top speed (braking torque is not limited by speed).

Pure Python floats, no numpy: one step is a few microseconds, and the clock runs it a thousand times a second.
"""
import math

G = 9.81          # m/s2
L = 1.0           # rod length, pivot to bob, m
M_NOM = 1.0       # bob mass, kg
C_NOM = 0.001     # pivot viscous damping, 1/s (theta'' term)

TAU_MAX = 3.0     # drive torque limit, N m (rl-control's tau_max)
W_MAX = 15.0      # motor top speed, rad/s (rl-control clamps the speed here)
TAU_E = 0.005     # drive current-loop time constant, s

H = 0.001         # integration step, s


def available(tau_cmd, w):
    """Torque the motor can give for a command at speed w: the limit, and none beyond top speed when motoring."""
    tau = max(-TAU_MAX, min(TAU_MAX, tau_cmd))
    if tau * w > 0:                                   # motoring: torque in the direction of motion
        cap = TAU_MAX * max(0.0, 1.0 - abs(w) / W_MAX)
        tau = max(-cap, min(cap, tau))
    return tau


def deriv(th, w, tm, tau_eff, F, m, c):
    """(theta', omega', tau_m') for state (theta, omega, tau_m)."""
    a = (G / L) * math.sin(th) + (tm + F * L * math.cos(th)) / (m * L * L) - c * w
    return w, a, (tau_eff - tm) / TAU_E


def rk4(th, w, tm, h, tau_cmd, F, m, c):
    """One RK4 step of length h. The drive's speed limit is evaluated at the start of the step."""
    te = available(tau_cmd, w)
    k1 = deriv(th, w, tm, te, F, m, c)
    k2 = deriv(th + h / 2 * k1[0], w + h / 2 * k1[1], tm + h / 2 * k1[2], te, F, m, c)
    k3 = deriv(th + h / 2 * k2[0], w + h / 2 * k2[1], tm + h / 2 * k2[2], te, F, m, c)
    k4 = deriv(th + h * k3[0], w + h * k3[1], tm + h * k3[2], te, F, m, c)
    return (th + h / 6 * (k1[0] + 2 * k2[0] + 2 * k3[0] + k4[0]),
            w + h / 6 * (k1[1] + 2 * k2[1] + 2 * k3[1] + k4[1]),
            tm + h / 6 * (k1[2] + 2 * k2[2] + 2 * k3[2] + k4[2]))


def energy(th, w, m=M_NOM):
    """Mechanical energy relative to resting upright, J: 0 balanced, -2 m g L hanging at rest (Astrom & Furuta 2000)."""
    return 0.5 * m * L * L * w * w + m * G * L * (math.cos(th) - 1.0)


def wrap(th):
    """Angle in (-pi, pi]."""
    r = math.fmod(th + math.pi, 2 * math.pi)
    if r <= 0:
        r += 2 * math.pi
    return r - math.pi


def linearised(upright=True, m=M_NOM, c=C_NOM):
    """A, B of x' = A x + B u about rest (upright or hanging), x = (theta, omega), u = motor torque."""
    s = 1.0 if upright else -1.0
    return [[0.0, 1.0], [s * G / L, -c]], [[0.0], [1.0 / (m * L * L)]]
