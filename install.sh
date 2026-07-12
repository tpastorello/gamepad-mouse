#!/usr/bin/env bash
# Install the gamepad-mouse systemd service (runs as root, starts at boot).
set -euo pipefail

if [[ $EUID -ne 0 ]]; then
    echo "Please run as root:  sudo ./install.sh" >&2
    exit 1
fi

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

echo "==> Installing dependency: python3-evdev"
if command -v apt-get >/dev/null 2>&1; then
    apt-get update -qq
    apt-get install -y python3-evdev
else
    echo "    apt-get not found. Install the 'python3-evdev' package manually." >&2
fi

echo "==> Loading the uinput kernel module"
modprobe uinput || true
echo uinput > /etc/modules-load.d/uinput.conf

echo "==> Installing files"
install -m 755 "$HERE/gamepad-mouse.py" /usr/local/bin/gamepad-mouse.py
install -m 644 "$HERE/gamepad-mouse.service" /etc/systemd/system/gamepad-mouse.service

echo "==> Enabling and starting the service"
systemctl daemon-reload
systemctl enable --now gamepad-mouse.service

echo
systemctl --no-pager --lines=0 status gamepad-mouse.service || true
echo
echo "Done. Grab your gamepad and move the D-pad."
