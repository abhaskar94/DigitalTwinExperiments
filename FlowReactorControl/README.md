# Flow reactor simulation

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

`--host 0.0.0.0` makes the HMI and the OPC UA server reachable from other machines on the network; add `--secure`
whenever you do (see [Security](#security)). `--port`, `--opcua-port` (0 turns the server off) and `--seed` are also available.

To keep it running on a small Linux computer (a Raspberry Pi works), starting at boot and restarting if it stops,
see [Run it as a service](../README.md#run-a-twin-as-a-service).

## The screens

The screens show the process, not a control room: there are no alarms, quality limits or loop states. Those belong to
whatever controls the simulation.

- **Overview** (`/`): a 3-D process graphic (the coil turns are coloured by product concentration in each model cell),
  the inputs (pump and bath setpoints, and the feed and reagent disturbances), the OPC UA server with who sets the
  setpoints, disturbance scenarios, and the analyser's four readings with short trends. Every header links Overview and
  Trends and has a light/dark switch.
- **Trends**: three columns. Step changes on the left (type a value or click a step); **inputs** in the middle (pump and
  bath setpoints with their readings, and the feed and reagent disturbances); **outputs** on the right (product B, residual A,
  impurities C and D, outlet and coil temperatures). Pick up to 5 trends per column with the tick boxes. Each change is marked
  on the charts, and hovering reads every chart at one moment.
- **Plant clock**: the plant has a date and time, starting at the moment of the last reset and running at the simulation speed.
- **Download CSV**: every 2 s sample in the chosen window, with a timestamp, every input and reading, the true values and the
  setpoint changes.
- **Model** (button in the header): the equations, the instruments and every parameter, read from the code that runs.
- **Who sets the pump and bath setpoints** (OPC UA server panel): **this screen** (OPC UA mode `Local`) or an **OPC UA
  client** (mode `Remote`). A client takes them as soon as it connects and starts its heartbeat; the pump and bath boxes
  on both screens then grey out and a bar names the client. **Disconnect client** closes the client's connection and
  gives the setpoints back to the screen; a client that reconnects can then only read until you press **Allow a
  client**. **Keep them here** stops any client from taking them. The panel also shows the server address and how many
  clients are connected. The disturbances can always be set on the screen.
- Speed: pause, 1×, 10×, 60× or 300× real time.

## OPC UA server

Endpoint `opc.tcp://localhost:4840/flowreactor/`, namespace `urn:digitaltwin:flowreactor`, under `Objects/R101`. Every
variable has a description, and the numeric ones carry `EngineeringUnits` and `EURange`, so a client can learn the process
by browsing. Source timestamps are plant time.

| Folder | Variables | Access |
|---|---|---|
| `Setpoints` | `P101_FlowSP` (mL/min), `TC101_BathSP` (°C) | **the two tags a controller writes**; accepted in Remote only; out-of-range values are refused |
| `Measurements` | `FT101_Flow`, `TT101_Bath`, `TT102_Outlet`, `AT101_A`, `AT101_B`, `AT101_C`, `AT101_D` | read |
| `Disturbances` | `FeedConcA`, `FeedTemp`, `ReagentActivity` | read (set on the HMI) |
| `Simulation` | `PlantTime`, `Speed`, `Paused`, true outlet values, `HottestPoint` | read |
| `Control` | `Mode`, `SetpointWritesAccepted`, `ClientActive`, `ClosedLoop`, `Connections` | read |
| `Control` | `ClientName`, `ClientHeartbeat`, `ClientClosedLoop` | written by the client |

To control the plant, a client:

1. writes its name to `Control/ClientName` (optional, shown on the screen);
2. changes `Control/ClientHeartbeat` (any new number) at least every few seconds. The first heartbeat switches the plant
   to Remote, unless the operator keeps the setpoints on the screen;
3. checks `Control/SetpointWritesAccepted`, then writes `Setpoints/P101_FlowSP` and `Setpoints/TC101_BathSP`.

If the heartbeat stops for 15 s the plant goes back to Local and keeps its last setpoints, and the client takes them
again when its heartbeat returns. If the operator presses **Disconnect client**, the server closes every client
connection and keeps the setpoints on the screen until the operator allows a client again. In Local, setpoint writes are
refused with `BadUserAccessDenied`.

### Security

By default the server has no security (security policy None, anonymous access), so it works on a laptop with no setup.
Keep it on localhost like that. Before the server is reachable from a network, start it with `--secure`:

```
python -m dcs.opcua_security add-user <name>      # once: asks for a password (at least 8 characters)
python run_hmi.py --host 0.0.0.0 --secure
```

With `--secure` the server offers only signed and encrypted endpoints (Basic256Sha256 and Aes256Sha256RsaPss, both
SignAndEncrypt), refuses anonymous clients and lets a client in only with a username and password from the users file.
It makes its own self-signed certificate on first start. The users file keeps a salted hash of each password, never the
password. Both live in `~/.config/digitaltwins/` (shared by every twin on the machine; `--users` and `--pki` change that).
`remove-user` and `list-users` manage the file; changes apply to the next login without a restart. Client certificates
are not checked against a trust list, so the password is what keeps others out.

A client connects with the same security policy and its own certificate, for example with asyncua:

```python
client = Client("opc.tcp://<host>:4840/flowreactor/")
client.application_uri = "urn:example:client"          # must match the URI in the client certificate
await client.set_security_string("Basic256Sha256,SignAndEncrypt,client_cert.der,client_key.pem")
client.set_user("<name>")
client.set_password("<password>")
```

The operator screens (HMI) have no login. On a network, anyone who can open the page can change the operator inputs.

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

## A control problem to try

The simulation has no quality limits of its own. One way to pose the control problem, used in `studies/open_loop.py`:
hold product B at about 1.43 mol/L (at least 1.38) while residual A stays at or below 1.60, impurity C at or below 1.40
and impurity D at or below 0.60 mol/L, against the feed and reagent disturbances, using only the pump and bath setpoints.

## References

The reaction scheme and the kinetic and thermal parameters come from the literature. The reactor as a coil of 10 cells
in a bath, the wall heat transfer, the pump, bath, instruments, noise and disturbances are this simulation's own design.

1. Reaction scheme A → B → C, 2A → D: Van de Vusse, J. G. (1964). Plug-flow type reactor versus tank reactor.
   *Chemical Engineering Science*, 19(12), 994–997. [doi:10.1016/0009-2509(64)85109-5](https://doi.org/10.1016/0009-2509(64)85109-5)
2. Rate constants, activation energies, reaction enthalpies, density and heat capacity: Klatt, K.-U., & Engell, S. (1998).
   Gain-scheduling trajectory control of a continuous stirred tank reactor. *Computers & Chemical Engineering*, 22(4–5), 491–502.
3. The parameter values as used in the do-mpc CSTR example: Fiedler, F., Karg, B., Lüken, L., Brandner, D., Heinlein, M.,
   Brabender, F., & Lucia, S. (2023). do-mpc: Towards FAIR nonlinear and robust model predictive control.
   *Control Engineering Practice*, 140, 105676. [doi:10.1016/j.conengprac.2023.105676](https://doi.org/10.1016/j.conengprac.2023.105676)

The same list is in the HMI's Model panel (`sim/describe.py`).

## Layout

| Folder | Contents |
|---|---|
| `sim/` | `model.py` (kinetics, balances, steady state), `plant.py` (equipment, instruments, disturbances) |
| `dcs/` | `system.py` (plant clock, setpoints, Local/Remote, scenarios, historian), `server.py` (web server and JSON API), `opcua_server.py` (OPC UA server), `opcua_security.py` (optional encryption and user login) |
| `hmi/` | the screens (plain HTML, CSS and JavaScript, no build step) |
| `tests/` | model checks |
| `studies/` | offline studies |
