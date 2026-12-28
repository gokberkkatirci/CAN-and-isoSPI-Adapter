# KiCad design V3 (Nano R4 adapter)

Open [CAN_isoSPI_adapter.kicad_pro](CAN_isoSPI_adapter.kicad_pro) in **KiCad 10.0.6** or newer. This is the current Nano R4 design. It has the circuit and parts of [V2](../kicad-V2/README.md) on a new 93.5 × 46 mm layout. See the [V3 notes](../../docs/v3.md). No V3 board has been built yet.

Mount **H2 and H3 with nylon hardware only**.

## Tools

Run them with KiCad's own Python from the repository root. Run ERC, DRC and the three checks after every change.

- `tools/make_v3.py` builds the V3 board from the V2 board: outline, placement, traces, planes and silkscreen. **It overwrites the board file**, so do not run it after editing the board by hand.
- `tools/check_layout.py` measures isolation gaps, via-to-pad distances and capacitor positions, and can compare the circuit with another board.
- `tools/check_jlcpcb.py` measures the board against JLCPCB's 4-layer limits.
- `tools/check_corners.py` lists sharp corners.
- `tools/simulate.py` compares two boards by simulation (about a minute).
- `tools/export_jlcpcb.py` writes the BOM and placement files to [manufacturing/prototype/V3](../../manufacturing/prototype/V3/README.md).

The symbols, footprints and 3D models in this folder are copies of the V2 ones. The board rules in `CAN_isoSPI_adapter.kicad_dru` hold the 8 mm isoSPI clearance, the 7.2 mm CAN isolation gap and the 0.25 mm via-to-pad distance.
