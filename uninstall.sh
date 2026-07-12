#!/usr/bin/env bash
# Remove the gamepad-mouse service and its files.
set -euo pipefail

if [[ $EUID -ne 0 ]]; then
    echo "Please run as root:  sudo ./uninstall.sh" >&2
    exit 1
fi

systemctl disable --now gamepad-mouse.service 2>/dev/null || true
rm -f /etc/systemd/system/gamepad-mouse.service
rm -f /usr/local/bin/gamepad-mouse.py
systemctl daemon-reload

echo "Removed. (Left /etc/modules-load.d/uinput.conf in place; delete it manually if you want.)"
