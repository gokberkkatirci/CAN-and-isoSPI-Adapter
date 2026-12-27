#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 gokberkkatirci
# SPDX-License-Identifier: MIT
"""Receive-only CAN listener for the Nano R4 CAN/isoSPI adapter.

Opens CAN at ONE bit rate, polls frames for a while, prints a per-ID summary
with CANopen names, then closes CAN. It never sends CAN TX.

The adapter has no listen-only mode: at a wrong bit rate it sends error flags
onto the bus. So the tool gives up after a short window if nothing decodes,
and it deliberately takes a single bit rate per run (no rate scanning).

    python can_listen.py COM13 --bitrate 500
    python can_listen.py COM13 --bitrate 250 --seconds 30 --csv frames.csv
"""
import argparse
import collections
import csv
import sys
import time

try:
    import serial
except ImportError:
    sys.exit("pyserial is missing: pip install pyserial")

PROBE_S = 2.0
FUNCTIONS = {0x180: "TPDO1", 0x200: "RPDO1", 0x280: "TPDO2", 0x300: "RPDO2", 0x380: "TPDO3",
             0x400: "RPDO3", 0x480: "TPDO4", 0x500: "RPDO4", 0x580: "SDO reply", 0x600: "SDO request"}
NMT_STATES = {"00": "boot-up", "04": "stopped", "05": "operational", "7F": "pre-operational"}


def canopen_name(cob_id, data):
    """Name under the CANopen predefined connection set (custom COB-IDs will be misnamed)."""
    node, function = cob_id & 0x7F, cob_id & 0x780
    if cob_id == 0x000:
        return "NMT command"
    if cob_id == 0x080:
        return "SYNC"
    if function == 0x080:
        return f"EMCY node {node}"
    if function == 0x700:
        return f"heartbeat node {node} ({NMT_STATES.get(data[:2], data[:2])})"
    if function in FUNCTIONS and node:
        return f"{FUNCTIONS[function]} node {node}"
    return ""


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("port", help="serial port, e.g. COM13 or /dev/ttyACM0")
    parser.add_argument("--bitrate", type=int, required=True, choices=(125, 250, 500, 1000),
                        help="bus bit rate in kbit/s; must match the bus")
    parser.add_argument("--seconds", type=float, default=10.0, help="listening time (default 10)")
    parser.add_argument("--csv", help="also write every frame to this CSV file")
    parser.add_argument("--quiet-ok", action="store_true",
                        help="keep listening for the full time even if nothing arrives at first")
    args = parser.parse_args()

    link = serial.Serial(args.port, 115200, timeout=0.5)
    link.dtr = True
    time.sleep(1.0)
    link.reset_input_buffer()

    def cmd(line):
        link.write((line + "\n").encode())
        return link.readline().decode(errors="replace").strip()

    rows = []
    counts, last = collections.Counter(), {}
    try:
        ping = cmd("PING")
        if ping != "OK CAN-ISOSPI 1":
            sys.exit(f"Unexpected PING reply {ping!r}: is the adapter firmware running?")
        opened = cmd(f"CAN OPEN {args.bitrate}")
        print(opened)
        if not opened.startswith("OK CAN"):
            sys.exit("CAN did not open (see STATUS FAULT= for a CAN supply fault).")
        start = time.perf_counter()
        probed = False
        while time.perf_counter() - start < args.seconds:
            reply = cmd("CAN RX")
            now = time.perf_counter() - start
            if reply.startswith("OK RX"):
                _, _, kind, ident, data = reply.split()
                key = (kind, int(ident, 16))
                counts[key] += 1
                last[key] = data
                rows.append((f"{now:.4f}", kind, ident, data))
            elif reply != "OK EMPTY":
                print(f"Adapter: {reply}")      # e.g. ERR can-closed after bus-off or supply fault
                break
            if not probed and now > PROBE_S:
                probed = True
                status = cmd("STATUS")
                print(f"after {PROBE_S:.0f} s: {len(rows)} frames | {status}")
                if not rows and not args.quiet_ok:
                    print("Nothing received: either the bus is quiet or the bit rate is wrong. "
                          "Closing CAN so a wrong-rate adapter stops disturbing the bus. "
                          "Use --quiet-ok if the bus is known to be at this rate but idle.")
                    break
        elapsed = time.perf_counter() - start
        print(cmd("STATUS"))
    finally:
        try:
            print(cmd("CAN CLOSE"))
        finally:
            link.dtr = False
            link.close()

    print(f"\n{len(rows)} frames in {elapsed:.1f} s ({len(rows) / elapsed:.1f}/s) at {args.bitrate} kbit/s")
    for (kind, cob_id), n in sorted(counts.items(), key=lambda item: item[0][1]):
        name = canopen_name(cob_id, last[(kind, cob_id)]) if kind == "S" else "extended ID"
        print(f"  {kind} 0x{cob_id:03X}  {n / elapsed:6.1f}/s  last {last[(kind, cob_id)]:<16}  {name}")
    if args.csv:
        with open(args.csv, "w", newline="", encoding="utf-8") as handle:
            writer = csv.writer(handle)
            writer.writerow(["t_s", "format", "id_hex", "data_hex"])
            writer.writerows(rows)
        print(f"Frames written to {args.csv}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
