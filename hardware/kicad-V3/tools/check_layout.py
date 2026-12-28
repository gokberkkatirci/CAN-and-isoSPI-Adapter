"""Measure what DRC only passes or fails: isolation gaps, via-to-pad gaps, capacitor positions.

    KICAD_PYTHON hardware/kicad-V3/tools/check_layout.py [board] [--same-circuit-as other_board]

With --same-circuit-as, parts, fields and pad nets are compared with another board file.
Distances are edge to edge in mm. Zone fills are included in the isolation gaps.
"""
import os
import sys

import pcbnew

args = sys.argv[1:]
other = None
if '--same-circuit-as' in args:
    i = args.index('--same-circuit-as')
    other = args[i + 1]
    del args[i:i + 2]
path = args[0] if args else os.path.join(os.path.dirname(__file__), '..', 'CAN_isoSPI_adapter.kicad_pcb')
b = pcbnew.LoadBoard(path)
F = pcbnew.F_Cu
MM = 1e6
CAN = {'/CAN_GND', '/CAN_5V', '/CAN_RECT', '/RECT_A', '/RECT_B', '/CAN_H', '/CAN_L', '/CAN_TERM'}
CAN_OPEN = ('(SW1-', '(U2-NC-Pad14', '(U5-')
failed = 0


def report(name, value, limit, where=''):
    global failed
    ok = value >= limit
    failed += not ok
    print(f'{"ok  " if ok else "FAIL"} {name:46s} {value:7.2f} mm   at least {limit:.2f}   {where}')


def domain(net):
    if net in CAN or any(s in net for s in CAN_OPEN):
        return 'CAN'
    for n, t in (('MAIN', 'T1'), ('AUX', 'T2')):
        if net in (f'/{n}_P', f'/{n}_N') or f'({t}-SEC_CT' in net:
            return n
    return 'USB'


def poly(item, layer):
    s = pcbnew.SHAPE_POLY_SET()
    item.TransformShapeToPolygon(s, layer, 0, 2000, pcbnew.ERROR_INSIDE)
    return s


def gap(p, q, start):
    """Edge-to-edge distance of two polygon sets, or start if they are further apart."""
    best = start
    for a, c in ((p, q), (q, p)):
        for i in range(a.OutlineCount()):
            line = a.Outline(i)
            for k in range(line.PointCount()):
                v = line.CPoint(k)
                if c.Contains(v):
                    return 0.0
                best = min(best, c.SquaredDistance(v) ** 0.5)
    return best


pads = [(p, f'{f.GetReference()}.{p.GetNumber()}') for f in b.GetFootprints() for p in f.Pads() if p.GetAttribute() != pcbnew.PAD_ATTRIB_NPTH]
box = b.GetBoardEdgesBoundingBox()
line = MM * 0.1                                 # the outline is drawn 0.1 mm wide
x0, y0, x1, y1 = box.GetX() + line / 2, box.GetY() + line / 2, box.GetRight() - line / 2, box.GetBottom() - line / 2
w, h = (x1 - x0) / MM, (y1 - y0) / MM
print(f'board {w:.1f} x {h:.1f} mm, {w * h:.0f} mm2')

# --- isolation gaps, layer by layer
for layer in b.GetEnabledLayers().CuStack():
    items = {}
    for p, n in pads:
        if p.IsOnLayer(layer):
            items.setdefault(domain(p.GetNetname()), []).append((poly(p, layer), n))
    for t in b.GetTracks():
        if t.IsOnLayer(layer):
            items.setdefault(domain(t.GetNetname()), []).append((poly(t, layer), t.GetNetname()))
    for z in b.Zones():
        if not z.GetIsRuleArea() and z.IsOnLayer(layer):
            items.setdefault(domain(z.GetNetname()), []).append((z.GetFilledPolysList(layer), z.GetNetname() + ' pour'))
    names = sorted(items)
    for i, d1 in enumerate(names):
        for d2 in names[i + 1:]:
            best, where = 30 * MM, ''
            for p, n in items[d1]:
                bp = p.BBox()
                for q, m in items[d2]:
                    g = q.BBox()
                    dx = max(bp.GetX() - g.GetRight(), g.GetX() - bp.GetRight(), 0)
                    dy = max(bp.GetY() - g.GetBottom(), g.GetY() - bp.GetBottom(), 0)
                    if (dx * dx + dy * dy) ** 0.5 >= best:
                        continue
                    d = gap(p, q, best)
                    if d < best:
                        best, where = d, f'{n} / {m}'
            if best < 30 * MM:
                limit = 8.0 if {'MAIN', 'AUX'} & {d1, d2} else 7.2
                report(f'isolation {d1}-{d2}, {b.GetLayerName(layer)}', best / MM, limit, where)

# --- vias next to pads (same net included)
near = []
for v in b.GetTracks():
    if v.Type() == pcbnew.PCB_VIA_T:
        c, r = v.GetPosition(), v.GetWidth(F) / 2
        for p, n in pads:
            if p.GetAttribute() == pcbnew.PAD_ATTRIB_SMD and p.IsOnLayer(F) and (p.GetPosition() - c).EuclideanNorm() < 5 * MM:
                s = poly(p, F)
                near.append(((-r if s.Contains(c) else s.SquaredDistance(c) ** 0.5 - r) / MM, f'{v.GetNetname()} via / {n}'))
report('via copper to SMD pad', min(near)[0], 0.25, min(near)[1])
print(f'     vias overlapping an SMD pad: {sum(d < 0 for d, _ in near)}, closer than 0.25 mm: {sum(d < 0.25 for d, _ in near)}')

# --- capacitors: distance to the board edge, distance to the pin they serve
edge = []
for p, n in pads:
    if n[0] == 'C':
        q = poly(p, F).BBox()
        edge.append((min(q.GetX() - x0, q.GetY() - y0, x1 - q.GetRight(), y1 - q.GetBottom()) / MM, n))
report('capacitor pad to board edge', min(edge)[0], 6.5, min(edge)[1])
where = {n: p for p, n in pads}
for pin, caps in (('U1.6', ''), ('U1.30', ''), ('U1.12', ''), ('U1.13', ''), ('U1.20', ''), ('U1.21', ''), ('U2.1', ''), ('U2.11', ''),
                  ('U2.16', ''), ('U3.1', ''), ('U4.2', ''), ('U5.1', ''), ('U5.8', '')):
    net = where[pin].GetNetname()
    d, n = min((gap(poly(where[pin], F), poly(p, F), 99 * MM) / MM, n) for p, n in pads if n[0] == 'C' and p.GetNetname() == net)
    print(f'     {pin:6s} {net:16s} nearest capacitor {n:6s} {d:5.2f} mm')

# --- same circuit?
if other:
    def circuit(board):
        out = {}
        for f in board.GetFootprints():
            fields = {k.GetName(): k.GetText() for k in f.GetFields()}
            out[f.GetReference()] = (f.GetFPID().GetUniStringLibId(), fields, sorted((p.GetNumber(), p.GetNetname(), p.GetSize(F).x, p.GetSize(F).y, p.GetDrillSize().x) for p in f.Pads()))
        return out
    one, two = circuit(b), circuit(pcbnew.LoadBoard(other))
    diff = sorted(set(one) ^ set(two)) + sorted(r for r in one if r in two and one[r] != two[r])
    failed += bool(diff)
    print(f'{"FAIL" if diff else "ok  "} circuit: {len(one)} footprints, {sum(len(v[2]) for v in one.values())} pads; '
          f'references, footprints, part fields, pads and nets {"differ: " + ", ".join(diff) if diff else "identical to " + os.path.basename(os.path.dirname(os.path.abspath(other)))}')
print('RESULT:', f'{failed} outside the limits' if failed else 'all within the limits')
