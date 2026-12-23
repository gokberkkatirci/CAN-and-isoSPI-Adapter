"""Measure the board against JLCPCB's published limits for a 4-layer, 1 oz board.

Limits read on 2026-12-23 from https://jlcpcb.com/capabilities/pcb-capabilities
Run DRC as well; this adds the fabrication figures DRC does not report.

    "%LOCALAPPDATA%\\Programs\\KiCad\\10.0\\bin\\python.exe" hardware/kicad-V2/tools/check_jlcpcb.py [board]
"""
import os
import sys

sys.path.insert(0, os.path.dirname(__file__))
import pcbnew
from smooth_routes import Obstacle, dist, polygon, seg_seg, inside

path = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(__file__), '..', 'CAN_isoSPI_adapter.kicad_pcb')
b = pcbnew.LoadBoard(path)
layers = list(b.GetEnabledLayers().CuStack())
pads = [(p, f'{fp.GetReference()}.{p.GetNumber()}') for fp in b.GetFootprints() for p in fp.Pads()]
vias = [t for t in b.GetTracks() if t.Type() == pcbnew.PCB_VIA_T]
traces = [t for t in b.GetTracks() if t.Type() != pcbnew.PCB_VIA_T]
mm = lambda p: (p.x / 1e6, p.y / 1e6)
failed = 0


def report(name, value, limit, where=''):
    global failed
    ok = value >= limit - 1e-3
    failed += not ok
    print(f'{"ok  " if ok else "FAIL"} {name:42s} {value:7.3f} mm   limit {limit:.2f}   {where}')


def gap(p, q):
    if inside(p.pts[0], q.pts) or inside(q.pts[0], p.pts):
        return 0.0
    return min(seg_seg(*s, *t) for s in p.segs for t in q.segs)


def closest(first, second, skip=lambda i, j: False, start=5.0):
    """Smallest gap between two lists of (outline, label, net)."""
    best, where = start, ''
    for i, (o, n, net) in enumerate(first):
        for j, (q, m, net2) in enumerate(second):
            if skip(i, j) or (net == net2 and net):
                continue
            if o.box[0] - best > q.box[2] or q.box[0] - best > o.box[2] or o.box[1] - best > q.box[3] or q.box[1] - best > o.box[3]:
                continue
            d = gap(o, q)
            if d < best:
                best, where = d, f'{n} / {m}'
    return best, where


box = b.GetBoardEdgesBoundingBox()
print(f'board {box.GetWidth() / 1e6:.1f} x {box.GetHeight() / 1e6:.1f} mm (with edge line), {len(layers)} layers, '
      f'{b.GetDesignSettings().GetBoardThickness() / 1e6:.1f} mm')
report('trace width', min(t.GetWidth() for t in traces) / 1e6, 0.09)
for l in layers:
    cu = [(Obstacle('', polygon(t, l), 0, True), f'{t.GetNetname()} trace', t.GetNetname()) for t in traces if t.GetLayer() == l]
    cu += [(Obstacle('', polygon(v, l), 0, True), f'{v.GetNetname()} via', v.GetNetname()) for v in vias]
    cu += [(Obstacle('', polygon(p, l), 0, True), n, p.GetNetname() or n) for p, n in pads if p.IsOnLayer(l)]
    v, w = closest(cu, cu, lambda i, j: j >= i)
    report(f'copper gap, {b.GetLayerName(l)}', v, 0.10, w)
report('via hole', min(v.GetDrillValue() for v in vias) / 1e6, 0.20)
report('via diameter (0.45 = no extra cost)', min(v.GetWidth(layers[0]) for v in vias) / 1e6, 0.45)
pth = [(p, n) for p, n in pads if p.GetAttribute() == pcbnew.PAD_ATTRIB_PTH]
npth = [(p, n) for p, n in pads if p.GetAttribute() == pcbnew.PAD_ATTRIB_NPTH]
v, w = min((min(p.GetSize(layers[0]).x - p.GetDrillSize().x, p.GetSize(layers[0]).y - p.GetDrillSize().y) / 2e6, n) for p, n in pth)
report('through-hole annular ring', v, 0.20, w)
report('via annular ring', min(v.GetWidth(layers[0]) - v.GetDrillValue() for v in vias) / 2e6, 0.05)
if npth:
    report('unplated hole', *min((p.GetDrillSize().x / 1e6, n) for p, n in npth)[:1], 0.5)
holes = [(mm(v.GetPosition()), v.GetDrillValue() / 2e6, f'via {v.GetNetname()}', 1, v.GetNetname()) for v in vias]
holes += [(mm(p.GetPosition()), p.GetDrillSize().x / 2e6, n, 0, p.GetNetname()) for p, n in pth + npth]
pairs = [(dist(a[0], c[0]) - a[1] - c[1], a, c) for i, a in enumerate(holes) for c in holes[:i]]
v, a, c = min(((d, a, c) for d, a, c in pairs if a[3] and c[3]), key=lambda t: t[0])
report('hole to hole, vias', v, 0.20, f'{a[2]} / {c[2]}')
v, a, c = min(((d, a, c) for d, a, c in pairs if not (a[3] and c[3])), key=lambda t: t[0])
report('hole to hole, pads', v, 0.45, f'{a[2]} / {c[2]}')
for name, kind, limit in (('via hole to other trace', 1, 0.20), ('pad hole to other trace', 0, 0.28)):
    best = (9, '')
    for c, r, n, k, net in holes:
        if k != kind:
            continue
        for t in traces:
            if t.GetNetname() != net:
                d = (t.GetEffectiveShape().SquaredDistance(pcbnew.VECTOR2I(int(c[0] * 1e6), int(c[1] * 1e6))) ** 0.5) / 1e6 - r \
                    if hasattr(t.GetEffectiveShape(), 'SquaredDistance') else min(
                        dist(c, q) for q in polygon(t, t.GetLayer())) - r
                best = min(best, (d, f'{n} / {t.GetNetname()}'))
    report(name, best[0], limit, best[1])
smd = [(Obstacle('', polygon(p, pcbnew.F_Cu), 0, True), n, p.GetNetname() or n) for p, n in pads
       if p.GetAttribute() == pcbnew.PAD_ATTRIB_SMD and p.IsOnLayer(pcbnew.F_Cu)]
v, w = closest([(o, n, '') for o, n, _ in smd], [(o, n, '') for o, n, _ in smd], lambda i, j: j >= i)
report('solder mask bridge between SMD pads', v - 2 * b.GetDesignSettings().m_SolderMaskExpansion / 1e6, 0.10, w)
report('smallest SMD pad side', *min((min(p.GetSize(pcbnew.F_Cu).x, p.GetSize(pcbnew.F_Cu).y) / 1e6, n) for p, n in pads
                                    if p.GetAttribute() == pcbnew.PAD_ATTRIB_SMD)[:1], 0.25)
in_pad = [n for v in vias for p, n in pads if p.GetAttribute() == pcbnew.PAD_ATTRIB_SMD and p.IsOnLayer(pcbnew.F_Cu)
          and gap(Obstacle('', [mm(v.GetPosition())] * 2, 0), Obstacle('', polygon(p, pcbnew.F_Cu), 0, True)) < v.GetDrillValue() / 2e6]
print(f'note via holes touching SMD pads: {len(in_pad)} {sorted(set(in_pad))}')
edges = [d for d in b.GetDrawings() if d.GetLayer() == pcbnew.Edge_Cuts]
best = (9, '')
for l in layers:
    for t in traces + vias:
        if t.IsOnLayer(l):
            for q in polygon(t, l):
                best = min(best, (min(q[0] - box.GetX() / 1e6, box.GetRight() / 1e6 - q[0], q[1] - box.GetY() / 1e6,
                                      box.GetBottom() / 1e6 - q[1]), t.GetNetname()))
report('trace or via to board edge', best[0], 0.20, best[1])
texts = [d for d in b.GetDrawings() if d.GetClass() == 'PCB_TEXT' and b.GetLayerName(d.GetLayer()).endswith('Silkscreen')]
texts += [f for fp in b.GetFootprints() for f in fp.GetFields() if f.IsVisible() and b.GetLayerName(f.GetLayer()).endswith('Silkscreen')]
report('silkscreen text height', min(t.GetTextHeight() for t in texts) / 1e6, 1.0)
report('silkscreen text stroke', min(t.GetTextThickness() for t in texts) / 1e6, 0.15)
for side, cu in ((pcbnew.F_SilkS, pcbnew.F_Cu), (pcbnew.B_SilkS, pcbnew.B_Cu)):
    ink = []
    for d in [d for d in b.GetDrawings() if d.GetLayer() == side] + \
             [g for fp in b.GetFootprints() for g in fp.GraphicalItems() if g.GetLayer() == side]:
        ps = pcbnew.SHAPE_POLY_SET()
        d.TransformShapeToPolygon(ps, side, 0, 5000, pcbnew.ERROR_INSIDE)
        for i in range(ps.OutlineCount()):
            o = ps.Outline(i)
            ink.append((Obstacle('', [mm(o.CPoint(k)) for k in range(o.PointCount())], 0, True), d.GetFriendlyName(), ''))
    v, w = closest(ink, [(Obstacle('', polygon(p, cu), 0, True), n, 'x') for p, n in pads if p.IsOnLayer(cu)])
    report(f'pad to silkscreen, {b.GetLayerName(side)}', v, 0.15, w)
print('RESULT:', 'all within JLCPCB limits' if not failed else f'{failed} outside the limits')
