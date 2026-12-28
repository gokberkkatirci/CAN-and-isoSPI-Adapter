# Nano R4 adapter V2 manufacturing files (JLCPCB)

> **The current layout is [V3](../V3/README.md)**, with the same circuit and parts.

**Status: lab prototype; no V2 board built yet.** V2 is R0E with the isoSPI transformer wiring fixed and the traces curved ([V2 notes](../../../docs/v2.md)). Do not order R0E: R0E boards need rework before isoSPI works.

| File | Contents |
|---|---|
| [Gerber and drill ZIP](CAN_isoSPI_adapter_V2_prototype_gerbers.zip) | Four copper layers, top paste, top and bottom silkscreen, both masks, rounded outline, separate plated and non-plated drill files |
| [Assembly BOM](bom-jlcpcb.csv) | JLCPCB part numbers and grouped designators; 20 lines, 14 SMT and 6 through-hole |
| [Placement file](cpl-jlcpcb.csv) | Top-side footprint origins in mm from the bottom-left auxiliary origin, with KiCad rotations; 41 parts (35 SMT, 6 through-hole) |
| [Engineering BOM](bom-engineering.csv) | Every fitted part, marked SMT or THT, and the separately installed Nano |
| [SHA256SUMS](SHA256SUMS) | Digests of the CAD source and exports, relative to the repository root |

The BOM and placement files are generated from the PCB by [export_jlcpcb.py](../../../hardware/kicad-V2/tools/export_jlcpcb.py). The placement file is identical to R0E; in the BOM only the J4/J5 terminals changed. In the Gerbers, three copper layers (top, inner 2, bottom) and the top silkscreen differ from R0E; the outline, drills, masks and paste do not. The board is within JLCPCB's published limits ([measured values](../../../docs/v2.md#can-jlcpcb-make-it)).

## Ordering at JLCPCB

1. Upload the Gerber ZIP.
   - Choose 4 layers, 1.6 mm, 82 × 64 mm, 1 oz outer copper and HASL or ENIG.
   - The smallest track is 0.2 mm and the vias are 0.6/0.3 mm.
   - Set the PCB quantity.
2. Choose PCB assembly: **Standard** PCBA, top side, same quantity. The Economic service does not solder through-hole parts. Upload `bom-jlcpcb.csv` and `cpl-jlcpcb.csv`.
3. On the BOM page, confirm that all 20 lines matched with the C-codes in the file. Use the exact C-code: a part number alone can match another manufacturer.
4. In the placement preview, check:
   - pin 1 of U1–U5 and the cathodes of D2/D3;
   - T1 and T2 (HM1238NLTP). The drawing has no pin-1 mark, and the uneven lead pitch fits only one way round: the two leads 2.54 mm apart go toward the bottom of the board in both rows, and pin 1 (a centre tap, left unconnected) is the upper-left lead;
   - the through-hole parts. Their placement points are pin 1, not the body centre, so the preview may draw them offset; JLCPCB places them by their holes.
     - The wire openings of J3 (CAN) face the left board edge, and those of J4/J5 (MAIN/AUX) face the right board edge.
     - J1/J2 sit along the Nano outline.

   Correct a rotation in the preview if a part is drawn turned.
5. Order the Arduino **Nano R4 with headers (ABX00143)** separately and plug it into J1/J2.
6. **Mount H3 with nylon M3 hardware only**: it is 6.7 mm from the AUX terminal.

Recheck JLCPCB stock before ordering. The last check was on 2026-12-23 and every line covers 10 boards ([stock table](../../../docs/components.md#nano-v2-stock-check-2026-12-23)). The J1/J2 sockets are the scarcest at 350, enough for 175 boards before spares.

![Top of the V2 board](../../../docs/images/board-v2-top.png)
