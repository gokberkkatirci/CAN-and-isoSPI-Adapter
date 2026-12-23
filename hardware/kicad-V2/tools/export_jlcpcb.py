"""Export the JLCPCB assembly BOM, placement file and engineering BOM from the Nano R4 board.

Run with KiCad's own Python, from the repository root:

    "%LOCALAPPDATA%\\Programs\\KiCad\\10.0\\bin\\python.exe" hardware/kicad-V2/tools/export_jlcpcb.py manufacturing/prototype/V2

Every footprint with a "JLCPCB Part #" goes into the assembly BOM and the placement file,
SMT and through-hole alike. Positions are footprint origins in mm from the auxiliary origin,
with Y pointing up, and rotations are KiCad rotations in 0-360 degrees.
"""
import csv
import os
import re
import sys

import pcbnew

BOARD = os.path.join(os.path.dirname(__file__), '..', 'CAN_isoSPI_adapter.kicad_pcb')
MODULE_ROW = ['MODULE', 'Nano R4 with headers', 'ABX00143', 'Installed in J1/J2', '', 'Socketed']


def natural(ref):
    m = re.match(r'([A-Z]+)(\d+)', ref)
    return (m.group(1), int(m.group(2)))


def field(fp, name):
    f = fp.GetField(name)
    return f.GetText() if f else ''


def main(out_dir):
    board = pcbnew.LoadBoard(BOARD)
    origin = board.GetDesignSettings().GetAuxOrigin()
    parts = []
    for fp in board.GetFootprints():
        ref = fp.GetReference()
        if ref.startswith(('H', 'TP', '#')):
            continue
        tht = any(p.GetAttribute() == pcbnew.PAD_ATTRIB_PTH for p in fp.Pads())
        parts.append(dict(
            ref=ref, value=fp.GetValue(), mpn=field(fp, 'MPN'), jlc=field(fp, 'JLCPCB Part #'),
            footprint=fp.GetFPID().GetLibItemName().wx_str(), tht=tht,
            x=pcbnew.ToMM(fp.GetPosition().x - origin.x), y=pcbnew.ToMM(origin.y - fp.GetPosition().y),
            rot=fp.GetOrientationDegrees() % 360, layer='Top' if fp.GetLayer() == pcbnew.F_Cu else 'Bottom'))
    parts.sort(key=lambda p: natural(p['ref']))
    missing = [p['ref'] for p in parts if not p['jlc']]
    if missing:
        sys.exit(f'No JLCPCB part number on: {", ".join(missing)}')

    groups = {}
    for p in parts:
        groups.setdefault(p['jlc'], []).append(p)
    with open(os.path.join(out_dir, 'bom-jlcpcb.csv'), 'w', newline='', encoding='utf-8') as f:
        w = csv.writer(f, lineterminator='\n')
        w.writerow(['Comment', 'Designator', 'Footprint', 'JLCPCB Part #'])
        for g in sorted(groups.values(), key=lambda g: natural(g[0]['ref'])):
            w.writerow([g[0]['mpn'], ','.join(p['ref'] for p in g), g[0]['footprint'], g[0]['jlc']])

    with open(os.path.join(out_dir, 'cpl-jlcpcb.csv'), 'w', newline='', encoding='utf-8') as f:
        w = csv.writer(f, lineterminator='\n')
        w.writerow(['Designator', 'Mid X', 'Mid Y', 'Rotation', 'Layer'])
        for p in parts:
            w.writerow([p['ref'], f"{p['x']:.6f}", f"{p['y']:.6f}", f"{p['rot']:.6f}", p['layer']])

    with open(os.path.join(out_dir, 'bom-engineering.csv'), 'w', newline='', encoding='utf-8') as f:
        w = csv.writer(f, lineterminator='\n')
        w.writerow(['Designator', 'Value', 'MPN', 'Footprint', 'JLCPCB Part #', 'Assembly'])
        for p in parts:
            w.writerow([p['ref'], p['value'], p['mpn'], p['footprint'], p['jlc'], 'THT' if p['tht'] else 'SMT'])
        w.writerow(MODULE_ROW)

    print(f'{len(parts)} placements, {len(groups)} BOM lines '
          f'({sum(p["tht"] for p in parts)} through-hole) written to {out_dir}')


if __name__ == '__main__':
    main(sys.argv[1] if len(sys.argv) > 1 else '.')
