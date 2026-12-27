#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 gokberkkatirci
# SPDX-License-Identifier: MIT
"""List Nano R4 CAN/isoSPI adapters and check the firmware on one of them.

Read-only: sends PING, STATUS and CAN RX (expects "ERR can-closed"). It never
opens CAN or clocks isoSPI. Requires pyserial (pip install pyserial).

    python adapter_check.py            # list adapters, check the only one
    python adapter_check.py COM13      # check this port
    python adapter_check.py --list     # list only, open nothing
"""
import argparse
import sys
import time

try:
    import serial
    from serial.tools import list_ports
except ImportError:
    sys.exit("pyserial is missing: pip install pyserial")

VID, APP_PID, BOOT_PID = 0x2341, 0x0074, 0x0374
EXPECTED_PING = "OK CAN-ISOSPI 1"


def find_boards():
    app, boot = [], []
    for port in list_ports.comports():
        if port.vid != VID:
            continue
        if port.pid == APP_PID:
            app.append(port)
        elif port.pid == BOOT_PID:
            boot.append(port)
    return sorted(app, key=lambda p: p.device), boot


def check(device):
    link = serial.Serial(device, 115200, timeout=0.5)
    link.dtr = True
    time.sleep(1.0)                 # session settle, as the host protocol requires
    link.reset_input_buffer()

    def cmd(line):
        link.write((line + "\n").encode())
        return link.readline().decode(errors="replace").strip()

    try:
        ping = cmd("PING")
        print(f"  PING   -> {ping or '(no reply)'}")
        if ping != EXPECTED_PING:
            print("  The adapter firmware is not running on this board. Flash it (see docs/user-manual-nano-r4.md).")
            return False
        print(f"  STATUS -> {cmd('STATUS')}")
        print(f"  CAN RX -> {cmd('CAN RX')}  (ERR can-closed is correct while CAN is closed)")
        return True
    finally:
        link.dtr = False            # ends the session; the firmware keeps CAN off
        link.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("port", nargs="?", help="serial port, e.g. COM13 or /dev/ttyACM0")
    parser.add_argument("--list", action="store_true", help="only list adapters, open nothing")
    args = parser.parse_args()

    app, boot = find_boards()
    for port in app:
        print(f"{port.device}: Nano R4, serial {port.serial_number}")
    for port in boot:
        print(f"Nano R4 in bootloader (DFU) mode, serial {port.serial_number}: "
              "no serial port until the firmware runs. Re-flash it, or press reset once.")
    if not app and not boot:
        print("No Nano R4 found (USB 2341:0074).")
    if args.list:
        return 0

    device = args.port or (app[0].device if len(app) == 1 else None)
    if device is None:
        print("Give the port to check, e.g. adapter_check.py COM13" if app else "")
        return 1
    print(f"Checking {device}:")
    try:
        return 0 if check(device) else 1
    except serial.SerialException as exc:
        print(f"  Cannot open {device}: {exc}")
        print("  Close the Arduino Serial Monitor or any other program using the port.")
        return 1


if __name__ == "__main__":
    sys.exit(main())
