# Nano R4 adapter R0E manufacturing files (JLCPCB)

> **Do not order R0E: order [V2](../V2/README.md).** R0E wires the HM1238NLTP centre taps (pins 1 and 6) as winding ends, so isoSPI needs rework on every board ([V2 notes](../../../docs/v2.md)).

**Status: lab prototype, ready to order.** On 2026-11-30 the BOM was updated so that JLCPCB can assemble every part on the board, through-hole parts included. On 2026-12-02 a quick-start guide was added to the back silkscreen. Every part was in stock for an order of 10 boards on 2026-12-02 ([stock check](../../../docs/components.md#stock-check-2026-11-30-nano-r0e-10-boards)). Only the Arduino Nano R4 is bought separately.

| File | Contents |
|---|---|
| [Gerber and drill ZIP](CAN_isoSPI_adapter_R0E_prototype_gerbers.zip) | Four copper layers, top paste, top and bottom silkscreen, both masks, rounded outline, separate plated and non-plated drill files |
| [Assembly BOM](bom-jlcpcb.csv) | JLCPCB part numbers and grouped designators; 20 lines, 14 SMT and 6 through-hole |
| [Placement file](cpl-jlcpcb.csv) | Top-side footprint origins in mm from the bottom-left auxiliary origin, with KiCad rotations; 41 parts (35 SMT, 6 through-hole) |
| [Engineering BOM](bom-engineering.csv) | Every fitted part, marked SMT or THT, and the separately installed Nano |
| [SHA256SUMS](SHA256SUMS) | Digests of the CAD source and exports, relative to the repository root |

The BOM and placement files are generated from the PCB by [export_jlcpcb.py](../../../hardware/kicad/tools/export_jlcpcb.py).

## Ordering at JLCPCB

1. Upload the Gerber ZIP. Choose 4 layers, 1.6 mm, 82 × 64 mm, 1 oz outer copper and HASL or ENIG. The smallest track is 0.2 mm and the vias are 0.6/0.3 mm. Set the PCB quantity to 10.
2. Choose PCB assembly, **Standard** PCBA, top side, assembly quantity 10. The Economic service does not solder through-hole parts. Upload `bom-jlcpcb.csv` and `cpl-jlcpcb.csv`.
3. On the BOM page, confirm that all 20 lines matched with the C-codes in the file. Use the exact C-code: a part number alone can match another manufacturer.
4. In the placement preview, check:
   - pin 1 of U1–U5 and the cathodes of D2/D3;
   - T1 and T2 (HM1238NLTP). The drawing has no pin-1 mark, and the uneven lead pitch fits only one way round: the two leads 2.54 mm apart go toward the bottom of the board in both rows, and pin 1 is the upper-left lead;
   - the through-hole parts. Their placement points are pin 1, not the body centre, so the preview may draw them offset; JLCPCB places them by their holes. The wire openings of J3 (CAN) face the left board edge, and those of J4/J5 (MAIN/AUX) face the right board edge. J1/J2 sit along the Nano outline.

   Correct a rotation in the preview if a part is drawn turned.
5. Order 10 × Arduino **Nano R4 with headers (ABX00143)** separately and plug them into J1/J2.
6. **Mount H3 with nylon M3 hardware only**: it is 6.7 mm from the AUX terminal ([R0D notes](../../../docs/r0d.md)).

The six test pads are bare copper with no paste or assembly entry.

## Back-side guide 2026-12-02

The back silkscreen now carries a quick-start guide and pin labels beside the CAN and isoSPI terminals, so the board can be used without this documentation. The text is written by [add_back_guide.py](../../../hardware/kicad/tools/add_back_guide.py); all of it is at least 1.0 mm high with a 0.15 mm stroke. The top-side "H3: NYLON M3 ONLY" note went from a 0.12 mm to a 0.15 mm stroke so it prints reliably.

Only the silkscreen changed. Copper, masks, paste, outline and both drill files regenerate identically to the previous ZIP; the ZIP gained `B_Silkscreen.gbo`. BOM and placement files are unchanged.

![Back of the R0E board](../../../docs/images/board-r0e-bottom.png)

## BOM update 2026-11-30

JLCPCB had only 3 of the CAN terminal and 2 of the isoSPI terminal left, and the Nano sockets had no JLCPCB code. These parts changed; their footprints, holes and copper did not:

| Ref | Before | Now | Why |
|---|---|---|---|
| J1, J2 | Samtec SSW-115-01-G-S, no JLCPCB code | Kinghelm KH-2.54FH-1X15P-H8.5 ([C2932676](https://jlcpcb.com/partdetail/C2932676)) | 1 × 15, 2.54 mm, 8.5 mm tall, gold flash. Its 1.02 mm recommended hole matches the 1.0 mm footprint |
| J3 | Phoenix 1715734 (C480520), 3 in stock | Kefa KF128-5.08-3P-AA ([C474953](https://jlcpcb.com/partdetail/C474953)) | No Phoenix 3-pole part is stocked. Same 5.08 mm pitch; its 0.8 × 0.9 mm pins fit the 1.3 mm holes. The body is 10.7 mm deep instead of 9.8 mm and stays 0.5 mm inside the left board edge. Rated 250 V (IEC), enough for the low-voltage CAN port |
| J4, J5 | Phoenix 1715721 (C480516), 2 in stock | The same Phoenix 1715721 under its other listing, MKDS 1,5/ 2-5,08 ([C5183929](https://jlcpcb.com/partdetail/C5183929)) | Same part; the listing's datasheet is Phoenix's 1715721 sheet |

## Changes from R0D

R0E replaces three parts that JLCPCB no longer stocked ([R0E notes](../../../docs/r0e.md)):

| Ref | R0D | R0E |
|---|---|---|
| T1, T2 | SM91801AL-E (C26423704) | HM1238NLTP (C49230397) |
| T3 | 760390014 (C2802211) | MXPP6-3K6110 (C19943838) |
| U5 | TLV76750DGNR (C3752807) | TPS7A1650QDGNRQ1 (C2832237) |

In the CPL, only T1 and T2 moved. In the Gerbers, the outline, B.Mask and NPTH drill file are unchanged. The PTH drill file has five more vias.
