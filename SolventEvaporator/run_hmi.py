"""Start the plant simulation, its OPC UA server and the process screens.

  python run_hmi.py                       # screens http://localhost:8830, OPC UA opc.tcp://localhost:4850/evaporator/
  python run_hmi.py --host 0.0.0.0        # both reachable from other machines on the network
  python run_hmi.py --opcua-port 0        # no OPC UA server
  python run_hmi.py --host 0.0.0.0 --secure
      # encrypted OPC UA with a username and password (add users with: python -m dcs.opcua_security add-user <name>)
"""
import argparse
import os
import sys

PROJECT_DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, PROJECT_DIR)
from dcs.server import serve      # noqa: E402
from dcs.system import System, fine_timer     # noqa: E402
from sim.spec import TWIN          # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("--host", default="127.0.0.1")
ap.add_argument("--port", type=int, default=TWIN["http_port"])
ap.add_argument("--opcua-port", type=int, default=TWIN["opcua_port"])
ap.add_argument("--seed", type=int, default=0)
ap.add_argument("--secure", action="store_true",
                help="OPC UA signed and encrypted, with a username and password; anonymous clients refused")
ap.add_argument("--users", default=None, help="OPC UA users file (default ~/.config/digitaltwins/opcua_users.json)")
ap.add_argument("--pki", default=None, help="folder for the server certificate (default ~/.config/digitaltwins/pki)")
args = ap.parse_args()

fine_timer()
system = System(seed=args.seed)
system.start()
if args.opcua_port:
    try:
        from dcs import opcua_security
        from dcs.opcua_server import PlantOpcServer
        opc = PlantOpcServer(system, args.host, args.opcua_port, secure=args.secure,
                             users=args.users or opcua_security.DEFAULT_USERS, pki=args.pki or opcua_security.DEFAULT_PKI)
        how = "encrypted, username and password" if args.secure else "no security: anonymous, unencrypted"
        print(f"OPC UA server on {opc.start()} ({how})", flush=True)
        if not args.secure and args.host not in ("127.0.0.1", "localhost"):
            print("Warning: the OPC UA server is open to the network with no security. Use --secure.", flush=True)
    except ImportError:
        print("OPC UA server off: install asyncua (pip install -r requirements.txt)", flush=True)
    except RuntimeError as e:
        print(e, flush=True)
        if args.secure:
            sys.exit(1)       # never fall back to an open server when security was asked for
httpd = serve(system, args.host, args.port)
try:
    from dcs.opcua_security import advertised_host
    shown = advertised_host(args.host)
except ImportError:
    shown = args.host
print(f"{TWIN['title']} screens on http://{shown}:{args.port}", flush=True)
try:
    httpd.serve_forever()
except KeyboardInterrupt:
    pass
