"""OPC UA server in front of the plant: every reading, the setpoints, and Local/Remote control.

Any OPC UA client (a controller, a step-test runner, UaExpert) browses the address space, reads the
values with their engineering units and ranges, and writes the pump and bath setpoints while the
operator has the plant in Remote. In Local the server refuses those writes (BadUserAccessDenied).

Address space, namespace "urn:digitaltwin:flowreactor":
  Objects/R101/
    Setpoints/     P101_FlowSP, TC101_BathSP      THE TWO TAGS A CONTROLLER WRITES (accepted in Remote)
    Measurements/  FT101_Flow, TT101_Bath, TT102_Outlet, AT101_A..D
    Disturbances/  FeedConcA, FeedTemp, ReagentActivity             (set on the HMI only)
    Simulation/    PlantTime, Speed, Paused, True_A..D, True_Outlet, HottestPoint
    Control/       Mode ("Local"/"Remote"), SetpointWritesAccepted, ClientActive, ClosedLoop, Connections (read only)
                   ClientName, ClientHeartbeat, ClientClosedLoop    (written by the client)
A client takes the setpoints by writing ClientHeartbeat (any changing number, at least every few seconds):
the first heartbeat switches the plant to Remote, unless the operator keeps the setpoints on the screen. If the
heartbeat stops for 15 s the plant goes back to Local. The operator's "Disconnect client" closes every client
connection and keeps the setpoints on the screen; a client that reconnects can then only read until the operator
lets a client take them again. Source timestamps are plant time.

Security: off by default (SecurityPolicy None, anonymous), which is fine on localhost. With secure=True
(run_hmi.py --secure) the endpoints are signed and encrypted and every client logs in with a username and
password; see dcs/opcua_security.py.
"""
import asyncio
import datetime as dt
import logging
import threading

from asyncua import Server, ua

from sim import plant as plant_mod

from . import opcua_security

NS_URI = "urn:digitaltwin:flowreactor"
APP_URI = "urn:digitaltwin:flowreactor:server"
UTC = dt.timezone.utc
D, S, B, U = ua.VariantType.Double, ua.VariantType.String, ua.VariantType.Boolean, ua.VariantType.UInt32

# folder, browse name, description, unit, low, high, variant type, getter(values) -> value
TAGS = [
    ("Setpoints", "P101_FlowSP", "SETPOINT to write: P-101 feed pump flow. Accepted while SetpointWritesAccepted is True (Mode Remote)", "mL/min", 0.0, plant_mod.PUMP_MAX, D, lambda v: v["inputs"]["pump_sp"]),
    ("Setpoints", "TC101_BathSP", "SETPOINT to write: TC-101 bath temperature. Accepted while SetpointWritesAccepted is True (Mode Remote)", "°C", plant_mod.BATH_MIN, plant_mod.BATH_MAX, D, lambda v: v["inputs"]["bath_sp"]),
    ("Measurements", "FT101_Flow", "FT-101 feed flow", "mL/min", 0.0, plant_mod.PUMP_MAX, D, lambda v: v["meas"]["FT101_flow"]),
    ("Measurements", "TT101_Bath", "TT-101 bath temperature", "°C", 0.0, 160.0, D, lambda v: v["meas"]["TT101_bath"]),
    ("Measurements", "TT102_Outlet", "TT-102 reactor outlet temperature", "°C", 0.0, 160.0, D, lambda v: v["meas"]["TT102_outlet"]),
    ("Measurements", "AT101_A", "AT-101 FTIR, residual A at the outlet", "mol/L", 0.0, 8.0, D, lambda v: v["meas"]["AT101_A"]),
    ("Measurements", "AT101_B", "AT-101 FTIR, product B at the outlet", "mol/L", 0.0, 8.0, D, lambda v: v["meas"]["AT101_B"]),
    ("Measurements", "AT101_C", "AT-101 FTIR, impurity C at the outlet", "mol/L", 0.0, 8.0, D, lambda v: v["meas"]["AT101_C"]),
    ("Measurements", "AT101_D", "AT-101 FTIR, impurity D at the outlet", "mol/L", 0.0, 8.0, D, lambda v: v["meas"]["AT101_D"]),
    ("Disturbances", "FeedConcA", "Feed concentration of A", "mol/L", 0.0, 8.0, D, lambda v: v["inputs"]["CA0"]),
    ("Disturbances", "FeedTemp", "Feed temperature", "°C", 0.0, 60.0, D, lambda v: v["inputs"]["Tin"]),
    ("Disturbances", "ReagentActivity", "Reagent activity (1 = nominal)", "", 0.3, 2.0, D, lambda v: v["inputs"]["act"]),
    ("Simulation", "PlantTime", "Plant seconds since the last reset", "s", None, None, D, lambda v: v["t"]),
    ("Simulation", "Speed", "Simulation speed, times real time", "", None, None, D, lambda v: float(v["speed"])),
    ("Simulation", "Paused", "Simulation paused", None, None, None, B, lambda v: bool(v["paused"])),
    ("Simulation", "True_A", "True residual A at the outlet (no delay or noise)", "mol/L", 0.0, 8.0, D, lambda v: v["truth"]["A"]),
    ("Simulation", "True_B", "True product B at the outlet", "mol/L", 0.0, 8.0, D, lambda v: v["truth"]["B"]),
    ("Simulation", "True_C", "True impurity C at the outlet", "mol/L", 0.0, 8.0, D, lambda v: v["truth"]["C"]),
    ("Simulation", "True_D", "True impurity D at the outlet", "mol/L", 0.0, 8.0, D, lambda v: v["truth"]["D"]),
    ("Simulation", "True_Outlet", "True outlet temperature", "°C", 0.0, 160.0, D, lambda v: v["truth"]["T_out"]),
    ("Simulation", "HottestPoint", "Hottest point in the coil", "°C", 0.0, 160.0, D, lambda v: v["truth"]["T_max"]),
    ("Control", "Mode", "Local: the setpoints are set on the simulation's screen. Remote: an OPC UA client writes them.", None, None, None, S,
     lambda v: "Remote" if v["mode"] == "remote" else "Local"),
    ("Control", "SetpointWritesAccepted", "True when writes to the Setpoints folder are accepted (Mode Remote)", None, None, None, B,
     lambda v: v["mode"] == "remote"),
    ("Control", "Connections", "Open OPC UA client connections", "", None, None, D, lambda v: float(v["connections"])),
    ("Control", "ClientActive", "A client has written ClientHeartbeat in the last 15 s", None, None, None, B, lambda v: bool(v["client_active"])),
    ("Control", "ClosedLoop", "Remote, client active and running its controller", None, None, None, B, lambda v: bool(v["closed_loop"])),
]
SETPOINTS = {"P101_FlowSP": "pump_sp", "TC101_BathSP": "bath_sp"}
FOLDER_DESC = {
    "Setpoints": "The setpoints a controller writes: P101_FlowSP (feed pump flow) and TC101_BathSP (bath temperature). "
                 "Accepted while Control/SetpointWritesAccepted is True.",
    "Measurements": "Instrument readings, with their lags, delays and noise. Read only.",
    "Disturbances": "Feed and reagent conditions, set on the simulation's screen. Read only.",
    "Simulation": "Plant time, speed and the true values without instrument delay or noise. Read only.",
    "Control": "Who sets the setpoints, and the tags a client writes to hold them (ClientName, ClientHeartbeat, ClientClosedLoop).",
}
CLIENT_TAGS = [("ClientName", "Name of the client holding Remote (written by the client)", S, ""),
               ("ClientHeartbeat", "Counter the client changes every few seconds while it is connected", U, 0),
               ("ClientClosedLoop", "The client sets this True while its controller writes the setpoints", B, False)]


class PlantOpcServer:
    def __init__(self, system, host="127.0.0.1", port=4840, secure=False,
                 users=opcua_security.DEFAULT_USERS, pki=opcua_security.DEFAULT_PKI):
        self.system = system
        self.host, self.secure, self.users, self.pki = host, secure, users, pki
        self.endpoint = f"opc.tcp://{opcua_security.advertised_host(host)}:{port}/flowreactor/"
        self._bind = f"opc.tcp://{host}:{port}/flowreactor/"
        self.ready = threading.Event()
        self.error = None
        self.thread = threading.Thread(target=self._thread, daemon=True, name="opcua-server")

    def start(self, timeout=20):
        self.thread.start()
        self.ready.wait(timeout)
        if self.error:
            raise RuntimeError(self.error)
        self.system.opcua_endpoint = self.endpoint
        self.system.opcua_secure = self.secure
        return self.endpoint

    def _thread(self):
        logging.getLogger("asyncua").setLevel(logging.CRITICAL)
        try:
            asyncio.run(self._main())
        except Exception as e:      # port taken, etc.: the HMI still runs
            self.error = f"OPC UA server did not start: {e}"
            self.ready.set()

    async def _main(self):
        srv = Server(user_manager=opcua_security.PasswordUserManager(self.users) if self.secure else None)
        await srv.init()
        srv.set_endpoint(self._bind)
        srv.set_server_name("R-101 flow reactor simulation")
        await srv.set_application_uri(APP_URI)
        if self.secure:
            await opcua_security.secure(srv, APP_URI, self.host, self.users, self.pki)
        else:
            srv.set_security_policy([ua.SecurityPolicyType.NoSecurity])
        idx = await srv.register_namespace(NS_URI)
        root = await srv.nodes.objects.add_object(idx, "R101")
        folders, self.nodes = {}, {}
        for folder, name, desc, unit, lo, hi, vt, get in TAGS:
            if folder not in folders:
                folders[folder] = await root.add_folder(idx, folder)
                if folder in FOLDER_DESC:
                    await folders[folder].write_attribute(ua.AttributeIds.Description,
                                                          ua.DataValue(ua.Variant(ua.LocalizedText(FOLDER_DESC[folder]))))
            node = await folders[folder].add_variable(ua.NodeId(f"R101.{folder}.{name}", idx), name,
                                                      ua.Variant(False if vt == B else "" if vt == S else 0.0, vt))
            await node.write_attribute(ua.AttributeIds.Description, ua.DataValue(ua.Variant(ua.LocalizedText(desc))))
            if unit is not None:
                await node.add_property(0, "EngineeringUnits", ua.EUInformation(
                    NamespaceUri="http://www.opcfoundation.org/UA/units/un/cefact", UnitId=-1,
                    DisplayName=ua.LocalizedText(unit), Description=ua.LocalizedText(unit)))
            if lo is not None:
                await node.add_property(0, "EURange", ua.Range(Low=lo, High=hi))
            if name in SETPOINTS:
                await node.set_writable()
            self.nodes[name] = (node, vt, get)
        self.client_nodes = {}
        for name, desc, vt, init in CLIENT_TAGS:
            node = await folders["Control"].add_variable(ua.NodeId(f"R101.Control.{name}", idx), name, ua.Variant(init, vt))
            await node.write_attribute(ua.AttributeIds.Description, ua.DataValue(ua.Variant(ua.LocalizedText(desc))))
            await node.set_writable()
            self.client_nodes[node.nodeid] = name
        self.sp_nodes = {self.nodes[n][0].nodeid: f for n, f in SETPOINTS.items()}
        self._guard_writes(srv)
        async with srv:
            loop = asyncio.get_running_loop()
            self.system.on_disconnect = lambda: loop.call_soon_threadsafe(self._disconnect_all, srv)
            self.ready.set()
            while True:
                await self._publish(srv)
                await asyncio.sleep(0.5)

    def _guard_writes(self, srv):
        """Setpoint writes go through the plant's own checks (Remote only, in range); client tags update the watchdog."""
        svc = srv.iserver.attribute_service
        original = svc.write
        sysm = self.system

        async def guarded(params, *args, **kwargs):
            results, passthrough = [None] * len(params.NodesToWrite), []
            for i, wv in enumerate(params.NodesToWrite):
                is_value = wv.AttributeId == ua.AttributeIds.Value
                value = wv.Value.Value.Value if wv.Value and wv.Value.Value else None
                if is_value and wv.NodeId in self.sp_nodes:
                    try:
                        sysm.write(self.sp_nodes[wv.NodeId], value, source="opcua")
                        results[i] = ua.StatusCode(ua.StatusCodes.Good)
                    except PermissionError:
                        results[i] = ua.StatusCode(ua.StatusCodes.BadUserAccessDenied)
                    except ValueError:
                        results[i] = ua.StatusCode(ua.StatusCodes.BadOutOfRange)
                    continue
                if is_value and wv.NodeId in self.client_nodes:
                    name = self.client_nodes[wv.NodeId]
                    if name == "ClientName":
                        sysm.client_update(name=value or "")
                    elif name == "ClientHeartbeat":
                        sysm.client_update(heartbeat=True)
                    else:
                        sysm.client_update(closed_loop=bool(value))
                passthrough.append(i)
            if passthrough:
                sub = ua.WriteParameters(NodesToWrite=[params.NodesToWrite[i] for i in passthrough])
                for i, code in zip(passthrough, await original(sub, *args, **kwargs)):
                    results[i] = code
            return results

        svc.write = guarded

    @staticmethod
    def _disconnect_all(srv):
        """Close every client connection (the operator took the setpoints back)."""
        for transport in list(srv.iserver.asyncio_transports):
            transport.close()

    async def _publish(self, srv):
        self.system.opcua_connections = len(srv.iserver.asyncio_transports)
        v = self.system.opc_values()
        stamp = dt.datetime.fromtimestamp(v["epoch0"] + v["t"], UTC)
        now = dt.datetime.now(UTC)
        for name, (node, vt, get) in self.nodes.items():
            try:
                val = get(v)
                if vt == D:
                    val = float(val)
            except (KeyError, TypeError, ValueError):
                continue
            await srv.write_attribute_value(node.nodeid, ua.DataValue(ua.Variant(val, vt), SourceTimestamp=stamp,
                                                                       ServerTimestamp=now))
