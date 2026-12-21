# Pendulum simulation

**Not like the other twins.** The others in this collection are chemical processes with time constants of minutes.
This one is a mechanical system, an inverted pendulum, whose time scale is a fraction of a second. It is here for fast
control: balancing, swing-up, and testing how quickly a controller can talk to a plant over OPC UA (Open Platform
Communications Unified Architecture).

A pendulum, a bob on a light rod, is turned at its pivot by a torque motor. Its angle is measured from upright: 0° is
balanced straight up, ±180° is hanging down, positive is the bob to the right. It starts hanging at rest. Like the other
twins it serves its own screens and an OPC UA server, so any controller can read it and write its torque from outside.

The plant is the one in [rl-control](https://github.com/abhaskar94/rl-control)'s `inverted-pendulum` (same equation,
convention and constants), rebuilt in this collection's twin architecture. It is mechanistic: Newton's second law for
rotation about the pivot.

- **Manipulated variable** (a setpoint of equipment): drive torque, MC-401, −3 to 3 N·m.
- **Measurements**: angle from the ZT-401 encoder, angular speed ST-401, the drive's torque reading.
- **Disturbances**: a steady side force on the bob, the bob's mass, the pivot's damping; pushes and gusts as scenarios.

What `tests/check_model.py` checks (13 checks):

- **Physics:**
  - hanging at rest stays at rest;
  - small swings have the period 2π√(L/g) = 2.006 s;
  - energy is conserved to 1e-11 J over 30 s with no damping;
  - near upright the angle grows as cosh(√(g/L) t), one unstable pole at +3.13 /s;
  - a steady torque balances gravity at the angle theory gives;
  - a push changes the speed by its impulse.
- **Equipment:** the drive's 5 ms lag, its ±3 N·m limit and its speed curve; a push ends by itself.
- **Instruments:** the encoder reads within half a count; the speed reading follows the true speed.
- **Numerics:**
  - 1 ms steps agree with 0.25 ms steps to 3e-12 rad;
  - the same seed gives the same run;
  - all 16 corners of the inputs stay finite;
  - controllable near upright;
  - 10 s of plant in about 0.03 s of computer time.

## Run it

Needs Python 3 with numpy and asyncua (`pip install -r requirements.txt`).

```
python run_hmi.py              # screens on http://localhost:8840, OPC UA on opc.tcp://localhost:4860/pendulum/
python tests/check_model.py    # model checks
python tests/opcua_timing.py   # with the twin running: how fast an OPC UA client can talk to it (see Timing)
```

`--host 0.0.0.0` makes the screens and the OPC UA server reachable from other machines; add `--secure` whenever you do
(see [Security](../FlowReactorControl/README.md#security); this twin works the same way). `--port`, `--opcua-port`
(0 turns the server off) and `--seed` are also available. To run it around the clock on a Raspberry Pi or any Linux
computer, see [Run a twin as a service](../README.md#run-a-twin-as-a-service).

## The screens

- **Overview** (`/`): the pendulum, drawn from its true angle, with the motor torque and the force on the bob as arrows
  and an energy gauge for swing-up. Below it the inputs, the OPC UA server with who sets the torque, the scenarios, and
  the angle, speed and torque with 20 s sparklines.
- **Hand controls**, under the inputs, with keys for each:
  - hold **◀ Torque** or **Torque ▶** (or the ← / → keys) for ∓1.5 N·m of drive torque; letting go sets it back to 0,
    as in rl-control. Only in Local: while a client sets the torque, the screen says so;
  - **◀ Push** and **Push ▶** (Shift+← / Shift+→) push the bob with 10 N for 0.1 s. These work in Remote too, to test a
    controller against a knock.
  - The keys do nothing while you are typing in a field, and a held key is let go if the window loses focus.
- **Speed**: real time, or slow motion at 0.5×, 0.25× or 0.1×. In slow motion the plant's 1 ms steps take 10 ms of
  your time at 0.1×, so a controller that can only manage 10 ms meets the pendulum as if it ran every millisecond.
- **Trends**: windows from 10 s to 20 min, a sample every 20 ms, CSV download. The angle is drawn round where it sits,
  so a pendulum swinging near the bottom shows as one line near 180°, not as dots at +180° and −180°.
- **Model**: the equation, equipment, instruments and every parameter, read from the code that runs.

## OPC UA server

Endpoint `opc.tcp://localhost:4860/pendulum/`, namespace `urn:digitaltwin:pendulum`, under `Objects/P401`. Every
numeric variable carries `EngineeringUnits` and `EURange`; source timestamps are plant time.

| Folder | Variables | Access |
|---|---|---|
| `Setpoints` | `MC401_TorqueSP` (N·m) | **the tag a controller writes**; accepted in Remote only; out-of-range values are refused |
| `Measurements` | `ZT401_Angle` (°, from upright, −180 to 180), `ST401_Speed` (°/s), `MC401_Torque` (N·m) | read |
| `Disturbances` | `SideForce` (N), `BobMass` (kg), `PivotDamping` (1/s) | read (set on the screens) |
| `Simulation` | `PlantTime`, `Speed`, `Paused`, `True_Angle`, `True_Speed`, `True_Torque`, `True_Energy`, `True_ForceOnBob` | read |
| `Control` | `Mode`, `SetpointWritesAccepted`, `ClientActive`, `ClosedLoop`, `Connections` | read |
| `Control` | `ClientName`, `ClientHeartbeat`, `ClientClosedLoop` | written by the client |

A client takes the torque the same way as on every twin in this collection: write a name to `Control/ClientName`, then
change `Control/ClientHeartbeat` every few seconds. The first heartbeat switches the plant to Remote, unless the
operator keeps the torque on the screen. If the heartbeat stops for 15 s, the plant goes back to Local and keeps its
torque (so a controller that dies leaves the last torque on: on a real rig a drive would have its own watchdog).

## Timing and OPC UA

Can OPC UA carry a 1 ms control loop? Measured with `tests/opcua_timing.py` on a Windows 11 laptop, client and twin on
the same computer, Python 3.14 and asyncua, 3 s per test:

| What | Median | 99th percentile |
|---|---|---|
| One read (request to answer) | 0.15 ms | 0.6 ms |
| One write | 0.14 ms | 0.6 ms |
| A control cycle: read angle and speed in one request, then write the torque | 0.30 ms | 1.0 ms |
| That cycle paced at 10 ms | 10.0 ms | 11.7 ms, none late |
| Paced at 5 ms | 5.0 ms | 6.2 ms, none late |
| Paced at 2 ms | 2.0 ms | 3.4 ms, 8% of cycles late |
| Paced at 1 ms | 1.15 ms | 2.8 ms, 43% of cycles late |
| Subscription: time between updates of a changing value | 2.7 ms | 5.4 ms |

What this means:

- **OPC UA client/server is request and answer over TCP.** On one computer a round trip is a fraction of a millisecond,
  but nothing bounds the worst case: Python's garbage collector, the operating system's scheduler and other programs
  all add delays of a millisecond or more now and then. A loop at 5–10 ms is reliable here; 2 ms mostly works; 1 ms
  misses its slot on almost half its cycles.
- **Windows needs its timer set to 1 ms.** By default Windows wakes a waiting program only every 15.6 ms, and asyncio
  (which asyncua uses) waits that way. Without the fix every loop above runs at 15–16 ms whatever is asked
  (`python tests/opcua_timing.py --coarse` shows it). The twin asks Windows for 1 ms resolution (`timeBeginPeriod`)
  because its timings are faster than 15.6 ms; a client on Windows must do the same. Linux needs nothing.
- **The twin refreshes its OPC UA values every 2 ms**, so a value read is at most about 2–3 ms old. The plant itself
  steps every 1 ms (fourth-order Runge–Kutta), so the encoder and the drive behave as they would at 1 kHz. This costs
  about 10% of one core on the laptop above, most of it the plant and the screens.
- **Over a network** add the network's own delay (not measured here): typically well under 1 ms on a wired local
  network, several ms and very uneven on Wi-Fi.
- **A guaranteed 1 ms needs other tools:** OPC UA PubSub over UDP (User Datagram Protocol) with TSN (time-sensitive
  networking) and a real-time operating system, a fieldbus such as EtherCAT, or the controller running in the same
  program or device as the plant. These are how real motion control reaches 1 ms and below.
- **This pendulum does not need 1 ms.** It falls away from upright with a time constant of 0.32 s; rl-control runs it
  at 20 ms steps. A balancing loop at 5–10 ms has plenty of margin, and slow motion lets a slower controller try
  harder cases.

## The model

```
dθ/dt = ω
dω/dt = (g/L) sin θ + (τm + F L cos θ) / (m L²) − c ω
dτm/dt = (τavail − τm) / Te
E = ½ m L² ω² + m g L (cos θ − 1)          energy from upright: 0 balanced, −2 m g L = −19.62 J hanging at rest
```

g = 9.81 m/s², L = 1 m, m = 1 kg, c = 0.001 /s, as in rl-control. τm is the motor's torque: it follows the clipped
setpoint τavail with a lag Te = 5 ms, and the torque available in the direction of motion falls linearly to zero at
the motor's top speed of 15 rad/s (rl-control clamps the speed at 15 rad/s instead). Braking torque is not limited.
F is the side force on the bob, plus any push or gust. With the 3 N·m limit the drive can hold the bob only within
±17.8° of upright; from further out, or from hanging, a controller has to pump energy in over several swings.

Equipment and instruments, this twin's own design:

- **MC-401 drive:** 5 ms torque lag, ±3 N·m, the speed curve above; its torque reading has noise σ 0.01 N·m.
- **ZT-401 encoder:** 4096 counts per turn (0.088°), read every millisecond, wrapped to ±180°.
- **ST-401 speed:** the count difference each millisecond, through a 10 ms filter.
- **Scenarios:** start 3° right of upright at rest; a 2 N gust for 2 s; the bob 50% heavier.

## A control problem to try

From hanging at rest, swing the pendulum up and balance it, using only the torque. 3 N·m cannot lift a 1 kg bob on a
1 m rod straight up (that needs 9.81 N·m), so the controller must swing it up by pumping energy (Åström & Furuta 2000),
then catch it within about ±17° and balance it. Then keep it up against pushes, a 2 N gust and a heavier bob, and find
the slowest loop period, and the most OPC UA delay, it still survives.

## References

1. The plant this twin reproduces (equation, angle convention, g, L, m, c and the torque limit): rl-control,
   `inverted-pendulum/env/pendulum.py`, https://github.com/abhaskar94/rl-control.
2. The energy from upright, and energy-based swing-up: Åström, K. J., & Furuta, K. (2000). Swinging up a pendulum by
   energy control. *Automatica*, 36(2), 287–295.

The drive, the encoder, the torque reading, the disturbances and the scenarios are this simulation's own design.

## Layout

| Folder | Contents |
|---|---|
| `sim/` | `model.py` (the equation and the drive), `plant.py` (encoder, torque reading, disturbances), `spec.py` (tags, ranges, timing, hand controls, trends and scenarios), `describe.py` (the Model panel) |
| `dcs/` | `system.py` (plant clock, setpoints, Local/Remote, scenarios, historian), `server.py` (web server and JSON API), `opcua_server.py`, `opcua_security.py`; all built from `sim/spec.py` |
| `hmi/` | the screens; only `process.js` (the graphic) is specific to this twin |
| `tests/` | `check_model.py` (model checks), `opcua_timing.py` (OPC UA timing) |
