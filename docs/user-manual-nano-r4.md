# Nano R4 adapter: user manual

How to get the Nano R4 CAN/isoSPI adapter (V2, V3 or a reworked R0E) running: flash the firmware, check it, wire it, and connect to a CAN bus or an isoSPI slave. Each step shows the commands that were used on the bench.

Related pages:
- [CAN guide](can-guide.md): everything about the CAN side in detail (protocol, timing, limits, errors, bus safety, Python reference). Start there if you write host software or let an AI agent drive the board.
- [Host communication guideline](host-protocol.md): protocol summary for host software.
- [Firmware README](../firmware/README.md#nano-r4-adapter): command list, LED meanings.
- [Board overview](../README.md#nano-r4-adapter-v3): hardware, pin map, R0E notes.

## 1  What you need

- A V2, V3 or reworked R0E carrier with an **Arduino Nano R4** (ABX00143) in sockets J1/J2, USB-C at the board edge.
- A **data-capable** USB-C cable to the Nano's own USB-C port. That cable powers the board and carries the serial link.
- On the PC:
  - **Arduino CLI** or **Arduino IDE** with the board package **Arduino UNO R4 Boards 1.6.0** (`arduino:renesas_uno`), to flash the firmware;
  - **Python 3** with **pyserial** (`pip install pyserial`), for the [host tools](#9--files) and your own scripts.

## 2  Flash the firmware

A new Nano R4 does not answer the adapter protocol. Flash the firmware once per board.

### 2.1  Arduino IDE

Install **Arduino UNO R4 Boards 1.6.0** in the Boards Manager, select **Arduino Nano R4** and the board's port, open [CanIsoSpiAdapter.ino](../firmware/CanIsoSpiAdapter/CanIsoSpiAdapter.ino) and press **Upload**.

### 2.2  Arduino CLI

From the repository root:

```sh
arduino-cli core install arduino:renesas_uno@1.6.0     # once per PC; also installs the DFU upload tool
arduino-cli board list                                  # find the board, e.g. COM13 or /dev/ttyACM0
arduino-cli compile --fqbn arduino:renesas_uno:nanor4 --output-dir firmware/build firmware/CanIsoSpiAdapter
arduino-cli upload  --fqbn arduino:renesas_uno:nanor4 --port COM13 --input-dir firmware/build firmware/CanIsoSpiAdapter
```

A correct build reports 60,492 bytes of flash and 6,052 bytes of RAM (core 1.6.0). The upload switches the Nano into its bootloader, writes the image, and the board comes back on its normal serial port. The output ends with `Done!` and `New upload port: … (serial)`. `firmware/build/` is ignored by git.

### 2.3  Board stuck in the bootloader

The board may show up as **"Nano R4 DFU"** (USB ID `2341:0374`) with no serial port and no answers. Then it is in its bootloader, not running the firmware. A quick double press of reset puts it there. A freshly flashed board also came up this way once, after it was moved to another USB socket.

Upload the firmware again through the bootloader. `arduino-cli board list` shows the board with protocol `dfu` and a USB address instead of a serial port:

```text
Port  Protocol Type     Board Name      FQBN
1-1   dfu      USB DFU  Arduino Nano R4 arduino:renesas_uno:nanor4
```

```sh
arduino-cli upload --fqbn arduino:renesas_uno:nanor4 --port 1-1 --protocol dfu --input-dir firmware/build firmware/CanIsoSpiAdapter
```

The board then restarts into the firmware on a normal serial port.

## 3  Check the board

Run the read-only check. It lists every Nano R4 and asks the firmware for `PING` and `STATUS`; it never opens CAN or isoSPI.

```sh
python firmware/tools/adapter_check.py          # checks the only board found
python firmware/tools/adapter_check.py COM13    # or a given port
```

A healthy board answers:

```text
COM13: Nano R4, serial <USB serial number>
Checking COM13:
  PING   -> OK CAN-ISOSPI 1
  STATUS -> OK STATUS CAN=0 FAULT=0 ERROR=0 MAIN_WAKE=0 AUX_WAKE=0 MAIN_INTR=0 AUX_INTR=0
  CAN RX -> ERR can-closed  (ERR can-closed is correct while CAN is closed)
```

| What you see | Meaning |
|---|---|
| `PING` gets no reply | The board runs some other sketch, or none: flash it (section 2) |
| "Cannot open …" | Another program holds the port, such as the Arduino Serial Monitor or another tool |
| "bootloader (DFU) mode" | See section 2.3 |
| `FAULT=1` | Latched CAN supply fault: check the CAN wiring for a short, then reopen |

You can also use the Arduino Serial Monitor: 115200, **Newline**, type `PING`. Close it again before running anything else, because only one program can hold the port.

### 3.1  Telling boards apart

Every Nano R4 reports its chip's unique 128-bit ID as its USB serial number (32 hex digits). The PC assigns a **new port number per board and per USB socket**, so identify a board by its serial number, not by its port. Serial numbers of different boards can share long stretches (two boards were seen ending in the same eight digits), so always compare the full number. A sticker with the last digits that differ helps on the bench.

## 4  Wiring

Hold the board with the USB-C connector at the top. The back silkscreen repeats this.

| Terminal | Pins (top to bottom) | Notes |
|---|---|---|
| Left: CAN | **H**, **L**, **GND** | GND is the **isolated** CAN reference, not USB ground. Connect it to the bus's CAN ground |
| Right, upper: **MAIN** isoSPI | **+**, **−** | Floating twisted pair, transformer-isolated |
| Right, lower: **AUX** isoSPI | **+**, **−** | Same as MAIN |

- **CAN termination:** set the slide switch to **120R** only if the adapter sits at an end of the bus that has no terminator yet. On a bus that already has both end terminators, leave it off. A correctly terminated, unpowered bus measures about 60 Ω between H and L.
- The CAN side has an isolated supply that the firmware switches on with `CAN OPEN`, and off with `CAN CLOSE`, at reset, or when the USB session ends.
- isoSPI pairs float: never connect them to any ground. Do not connect the adapter to an energized high-voltage battery. The isoSPI wiring of such a battery can itself carry high voltage, so disconnect the battery before touching any terminal.
- **Mounting holes next to the isoSPI terminals take nylon hardware only**: H2 and H3 on V3, H3 on V2 and R0E.

## 5  Connect to a CAN bus

The [CAN guide](can-guide.md) covers this in full. The essentials:

1. **Find out the bus bit rate first** (125, 250, 500 or 1000 kbit/s). The adapter has no listen-only mode. At a wrong bit rate it disturbs the bus with error flags, and the `STATUS` error field does not reliably show the mistake: "no frames" is the sign. Do not try rates one after another on a running system ([CAN guide, section 8](can-guide.md#8--bit-rate-and-bus-safety)).
2. Wire H, L and GND, and set the terminator (section 4).
3. Listen without transmitting:

```sh
python firmware/tools/can_listen.py COM13 --bitrate 500
python firmware/tools/can_listen.py COM13 --bitrate 250 --seconds 30 --csv frames.csv
```

[can_listen.py](../firmware/tools/can_listen.py) opens CAN at the one rate you give, polls frames, prints a per-ID summary with CANopen names, and closes CAN. It never transmits. If nothing arrives in the first 2 s, it closes CAN and stops, so a wrong rate disturbs the bus only briefly. Example output (example values, middle part shortened):

```text
OK CAN 500 ACTIVE
after 2 s: 10 frames | OK STATUS CAN=500 FAULT=0 ERROR=0 MAIN_WAKE=0 AUX_WAKE=0 MAIN_INTR=0 AUX_INTR=0
...
25 frames in 5.0 s (5.0/s) at 500 kbit/s
  S 0x185     1.0/s  last 1122334455667788  TPDO1 node 5
  S 0x705     1.0/s  last 05                heartbeat node 5 (operational)
```

The names assume the standard CANopen ID layout. Devices with custom IDs will be misnamed.

## 6  Use it from host software

The protocol is plain text, one command and one reply line at a time: open the port with **DTR on**, wait 1 s, flush, `CAN OPEN 500`, then poll `CAN RX` (`OK RX S 702 05` or `OK EMPTY`), and finish with `CAN CLOSE`. Dropping DTR also closes CAN. A command round trip takes about 0.44 ms (median), so about 2,000 polls per second.

- [CAN guide, section 11](can-guide.md#11--python-reference): a complete Python client, and the design used to integrate the adapter as a python-can bus under a CANopen stack.
- [Host communication guideline](host-protocol.md): rules and error replies in short form.

Host software should find the adapter by USB ID `2341:0074` without opening it, remember it by its full USB serial number, and treat `ERR can-closed` during a capture as "CAN was closed by the firmware" (bus-off or supply fault): show the reason, and do not reconnect automatically. On Linux the port is `/dev/ttyACM*` and the user needs to be in the `dialout` group.

## 7  Connect an isoSPI slave

Wire the slave's isoSPI port to **MAIN** (or AUX), + to + and − to −. The firmware only moves bytes: `ISO XFER MAIN 500000 1 <hex>` sends wake pulses, then clocks the bytes, and the reply carries the same number of bytes back. The host builds commands and PEC and checks the replies (see the [firmware README](../firmware/README.md#usb-serial-commands)).

- SPI mode 0. Clocks 100 kHz, 500 kHz, 1 MHz or 2 MHz; 500 kHz is a safe start.
- With no slave answering, every received byte reads `FF`.
- `MAIN_WAKE`/`AUX_WAKE` in `STATUS` only show the adapter's own transceiver (the last port used). They do not prove a slave answered.
- Before writing anything to a battery monitor, start with read-only commands, such as reading its serial ID or configuration.

**Status:** R0E boards need a transformer rework before isoSPI works ([V2 notes](v2.md#reworking-r0e-boards)). On 2026-12-21, reworked R0E boards read isoSPI cell monitors over MAIN at 500 kHz and 1 MHz. V2 and V3 have the fix in copper but have not been built yet. See the [verification plan](../tests/verification-plan.md).

## 8  Troubleshooting

| Symptom | Cause and fix |
|---|---|
| No serial port; the PC shows "Nano R4 DFU" | Board in bootloader: upload through DFU (section 2.3) |
| Serial port present, `PING` silent | Firmware not on this board: flash it (section 2). Also make sure DTR is on |
| "Access denied" / "Cannot open" | Port held by another program: close it |
| `CAN OPEN` works but no frames arrive | Wrong bit rate, idle bus, H/L swapped or not connected. Check the rate first; close CAN quickly if unsure |
| `ERR can-closed` while CAN was open | The firmware closed CAN: bus-off or CAN supply fault. Look at `STATUS` (`FAULT=1` = supply fault), fix the cause, then `CAN OPEN` again |
| Every isoSPI byte reads `FF` | No reply from the slave: check its supply, cable, polarity and port (section 7) |
| Two adapters look alike in a list | Compare the full USB serial numbers (section 3.1) |

More CAN cases: [CAN guide, section 14](can-guide.md#14--troubleshooting).

## 9  Files

| Path | Content |
|---|---|
| [firmware/CanIsoSpiAdapter/](../firmware/CanIsoSpiAdapter/CanIsoSpiAdapter.ino) | Firmware source |
| [firmware/tools/adapter_check.py](../firmware/tools/adapter_check.py) | Lists boards and checks the firmware (read-only) |
| [firmware/tools/can_listen.py](../firmware/tools/can_listen.py) | Receive-only CAN listener at one bit rate |
| [docs/can-guide.md](can-guide.md) | CAN in detail, for people and AI agents |
| [docs/host-protocol.md](host-protocol.md) | Serial protocol summary for host software |
