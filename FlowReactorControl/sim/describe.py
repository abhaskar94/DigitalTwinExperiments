"""The model's constants, read from the code that runs it, for the HMI's Model panel."""
from . import model as M, plant as P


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
    }
