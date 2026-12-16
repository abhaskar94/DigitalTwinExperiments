#!/usr/bin/env bash
# Install one digital twin as a service on Linux (a Raspberry Pi works): it starts at boot,
# restarts if it stops, and serves its screens and an encrypted OPC UA server to the network.
#
#   deploy/install.sh FlowReactorControl
#
# Run it again after a git pull to update; it reinstalls the Python packages and restarts the twin.
set -euo pipefail
TWIN=${1:?"usage: deploy/install.sh <twin folder>, for example FlowReactorControl"}
REPO=$(cd "$(dirname "$0")/.." && pwd)
DIR="$REPO/$TWIN"
[ -f "$DIR/run_hmi.py" ] || { echo "No $TWIN/run_hmi.py in $REPO"; exit 1; }

echo "Python environment for $TWIN"
[ -x "$DIR/.venv/bin/python" ] || python3 -m venv "$DIR/.venv"
"$DIR/.venv/bin/pip" install --quiet --upgrade pip
"$DIR/.venv/bin/pip" install --quiet -r "$DIR/requirements.txt"

CONF="$HOME/.config/digitaltwins"
mkdir -p "$CONF"
if [ ! -s "$CONF/opcua_users.json" ]; then
  echo "The OPC UA server needs a user. Choose a username and password for your OPC UA clients."
  read -rp "Username: " NAME
  (cd "$DIR" && .venv/bin/python -m dcs.opcua_security add-user "$NAME")
fi

echo "Service digitaltwin@$TWIN"
mkdir -p "$HOME/.config/systemd/user"
sed "s|@REPO@|$REPO|g" "$REPO/deploy/digitaltwin@.service" > "$HOME/.config/systemd/user/digitaltwin@.service"
# keep user services running without a login session, and start them at boot
loginctl enable-linger "$USER" 2>/dev/null || sudo loginctl enable-linger "$USER"
systemctl --user daemon-reload
systemctl --user enable "digitaltwin@$TWIN" >/dev/null
systemctl --user restart "digitaltwin@$TWIN"
sleep 3
systemctl --user --no-pager --lines=5 status "digitaltwin@$TWIN" || true
echo
echo "Logs:    journalctl --user -u digitaltwin@$TWIN -f"
echo "Stop:    systemctl --user stop digitaltwin@$TWIN"
echo "Remove:  systemctl --user disable --now digitaltwin@$TWIN"
