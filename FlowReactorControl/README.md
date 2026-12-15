# Flow reactor digital twin

A simulated flow-chemistry plant: a 100 mL coil reactor in a heated bath, fed by a pump and watched by an inline
Fourier-transform infrared (FTIR) analyser, with a browser-based human–machine interface (HMI) to run it.
It is the test bed for comparing linear model predictive control (MPC), nonlinear MPC (NMPC) and reinforcement learning (RL)
on the same process. It is the simulation only: it serves its own operator screens and an OPC UA (Open Platform
Communications Unified Architecture) server, so any controller or tool can read it and write its setpoints from outside.
Modelling and control live in a separate project, [AdvancedProcessControl](https://github.com/abhaskar94/AdvancedProcessControl),
which connects to this server as an OPC UA client.

## Run it

Needs Python 3 with numpy and asyncua (`pip install -r requirements.txt`).

```
python run_hmi.py            # HMI on http://localhost:8810, OPC UA on opc.tcp://localhost:4840/flowreactor/
python tests/check_model.py  # model checks
python studies/open_loop.py  # open-loop disturbance study, writes studies/out/
```

`--host 0.0.0.0` makes the HMI and the OPC UA server reachable from other machines on the network; `--port`,
`--opcua-port` (0 turns the server off) and `--seed` are also available.

## The screens

- **Overview** (`/`): a 3-D process graphic (the coil turns are coloured by product concentration in each model cell),
  setpoints for the pump, bath and disturbances, the control mode (Local or Remote), test scenarios, and the critical
  quality attributes (CQAs) with short trends. Every header links Overview and Trends and has a light/dark switch.
- **Trends**: three columns. Step changes on the left (type a value or click a step); **inputs** in the middle (pump and
  bath setpoints with their readings, and the feed and reagent disturbances); **outputs** on the right (product B, residual A,
  impurities C and D, outlet and coil temperatures). Pick up to 5 trends per column with the tick boxes. Each change is marked
  on the charts, and hovering reads every chart at one moment.
- **Plant clock**: the plant has a date and time, starting at the moment of the last reset and running at the simulation speed.
- **Download CSV**: every 2 s sample in the chosen window, with a timestamp, every input and reading, the true values and the
  setpoint changes.
- **Model** (button in the header): the equations, the instruments and every parameter, read from the code that runs.
- **Control mode**: **Local**, the operator sets the pump and bath setpoints; **Remote**, an OPC UA client may write them and
  the setpoint boxes on the screens are locked. The header shows Open loop, Remote (no client or loop open) or Closed loop.
- Speed: pause, 1×, 10×, 60× or 300× real time.

## OPC UA server

Endpoint `opc.tcp://localhost:4840/flowreactor/`, namespace `urn:digitaltwin:flowreactor`, under `Objects/R101`. Every
variable has a description, and the numeric ones carry `EngineeringUnits` and `EURange`, so a client can learn the process
by browsing. Source timestamps are plant time.

| Folder | Variables | Access |
|---|---|---|
| `Setpoints` | `P101_FlowSP` (mL/min), `TC101_BathSP` (°C) | written by a client in Remote only; out-of-range values are refused |
| `Measurements` | `FT101_Flow`, `TT101_Bath`, `TT102_Outlet`, `AT101_A`, `AT101_B`, `AT101_C`, `AT101_D` | read |
| `Disturbances` | `FeedConcA`, `FeedTemp`, `ReagentActivity` | read (set on the HMI) |
| `Simulation` | `PlantTime`, `Speed`, `Paused`, true outlet values, `HottestPoint` | read |
| `Control` | `Mode`, `ClientActive`, `ClosedLoop` | read |
| `Control` | `ClientName`, `ClientHeartbeat`, `ClientClosedLoop` | written by the client |

A client that holds the plant in Remote changes `ClientHeartbeat` at least every few seconds; if it stops for 15 s the plant
goes back to Local and keeps its last setpoints. In Local, setpoint writes are refused with `BadUserAccessDenied`.
There is no security yet (security policy None, anonymous access), so keep the server on localhost or a trusted network.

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
| `dcs/` | `system.py` (plant clock, setpoints, Local/Remote, scenarios, alarms, historian), `server.py` (web server and JSON API), `opcua_server.py` (OPC UA server) |
| `hmi/` | the screens (plain HTML, CSS and JavaScript, no build step) |
| `tests/` | model checks |
| `studies/` | offline studies |
