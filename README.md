# CAN and isoSPI Adapters

Two USB adapters for general CAN and isoSPI bench work. Both connect a host PC to isolated Classical CAN and isoSPI, with socketed controller modules and switchable CAN termination.

> **Personal project, not a product.** These are hobby designs, and the files are intended for hobby use. The boards are designed privately from public datasheets and application notes, as general-purpose tools for ordinary CAN and isoSPI signals. They have nothing to do with any employer, company product or customer.
>
> **Unqualified engineering prototypes. Not intended for connection to energized high-voltage systems.** The boards are not certified, their insulation has not been tested, and they come without any warranty.

| | [Nano R4 · V3](#nano-r4-adapter-v3) | [Teensy 4.1 · T41-R0D](#teensy-41-adapter-t41-r0d) |
|---|:---:|:---:|
| Top view | <a href="docs/images/board-v3-top.png"><img src="docs/images/board-v3-top.png" alt="Nano R4 V3 top render with one CAN terminal and two isoSPI terminals" width="360"></a> | <a href="docs/images/board-t41-r0d-top.png"><img src="docs/images/board-t41-r0d-top.png" alt="Teensy 4.1 T41-R0D top render with six DSUB-9 CAN connectors and six isoSPI terminals" width="450"></a> |
| Controller | Arduino Nano R4 (socketed) | Teensy 4.1 (socketed) |
| USB | Nano's own USB-C | Carrier USB-C for power and data |
| CAN ports | 1, screw terminal | 6, vertical DSUB-9 female (CiA 303-1 pinout) |
| CAN isolation | ISO1042 with isolated 5 V supply | Six independent ISO1042 channels, each with its own isolated 5 V supply |
| CAN termination | 120 Ω slide switch | 120 Ω slide switch on every port |
| isoSPI ports | 2 (MAIN, AUX) | 6 |
| Board | 93.5 × 46 mm, 4 layers | 216 × 120 mm, 6 layers |
| Prototype files | [Nano Gerbers, BOM and CPL](manufacturing/prototype/V3/) | [Teensy Gerbers, BOM and CPL](manufacturing/prototype/T41-R0D/) |

> **Prototype status.** Both boards pass their recorded KiCad ERC, DRC and schematic-parity checks. Every JLCPCB part on both BOMs was in stock on 2026-11-24. On 2026-11-30 the Nano BOM was updated for a 10-board order: JLCPCB now assembles every part, through-hole included. The Nano R4 adapter has been built as revision R0E and works on the bench; its isoSPI MAIN port needed a transformer rework, and AUX has not been tested ([V2 notes](docs/v2.md)). V2 contains the fix, and V3 is the same circuit on a new layout. V2, V3 and the Teensy 4.1 adapter have not been built yet. The insulation has not been tested, so the boards are not intended for energized high-voltage systems. The manufacturing files are for prototype review. See the [bench verification plan](tests/verification-plan.md).

## Nano R4 adapter (V3)

V3 (2026-12-28) has the circuit and parts of V2 on a new layout: 93.5 × 46 mm instead of 82 × 64 mm, capacitors at the pins they serve, no via on or next to a solder pad, and ground and 5 V planes on both sides of the CAN isolation. A simulation compares the two layouts ([V3 notes](docs/v3.md)).

> **V2 and V3 fix the isoSPI transformer wiring of R0E (2026-12-21).** The HM1238NLTP centre taps are pins 1 and 6; R0E drove them instead of the winding ends, so its isoSPI pulses are too weak for a slave to answer. Order V3. R0E boards work on isoSPI after a two-bridge rework per transformer ([V2 notes](docs/v2.md)). The Teensy T41-R0C had the same fault; [T41-R0D](docs/t41-r0d.md) fixes it.

| Interface | Hardware |
|---|---|
| Controller | Arduino Nano R4 with headers (ABX00143), installed in J1/J2 |
| CAN | ISO1042DWR, up to 1 Mbit/s, isolated regulated supply, TVS and switchable 120 Ω |
| isoSPI | ADBMS6822 with MAIN and AUX on separate floating twisted pairs |
| isoSPI magnetics | Two CND-tek HM1238NLTP transformers, each specified for 1,000 V DC working voltage and basic insulation |

Orient the board with USB-C at the top. The left terminal is marked **CAN H**, **CAN L** and **GND** from top to bottom. This GND is the isolated CAN reference. Set the slide switch to **120R** when the adapter terminates an end of the bus. The two right terminals are **MAIN** and **AUX**, each a floating differential pair with **+** above **−**.

| Nano pins | Function |
|---|---|
| D4 / D5 | CAN TX / RX |
| D8 / A3 | CAN supply enable, active high / fault, active low |
| D13 / D11 / D12 | SPI clock / controller out / controller in |
| D10 / D9 | MAIN / AUX chip select |
| D2 / D3 | MAIN / AUX interrupt status |
| D6 / D7 | MAIN / AUX wake status |

R0E replaces three parts that JLCPCB no longer stocked: the isoSPI transformers (now HM1238NLTP), the CAN supply transformer (now MXPP6-3K6110) and the CAN LDO (now TPS7A1650-Q1). See the [R0E notes](docs/r0e.md). Mounting holes H2 and H3 are close to the MAIN and AUX terminals and must take **nylon hardware only**; the silkscreen says so.

- [KiCad project V3](hardware/kicad-V3/CAN_isoSPI_adapter.kicad_pro), [schematic](hardware/kicad-V3/CAN_isoSPI_adapter.kicad_sch) and [routed PCB](hardware/kicad-V3/CAN_isoSPI_adapter.kicad_pcb); [V2](hardware/kicad-V2/README.md) and [R0E as produced](hardware/kicad/) stay in their own folders
- [User manual](docs/user-manual-nano-r4.md) — flashing, checking, wiring, connecting to CAN and isoSPI
- [CAN guide](docs/can-guide.md) — the CAN side in detail: protocol, timing, limits, error codes, bus safety, Python reference (written for people and AI agents)
- [Nano R4 firmware](firmware/README.md#nano-r4-adapter)
- [V3 fabrication files](manufacturing/prototype/V3/README.md) and [checks](tests/V3/); [V2 fabrication files](manufacturing/prototype/V2/README.md); [R0E fabrication files](manufacturing/prototype/R0E/README.md) (needs rework)

## Teensy 4.1 adapter (T41-R0D)

Six isolated CAN ports on DSUB-9 connectors along one long edge and six isoSPI terminals along the opposite long edge. **Channel N** is one column: CAN N sits directly opposite isoSPI N, numbered 1–6 from left to right, and the same number is used on the silkscreen, in the schematic, in reference designators and in the firmware. Each adapter reports a unique ID and an optional stored label, so several can share one host. A single USB-C connector supplies power and USB data; the data lines reach the Teensy through two pogo pins that touch its USB device pads. **Keep the Teensy's VIN–VUSB pads joined** and never plug its own micro-USB.

> **Do not use R0A–R0C files.** They connect the six ADBMS6822 INTR outputs, which can reach 5 V, straight to the Teensy’s 3.3 V inputs. R0D leaves INTR open ([T41-R0D notes](docs/t41-r0d.md#intr-lines)).

R0D corrects the isoSPI transformer pins on all six ports, as V2 did for the Nano, and redraws the traces with 45° bends ([T41-R0D notes](docs/t41-r0d.md)). R0C replaced the same three out-of-stock parts as the Nano R0E ([T41-R0C notes](docs/t41-r0c.md)). R0B fixed the USB path of R0A: the Teensy VUSB pin is powered again, the D+/D− lines lost their 90 mm test-pad stubs, and VBUS runs on a 1 mm outer-layer track ([T41-R0B notes](docs/t41-r0b.md)).

| Interface | Hardware |
|---|---|
| Controller | Teensy 4.1 with pins, in two 1 × 24 sockets |
| CAN1–CAN3 | Teensy FlexCAN1–3 (CAN3 is CAN FD capable) |
| CAN4–CAN6 | MCP2518FD controllers on SPI1, 40 MHz crystals |
| Each CAN port | ISO1042DWR, TPS2553 current-limited switch, SN6505B + MXPP6-3K6110 isolated supply, TPS7A1650-Q1 LDO, PESD2CANFD24V TVS, 120 Ω switch, power LED |
| CAN connector | DSUB-9 female: pin 2 CAN_L, pin 7 CAN_H, pins 3 and 6 CAN_GND, pin 5 and shell to a 1 MΩ ∥ 4.7 nF shield network |
| isoSPI | Three ADBMS6822, six HM1238NLTP transformers, six two-pole terminals |
| USB-C | 5.1 kΩ CC pull-downs read by the Teensy for power budgeting, USBLC6 ESD, 2 A PTC, SMAJ5.0A |

- [User manual](docs/user-manual-t41.md) — assembly, flashing, commands and usage examples
- [Hardware notes and pin map](hardware/teensy41/README.md)
- [KiCad project](hardware/teensy41/CAN6_isoSPI6_T41.kicad_pro), generated from [design.py](hardware/teensy41/tools/design.py)
- [Teensy firmware](firmware/README.md#teensy-41-adapter)
- [R0D fabrication files for JLCPCB](manufacturing/prototype/T41-R0D/README.md) and [checks](tests/T41-R0D/)

## Shared documentation

- [Design rationale](docs/hardware-plan.md), [decisions](docs/decisions.md), [component sourcing](docs/components.md) and [references](docs/references.md)
- [Bench verification plan](tests/verification-plan.md)
- [3D model sources](hardware/kicad/models/README.md) and [third-party materials](THIRD_PARTY.md)

## Prototype limits

The PCB rules require **8 mm copper clearance** around each floating isoSPI cable domain. The **1 kV DC** transformer working rating applies to the HM1238NLTP, which provides basic insulation. It is a rating of that part, not of the board. The insulation of the complete boards has not been designed or tested as protection, so do not connect them to energized high-voltage systems. The CAN ports are intended for low-voltage CAN networks.

On 2026-11-24 JLCPCB stocked every part. On 2026-11-30 the Nano BOM covered 10 boards, with ISO1042DWR (83) the scarcest part ([Nano stock check](docs/components.md#stock-check-2026-11-30-nano-r0e-10-boards)). The Teensy T41-R0D uses the same isoSPI terminal as the Nano V2 and V3, KF128-5.08-2P-AA (C474952); its other parts were last checked on 2026-11-24 ([stock list](docs/components.md#stock-check-2026-11-24)). Recheck stock, placement rotations, through-hole assembly and socket fit before ordering. See the [design decisions](docs/decisions.md) and [manufacturing workflow](manufacturing/README.md).

## License

This is open source hardware. You may use, study, change, build and sell it, as long as you keep the license notices and say what you changed.

| Part | License |
|---|---|
| Hardware: KiCad projects, design scripts, manufacturing files, documentation and images | [CERN-OHL-P v2](LICENSE) (permissive) |
| Firmware and host tools in [firmware](firmware/) | [MIT](firmware/LICENSE) |
| `TestPoint_Pad_D1.5mm_SilkGap.kicad_mod`, a modified KiCad library footprint | [CC BY-SA 4.0 with the KiCad exception](https://www.kicad.org/libraries/license/) |

Copyright and warranty notices are in [NOTICE](NOTICE). If you share a modified version, describe your change in [CHANGES.txt](CHANGES.txt). Parts from other sources are listed in [third-party materials](THIRD_PARTY.md). Product and company names belong to their owners.
