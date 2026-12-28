# Firmware

Two USB-serial bridge sketches: [Nano R4 adapter](#nano-r4-adapter) and [Teensy 4.1 adapter](#teensy-41-adapter). Both use the same line-based ASCII protocol style. Everything in this folder is licensed under the [MIT License](LICENSE).

## Nano R4 adapter

The sketch in [CanIsoSpiAdapter](CanIsoSpiAdapter/CanIsoSpiAdapter.ino) exposes Classical CAN and raw isoSPI transfers over the Nano R4's native USB serial port. It is intended for bench bring-up on R0A to R0E; V2 and V3 use the same pins. It uses the Arduino UNO R4 core's bundled CAN and SPI libraries.

To flash a board and connect it step by step, see the [Nano R4 user manual](../docs/user-manual-nano-r4.md). For CAN in depth (protocol, timing, limits, error codes, bus safety, Python reference), see the [CAN guide](../docs/can-guide.md). [tools](tools/) has a read-only board check and a receive-only CAN listener.

### Build and flash

In Arduino IDE, install **Arduino UNO R4 Boards 1.6.0** in Boards Manager, select **Arduino Nano R4** and the Nano's USB port, open the sketch and select Upload. The [Arduino Nano R4 documentation](https://docs.arduino.cc/hardware/nano-r4/) has board setup and recovery information.

The equivalent Arduino CLI steps from the repository root are:

```sh
arduino-cli core update-index
arduino-cli core install arduino:renesas_uno@1.6.0
arduino-cli board list
arduino-cli compile --fqbn arduino:renesas_uno:nanor4 --output-dir firmware/build firmware/CanIsoSpiAdapter
arduino-cli upload --fqbn arduino:renesas_uno:nanor4 --port YOUR_PORT --input-dir firmware/build firmware/CanIsoSpiAdapter
```

Replace `YOUR_PORT` with the port from `board list`. Use a data-capable USB-C cable. To enter the bootloader if the application port is unavailable, double tap the Nano's reset button and select the bootloader port.

### USB serial commands

For host and GUI development (session rules, error handling, polling and an example CANopen bus), see the [host communication guideline](../docs/host-protocol.md) and the [CAN guide](../docs/can-guide.md).

Open the port with DTR asserted. Arduino Serial Monitor can use **115200** and **Newline**. USB CDC ignores the numeric baud rate. Send one ASCII command at a time and wait for its `OK` or `ERR` response. Commands are case sensitive. Numbers are decimal unless marked hex.

| Command | Behavior |
|---|---|
| `PING` | Identifies the firmware and reports protocol version 1. |
| `STATUS` | Reports CAN bitrate (zero when closed), latched CAN supply fault, last CAN driver event, and the two channels' raw WAKE and INTR pin levels. |
| `CAN OPEN 500` | Starts CAN at 125, 250, 500, or 1000 kbit/s and enables the isolated CAN supply. This is active CAN and participates in acknowledgement. |
| `CAN TX S 123 AABB` | Queues a standard data frame. Use `X` for extended IDs. ID and data are hex, with up to eight bytes and `-` for zero bytes. `OK QUEUED` confirms submission to the controller. |
| `CAN RX` | Returns `OK RX S 123 AABB` for the next queued data frame, or `OK EMPTY`. Poll often enough for the expected frame rate. |
| `CAN CLOSE` | Disables CAN power and clears queued receive frames. |
| `ISO XFER MAIN 1000000 1 000407C2FFFFFFFFFFFFFFFF` | Selects MAIN or AUX, sets SPI clock in Hz, sends 0–32 wake pulses, and clocks 1–64 hex bytes. The response contains the same number of raw received bytes. |

At reset both isoSPI chip selects are high and CAN power is off. A reported CAN bus-off event, a CAN supply fault, or USB session closure turns CAN power off. Reopen explicitly after resolving the cause. CAN receive buffering is limited by the Arduino core and the USB polling rate. The sketch supports Classical CAN data frames.

isoSPI is SPI mode 0, MSB first. Clock options are 100 kHz, 500 kHz, 1 MHz and 2 MHz. Begin with a low-energy fixture and a short cable. Validate 2 MHz with the actual slave board before use. The example above reads ADBMS1818 cell register group A from a single device. The command and PEC are `000407C2` followed by eight dummy bytes. Discard the four bytes received while sending the command and check the PEC on the remaining register response. The firmware handles the electrical transport. The host supplies command framing and PEC, configures acquisition, and interprets monitor data. [ADBMS1818 data sheet](https://www.analog.com/media/en/technical-documentation/data-sheets/adbms1818.pdf) · [ADBMS6822 data sheet](https://www.analog.com/media/en/technical-documentation/data-sheets/adbms6821-adbms6822.pdf)

### Onboard LED indicators

The Nano R4 LEDs work without the carrier PCB. The separate built-in LED flashes briefly once per second while the main loop runs. The RGB LED shows:

| Pattern | Meaning |
|---|---|
| Red, green, blue, cyan, magenta, white (300 ms each) | Startup colour test, or `LED TEST` command |
| Short blue flash every two seconds | Running, waiting for a USB serial session (DTR) |
| Solid blue | USB serial session open, CAN closed |
| Solid green | CAN controller open; this does not prove a working physical bus |
| White pulse | `PING`, CAN frame queued, or CAN frame read by the host |
| Cyan / magenta pulse | MAIN / AUX SPI transfer; this does not verify a slave response |
| Red for one second | Command error or CAN driver error |
| Repeating red flash | Latched CAN supply fault |

`LED TEST` returns `OK LED TEST` and previews the colours without enabling CAN or clocking SPI. Fault indication takes priority over activity and the colour test. Activity pulses last 180 ms; LED updates add no delays. WAKE, INTR and fault inputs can float without the PCB, so their levels are not hardware validation.

USB receive flushing is guarded by USB readiness so it never targets an unconfigured endpoint during enumeration.

## Teensy 4.1 adapter

[Teensy41CanIsoSpi](Teensy41CanIsoSpi/Teensy41CanIsoSpi.ino) bridges six CAN ports and six isoSPI ports over the Teensy's native USB serial port. CAN1–CAN3 use FlexCAN through the **FlexCAN_T4** library that ships with Teensyduino. CAN4–CAN6 use the MCP2518FD controllers through the **ACAN2517FD** library (Arduino Library Manager). All CAN ports run Classical CAN.

### Build and flash

Versions used for the last real build: Arduino CLI **1.6.0**, Teensy board package **1.62.0**, **ACAN2517FD 2.1.16**, board **Teensy 4.1**, **USB Type: Serial**. FlexCAN_T4 is bundled with that board package. With Arduino CLI:

```sh
arduino-cli core install teensy:avr@1.62.0 --additional-urls https://www.pjrc.com/teensy/package_teensy_index.json
arduino-cli lib install ACAN2517FD@2.1.16
arduino-cli compile --fqbn teensy:avr:teensy41:usb=serial firmware/Teensy41CanIsoSpi
arduino-cli upload --fqbn teensy:avr:teensy41:usb=serial --port YOUR_PORT firmware/Teensy41CanIsoSpi
```

Keep the Teensy's VIN–VUSB pads joined; the carrier USB-C supplies VIN and, through the pads, VUSB. Program through the carrier USB-C. Never plug the Teensy's own micro-USB while it is on the carrier.

### USB serial commands

Commands follow the Nano protocol with a channel number added. **Channel N is CAN port N and isoSPI port N**; they sit opposite each other on the board and are numbered 1–6 from left to right with the USB-C connector on the left. When several adapters share a host, tell them apart with `ID` (a factory-fuse-derived identifier) and an optional `ID SET` label.

| Command | Behavior |
|---|---|
| `PING` | Returns `OK CAN6-ISOSPI6 1`. |
| `VERSION` | Returns firmware `0.2.0`, protocol 1 and board target. |
| `CAN STATS 3` | Reports TX submissions, RX frames, application drops, queue occupancy, overflow indications, unsupported frames, bus-off and raw controller status. |
| `ID` | Returns the Teensy's factory-unique 64-bit ID and the stored label, for example `OK ID 1A2B3C4D5E6F7788 LABEL=rack-left`. |
| `ID SET rack-left` | Stores a label of up to 22 letters, digits, `-` or `_` in EEPROM. |
| `MAP` | Lists which controller and isoSPI port belong to channels 1–6. |
| `STATUS` | Bit rate of each CAN port (0 when closed), latched supply fault, USB-C current advertisement read from CC (`DEFAULT`, `1.5A`, `3.0A`), CC voltage, and the latched `STALL` and `BUDGET` faults. |
| `CAN OPEN 3 500` | Initializes the controller, powers CAN port 3 and waits 25 ms while monitoring faults. Supports 125, 250, 500 or 1000 kbit/s. Provisional admission policy: at most two CAN ports on a default/unknown source; no `FORCE` bypass. |
| `CAN TX 3 S 123 AABB` | Queues a standard (`S`) or extended (`X`) data frame on port 3. Hex ID and data, up to eight bytes, `-` for none. |
| `CAN RX 3` | Returns `OK RX 3 S 123 AABB` or `OK EMPTY`. |
| `CAN CLOSE 3` / `CAN CLOSE ALL` | Stops the controller and switches the isolated supply off. |
| `ISO XFER 5 1000000 1 000407C2FFFFFFFFFFFFFFFF` | isoSPI port 5: SPI clock in Hz (100 k, 500 k, 1 M or 2 M), 0–32 wake pulses, 1–268 hex bytes. Returns the raw received bytes and invalidates interpreted BMS state on that port. |

The six TPS2553 fault outputs share one line, so a supply fault switches every open CAN port off and latches `FAULT=1` until the next successful `CAN OPEN`. Closing the USB session (DTR low) also switches all CAN supplies off. The green status LED shows that at least one CAN port is open and the red LED shows a supply fault.

### Verification status

Firmware 0.2.0 passes the [host tests](tests/teensy/smoke.cpp), which run the sketch against stand-ins for the Teensy libraries. An earlier 0.2.0 for T41-R0B also passed a real Teensy build on 2026-11-20; that build has not been repeated for this version. It has never run on hardware, because no Teensy adapter has been built yet. See [firmware verification](../tests/T41-R0D/firmware.md).

### Repeatable build

From the repository root:

```sh
python3 firmware/Teensy41CanIsoSpi/build.py --install
```

Omit `--install` when the pinned dependencies are already present. `--cli` and
`--config-file` select an existing Arduino CLI and optional isolated configuration.
The helper checks dependency versions and creates a HEX and source-hash manifest
under ignored `firmware/build/teensy/`. It does not upload or modify the core.
Keep ELF files and verbose build logs out of public commits because they can
contain local filesystem paths.

### Fault handling and limits

Firmware 0.2.0 retains the protocol-1 frame syntax and adds `VERSION`, `CAN STATS`
and the BMS commands below. The previous `CAN OPEN … FORCE` form is rejected.
Every CAN channel has a 128-frame application FIFO; newest frames are dropped
when full. Counters reset at each channel open. `TXQ` counts accepted submissions,
not acknowledged delivery. `DROP` counts application FIFO drops, `OVERRUN` counts
FlexCAN overrun indications, and `HWOVF` is the MCP driver's 8-bit hardware-overflow
counter while open. These do not establish a complete count of every frame lost
inside a controller or driver. Only Classical CAN data frames are supported;
remote/FD frames are not returned as ordinary data frames.

Detected bus-off disables the affected transceiver and requires explicit reopen.
The shared supply fault disables every open port. A reduction from a high-current
CC advertisement to default/unknown disables all ports when more than two are
open. The CC thresholds and current budget still need physical qualification.
The stock Teensy USB power descriptor also needs review against the carrier load.

USB replies have a bounded pending buffer. The main loop continues monitoring
faults under host backpressure; an unsent reply older than one second shuts down
CAN and latches `STALL`. Toggle DTR off/on before reopening. `STATUS` adds `STALL`
and `BUDGET`. The error LED includes latched bus-off, budget and USB-stall faults.
Closing a CAN port clears its application receive queue; the next open resets
its controller. FlexCAN transmission only admits frames when a hardware mailbox
is free, avoiding an unflushable driver software transmit queue.

### Variable ADBMS chain support

```text
BMS SCAN 1 AUTO
BMS SCAN 2 ADBMS1818
BMS GROUP 1 A
BMS RESET 1
```

- `SCAN <port> <profile>` probes 1–32 reachable ICs using three consistent,
  PEC-validated reads and one extra block to detect overlength chains. Read clock
  is 1 MHz. Ports are independent; use channels 1–6 on the Teensy.
- `AUTO` identifies **ADBMS6830B**, a 16-cell profile, using its documented SID
  device code. `ADBMS6830B` also selects this path explicitly.
- `ADBMS1818` selects the 18-cell PEC15 protocol. A valid configuration response
  does not uniquely identify this model: the response says `ID=USER-SELECTED`.
- `GROUP <port> A` through `F` rechecks the saved chain count and returns
  `OK BMSREG <port> GROUP=A COUNT=N RAW=<hex>`. `RAW` contains N blocks of six
  register bytes plus two PEC/counter bytes, in wire-return order. In the
  16-cell profile the unused entries in the final group are not extra cells.
- Group reads are **cached register reads**. They neither start ADC conversions
  nor prove freshness, calibration, cell population or pack safety. ASIC-specific
  configuration and acquisition remain application work through the raw interface.
- `RESET` clears the remembered topology without sending a chip-reset command.
  Use it only after reviewing an intentional chain change, then scan again.

A changed count, inconsistent scan, bad PEC, unsupported family or ambiguous tail
returns an error. An initial broken chain can resemble a shorter valid chain;
compare the count against the expected installation. Raw `ISO XFER` and DTR loss
invalidate interpreted BMS state. A rescan is required. Raw commands retain the
old topology baseline so accidental shrinkage still requires explicit reset.

An idle tail of `0xFF` and wake propagation are implementation assumptions pending
real-chain validation. Mixed-family chains, automatic reversible failover,
ADC configuration, cell balancing and calibrated voltage conversion are not
implemented by these commands. Other monitor types work
only through the raw `ISO XFER` command.

Public protocol references: [ADBMS1818 Rev. B](https://www.analog.com/media/en/technical-documentation/data-sheets/adbms1818.pdf),
[ADBMS6830B Rev. 0](https://www.analog.com/media/en/technical-documentation/data-sheets/adbms6830b.pdf?isDownload=true).
