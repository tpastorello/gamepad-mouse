#!/usr/bin/env python3
"""Gamepad -> Mouse bridge (SNES / Xbox360-style pad).

D-pad moves the cursor (with acceleration); face buttons act as mouse clicks;
shoulder buttons scroll. Output is emitted through /dev/uinput at the kernel
input layer, so it works under both X11 and Wayland (and even at the login
screen), independent of any desktop app.

Default mapping (edit the constants below to taste):
    D-pad      -> move cursor
    B          -> left click
    A          -> right click
    L          -> scroll up
    R          -> scroll down
"""
import time
import threading
import os
import evdev
from evdev import ecodes, UInput

# --- click buttons ---
# NOTE: many SNES->USB adapters swap A/B relative to the Xbox layout, so the
# physical "B" ends up on BTN_SOUTH. Adjust these two lines if yours differs.
LEFT_BTN = ecodes.BTN_SOUTH   # physical "B" -> left click
RIGHT_BTN = ecodes.BTN_EAST   # physical "A" -> right click

# --- scroll buttons ---
SCROLL_UP_BTN = ecodes.BTN_TL    # L
SCROLL_DOWN_BTN = ecodes.BTN_TR  # R

# --- motion tuning ---
BASE = 3.0        # initial speed (px per tick)
MAXV = 22.0       # maximum speed
ACCEL = 1.0       # speed gained per tick while a direction is held
INTERVAL = 0.012  # main loop period (~83 Hz)
DZ = 16000        # deadzone, in case the d-pad reports as an analog axis
SCROLL_TICKS = 6  # one scroll notch every N ticks (~72 ms) while held


def find_dev():
    """Return the first input device that looks like a gamepad."""
    for p in evdev.list_devices():
        try:
            d = evdev.InputDevice(p)
        except Exception:
            continue
        keys = d.capabilities().get(ecodes.EV_KEY, [])
        if any(k in keys for k in (ecodes.BTN_SOUTH, ecodes.BTN_A, ecodes.BTN_GAMEPAD)):
            return d
    return None


def main():
    # Wait for the pad to show up (e.g. at boot, before USB enumerates).
    dev = None
    while dev is None:
        dev = find_dev()
        if dev is None:
            time.sleep(2)

    ui = UInput({
        ecodes.EV_REL: [ecodes.REL_X, ecodes.REL_Y, ecodes.REL_WHEEL],
        ecodes.EV_KEY: [ecodes.BTN_LEFT, ecodes.BTN_RIGHT, ecodes.BTN_MIDDLE],
    }, name="gamepad-virtual-mouse")

    raw = {"hat_x": 0, "hat_y": 0, "ax": 0, "ay": 0}
    held = {"left": False, "right": False, "up": False, "down": False}
    scroll = {"up": False, "down": False}

    def recompute():
        held["left"] = raw["hat_x"] < 0 or raw["ax"] < -DZ
        held["right"] = raw["hat_x"] > 0 or raw["ax"] > DZ
        held["up"] = raw["hat_y"] < 0 or raw["ay"] < -DZ
        held["down"] = raw["hat_y"] > 0 or raw["ay"] > DZ

    def reader():
        try:
            for ev in dev.read_loop():
                if ev.type == ecodes.EV_ABS:
                    if ev.code == ecodes.ABS_HAT0X:
                        raw["hat_x"] = ev.value
                    elif ev.code == ecodes.ABS_HAT0Y:
                        raw["hat_y"] = ev.value
                    elif ev.code == ecodes.ABS_X:
                        raw["ax"] = ev.value
                    elif ev.code == ecodes.ABS_Y:
                        raw["ay"] = ev.value
                    else:
                        continue
                    recompute()
                elif ev.type == ecodes.EV_KEY:
                    if ev.code == LEFT_BTN:
                        ui.write(ecodes.EV_KEY, ecodes.BTN_LEFT, 1 if ev.value else 0)
                        ui.syn()
                    elif ev.code == RIGHT_BTN:
                        ui.write(ecodes.EV_KEY, ecodes.BTN_RIGHT, 1 if ev.value else 0)
                        ui.syn()
                    elif ev.code == SCROLL_UP_BTN:
                        scroll["up"] = bool(ev.value)
                    elif ev.code == SCROLL_DOWN_BTN:
                        scroll["down"] = bool(ev.value)
        except OSError:
            # Controller unplugged -> exit; the service manager restarts us.
            os._exit(1)

    threading.Thread(target=reader, daemon=True).start()

    speed = 0.0
    stick = 0
    while True:
        dx = (1 if held["right"] else 0) - (1 if held["left"] else 0)
        dy = (1 if held["down"] else 0) - (1 if held["up"] else 0)
        if dx or dy:
            speed = BASE if speed == 0.0 else min(MAXV, speed + ACCEL)
            norm = (dx * dx + dy * dy) ** 0.5
            mx = int(round(dx / norm * speed))
            my = int(round(dy / norm * speed))
            if mx:
                ui.write(ecodes.EV_REL, ecodes.REL_X, mx)
            if my:
                ui.write(ecodes.EV_REL, ecodes.REL_Y, my)
            ui.syn()
        else:
            speed = 0.0

        sdir = (1 if scroll["up"] else 0) - (1 if scroll["down"] else 0)
        if sdir:
            stick += 1
            if stick >= SCROLL_TICKS:
                stick = 0
                ui.write(ecodes.EV_REL, ecodes.REL_WHEEL, sdir)
                ui.syn()
        else:
            stick = SCROLL_TICKS  # next scroll notch fires immediately

        time.sleep(INTERVAL)


if __name__ == "__main__":
    main()
