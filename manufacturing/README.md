# Manufacturing workflow

The manufacturing files are licensed under the [CERN-OHL-P v2](../LICENSE), without any warranty.

Prototype exports: [Nano R4 adapter V3](prototype/V3/README.md) ([V2](prototype/V2/README.md) is the older layout; R0E [as produced](prototype/R0E/README.md) needs rework) and [Teensy 4.1 adapter T41-R0D](prototype/T41-R0D/README.md). Each contains the BOM, CPL, Gerber and drill data exported from the checked native source, with ordering steps. All parts were in stock at JLCPCB on 2026-11-24. Review stock, PCBA rotations, mechanical fit and the intended test scope before ordering.

## Release sequence

1. Finish source design and verify the selected JLCPCB fabrication stackup and mixed SMT/through-hole assembly service. Confirm whether sockets, terminals and switches are included in the quoted process; install the Nano or Teensy module separately unless explicitly covered.
2. Resolve shortages and all unspecified parts. On 2026-11-24 every part was in stock; the scarcest were EG1218 (139) and ISO1042DWR (206) ([stock list](../docs/components.md#stock-check-2026-11-24)). On 2026-11-30 the Nano R0E BOM was rechecked for 10 boards and its terminals and sockets were changed to stocked parts ([Nano stock check](../docs/components.md#stock-check-2026-11-30-nano-r0e-10-boards)). Recheck exact manufacturer/MPN/C-code, lifecycle, stock, assembly attrition and quantities at order time.
3. Approve ERC, DRC, footprint audit, power/insulation calculations and mechanical fit. Assign a hardware revision and record KiCad version.
4. Export Gerbers, plated/non-plated drill data, schematic PDF, assembly drawings and layer/stackup notes from the same source revision.
5. Export JLCPCB BOM with `Comment`, `Designator`, `Footprint`, `JLCPCB Part #`. Verify the current uploader's accepted columns when exporting. Include one exact purchasable component per grouped line; exclude DNP and separately installed items from the assembly BOM while documenting them in the full engineering BOM.
6. Export CPL/centroid data with `Designator`, `Mid X`, `Mid Y`, `Rotation`, `Layer`; use millimetres and a documented common origin. Review top/bottom transformations and component rotation in JLCPCB's assembly preview. Never invent coordinates in advance.
7. Cross-check every fitted reference between schematic, PCB, BOM and CPL. Resolve pin-1/orientation concerns against assembly drawings, not only the renderer. Clearly identify any THT parts handled outside the SMT centroid workflow.
8. Put approved outputs under `releases/<hardware-revision>/`, add a manifest of source commit/tool version/stackup/options and checksums, and package a fabrication ZIP. Tag the corresponding source revision.

Suggested future package: `gerbers/`, `drill/`, `bom-jlcpcb.csv`, `cpl-jlcpcb.csv`, `bom-engineering.csv`, `schematic.pdf`, `assembly-top.pdf`, `assembly-bottom.pdf`, `fabrication-notes.md`, and `manifest.txt`. Files are intentionally not created as empty manufacturing deliverables.

Official guidance checked during planning: [JLCPCB KiCad BOM/CPL export](https://jlcpcb.com/help/article/how-to-generate-the-bom-and-centroid-file-from-kicad), [PCB capabilities](https://jlcpcb.com/capabilities/pcb-capabilities/), and [assembly capabilities](https://jlcpcb.com/capabilities/pcb-assembly-capabilities). Recheck these at release time.
