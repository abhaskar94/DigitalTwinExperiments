"""Start the plant simulation, its OPC UA server and the process HMI.

  python run_hmi.py                       # HMI http://localhost:8810, OPC UA opc.tcp://localhost:4840/flowreactor/
  python run_hmi.py --host 0.0.0.0        # both reachable from other machines on the network
  python run_hmi.py --opcua-port 0        # no OPC UA server
"""
import argparse
import os
import sys

PROJECT_DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, PROJECT_DIR)
from dcs.server import serve      # noqa: E402
from dcs.system import System     # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("--host", default="127.0.0.1")
ap.add_argument("--port", type=int, default=8810)
ap.add_argument("--opcua-port", type=int, default=4840)
ap.add_argument("--seed", type=int, default=0)
args = ap.parse_args()

system = System(seed=args.seed)
system.start()
if args.opcua_port:
    try:
        from dcs.opcua_server import PlantOpcServer
        print(f"OPC UA server on {PlantOpcServer(system, args.host, args.opcua_port).start()}", flush=True)
    except ImportError:
        print("OPC UA server off: install asyncua (pip install -r requirements.txt)", flush=True)
    except RuntimeError as e:
        print(e, flush=True)
httpd = serve(system, args.host, args.port)
print(f"Flow reactor HMI on http://{'localhost' if args.host == '127.0.0.1' else args.host}:{args.port}", flush=True)
try:
    httpd.serve_forever()
except KeyboardInterrupt:
    pass
