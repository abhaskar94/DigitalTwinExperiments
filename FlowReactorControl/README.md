# Flow reactor digital twin

A simulated flow-chemistry plant: a 100 mL coil reactor in a heated bath, fed by a pump and watched by an inline
Fourier-transform infrared (FTIR) analyser, with a browser-based human–machine interface (HMI) to run it.
It is the test bed for comparing linear model predictive control (MPC), nonlinear MPC (NMPC) and reinforcement learning (RL)
on the same process. At this stage it is the simulation only: no controller is connected.

## Run it

Needs Python 3 and numpy (`pip install -r requirements.txt`).

```
python run_hmi.py            # then open http://localhost:8810
python tests/check_model.py  # model checks
python studies/open_loop.py  # open-loop disturbance study, writes studies/out/
```

`--host 0.0.0.0` makes the HMI reachable from other machines on the network; `--port` and `--seed` are also available.

## The screens

- **Overview**: a 3-D process graphic (the coil turns are coloured by product concentration in each model cell),
  setpoints for the pump, bath and disturbances, test scenarios, and the critical quality attributes (CQAs) with short trends.
- **Trends**: a step-change panel (type a value or click a step) beside trends of every quality attribute, temperature, flow and
  disturbance. Each setpoint change is marked on the charts. CSV download, and an option to overlay the true values.
- **Model** (button in the header): the equations, the instruments and every parameter, read from the code that runs.
- Speed: pause, 1×, 10×, 60× or 300× real time.

## The model

Reactions (Van de Vusse scheme, Klatt and Engell parameters):

| Reaction | Rate | Role |
|---|---|---|
| A → B | r1 = a · k1(T) · C_A | wanted product; a is the reagent activity |
| B → C | r2 = k2(T) · C_B | over-reaction |
| 2A → D | r3 = k3(T) · C_A² | side reaction |

with k_i(T) = k0_i · exp(−(E_i/R) / (T + 273.15)).

The coil is 10 well-mixed cells in series. For cell j, with q = F / V_cell:

```
dC_A,j/dt = q (C_A,j-1 − C_A,j) − r1 − r3
dC_B,j/dt = q (C_B,j-1 − C_B,j) + r1 − r2
dC_C,j/dt = q (C_C,j-1 − C_C,j) + r2
dC_D,j/dt = q (C_D,j-1 − C_D,j) + r3 / 2
dT_j/dt   = q (T_j-1 − T_j) − (r1 ΔH_AB + r2 ΔH_BC + r3 ΔH_AD) / (ρ c_p) + (U · 4/d) / (ρ c_p) · (T_bath − T_j)
```

Equipment and instruments:

- Feed pump P-101: first-order lag of 3 s, 0–150 mL/min.
- Bath TC-101: lag of 60 s, heating at most 3 K/min and cooling at most 1.5 K/min, 20–150 °C.
- Outlet thermocouple TT-102: 5 s lag.
- FTIR analyser AT-101: reads A, B, C and D from the outlet after a 5 mL line (the delay is counted in volume),
  every 15 s, with 0.5% noise.

All noise comes from a seeded generator, so runs repeat exactly. Integration is fourth-order Runge–Kutta (RK4) with automatic substeps.

## Layout

| Folder | Contents |
|---|---|
| `sim/` | `model.py` (kinetics, balances, steady state), `plant.py` (equipment, instruments, disturbances) |
| `dcs/` | `system.py` (plant clock, setpoints, scenarios, alarms, historian), `server.py` (web server and JSON API) |
| `hmi/` | the screens (plain HTML, CSS and JavaScript, no build step) |
| `tests/` | model checks |
| `studies/` | offline studies |
