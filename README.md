# Digital twin experiments

Open-source process simulations ("digital twins") built from models in the published literature, for testing control
strategies on realistic problems. Each twin is a plant you run, not a script: it keeps time, serves simple screens of
its equipment, and has an OPC UA (Open Platform Communications Unified Architecture) server. Any controller, in any
language, can read the twin and write its setpoints over that server, the same way it would on a real plant.

| Twin | Process | Model from | Screens / OPC UA ports |
|---|---|---|---|
| [FlowReactorControl](FlowReactorControl/) | Coil flow reactor in a heated bath, with feed pump, bath and inline FTIR (Fourier-transform infrared) analyser | Van de Vusse (1964) reaction scheme, Klatt & Engell (1998) parameters | 8810 / 4840 |
| [SolventEvaporator](SolventEvaporator/) | Forced-circulation evaporator under vacuum concentrating an API (active pharmaceutical ingredient) solution: steam-heated exchanger, separator, condenser. A near-linear 3 × 3 baseline for linear MPC (model predictive control) | Newell & Lee (1989) | 8830 / 4850 |
| [InvertedPendulum](InvertedPendulum/) | (Not like the others: the others are chemical processes, and this is not a process but an inverted pendulum, a mechanical system that moves in fractions of a second.) A pendulum on a torque motor, with encoder, to swing up and balance; for fast control and for testing OPC UA timing. Arrow keys drive and push it by hand | [rl-control](https://github.com/abhaskar94/rl-control)'s inverted pendulum; Åström & Furuta (2000) | 8840 / 4860 |

## What every twin has

- **A model from the literature, cited.** The twin's README and its Model panel list the papers its equations and
  parameters come from, and say which parts (equipment, instruments, disturbances) are the twin's own design.
- **Real equipment around the model.** The inputs are setpoints of equipment (a pump, a heater), which respond with
  their own lags and limits. Measurements come from instruments with lags, delays and noise; the noise is seeded, so a
  run repeats exactly. The true values are published separately, for checking estimators.
- **An OPC UA server** with the same layout in every twin, so a client written for one works on the others:
  - namespace `urn:digitaltwin:<twin>`, one object per process unit, with the folders `Setpoints`, `Measurements`,
    `Disturbances`, `Simulation` and `Control`;
  - engineering units (`EngineeringUnits`) and ranges (`EURange`) on every numeric variable, and plant-time source timestamps;
  - **Local / Remote**: a client may write setpoints only after the operator switches the twin to Remote;
  - a client heartbeat (`ClientHeartbeat`): if a client in Remote stops for 15 s, the twin goes back to Local and keeps its setpoints;
  - optional encryption with a username and password (`--secure`).
- **Simple process screens**: the equipment with its live values, and trends with CSV download. The plant has a clock and
  runs at 1×, 10×, 60× or 300× real time (the pendulum: real time or slow motion, down to 0.1×).
- **No control code.** Controllers run as separate programs and connect as OPC UA clients, for example
  [AdvancedProcessControl](https://github.com/abhaskar94/AdvancedProcessControl).
- **Model checks** in each twin's `tests/` folder.

## Run a twin

Each twin runs on its own with Python 3. See its README, for example:

```
cd FlowReactorControl
pip install -r requirements.txt
python run_hmi.py
```

## Run a twin as a service

On any Linux computer with systemd (a Raspberry Pi works), a twin can run around the clock: it starts at boot,
restarts if it stops, and serves its screens and an encrypted OPC UA server to the network.

```
git clone https://github.com/abhaskar94/DigitalTwinExperiments.git
cd DigitalTwinExperiments
deploy/install.sh FlowReactorControl
```

The script makes the twin's Python environment, asks for an OPC UA username and password the first time, and installs
the systemd user service `digitaltwin@FlowReactorControl` ([deploy/digitaltwin@.service](deploy/digitaltwin@.service)).
To update, run `git pull` and the same script again. Several twins can run side by side, since each has its own ports.
The start options can be changed in `~/.config/digitaltwins/<twin>.env`, for example
`TWIN_ARGS=--host 0.0.0.0 --secure --port 8810 --opcua-port 4840`.

```
journalctl --user -u digitaltwin@FlowReactorControl -f      # its log
systemctl --user stop digitaltwin@FlowReactorControl        # stop it
systemctl --user disable --now digitaltwin@FlowReactorControl   # remove it
```

A twin keeps its state in memory: a restart starts the plant again from its starting steady state.

## Related

- [AdvancedProcessControl](https://github.com/abhaskar94/AdvancedProcessControl): modelling, estimation and model
  predictive control (MPC), connecting to these twins over OPC UA.
- [rl-control](https://github.com/abhaskar94/rl-control): reinforcement learning (RL) control experiments.

## Licence

[MIT](LICENSE): anyone may use, change and share these twins, commercial use included, as long as the copyright notice
stays with the code. The models come from the papers cited in each twin's README; please cite those papers, too.
