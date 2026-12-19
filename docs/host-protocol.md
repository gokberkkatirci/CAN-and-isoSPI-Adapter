# Host communication guideline (Nano R4 adapter)

This guide is for anyone writing a host program or GUI for the Nano R4 CAN/isoSPI adapter running [CanIsoSpiAdapter](../firmware/CanIsoSpiAdapter/CanIsoSpiAdapter.ino). It covers the USB serial protocol, how to drive it reliably, and what a typical CANopen bus looks like through the adapter. The [CAN guide](can-guide.md) has the full detail on the CAN side: limits, timing, error codes and bus safety. The firmware source is the reference: if this page and the sketch disagree, the sketch is right.

## 1. Connection

| Item | Value |
|---|---|
| Transport | USB CDC serial (native USB on the Nano R4) |
| USB ID | VID `0x2341`, PID `0x0074` ("Nano R4"). In bootloader mode: PID `0x0374` |
| Baud rate | Any. USB CDC ignores it; use 115200 by convention |
| DTR | **Must be asserted.** The firmware treats DTR low as "no session" |
| Line ending | Send `\n` (or `\r`). Replies end with `\n` |
| Characters | Printable ASCII and tab only, at most 191 characters per line |

Find the port by USB ID rather than by COM number, because the number can change between PCs.

**Session rules**

- Opening the port with DTR high starts a session. Wait about 1 s after opening, then discard anything already in the receive buffer.
- When DTR drops (the port closes or the program exits), the firmware **turns CAN off** and discards unread input. CAN must be opened again in the next session.
- Only one program can hold the port at a time. Close the Arduino Serial Monitor before running a GUI.

## 2. Command/response model

- The protocol is strictly **one command, one reply line**. Send a command, then read exactly one line before sending the next. Do not pipeline commands.
- Every reply starts with `OK` or `ERR`.
- Commands and keywords are **case sensitive** (`PING`, not `ping`). Send hex in upper case.
- Numbers are decimal unless the field says hex.
- A sensible reply timeout is 500 ms. `ISO XFER` with many wake pulses can take up to about 35 ms; everything else replies within a few milliseconds.

## 3. Commands

### General

| Command | Reply | Notes |
|---|---|---|
| `PING` | `OK CAN-ISOSPI 1` | Firmware ID and protocol version 1. Use this to identify the adapter |
| `STATUS` | `OK STATUS CAN=<kbps> FAULT=<0/1> ERROR=<n> MAIN_WAKE=<0/1> AUX_WAKE=<0/1> MAIN_INTR=<0/1> AUX_INTR=<0/1>` | `CAN=0` means closed. `FAULT=1` is a latched CAN supply fault. `ERROR` is the last CAN driver error code (0 = none) |
| `LED TEST` | `OK LED TEST` | Cycles the RGB LED colours. No effect on CAN or SPI |

### CAN

| Command | Reply | Notes |
|---|---|---|
| `CAN OPEN <kbps>` | `OK CAN <kbps> ACTIVE` | `kbps` is 125, 250, 500 or 1000. Powers the isolated CAN side and joins the bus |
| `CAN CLOSE` | `OK CLOSED` | Leaves the bus, powers CAN off, drops queued frames |
| `CAN TX <S\|X> <id> <data>` | `OK QUEUED` | `S` = 11-bit ID, `X` = 29-bit ID. `id` and `data` in hex. `data` is 0–8 bytes; use `-` for no data. Example: `CAN TX S 000 0100` |
| `CAN RX` | `OK RX <S\|X> <id> <data>` or `OK EMPTY` | Returns the oldest received frame. `id` hex without leading zeros, `data` hex or `-` |

CAN errors:

| Reply | Cause |
|---|---|
| `ERR can-rate` | Bit rate not 125/250/500/1000 |
| `ERR can-already-open` | `CAN OPEN` while already open. Send `CAN CLOSE` first |
| `ERR can-init` | The CAN controller failed to start |
| `ERR can-startup` | The CAN supply reported a fault right after power-up |
| `ERR can-closed` | `CAN TX` or `CAN RX` while CAN is closed. Also how you find out the firmware closed CAN on its own (see below) |
| `ERR can-frame` | Bad `S`/`X`, ID out of range, odd hex length or more than 8 bytes |
| `ERR can-write <n>` | The transmit queue was full or the driver refused the frame |

**The firmware closes CAN by itself** on a CAN supply fault (`FAULT=1`) or a bus-off event. A GUI should treat `ERR can-closed` during a capture as "CAN was dropped", read `STATUS` to find out why, and show it to the user instead of reopening automatically.

### isoSPI

| Command | Reply |
|---|---|
| `ISO XFER <MAIN\|AUX> <hz> <wakes> <hexbytes>` | `OK ISO <MAIN\|AUX> <hexbytes>` |

- `hz` is 100000, 500000, 1000000 or 2000000.
- `wakes` is 0–32 wake pulses sent before the transfer (about 1 ms each).
- `hexbytes` is 1–64 bytes. The reply has the same number of bytes, as clocked back in.
- SPI mode 0, MSB first. The firmware only moves bytes. The host builds ADBMS commands and PEC and checks the PEC of the reply.
- Bad arguments give `ERR iso-arguments`.

### General errors

| Reply | Cause |
|---|---|
| `ERR syntax` | Unknown command or wrong number of words |
| `ERR invalid-line` | Line too long (over 191 characters) or contains control/non-ASCII characters |

## 4. Receiving CAN reliably

The adapter does not push frames: the host has to poll with `CAN RX`, one frame per round trip. A round trip measured 0.44 ms median (0.79 ms 99th percentile), so the practical ceiling is about 2,000 frames/s. The Arduino CAN library's receive buffer holds 32 frames and silently drops new frames when full, so frames are lost if the host polls more slowly than the bus delivers them.

Recommended capture loop:

1. Send `CAN RX`.
2. If the reply is `OK RX …`, record it with a host timestamp and send `CAN RX` again right away.
3. If the reply is `OK EMPTY`, wait 1–2 ms and poll again.
4. Every second or so, send `STATUS` and check `CAN`, `FAULT` and `ERROR`.

Timestamps come from the host, so they include USB jitter of a few milliseconds. The firmware does not report hardware timestamps.

## 5. Bus safety

`CAN OPEN` joins the bus as an **active node**: it acknowledges every frame and sends error frames when it sees errors. There is no listen-only mode. On a live system:

- **Open at the correct bit rate only.** A node at the wrong bit rate sends error frames that can push the other nodes into error-passive or bus-off. Do not "scan" bit rates on a running installation; get the rate from the system's documentation. A wrong rate does not reliably show in `STATUS` (`ERROR` can stay 0): the sign is that no frames arrive.
- Never let the host software send `CAN TX` without an explicit user action.
- Show clearly in the host software when CAN is open, and close it when the user stops the capture.

## 6. Decoding CANopen frames

On a CANopen bus the 11-bit ID (COB-ID) is a function code plus the node ID. The standard assignments:

| Frames | COB-ID |
|---|---|
| NMT command | `0x000` |
| SYNC | `0x080` |
| Emergency | `0x080 + node` |
| Process data (TPDO 1–4) | `0x180/0x280/0x380/0x480 + node` |
| SDO request to a node | `0x600 + node` |
| SDO reply from a node | `0x580 + node` |
| Heartbeat | `0x700 + node`, data `05` = operational |

Decoding rules:

- `node = id & 0x7F`, `function = id & 0x780`.
- In an SDO frame, byte 0 is the command, bytes 1–2 are the index (little endian) and byte 3 is the sub-index. Command `0x40` = upload request. Command `0x80` = abort, with the abort code in bytes 4–7 (little endian). For example, `80 00 00 00 00 00 04 05` is abort code `0x05040000` (SDO protocol timed out).

## 7. Minimal Python reference

```python
import time
import serial                      # pip install pyserial
from serial.tools import list_ports

def find_adapter():
    for p in list_ports.comports():
        if p.vid == 0x2341 and p.pid == 0x0074:
            return p.device
    raise RuntimeError("Nano R4 adapter not found")

class Adapter:
    def __init__(self, port):
        self.s = serial.Serial(port, 115200, timeout=0.5)
        self.s.dtr = True
        time.sleep(1.0)
        self.s.reset_input_buffer()

    def cmd(self, line):
        self.s.write((line + "\n").encode("ascii"))
        reply = self.s.readline().decode("ascii").strip()
        if not reply:
            raise TimeoutError(line)
        return reply

    def frames(self):
        """Yield (time, ext, id, data) while CAN is open."""
        while True:
            r = self.cmd("CAN RX")
            if r == "OK EMPTY":
                time.sleep(0.002)
                continue
            if not r.startswith("OK RX"):
                raise RuntimeError(r)   # e.g. ERR can-closed: check STATUS
            _, _, kind, ident, data = r.split()
            yield (time.time(), kind == "X", int(ident, 16),
                   b"" if data == "-" else bytes.fromhex(data))

a = Adapter(find_adapter())
print(a.cmd("PING"))
print(a.cmd("CAN OPEN 250"))
try:
    for t, ext, ident, data in a.frames():
        print(f"{t:.3f} {ident:03X} node {ident & 0x7F:02X} {data.hex().upper()}")
finally:
    a.cmd("CAN CLOSE")
```
