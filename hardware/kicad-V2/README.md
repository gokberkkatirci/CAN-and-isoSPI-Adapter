# KiCad design V2 (Nano R4 adapter)

> **Superseded by [V3](../kicad-V3/README.md)**, which has the same circuit and parts on a new layout.

Open [CAN_isoSPI_adapter.kicad_pro](CAN_isoSPI_adapter.kicad_pro) in **KiCad 10.0.6** or newer. It is R0E ([../kicad](../kicad/README.md), kept unchanged as produced) with the HM1238NLTP transformer pins fixed: IP/IM on pins 2/3, P/N on pins 5/4, centre taps 1 and 6 unconnected, and all traces curved. See the [V2 notes](../../docs/v2.md).

- `tools/make_v2.py` turns a copy of the R0E board into V2 and documents every track it changes. It has already been applied; running it again stops with "board is already V2".
- `tools/smooth_routes.py` re-routes the traces with curved corners. It has already been applied, and it stops on a board that already has arcs.
- `tools/check_corners.py` lists any sharp corner left on the board.
- `tools/check_jlcpcb.py` measures the board against JLCPCB's 4-layer limits (about a minute). Run it, ERC and DRC after every change.
- `tools/export_jlcpcb.py` writes the BOM and placement files to [manufacturing/prototype/V2](../../manufacturing/prototype/V2/README.md).

The project-local symbols, footprints and 3D models are copies of the R0E ones, with these changes: the T1/T2 pin numbers in `Carrier.kicad_sym` and the schematic, the T3 pin-1 dot (moved 0.06 mm away from the pad), and a test point footprint with a slightly larger silkscreen ring. Mount H3 with nylon hardware only.
