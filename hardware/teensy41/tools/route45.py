"""Clean up the track shapes of a routed board: straight and 45 degree segments, no 90 degree bends.

    python route45.py ../CAN6_isoSPI6_T41.kicad_pcb           # change the board
    python route45.py ../CAN6_isoSPI6_T41.kicad_pcb --check   # only report

1. square():  every odd-angle track becomes a straight plus 45 degree pair with the same end
   points. The pad fan-outs of generate_t41.py are drawn point to point, at any angle.
2. chamfer(): every bend of 90 degrees or sharper is cut into two 45 degree bends.

Widths, nets, layers and vias do not change. A bend whose corner lies under a pad or via of
its own net is left alone, because the copper there hides it. T-junctions are not bends.
Run DRC afterwards.
"""
import math
import sys

import pcbnew

MM = pcbnew.FromMM
LIMIT = MM(0.003)           # smaller deviations are coordinate rounding
GAP = MM(0.2)               # clearance every new segment must keep to other nets
CUTS = (1.0, 0.8, 0.6, 0.5, 0.4, 0.3, 0.25, 0.2, 0.15, 0.1)     # leg length removed at a bend, mm


def vec(x, y):
    return pcbnew.VECTOR2I(int(round(x)), int(round(y)))


def key(p):
    return (p.x, p.y)


def uid(t):
    return t.m_Uuid.AsString()


def off_angle(t):
    """Distance in nm by which a track misses the nearest 0/45/90 degree direction."""
    d = t.GetEnd() - t.GetStart()
    dx, dy = abs(d.x), abs(d.y)
    return min(dx, dy, abs(dx - dy) / math.sqrt(2))


def segments(b):
    return [t for t in b.GetTracks() if t.Type() == pcbnew.PCB_TRACE_T]


def odd_tracks(b):
    return [t for t in segments(b) if off_angle(t) > LIMIT]


class Copper:
    """Pads, tracks and vias with cached boxes, for quick clearance questions."""

    def __init__(self, b):
        self.items = []
        self.fixed = [p for f in b.GetFootprints() for p in f.Pads()]
        self.fixed += [t for t in b.GetTracks() if t.Type() == pcbnew.PCB_VIA_T]
        for i in self.fixed + segments(b):
            self.add(i)

    def add(self, i):
        x = i.GetBoundingBox()
        self.items.append((x.GetLeft(), x.GetTop(), x.GetRight(), x.GetBottom(), i.GetNetCode(), i))

    def room(self, points, t, cap=MM(0.5)):
        """Smallest gap in nm (at most cap) between a new polyline and copper of other nets."""
        layer, net, best = t.GetLayer(), t.GetNetCode(), cap
        shapes = [pcbnew.SHAPE_SEGMENT(p, q, t.GetWidth()) for p, q in zip(points, points[1:]) if p != q]
        m = cap + t.GetWidth()
        x0, x1 = min(p.x for p in points) - m, max(p.x for p in points) + m
        y0, y1 = min(p.y for p in points) - m, max(p.y for p in points) + m
        for left, top, right, bottom, n, i in self.items:
            if n == net or left > x1 or right < x0 or top > y1 or bottom < y0 or not i.IsOnLayer(layer):
                continue
            other = i.GetEffectiveShape(layer)
            for s in shapes:
                lo, hi = 0, best
                if not s.Collide(other, hi):
                    continue
                while hi - lo > 1000:
                    mid = (lo + hi) // 2
                    lo, hi = (lo, mid) if s.Collide(other, mid) else (mid, hi)
                best = lo
        return best


def new_track(b, t, p, q):
    n = pcbnew.PCB_TRACK(b)
    n.SetStart(p)
    n.SetEnd(q)
    n.SetWidth(t.GetWidth())
    n.SetLayer(t.GetLayer())
    n.SetNet(t.GetNet())
    b.Add(n)
    return n


def candidates(a, c):
    """Corner lists from a to c: straight first, diagonal first, and diagonal in the middle."""
    dx, dy = c.x - a.x, c.y - a.y
    m = min(abs(dx), abs(dy))
    diag = vec(math.copysign(m, dx), math.copysign(m, dy))
    rest = pcbnew.VECTOR2I(dx - diag.x, dy - diag.y)
    half = vec(rest.x / 2, rest.y / 2)
    return [[a, a + rest, c], [a, a + diag, c], [a, a + half, a + half + diag, c]]


def square(b):
    """Square up all odd-angle tracks of board b; returns how many were replaced."""
    cu, odd = Copper(b), odd_tracks(b)
    via_at = {key(v.GetPosition()) for v in cu.fixed if v.Type() == pcbnew.PCB_VIA_T}
    for t in odd:
        a, c = pcbnew.VECTOR2I(t.GetStart()), pcbnew.VECTOR2I(t.GetEnd())
        if key(a) in via_at and key(c) not in via_at:       # leave the pad straight, meet the via diagonally
            a, c = c, a
        scored = [(cu.room(k, t), -n, k) for n, k in enumerate(candidates(a, c))]
        good = [s for s in scored if s[0] >= GAP - 2000]
        points = (good or [max(scored, key=lambda s: s[:2])])[0][2]
        for p, q in zip(points, points[1:]):
            if p != q:
                cu.add(new_track(b, t, p, q))
    for t in odd:
        b.Delete(t)
    return len(odd)


def groups(b):
    """Tracks by (layer, net)."""
    g = {}
    for t in segments(b):
        g.setdefault((t.GetLayer(), t.GetNetCode()), []).append(t)
    return g


def bends(b, cu, g):
    """Open bends of 90 degrees or sharper: (corner, track, far end, track, far end)."""
    found = []
    for (layer, net), tracks in g.items():
        ends = {}
        for t in tracks:
            p, q = pcbnew.VECTOR2I(t.GetStart()), pcbnew.VECTOR2I(t.GetEnd())
            ends.setdefault(key(p), []).append((t, q))
            ends.setdefault(key(q), []).append((t, p))
        fixed = None
        for (x, y), at in ends.items():
            if len(at) != 2:
                continue
            (t, p), (u, q) = at
            ax, ay, bx, by = p.x - x, p.y - y, q.x - x, q.y - y
            la, lb = math.hypot(ax, ay), math.hypot(bx, by)
            if not la or not lb or (ax * bx + ay * by) / (la * lb) < -0.02:     # turns by less than 90 degrees
                continue
            c = pcbnew.VECTOR2I(x, y)
            if fixed is None:
                fixed = [i for i in cu.fixed if i.GetNetCode() == net and i.IsOnLayer(layer)]
            if any(i.HitTest(c) for i in fixed):
                continue
            # another track passing through the corner makes it a junction
            if any(uid(o) not in (uid(t), uid(u)) and o.HitTest(c) for o in tracks):
                continue
            found.append((c, t, p, u, q))
    return found


def cut_ends(c, p, q, d):
    """The points d nm (on the longer axis) along both legs; their join is again a legal direction."""
    def on(e):
        dx, dy = e.x - c.x, e.y - c.y
        m = max(abs(dx), abs(dy))
        return vec(c.x + dx * d / m, c.y + dy * d / m)
    return on(p), on(q)


def chamfer(b):
    """Cut open 90 degree bends; returns (number cut, corners that had no room)."""
    done, stuck = 0, set()
    while True:
        cu, g = Copper(b), groups(b)
        todo = [x for x in bends(b, cu, g) if (x[1].GetLayer(),) + key(x[0]) not in stuck]
        if not todo:
            return done, sorted(stuck)
        used = set()
        for c, t, p, u, q in todo:
            ids = {uid(t), uid(u)}
            if ids & used:                  # a neighbouring bend changed this leg: next round
                continue
            used |= ids
            net, layer = t.GetNetCode(), t.GetLayer()
            reach = min(max(abs(p.x - c.x), abs(p.y - c.y)), max(abs(q.x - c.x), abs(q.y - c.y))) * 0.5
            # points on the legs where something else joins must stay connected
            joints = [e for o in g[layer, net] if uid(o) not in ids for e in (o.GetStart(), o.GetEnd())]
            joints += [i.GetPosition() for i in cu.fixed if i.GetNetCode() == net and i.IsOnLayer(layer)]
            for e in joints:
                if key(e) not in (key(p), key(q)) and (t.HitTest(e) or u.HitTest(e)):
                    reach = min(reach, max(abs(e.x - c.x), abs(e.y - c.y)))
            for d in [MM(v) for v in CUTS if MM(v) <= reach] + [int(reach)]:
                m, n = cut_ends(c, p, q, d)
                if d >= MM(0.03) and cu.room([m, n], t) >= GAP - 2000:
                    cu.add(new_track(b, t if t.GetWidth() <= u.GetWidth() else u, m, n))
                    for trk, far, near in ((t, p, m), (u, q, n)):
                        trk.SetStart(far)
                        trk.SetEnd(near)
                    done += 1
                    break
            else:
                stuck.add((layer,) + key(c))


def report(b):
    sharp = bends(b, Copper(b), groups(b))
    print("odd-angle tracks: %d, open bends of 90 degrees or sharper: %d" % (len(odd_tracks(b)), len(sharp)))
    for c, t, p, u, q in sharp:
        print("  %s %s at %.3f, %.3f  legs %.2f %.2f" % (t.GetNetname(), b.GetLayerName(t.GetLayer()), c.x / 1e6, c.y / 1e6,
              t.GetLength() / 1e6, u.GetLength() / 1e6))


if __name__ == "__main__":
    board = pcbnew.LoadBoard(sys.argv[1])
    if "--check" not in sys.argv:
        print("squared up", square(board), "tracks; cut bends", chamfer(board))
        pcbnew.ZONE_FILLER(board).Fill(board.Zones())
        pcbnew.SaveBoard(sys.argv[1], board)
    report(board)
