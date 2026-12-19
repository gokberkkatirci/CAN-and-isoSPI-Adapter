# CAN guide: Nano R4 CAN/isoSPI adapter

This guide explains how the CAN side of the Nano R4 adapter works and how to use it from a PC: wiring, the serial protocol, timing, limits, error handling and safe use on a live bus. It is written for people and for AI agents that drive the board. Everything here was taken from the firmware source ([CanIsoSpiAdapter.ino](../firmware/CanIsoSpiAdapter/CanIsoSpiAdapter.ino)), the Arduino CAN library it uses (Arduino UNO R4 Boards core 1.6.0), the schematic, and bench tests on live CANopen buses. If this page and the firmware ever disagree, the firmware is right.

Related pages: [user manual](user-manual-nano-r4.md) (flashing, wiring, first steps) · [host communication guideline](host-protocol.md) (protocol summary for host software) · [firmware README](../firmware/README.md#nano-r4-adapter) (all commands, LEDs).

## 1  Summary

| Item | Value |
|---|---|
| What it is | A USB-to-CAN adapter: Arduino Nano R4 (Renesas RA4M1 with its built-in CAN controller) on a carrier with an isolated ISO1042 CAN transceiver |
| PC connection | USB CDC serial ("virtual COM port"), USB ID `2341:0074`. No driver needed on Windows 10/11, Linux or macOS |
| Protocol | Plain ASCII lines. **One command, one reply line.** Every reply starts with `OK` or `ERR` |
| CAN | Classical CAN 2.0A/2.0B **data frames**, 11-bit and 29-bit IDs, 0–8 data bytes |
| Bit rates | 125, 250, 500 and 1000 kbit/s only |
| Bus role | **Always an active node**: it acknowledges frames and sends error frames. There is **no listen-only mode** |
| Receiving | The host **polls** with `CAN RX`, one frame per command. No push, no hardware timestamps |
| Throughput | About 0.44 ms per command round trip (median), so about 2,000 polls per second |
| Not supported | CAN FD, remote (RTR) frames, listen-only, hardware ID filters, bus-error frames to the host, automatic bit-rate detection |

### 1.1  Rules for an AI agent driving this board

1. **Find out the bus bit rate before opening CAN.** Ask the owner of the system, or read its documentation. A wrong bit rate disturbs the whole bus (section 8). Never try bit rates one after another on a running system.
2. **Do not transmit (`CAN TX`) unless the person explicitly asked for that exact frame.** On a live system any frame can trigger an action (NMT commands, SDO writes, set-points). Listening is safe; transmitting is not.
3. Send exactly one command, then read exactly one reply line, then send the next.
4. Keep the serial port open for the whole session. Closing it (or dropping DTR) **turns CAN off**.
5. If a capture ends with `ERR can-closed`, the firmware closed CAN on its own (bus-off or supply fault). Read `STATUS`, report it, and **do not reopen automatically**.
6. Always send `CAN CLOSE` when done, then close the port.

## 2  How it works

```text
 PC ──USB──► Nano R4 (RA4M1) ──D4 TX / D5 RX──► ISO1042 ──► CAN H / CAN L / GND terminal
              │  CAN controller        │              (isolated side)
              │                        └─ D8: switches the isolated 5 V CAN supply on/off
              └─ native USB serial        A3: supply fault input (low = fault)
```

- The **CAN controller** is inside the RA4M1 microcontroller. The firmware uses the Arduino `Arduino_CAN` library.
- The **ISO1042** transceiver galvanically isolates the bus from the USB/PC side. The CAN side has its own isolated, regulated 5 V supply, which the firmware switches on at `CAN OPEN` and off at `CAN CLOSE`. The **GND pin of the CAN terminal is that isolated ground**, not USB ground.
- A **120 Ω terminator** can be switched in with the slide switch.
- At power-up and reset, CAN is off (supply off, controller stopped).

### 2.1  What `CAN OPEN` does, in order

1. Checks the rate (125/250/500/1000) and that CAN is not already open.
2. Clears the latched `FAULT` and `ERROR` values.
3. Starts the CAN controller at the requested rate.
4. Switches on the isolated CAN supply and waits 25 ms for it to settle.
5. Checks the supply fault input. If it reports a fault, CAN is closed again and the reply is `ERR can-startup`.
6. Replies `OK CAN <kbps> ACTIVE`. From now on the adapter receives every frame on the bus and acknowledges it.

### 2.2  Bit timing

The library derives the timing from a 24 MHz CAN clock with 8–25 time quanta per bit, **sample point 75 %**, synchronisation jump width 1 time quantum. Many CANopen and automotive networks use 80–87.5 %. On short bench buses that mismatch works fine at 250 and 500 kbit/s. On long buses at 500 kbit/s or 1 Mbit/s it reduces the timing margin.

## 3  Wiring

Hold the board with the Nano's USB-C connector at the top. The left terminal block is CAN:

| Terminal pin (top to bottom) | Connect to |
|---|---|
| **H** | CAN_H |
| **L** | CAN_L |
| **GND** | The bus's CAN ground / reference (isolated from USB) |

- **Termination:** a CAN bus needs one 120 Ω terminator at **each** end. Set the switch to **120R** only if the adapter is at an end that has no terminator. If both ends are already terminated, leave it **off**. With all devices unpowered, a correctly terminated bus measures about **60 Ω** between H and L; 120 Ω means one terminator is missing, 40 Ω means one too many.
- Use twisted pair for H/L and keep the stub from the bus to the adapter short (well under 1 m at 500 kbit/s).
- Connect GND as well. Without a common reference the isolated transceiver can sit outside its common-mode range.
- The bus side is rated for low-voltage CAN only.
- The board is powered entirely from the PC's USB port; the CAN bus does not power it.

## 4  Connecting from a PC

| Setting | Value |
|---|---|
| Port | The serial port with USB ID `2341:0074`. On Windows a `COMn` port, on Linux `/dev/ttyACMn`, on macOS `/dev/cu.usbmodem…` |
| Baud rate | Any (ignored by USB CDC). Use 115200 |
| DTR | **Must be on.** DTR on = session open. DTR off = session closed, and the firmware turns CAN off |
| Line ending | `\n` (or `\r`, or `\r\n`). Replies end with `\n` |
| Reply timeout | 500 ms is safe. `CAN OPEN` takes about 25–30 ms, everything else a few ms |

Opening procedure:

1. Find the port by USB ID, not by its number. Windows gives each board, and the same board on another USB socket, a different COM number. Each board has a unique USB serial number (its chip ID), which you can use to pick a specific board.
2. Open the port with DTR on.
3. Wait **1 s**, then discard anything in the receive buffer.
4. Send `PING`. The reply must be exactly `OK CAN-ISOSPI 1`. Anything else, or nothing, means the adapter firmware is not running (see the [user manual](user-manual-nano-r4.md#2--flash-the-firmware)).
5. Send `STATUS` and check `CAN=0 FAULT=0`.

Only one program can hold the port. Close the Arduino Serial Monitor and other tools first.

If the PC shows the board as **"Nano R4 DFU"** (USB ID `2341:0374`) and offers no COM port, the board is in its bootloader and has to be re-flashed ([user manual, section 2.3](user-manual-nano-r4.md#23--board-stuck-in-the-bootloader)).

## 5  Protocol reference (CAN part)

### 5.1  Line rules

- One command per line, words separated by spaces or tabs. At most **6 words** and **191 characters**.
- Command words are **case sensitive** (`CAN RX`, not `can rx`).
- Hex numbers (IDs, data) are accepted in upper or lower case. Replies always use **upper case**.
- Only printable ASCII and tab are allowed. Any other character, or a line over 191 characters, makes the whole line fail with `ERR invalid-line`.
- **An empty line gets no reply at all.** Never send one and then wait for an answer.
- Do not send the next command before the reply to the previous one has arrived.

### 5.2  Commands

| Command | Success reply | What it does |
|---|---|---|
| `PING` | `OK CAN-ISOSPI 1` | Identifies the firmware and protocol version 1 |
| `STATUS` | `OK STATUS CAN=<kbps> FAULT=<0/1> ERROR=<code> MAIN_WAKE=<0/1> AUX_WAKE=<0/1> MAIN_INTR=<0/1> AUX_INTR=<0/1>` | `CAN=0` means closed. `FAULT` and `ERROR` are explained in section 7. The last four fields belong to isoSPI |
| `CAN OPEN <kbps>` | `OK CAN <kbps> ACTIVE` | Starts CAN at 125, 250, 500 or 1000 kbit/s (section 2.1) |
| `CAN CLOSE` | `OK CLOSED` | Leaves the bus, switches the CAN supply off and discards received frames. Always succeeds, even if CAN was closed |
| `CAN RX` | `OK RX <S/X> <id> <data>` or `OK EMPTY` | Returns the **oldest** received frame, or `OK EMPTY` if none is waiting |
| `CAN TX <S/X> <id> <data>` | `OK QUEUED` | Hands one data frame to the CAN controller (section 6.3) |
| `LED TEST` | `OK LED TEST` | Cycles the RGB LED colours. No effect on CAN |

Frame fields, in both `CAN RX` replies and `CAN TX` commands:

| Field | Meaning |
|---|---|
| `S` / `X` | `S` = standard 11-bit ID (0–7FF), `X` = extended 29-bit ID (0–1FFFFFFF) |
| `id` | Hex. Replies have no leading zeros (`OK RX S 80 -` is ID 0x080). Commands may use leading zeros |
| `data` | 0–8 bytes as hex, two digits per byte, no spaces (`0102AABB`). `-` means no data bytes (DLC 0) |

Examples:

```text
> CAN RX
< OK RX S 702 05                      heartbeat of CANopen node 2, state 05 (operational)
> CAN RX
< OK RX S 182 1122334455667788        8-byte frame with ID 0x182
> CAN RX
< OK RX S 80 -                        ID 0x080 with no data (a CANopen SYNC)
> CAN RX
< OK RX X 18FF50E5 0102030405060708   extended ID
> CAN RX
< OK EMPTY
> CAN TX S 601 4018100100000000       SDO upload request to node 1 (only if asked to!)
< OK QUEUED
```

### 5.3  Error replies

| Reply | Meaning | What to do |
|---|---|---|
| `ERR syntax` | Unknown command or wrong number of words | Fix the command |
| `ERR invalid-line` | Line over 191 characters, or a non-printable / non-ASCII character | Fix the line |
| `ERR can-rate` | Bit rate is not 125, 250, 500 or 1000 | Use one of those |
| `ERR can-already-open` | `CAN OPEN` while CAN is open | `CAN CLOSE` first, or keep using the open session |
| `ERR can-init` | The CAN controller did not start | Retry once; if it persists, power-cycle the board (unplug USB) |
| `ERR can-startup` | The CAN supply reported a fault right after switching on | Check the CAN wiring for a short circuit (section 7.2) |
| `ERR can-closed` | `CAN RX` or `CAN TX` while CAN is closed | If you did not close it yourself, the firmware did: read `STATUS` (section 7) |
| `ERR can-frame` | Bad `S`/`X`, ID out of range, odd number of hex digits, or more than 8 bytes | Fix the frame. (The frame is checked before the closed check, so a bad frame gives this even when CAN is closed) |
| `ERR can-write <n>` | The controller did not accept the frame. `-60003` = the previous frame of the same ID type is still being sent | Wait about 1 ms and retry (section 6.3) |

## 6  Using CAN

### 6.1  States

| State | How you get there | `STATUS` | `CAN RX` |
|---|---|---|---|
| No session | Port closed or DTR off; power-up | (no session) | – |
| Session, CAN closed | Port opened with DTR; `CAN CLOSE`; firmware drop | `CAN=0` | `ERR can-closed` |
| CAN open | `CAN OPEN <kbps>` → `OK CAN <kbps> ACTIVE` | `CAN=<kbps>` | `OK RX …` / `OK EMPTY` |

The firmware leaves "CAN open" on its own, without a message, in three cases:
- **bus-off** (`ERROR` has bit 8 set);
- **CAN supply fault** (`FAULT=1`);
- **the USB session ends** (DTR off, port closed, cable pulled).

The host only notices at its next `CAN RX`/`CAN TX` (`ERR can-closed`) or `STATUS` (`CAN=0`).

### 6.2  Receiving reliably

The adapter keeps received frames in a **32-frame buffer**. When the buffer is full, **new frames are dropped silently**: no error, no counter. The host has to poll faster than frames arrive.

Recommended loop:

1. Send `CAN RX`.
2. On `OK RX …`: store the frame with a host timestamp and poll again **immediately**.
3. On `OK EMPTY`: wait 1–2 ms, then poll again.
4. About once per second, send `STATUS`. Check `CAN` is still the open rate, `FAULT=0`, and watch `ERROR`.

Capacity:

| | Value |
|---|---|
| Polls per second | About 2,000 (0.44 ms median, 0.79 ms 99th percentile round trip, measured on Windows) |
| Sustained receive rate | Up to about 2,000 frames/s, less if the host also sends other commands |
| Buffer | 32 frames: at 150 frames/s that covers a host pause of about 200 ms, at 1,000 frames/s only about 30 ms |
| Fully loaded bus, for comparison | 500 kbit/s carries up to about 4,000 frames/s; 1 Mbit/s up to about 8,000 |

So the adapter suits buses with moderate load: CANopen device networks, battery or motor-controller buses, bench setups. It cannot capture a heavily loaded 500 kbit/s or 1 Mbit/s bus without gaps.

Timestamps are taken on the PC when the frame is read, so they carry the polling delay plus USB and scheduling jitter: about a millisecond, more when the PC is busy or the buffer has filled. There are no hardware timestamps. The CAN controller accepts every ID; filter on the PC.

### 6.3  Transmitting

- `OK QUEUED` means the controller **accepted** the frame. It does not mean another node received or acknowledged it. The firmware does not report transmit completion.
- The controller has **one transmit slot for standard IDs and one for extended IDs**. A second `CAN TX` of the same ID type before the first has gone out returns `ERR can-write -60003`. At 500 kbit/s a frame takes about 0.25 ms on an idle bus. Waiting about 1 ms and retrying is enough; for a burst, send one frame per command round trip and retry on `-60003`.
- If no other node is on the bus (or they are all off), nobody acknowledges the frame. The controller then keeps retransmitting it, its transmit error counter climbs, and `ERROR` shows error-passive (4). Test transmission only with at least one other active node, or with an interface that acknowledges.
- Only data frames can be sent. Remote frames (RTR) and CAN FD are not supported.

### 6.4  Closing

Send `CAN CLOSE` (reply `OK CLOSED`), then close the port. If the program crashes, the port closing still turns CAN off, because the firmware treats DTR off as the end of the session.

## 7  Errors and faults

### 7.1  The `ERROR` field

`ERROR` holds the **last** CAN controller event. It is cleared only by the next `CAN OPEN`, so after one event it keeps showing that value. Codes:

| Code | Event | Meaning |
|---|---|---|
| 0 | none | No error event since `CAN OPEN` |
| 2 | error warning | An error counter reached 96 |
| 4 | error passive | An error counter reached 128; the adapter now sends passive error flags only |
| 8 | **bus-off** | Transmit error counter passed 255. **The firmware closes CAN** |
| 16 | bus-off recovery | |
| 32 | mailbox overrun | A hardware receive mailbox was overwritten (frames lost inside the controller) |
| 128 | bus lock | 32 or more consecutive dominant bits: H and L shorted, or a stuck node |
| 256 | channel error | |
| 512 | transmit aborted | |
| 4096 | global error | |

The CAN error counters climb gradually: the receive counter mostly by 1 per receive error, the transmit counter by 8 per transmit error. An event is only reported when a counter crosses 96 (warning), 128 (passive) or 255 (bus-off). So `ERROR` can stay **0 for many bad frames**, for example while listening at the wrong bit rate on a quiet bus. Do not treat `ERROR=0` as proof that the bus is healthy. **Frames arriving** is the proof.

### 7.2  Supply fault (`FAULT=1`)

The isolated CAN supply has a fault output. When it trips (typically a short circuit or overload on the CAN side), the firmware latches `FAULT=1`, closes CAN, and flashes the RGB LED red. Fix the wiring, then `CAN OPEN` again, which clears the latch.

### 7.3  When the firmware dropped CAN

1. `ERR can-closed` arrives (or `STATUS` shows `CAN=0`).
2. Send `STATUS`. `FAULT=1` means a supply fault. `ERROR` with bit 8 (value 8) means bus-off.
3. Report it to the person. Bus-off usually means a wrong bit rate, a wiring fault, or a bus without a second active node while transmitting.
4. Reopen only after the cause is fixed, and only on request.

## 8  Bit rate and bus safety

Because the adapter is always an active node, opening it at the **wrong bit rate** on a running bus makes it see every frame as an error and send error flags. That corrupts frames for every other node until the adapter goes error-passive. Other nodes may count errors, log faults or go bus-off themselves.

- **Get the bit rate from the system's documentation or its owner.** Common values: CANopen industrial devices 125–500 kbit/s, many battery and drive systems 250 or 500 kbit/s, automotive 500 kbit/s.
- If you cannot find out, measure instead of guessing: on an oscilloscope, the shortest bit on CAN_H − CAN_L is 8 µs at 125 kbit/s, 4 µs at 250, 2 µs at 500 and 1 µs at 1000.
- If you must try a rate on a live bus, keep the window short (1–2 s). Accept only "frames arrive" as success, and `CAN CLOSE` immediately if nothing decodes. The [can_listen.py](../firmware/tools/can_listen.py) tool does exactly this. The `ERROR` field is not a fast wrong-rate indicator (section 7.1).
- **Observed:** with the adapter at 250 kbit/s on a 500 kbit/s bus carrying about 20 frames/s, nothing was received and `ERROR` stayed 0 for 4 s. At 500 kbit/s the same bus was received cleanly.

## 9  CANopen cheat sheet

Many buses this adapter is used on run CANopen. With the predefined connection set, the 11-bit ID is `function code + node ID` (node 1–127):

| ID range | Object | Direction / notes |
|---|---|---|
| `0x000` | NMT command | Master → nodes. Byte 0 = command (`01` start, `02` stop, `80` pre-operational, `81` reset node, `82` reset communication), byte 1 = node (0 = all). **Never send unless asked** |
| `0x080` | SYNC | Usually no data, sometimes one counter byte |
| `0x081`–`0x0FF` | EMCY | Emergency from node `id − 0x80`. Bytes 0–1 error code (little endian), byte 2 error register |
| `0x180/0x280/0x380/0x480 + node` | TPDO1–4 | Process data sent by the node |
| `0x200/0x300/0x400/0x500 + node` | RPDO1–4 | Process data sent to the node |
| `0x580 + node` | SDO reply | Node → client |
| `0x600 + node` | SDO request | Client → node |
| `0x700 + node` | Heartbeat / boot-up | One byte: `00` boot-up, `04` stopped, `05` operational, `7F` pre-operational |

Decoding: `node = id & 0x7F`, `function = id & 0x780`. Devices may use custom IDs for PDOs, so a name from this table is a guess until confirmed by the device's documentation.

SDO frame layout: byte 0 = command, bytes 1–2 = object index (little endian), byte 3 = sub-index, bytes 4–7 = data. Command `40` = upload (read) request; replies `4F`/`4B`/`47`/`43` carry 1/2/3/4 data bytes; `80` = abort, with the abort code in bytes 4–7 (little endian). For example, `80 00 00 00 00 00 04 05` is abort code `0x05040000` (SDO protocol timed out).

Example: reading object 0x1018 sub 1 (vendor ID) from node 1 sends `CAN TX S 601 4018100100000000`, and the node answers on `0x581`. This is a read and normally harmless, but it is still a transmission: only on request.

## 10  Example sessions

First contact (`>` sent, `<` received):

```text
> PING
< OK CAN-ISOSPI 1
> STATUS
< OK STATUS CAN=0 FAULT=0 ERROR=0 MAIN_WAKE=0 AUX_WAKE=0 MAIN_INTR=0 AUX_INTR=0
> CAN RX
< ERR can-closed
```

Listening on a 500 kbit/s CANopen bus:

```text
> CAN OPEN 500
< OK CAN 500 ACTIVE
> CAN RX
< OK RX S 705 05
> CAN RX
< OK RX S 285 0011223344556677
> CAN RX
< OK EMPTY
> STATUS
< OK STATUS CAN=500 FAULT=0 ERROR=0 MAIN_WAKE=0 AUX_WAKE=0 MAIN_INTR=0 AUX_INTR=0
> CAN CLOSE
< OK CLOSED
```

Summary printed by `can_listen.py` on a bus like that (5 s, example values):

```text
25 frames in 5.0 s (5.0/s) at 500 kbit/s
  S 0x080     1.0/s  last -                 SYNC
  S 0x185     1.0/s  last 1122334455667788  TPDO1 node 5
  S 0x285     1.0/s  last 0011223344556677  TPDO2 node 5
  S 0x3A0     1.0/s  last 0102              TPDO3 node 32
  S 0x705     1.0/s  last 05                heartbeat node 5 (operational)
```

`0x3A0` has no matching node 32 heartbeat, so it is probably a PDO with a custom ID rather than a TPDO of node 32. Confirm guesses like this against the device documentation.

## 11  Python reference

Minimal client with pyserial (`pip install pyserial`). It follows every rule above.

```python
import time
import serial
from serial.tools import list_ports

def find_adapters():
    """(port, usb_serial) for every adapter, found by USB ID."""
    return [(p.device, p.serial_number) for p in list_ports.comports()
            if p.vid == 0x2341 and p.pid == 0x0074]

class CanIsoSpiAdapter:
    def __init__(self, port):
        self.link = serial.Serial(port, 115200, timeout=0.5)
        self.link.dtr = True                 # DTR on = session open
        time.sleep(1.0)                      # settle, then drop stale bytes
        self.link.reset_input_buffer()
        if self.cmd("PING") != "OK CAN-ISOSPI 1":
            raise RuntimeError("adapter firmware not running on " + port)

    def cmd(self, line):
        """Send one command, return its one reply line."""
        self.link.write((line + "\n").encode("ascii"))
        reply = self.link.readline().decode("ascii", "replace").strip()
        if not reply:
            raise TimeoutError(line)
        return reply

    def open_can(self, kbps):
        reply = self.cmd(f"CAN OPEN {kbps}")
        if reply != f"OK CAN {kbps} ACTIVE":
            raise RuntimeError(reply)

    def status(self):
        fields = self.cmd("STATUS").split()[2:]
        return {k: int(v) for k, v in (f.split("=") for f in fields)}

    def receive(self):
        """One frame as (extended, id, data), or None if nothing is waiting."""
        reply = self.cmd("CAN RX")
        if reply == "OK EMPTY":
            return None
        if not reply.startswith("OK RX "):
            raise RuntimeError(reply)        # ERR can-closed: firmware dropped CAN
        _, _, kind, ident, data = reply.split()
        return kind == "X", int(ident, 16), b"" if data == "-" else bytes.fromhex(data)

    def send(self, ident, data=b"", extended=False, retries=5):
        """Transmit one data frame. Only call this when explicitly asked to."""
        line = f"CAN TX {'X' if extended else 'S'} {ident:X} {data.hex().upper() or '-'}"
        for _ in range(retries):
            reply = self.cmd(line)
            if reply == "OK QUEUED":
                return
            if not reply.startswith("ERR can-write"):
                raise RuntimeError(reply)
            time.sleep(0.001)                # transmit slot still busy
        raise RuntimeError(reply)

    def close(self):
        try:
            self.cmd("CAN CLOSE")
        finally:
            self.link.dtr = False
            self.link.close()

if __name__ == "__main__":
    port, usb_serial = find_adapters()[0]
    adapter = CanIsoSpiAdapter(port)
    adapter.open_can(500)                    # the bus's real bit rate
    try:
        next_status = time.monotonic() + 1.0
        while True:
            frame = adapter.receive()
            if frame is None:
                time.sleep(0.002)
            else:
                extended, ident, data = frame
                print(f"{time.time():.3f} {ident:03X} [{len(data)}] {data.hex().upper()}")
            if time.monotonic() >= next_status:
                next_status += 1.0
                state = adapter.status()
                if state["CAN"] == 0:
                    raise RuntimeError(f"CAN dropped by the firmware: {state}")
    finally:
        adapter.close()
```

### 11.1  Building it into an application

To integrate the adapter as a CAN backend in a host application (for example a python-can `BusABC` subclass under a CANopen stack), use this design:

- **One thread owns the serial port.** Everything else talks to it through queues, because the protocol cannot interleave commands.
- In that thread: transmit requests from a queue **first**, then `STATUS` once per second, then `CAN RX` polling. On `OK EMPTY` it waits on an event for up to 2 ms, so a new transmit request wakes it at once.
- Received frames get a host timestamp and go into a receive queue.
- `ERR can-closed` or `CAN=0` in `STATUS` raises a "dropped by the firmware" error. The application then disconnects and tells the user, **without reconnecting automatically**.
- A lost USB link (unplugged cable, serial exception) is treated as a transport error, which may be retried by reconnecting once the port is back.
- On shutdown it sends `CAN CLOSE`, drops DTR and closes the port.
- It finds adapters by USB ID without opening them (opening starts a session), and remembers the chosen board by its full USB serial number. Serial numbers of different boards can share long stretches, so compare the whole number.

## 12  Tools in this repository

| Tool | Does |
|---|---|
| [firmware/tools/adapter_check.py](../firmware/tools/adapter_check.py) | Lists adapters (including ones in the bootloader) and checks one with `PING`, `STATUS`, `CAN RX`. Never opens CAN |
| [firmware/tools/can_listen.py](../firmware/tools/can_listen.py) | Opens CAN at **one** given bit rate, prints a per-ID summary with CANopen names, optional CSV, closes CAN. Never transmits. Gives up after 2 s if nothing arrives |

```sh
python firmware/tools/adapter_check.py
python firmware/tools/can_listen.py COM13 --bitrate 500 --seconds 10 --csv frames.csv
```

## 13  LED indicators

| LED | Meaning |
|---|---|
| Small built-in LED, short flash every second | Firmware running |
| RGB solid **green** | CAN open (the controller is running; it does not prove the bus works) |
| RGB solid **blue** | Session open, CAN closed |
| RGB short blue flash every 2 s | Waiting for a session (port closed or DTR off) |
| RGB white pulse | Frame read by the host, frame queued, or `PING` |
| RGB red for 1 s | A command returned `ERR`, or a CAN error event |
| RGB repeating red flash | Latched CAN supply fault (`FAULT=1`) |
| Red, green, blue, cyan, magenta, white in turn | Start-up or `LED TEST` |

## 14  Troubleshooting

| Symptom | Likely cause | Fix |
|---|---|---|
| No serial port; the PC shows "Nano R4 DFU" (`2341:0374`) | Board in its bootloader | Re-flash ([user manual 2.3](user-manual-nano-r4.md#23--board-stuck-in-the-bootloader)) |
| Port opens, `PING` gets no reply | Other firmware on the board, DTR off, or you sent an empty line | Turn DTR on; flash the adapter firmware |
| "Access denied" / port busy | Another program holds the port | Close it (Serial Monitor, other tools) |
| `OK CAN … ACTIVE` but only `OK EMPTY` | Wrong bit rate, quiet bus, H/L swapped or not connected, missing GND | Check the bit rate first; close CAN quickly if unsure (section 8) |
| Frames arrive but some are missing | Host polls too slowly (32-frame buffer) or the bus is too busy | Poll continuously; avoid long pauses; reduce other commands |
| `ERR can-closed` during a capture | Firmware closed CAN: bus-off or supply fault | `STATUS`, then section 7.3 |
| `ERROR=4` after transmitting | No other node acknowledges | Make sure another active node is on the bus |
| `ERROR=128` | Bus stuck dominant | Check for an H–L short or a faulty node |
| `ERR can-write -60003` | Previous frame still being sent | Wait about 1 ms and retry |
