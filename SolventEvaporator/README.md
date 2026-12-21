# Evaporator simulation

A simulated forced-circulation evaporator under vacuum. It concentrates a dilute aqueous solution, pictured here as an
active pharmaceutical ingredient (API) solution taken from about 5% to 25% before crystallisation. The evaporator has a
steam-heated heat exchanger, a separator, a water-cooled condenser, and a product pump. It serves its own screens and an OPC UA
(Open Platform Communications Unified Architecture) server, so any controller can read it and write its setpoints from
outside, as on a real plant.

The model is the published mechanistic model of Newell and Lee (1989): mass balances for the liquid, the solute and the
vapour, with heat-transfer relations for the evaporator and condenser. It is a square 3 × 3 problem that is close to linear
around its operating point, which makes it a baseline for linear model predictive control (MPC):

- **Manipulated variables** (setpoints of equipment): product flow (FIC-201), steam pressure (PIC-202), cooling water flow (FIC-203).
- **Controlled variables**: separator level (LT-201), product concentration (AT-201), operating pressure (PT-202).
- **Disturbances**: feed flow, feed concentration, feed temperature, cooling water temperature.

What makes it a fair linear baseline, checked by `tests/check_model.py`:

- **Controllable:** the linearised model has full rank (3).
- **Close to linear:** over ±10% moves of any input, no steady-state gain changes by more than 23%, and none changes sign.
- **Truly multivariable:** steam and cooling water each move both the level and the pressure.
- **An integrating level:** the level has no steady state of its own. With no control, any imbalance of feed, vapour and product makes it rise or fall steadily, until the separator empties or overflows.
- **Time constants of 10 and 18 minutes.**

## Run it

Needs Python 3 with numpy and asyncua (`pip install -r requirements.txt`).

```
python run_hmi.py            # screens on http://localhost:8830, OPC UA on opc.tcp://localhost:4850/evaporator/
python tests/check_model.py  # model checks
```

`--host 0.0.0.0` makes the screens and the OPC UA server reachable from other machines; add `--secure` whenever you do
(see [Security](../FlowReactorControl/README.md#security); this twin works the same way). `--port`, `--opcua-port`
(0 turns the server off) and `--seed` are also available. To run it around the clock on a Raspberry Pi or any Linux
computer, see [Run a twin as a service](../README.md#run-a-twin-as-a-service).

## The screens

- **Overview** (`/`): the process graphic, the inputs, the OPC UA server with who sets the setpoints, disturbance scenarios,
  and the level, concentration and pressure with short trends. Click the product pump or a valve to set it.
- **Trends**: step changes on the left, inputs in the middle, instrument readings on the right (up to 5 per column, with
  the true values as an option), moving through time, zoom and CSV download.
- **Model**: the equations, equipment, instruments and every parameter, read from the code that runs.
- There are no alarms, quality limits or loop states. Those belong to whatever controls the simulation.

## OPC UA server

Endpoint `opc.tcp://localhost:4850/evaporator/`, namespace `urn:digitaltwin:evaporator`, under `Objects/E201`. Every
numeric variable carries `EngineeringUnits` and `EURange`; source timestamps are plant time.

| Folder | Variables | Access |
|---|---|---|
| `Setpoints` | `FIC201_ProductFlowSP` (kg/min), `PIC202_SteamPressureSP` (kPa), `FIC203_CoolingWaterSP` (kg/min) | **the three tags a controller writes**; accepted in Remote only; out-of-range values are refused |
| `Measurements` | `LT201_Level`, `AT201_ProductConc`, `PT202_Pressure`, `TT201_ProductTemp`, `FT202_SteamFlow`, `TT204_CoolingWaterOut`, `FT201_ProductFlow`, `PT203_SteamPressure`, `FT203_CoolingWater` | read |
| `Disturbances` | `FeedFlow`, `FeedConc`, `FeedTemp`, `CoolingWaterTemp` | read (set on the screens) |
| `Simulation` | `PlantTime`, `Speed`, `Paused`, `True_*` (each reading without lag, delay or noise), `True_VapourFlow`, `True_SteamDuty` | read |
| `Control` | `Mode`, `SetpointWritesAccepted`, `ClientActive`, `ClosedLoop`, `Connections` | read |
| `Control` | `ClientName`, `ClientHeartbeat`, `ClientClosedLoop` | written by the client |

A client takes the setpoints the same way as on every twin in this collection:

1. Write a name to `Control/ClientName`.
2. Change `Control/ClientHeartbeat` every few seconds. The first heartbeat switches the plant to Remote, unless the operator keeps the setpoints on the screen.
3. Write the setpoints while `Control/SetpointWritesAccepted` is True.

If the heartbeat stops for 15 s, the plant goes back to Local and keeps its setpoints.

## The model

States (time in minutes): separator level `L2` (m), product concentration `X2` (%), operating pressure `P2` (kPa).

```
20 dL2/dt = F1 - F4 - F2                     liquid
20 dX2/dt = F1 X1 - F2 X2                    solute
 4 dP2/dt = F4 - F5                          vapour
T2 = 0.5616 P2 + 0.3126 X2 + 48.43           boiling liquor
T3 = 0.507 P2 + 55.0                         vapour
T100 = 0.1538 P100 + 90.0                    steam
Q100 = 0.16 (F1 + F3) (T100 - T2)            evaporator duty, kW
F4 = (Q100 - 0.07 F1 (T2 - T1)) / 38.5       vapour made
Q200 = 6.84 (T3 - T200) / (1 + 6.84 / (2 * 0.07 F200))   condenser duty, kW
F5 = Q200 / 38.5                             vapour condensed
```

Published operating point: feed 10 kg/min at 5% and 40 °C, product 2 kg/min, steam 194.7 kPa, cooling water 208 kg/min
at 25 °C, giving 25% product at 50.5 kPa with the level at 1 m. At start and reset the steam pressure is trimmed (to
194.6996 kPa) so the level holds exactly still.

Equipment and instruments, this twin's own design:

- **Equipment:**
  - product pump: 10 s lag;
  - steam valve: 30 s lag, at most 30 kPa/min;
  - cooling water valve: 10 s lag;
  - separator: 0–2 m, overflowing at the top; when it is empty, the product pump takes only what arrives.
- **Instruments:**
  - level and pressure transmitters: 2 s lags;
  - refractometer AT-201: 60 s sample line, a reading every 10 s, noise σ 0.06%;
  - product temperature: 10 s lag;
  - seeded noise on every reading.

## A control problem to try

Hold the product at 25% and the separator at 1 m, and keep the pressure near 50.5 kPa. Do it against the scenarios on the
overview (feed +10%, feed concentration −10%, cooling water +5 °C), using only the three setpoints. The level integrates,
so an open loop drifts away. Any controller must hold it.

## References

1. The model, its parameters and operating point: Newell, R. B., & Lee, P. L. (1989). *Applied Process Control: A Case
   Study*. Prentice Hall, Sydney.
2. The equations as reproduced for a control benchmark, used to check this code: US Patent 7,546,170 (2009), *Easily
   tuned and robust control algorithm for single or multiple variable systems*.

The pharmaceutical setting, the equipment lags and limits, the instruments, noise, separator limits and scenarios are this
simulation's own design.

## Layout

| Folder | Contents |
|---|---|
| `sim/` | `model.py` (the published model), `plant.py` (equipment, instruments, disturbances), `spec.py` (tags, ranges, trends and scenarios: everything the server and screens need), `describe.py` (the Model panel) |
| `dcs/` | `system.py` (plant clock, setpoints, Local/Remote, scenarios, historian), `server.py` (web server and JSON API), `opcua_server.py`, `opcua_security.py`; all built from `sim/spec.py` |
| `hmi/` | the screens; only `process.js` (the graphic) is specific to this process |
| `tests/` | model checks |
