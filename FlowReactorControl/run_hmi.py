"""Start the plant simulation and serve the HMI.

  python run_hmi.py                 # http://localhost:8810
  python run_hmi.py --host 0.0.0.0  # reachable from other machines on the network
"""
import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from dcs.server import serve      # noqa: E402
from dcs.system import System     # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("--host", default="127.0.0.1")
ap.add_argument("--port", type=int, default=8810)
ap.add_argument("--seed", type=int, default=0)
args = ap.parse_args()

system = System(seed=args.seed)
system.start()
httpd = serve(system, args.host, args.port)
print(f"Flow reactor HMI on http://{'localhost' if args.host == '127.0.0.1' else args.host}:{args.port}", flush=True)
try:
    httpd.serve_forever()
except KeyboardInterrupt:
    pass
