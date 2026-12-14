"""
bittle.py - safe serial driver for a Petoi Bittle X running OpenCat firmware.

The agent only reaches the dog through this file. Anything not in the
whitelist below cannot be sent, so no flips, rolls or raw joint moves.

Quick test (battery ON, USB plugged in, dog on the floor):
    python bittle.py
"""

import glob
import time

import serial

BAUD = 115200

# Skill tokens. These are the common OpenCat names; if one doesn't do what
# you expect, check Petoi's serial protocol page or the skill list in the
# Petoi Desktop App and edit the token here.
SAFE_SKILLS = {
    "sit": "ksit",
    "stand": "kbalance",
    "hi": "khi",
    "stretch": "kstr",
    "rest": "d",
}

GAITS = {
    "forward": "kwkF",
    "left": "kwkL",     # walk curving left
    "right": "kwkR",    # walk curving right
    "back": "kbk",
}

TURNS = {
    "left": "kvtL",     # turn in place; verify on your firmware
    "right": "kvtR",
}

MAX_WALK_S = 3.0
MAX_TURN_S = 2.0


def find_port():
    ports = sorted(glob.glob("/dev/ttyACM*") + glob.glob("/dev/ttyUSB*"))
    if not ports:
        raise RuntimeError("No Bittle serial port found. Is the USB cable plugged in?")
    return ports[0]


class Bittle:
    def __init__(self, port=None):
        self.port = port or find_port()
        self.ser = serial.Serial(self.port, BAUD, timeout=0.5)
        time.sleep(2)               # board resets when the port opens
        self.ser.reset_input_buffer()

    # --- low level -------------------------------------------------------
    def _send(self, token):
        self.ser.write((token + "\n").encode())
        self.ser.flush()

    def read_reply(self):
        return self.ser.read_all().decode(errors="ignore").strip()

    # --- public, whitelisted actions -------------------------------------
    def skill(self, name):
        if name not in SAFE_SKILLS:
            raise ValueError(f"'{name}' is not an allowed skill: {sorted(SAFE_SKILLS)}")
        self._send(SAFE_SKILLS[name])
        time.sleep(2)
        return f"did {name}"

    def walk(self, direction, seconds):
        if direction not in GAITS:
            raise ValueError(f"direction must be one of {sorted(GAITS)}")
        seconds = max(0.2, min(float(seconds), MAX_WALK_S))
        self._send(GAITS[direction])
        time.sleep(seconds)
        self._send(SAFE_SKILLS["stand"])   # stop
        time.sleep(0.8)
        return f"walked {direction} for {seconds:.1f}s"

    def turn(self, direction, seconds):
        if direction not in TURNS:
            raise ValueError(f"direction must be one of {sorted(TURNS)}")
        seconds = max(0.2, min(float(seconds), MAX_TURN_S))
        self._send(TURNS[direction])
        time.sleep(seconds)
        self._send(SAFE_SKILLS["stand"])
        time.sleep(0.8)
        return f"turned {direction} for {seconds:.1f}s"

    def rest(self):
        try:
            self._send(SAFE_SKILLS["rest"])
            time.sleep(1)
        except Exception:
            pass

    def close(self):
        self.rest()
        self.ser.close()

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()


if __name__ == "__main__":
    with Bittle() as dog:
        print("Connected on", dog.port)
        print(dog.skill("sit"))
        print(dog.skill("stand"))
        print(dog.walk("forward", 1.5))
        print(dog.turn("left", 1.0))
        print("Board says:", dog.read_reply()[:200])
    print("Done - dog should be resting.")
