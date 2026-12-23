"""List corners sharper than a limit on the routed board (arcs included).

For every place where two traces of a net meet, take the angle by which the copper turns.
Corners covered by a pad or via do not show on the board and are counted separately.

    "%LOCALAPPDATA%\\Programs\\KiCad\\10.0\\bin\\python.exe" hardware/kicad-V2/tools/check_corners.py [board] [limit]
"""
import collections
import math
import os
import sys

import pcbnew

path = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(__file__), '..', 'CAN_isoSPI_adapter.kicad_pcb')
limit = float(sys.argv[2]) if len(sys.argv) > 2 else 10
board = pcbnew.LoadBoard(path)
items = [(t, t.GetClass()) for t in board.GetTracks()]
covers = [p for fp in board.GetFootprints() for p in fp.Pads()] + [t for t, c in items if c == 'PCB_VIA']
nodes, kinds = collections.defaultdict(list), collections.Counter(c for _, c in items)
for t, cls in items:
    if cls == 'PCB_VIA':
        continue
    s, e = t.GetStart(), t.GetEnd()
    for a, b in ((s, e), (e, s)):
        d = (b.x - a.x, b.y - a.y)
        if cls == 'PCB_ARC':
            c = t.GetCenter()
            r = (a.x - c.x, a.y - c.y)
            d = max(((-r[1], r[0]), (r[1], -r[0])), key=lambda q: q[0] * d[0] + q[1] * d[1])
        n = math.hypot(*d)
        nodes[(t.GetLayer(), t.GetNetname(), round(a.x, -1), round(a.y, -1))].append((d[0] / n, d[1] / n, cls))
print(dict(kinds))
hidden, flared, seen = 0, 0, []


def on_trace(layer, net, x, y):
    for t, cls in items:
        if cls == 'PCB_TRACK' and t.GetLayer() == layer and t.GetNetname() == net:
            a, b = t.GetStart(), t.GetEnd()
            dx, dy = b.x - a.x, b.y - a.y
            f = ((x - a.x) * dx + (y - a.y) * dy) / (dx * dx + dy * dy)
            if 0 < f < 1 and math.hypot(a.x + f * dx - x, a.y + f * dy - y) < 2000 and \
                    min(math.hypot(a.x - x, a.y - y), math.hypot(b.x - x, b.y - y)) > 10000:
                return True
    return False


def rounded(layer, net, x, y):
    return any(cls == 'PCB_ARC' and t.GetLayer() == layer and t.GetNetname() == net and
               math.hypot(t.GetMid().x - x, t.GetMid().y - y) < 6e5 and
               on_trace(layer, net, t.GetStart().x, t.GetStart().y) for t, cls in items)


for (layer, net, x, y), legs in nodes.items():
    if len(legs) < 2:
        continue
    # best partner for each leg: a leg is smooth if some other leg carries straight on
    worst = 0
    for i, u in enumerate(legs):
        turns = [180 - math.degrees(math.acos(max(-1, min(1, u[0] * v[0] + u[1] * v[1])))) for j, v in enumerate(legs) if j != i]
        worst = max(worst, min(turns))
    if worst <= limit:
        continue
    p = pcbnew.VECTOR2I(x, y)
    if any(c.GetNetname() == net and c.IsOnLayer(layer) and c.HitTest(p) for c in covers):
        hidden += 1
    elif len(legs) == 2 and on_trace(layer, net, x, y):
        pass  # rounding arc of a T-junction, ending on the trace it joins
    elif len(legs) > 2 and rounded(layer, net, x, y):
        flared += 1
    else:
        seen.append((round(worst), len(legs), board.GetLayerName(layer), net, x / 1e6, y / 1e6))
print(f'corners over {limit:g} degrees: {len([q for q in seen if q[1] == 2])} bends, '
      f'{len([q for q in seen if q[1] > 2])} junctions, {hidden} under a pad or via, {flared} rounded junctions')
tight = [t for t, c in items if c == 'PCB_ARC' and t.GetRadius() < 0.75 * t.GetWidth()]
print(f'arcs tighter than 0.75 x trace width: {len(tight)}')
for t in tight:
    print('  r %.2f mm, %s %s at %.2f,%.2f' % (t.GetRadius() / 1e6, t.GetLayerName(), t.GetNetname(), t.GetMid().x / 1e6, t.GetMid().y / 1e6))
for q in sorted(seen, reverse=True):
    print('  turn %d deg, %d traces, %s %s at %.2f,%.2f' % q)
