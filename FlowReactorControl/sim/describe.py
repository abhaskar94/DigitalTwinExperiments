"""The model's constants, read from the code that runs it, for the HMI's Model panel."""
from . import model as M, plant as P

# Where the model comes from. Everything not listed here (the coil as 10 cells in a bath, the wall heat
# transfer, the pump, bath, instruments, noise and disturbances) is this simulation's own design.
REFERENCES = [
    {"use": "Reaction scheme A → B → C, 2A → D",
     "cite": "Van de Vusse, J. G. (1964). Plug-flow type reactor versus tank reactor. Chemical Engineering Science, 19(12), 994–997.",
     "doi": "10.1016/0009-2509(64)85109-5"},
    {"use": "Rate constants, activation energies, reaction enthalpies, density and heat capacity",
     "cite": "Klatt, K.-U., & Engell, S. (1998). Gain-scheduling trajectory control of a continuous stirred tank reactor. "
             "Computers & Chemical Engineering, 22(4–5), 491–502.",
     "doi": None},
    {"use": "Parameter values as used in the do-mpc CSTR example",
     "cite": "Fiedler, F., Karg, B., Lüken, L., Brandner, D., Heinlein, M., Brabender, F., & Lucia, S. (2023). do-mpc: Towards FAIR "
             "nonlinear and robust model predictive control. Control Engineering Practice, 140, 105676.",
     "doi": "10.1016/j.conengprac.2023.105676"},
]


def model_info():
    return {
        "k0": M.K0, "E_R": M.E, "dH": M.H, "rho": M.RHO, "cp": M.CP,
        "V_L": M.V_REACTOR, "N": M.N_CELLS, "d_m": M.D_TUBE, "U": M.U_WALL, "UA_per_L": M.UA_PER_L,
        "pump_max": P.PUMP_MAX, "pump_tau": P.PUMP_TAU_S,
        "bath_min": P.BATH_MIN, "bath_max": P.BATH_MAX, "bath_tau": P.BATH_TAU_S,
        "bath_heat": P.BATH_HEAT_K_PER_S * 60, "bath_cool": P.BATH_COOL_K_PER_S * 60,
        "tc_tau": P.TC_TAU_S, "ftir_line": P.FTIR_LINE_ML, "ftir_scan": P.FTIR_SCAN_S,
        "ftir_rel": P.FTIR_NOISE_REL, "ftir_abs": P.FTIR_NOISE_ABS,
        "tc_noise": P.TC_NOISE, "bath_noise": P.BATH_NOISE, "flow_noise": P.FLOW_NOISE_REL,
        "max_substep": P.MAX_SUBSTEP_S,
        "references": REFERENCES,
    }
