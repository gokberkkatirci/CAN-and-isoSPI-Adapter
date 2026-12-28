# Nano R4 adapter V3 manufacturing files (JLCPCB)

**Status: lab prototype; no V3 board built yet.** V3 is the V2 circuit on a new, smaller layout ([V3 notes](../../../docs/v3.md)). Order a small quantity first.

| File | Contents |
|---|---|
| [Gerber and drill ZIP](CAN_isoSPI_adapter_V3_prototype_gerbers.zip) | Four copper layers, top paste, top and bottom silkscreen, both masks, rounded outline, separate plated and non-plated drill files |
| [Assembly BOM](bom-jlcpcb.csv) | JLCPCB part numbers and grouped designators; 20 lines, 14 SMT and 6 through-hole. Identical to V2 |
| [Placement file](cpl-jlcpcb.csv) | Top-side footprint origins in mm from the bottom-left auxiliary origin, with KiCad rotations; 41 parts (35 SMT, 6 through-hole) |
| [Engineering BOM](bom-engineering.csv) | Every fitted part, marked SMT or THT, and the separately installed Nano. Identical to V2 |
| [SHA256SUMS](SHA256SUMS) | Digests of the CAD source and exports, relative to the repository root |

**Use the V3 placement file with the V3 Gerbers.** All parts have moved since V2.

## Ordering at JLCPCB

1. Upload the Gerber ZIP.
   - Choose 4 layers, 1.6 mm, 93.5 × 46 mm, 1 oz outer copper and HASL or ENIG.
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
6. **Mount H2 and H3 with nylon M3 hardware only**: they are 5.5 mm and 5.4 mm from the MAIN and AUX terminals.

Recheck JLCPCB stock before ordering. The BOM is the V2 one, last checked on 2026-12-23 for 10 boards ([stock table](../../../docs/components.md#nano-v2-stock-check-2026-12-23)).

![Top of the V3 board](../../../docs/images/board-v3-top.png)
