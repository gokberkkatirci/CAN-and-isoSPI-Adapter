"""Clean up the routing of the V2 board: straight and 45 degree runs only, every bend an arc.

Parts, vias, nets, widths and layers stay as they are. Each trace is re-routed between its
fixed ends (pads, vias, junctions) with as few bends as possible, close to its old path,
then every bend is replaced by an arc. Every new piece is checked against the other nets;
if there is no clear path, the old one stays. Always run ERC/DRC afterwards.

Run once after make_v2.py, with KiCad's Python from the repository root:

    "%LOCALAPPDATA%\\Programs\\KiCad\\10.0\\bin\\python.exe" hardware/kicad-V2/tools/smooth_routes.py
"""
import collections
import math
import os
import sys

import pcbnew

BOARD = os.path.join(os.path.dirname(__file__), '..', 'CAN_isoSPI_adapter.kicad_pcb')
CLEARANCE = 0.2          # mm between different nets
CABLE_CLEARANCE = 8.0    # mm around the floating isoSPI cable nets
CABLE = ('/MAIN_P', '/MAIN_N', '/AUX_P', '/AUX_N', 'SEC_CT')
MAX_RADIUS = 3.0         # mm, bend radius where there is room
PASSES = 4
EPS = 1e-6


def is_cable(net):
    return any(c in net for c in CABLE)


def dist(a, b):
    return math.hypot(a[0] - b[0], a[1] - b[1])


def point_seg(p, a, b):
    dx, dy = b[0] - a[0], b[1] - a[1]
    d2 = dx * dx + dy * dy
    t = 0 if d2 < 1e-18 else max(0, min(1, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / d2))
    return math.hypot(p[0] - a[0] - t * dx, p[1] - a[1] - t * dy)


def cross(o, a, b):
    return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])


def seg_seg(a, b, c, d):
    if cross(a, b, c) * cross(a, b, d) < 0 and cross(c, d, a) * cross(c, d, b) < 0:
        return 0.0
    return min(point_seg(a, c, d), point_seg(b, c, d), point_seg(c, a, b), point_seg(d, a, b))


def inside(p, poly):
    hit = False
    for (x1, y1), (x2, y2) in zip(poly, poly[1:] + poly[:1]):
        if (y1 > p[1]) != (y2 > p[1]) and p[0] < (x2 - x1) * (p[1] - y1) / (y2 - y1) + x1:
            hit = not hit
    return hit


class Obstacle:
    """A polyline or filled polygon with a radius, on one net."""

    def __init__(self, net, pts, radius, filled=False):
        self.net, self.pts, self.r, self.filled = net, pts, radius, filled
        self.segs = list(zip(pts, pts[1:] + pts[:1])) if filled else list(zip(pts, pts[1:])) or [(pts[0], pts[0])]
        xs, ys = [p[0] for p in pts], [p[1] for p in pts]
        self.box = (min(xs) - radius, min(ys) - radius, max(xs) + radius, max(ys) + radius)

    def gap(self, a, b, half):
        d = 0.0 if self.filled and inside(a, self.pts) else min(seg_seg(a, b, c, e) for c, e in self.segs)
        return d - self.r - half


def polygon(item, layer):
    ps = pcbnew.SHAPE_POLY_SET()
    item.TransformShapeToPolygon(ps, layer, 0, 5000, pcbnew.ERROR_OUTSIDE)
    o = ps.Outline(0)
    return [(o.CPoint(i).x / 1e6, o.CPoint(i).y / 1e6) for i in range(o.PointCount())]


def key(p):
    return (round(p[0], 4), round(p[1], 4))


def turn(u, v):
    """Turning angle in degrees between two unit vectors (0 = straight on)."""
    return math.degrees(math.acos(max(-1, min(1, u[0] * v[0] + u[1] * v[1]))))


def unit(a, b):
    d = dist(a, b)
    return ((b[0] - a[0]) / d, (b[1] - a[1]) / d)


def connectors(a, b):
    """The direct octilinear ways from a to b: one straight run, or a straight and a 45 degree run."""
    dx, dy = b[0] - a[0], b[1] - a[1]
    ax, ay = abs(dx), abs(dy)
    # an offset of a few hundredths over a long run is drawn straight, not as a tiny jog
    slack = min(0.05, 0.03 * max(ax, ay)) + 1e-5
    if ax < slack or ay < slack or abs(ax - ay) < slack:
        return [[a, b]]
    m, sx, sy = min(ax, ay), math.copysign(1, dx), math.copysign(1, dy)
    diag = (a[0] + sx * m, a[1] + sy * m)
    flat = (b[0] - sx * m, b[1] - sy * m)
    return [[a, diag, b], [a, flat, b]]


def bend_cost(deg):
    if deg < 3:
        return 0
    if deg < 46:
        return 0.35
    if deg < 91:
        return 4
    return 40


class Router:
    def __init__(self, board):
        self.board = board
        self.chains = []
        self.fixed = collections.defaultdict(list)
        self.anchors = collections.defaultdict(list)
        self.read()

    def read(self):
        b = self.board
        layers = [l for l in b.GetEnabledLayers().CuStack()]
        pads = [p for fp in b.GetFootprints() for p in fp.Pads()]
        tracks = [t for t in b.GetTracks()]
        vias = [t for t in tracks if t.Type() == pcbnew.PCB_VIA_T]
        self.old = [t for t in tracks if t.Type() != pcbnew.PCB_VIA_T]
        if any(t.Type() == pcbnew.PCB_ARC_T for t in self.old):
            raise SystemExit('board already has arcs: start again from the make_v2.py output')
        for l in layers:
            for p in pads:
                if p.IsOnLayer(l):
                    self.fixed[l].append(Obstacle(p.GetNetname(), polygon(p, l), 0, True))
                elif p.GetDrillSize().x:
                    c = p.GetPosition()
                    self.fixed[l].append(Obstacle('', [(c.x / 1e6, c.y / 1e6)], p.GetDrillSize().x / 2e6 + 0.1))
            for v in vias:
                c = v.GetPosition()
                self.fixed[l].append(Obstacle(v.GetNetname(), [(c.x / 1e6, c.y / 1e6)], v.GetWidth(l) / 2e6))
        graph = collections.defaultdict(lambda: collections.defaultdict(dict))
        ends = collections.defaultdict(set)
        for t in self.old:
            for q in (t.GetStart(), t.GetEnd()):
                ends[(t.GetLayer(), t.GetNetname())].add(key((q.x / 1e6, q.y / 1e6)))
        for v in vias:
            for l in layers:
                ends[(l, v.GetNetname())].add(key((v.GetPosition().x / 1e6, v.GetPosition().y / 1e6)))
        # a trace that only crosses a pad gets a node there, so it keeps running through the pad
        crossing = {}
        for t in self.old:
            k = (t.GetLayer(), t.GetNetname())
            a, c = [(q.x / 1e6, q.y / 1e6) for q in (t.GetStart(), t.GetEnd())]
            for p in pads:
                if p.GetNetname() != k[1] or not p.IsOnLayer(k[0]):
                    continue
                poly = polygon(p, k[0])
                m = (p.GetPosition().x / 1e6, p.GetPosition().y / 1e6)
                if any(inside(q, poly) for q in ends[k]) or point_seg(m, a, c) > 0.8 or a == c:
                    continue
                f = ((m[0] - a[0]) * (c[0] - a[0]) + (m[1] - a[1]) * (c[1] - a[1])) / dist(a, c) ** 2
                q = (a[0] + f * (c[0] - a[0]), a[1] + f * (c[1] - a[1]))
                if 0 < f < 1 and inside(q, poly):
                    crossing[(k, key(q))] = m
        for k, q in crossing:
            ends[k].add(q)
        self.widths = []
        for t in self.old:
            s, e = t.GetStart(), t.GetEnd()
            a, c = key((s.x / 1e6, s.y / 1e6)), key((e.x / 1e6, e.y / 1e6))
            if a == c:
                continue
            k = (t.GetLayer(), t.GetNetname())
            # split where another trace or a via of the same net joins mid-run
            stops = sorted((q for q in ends[k] if point_seg(q, a, c) < 1e-3), key=lambda q: dist(q, a))
            for q, r in zip(stops, stops[1:]):
                i = len(self.widths)
                self.widths.append(t.GetWidth() / 1e6)
                graph[k][q][r] = i
                graph[k][r][q] = i
        graph = {k: {n: list(m.items()) for n, m in g.items()} for k, g in graph.items()}
        for (l, net), g in graph.items():
            width = self.widths.__getitem__
            stop, move = set(), {}
            for v in vias:
                if v.GetNetname() == net:
                    c = (v.GetPosition().x / 1e6, v.GetPosition().y / 1e6)
                    near = [n for n in g if dist(n, c) < v.GetWidth(l) / 2e6]
                    for n in near:
                        if dist(n, c) < 0.02 or len(g[n]) != 2:
                            stop.add(n)
            for p in pads:
                if p.GetNetname() == net and p.IsOnLayer(l):
                    c = (p.GetPosition().x / 1e6, p.GetPosition().y / 1e6)
                    poly = polygon(p, l)
                    near = sorted((n for n in g if inside(n, poly)), key=lambda n: dist(n, c))
                    if near:
                        stop.add(near[0])
                        if dist(near[0], c) < 0.15:
                            move[near[0]] = c
            for (k, q), c in crossing.items():
                if k == (l, net):
                    stop.add(q)
                    move[q] = c
            for n, links in g.items():
                if len(links) != 2 or len({width(i) for _, i in links}) > 1:
                    stop.add(n)
            used = set()
            for n in sorted(stop):
                for nxt, i in g[n]:
                    if i in used:
                        continue
                    path, cur, prev = [n], nxt, i
                    used.add(i)
                    while cur not in stop:
                        path.append(cur)
                        cur, prev = next((m, j) for m, j in g[cur] if j != prev)
                        used.add(prev)
                    path.append(cur)
                    self.chains.append(dict(layer=l, net=net, w=width(i), pts=[move.get(q, q) for q in path]))
            if len(used) != len({i for v in g.values() for _, i in v}):
                raise SystemExit(f'closed loop on {net}')

    def obstacles(self, ch, box, clear):
        """Other nets' copper on this layer near box, each with its required clearance."""
        out = []
        everything = self.fixed[ch['layer']] + [
            Obstacle(o['net'], o['pts'], o['w'] / 2) for o in self.chains if o is not ch and o['layer'] == ch['layer']]
        for o in everything:
            if o.net == ch['net'] and o.net:
                continue
            need = CABLE_CLEARANCE if is_cable(o.net) != is_cable(ch['net']) and (o.net or is_cable(ch['net'])) else clear
            m = need + ch['w']
            if o.box[0] - m <= box[2] and o.box[2] + m >= box[0] and o.box[1] - m <= box[3] and o.box[3] + m >= box[1]:
                out.append((o, need))
        return out

    @staticmethod
    def clear(a, b, half, obs):
        x0, x1, y0, y1 = min(a[0], b[0]), max(a[0], b[0]), min(a[1], b[1]), max(a[1], b[1])
        for o, need in obs:
            m = need + half
            if o.box[0] - m > x1 or o.box[2] + m < x0 or o.box[1] - m > y1 or o.box[3] + m < y0:
                continue
            if o.gap(a, b, half) < need - 1e-4:
                return False
        return True

    def others_at(self, ch, p):
        dirs = []
        for o in self.chains:
            if o is ch or o['layer'] != ch['layer'] or o['net'] != ch['net']:
                continue
            for q in (o['pts'], o['pts'][::-1]):
                if dist(q[0], p) < 0.01:
                    dirs.append(unit(q[0], q[1]))
        return dirs

    def end_cost(self, d, others):
        """Cost of leaving a shared point in direction d: avoid acute angles with the other traces."""
        c = 0
        for o in others:
            open_angle = turn(d, o)
            c += 6 if open_angle < 44 else 1.2 if open_angle < 89 else 0.4 if open_angle < 91 else 0
        return c

    def reroute(self, ch, clear):
        pts, half = ch['pts'], ch['w'] / 2
        total = sum(dist(a, b) for a, b in zip(pts, pts[1:]))
        step = max(0.2, total / 70)
        cand = [pts[0]]
        for a, b in zip(pts, pts[1:]):
            n = max(1, int(dist(a, b) / step))
            cand += [(a[0] + (b[0] - a[0]) * k / n, a[1] + (b[1] - a[1]) * k / n) for k in range(1, n + 1)]
        xs, ys = [p[0] for p in cand], [p[1] for p in cand]
        obs = self.obstacles(ch, (min(xs), min(ys), max(xs), max(ys)), clear)
        start, end = self.others_at(ch, pts[0]), self.others_at(ch, pts[-1])
        N, best = len(cand), [dict() for _ in cand]
        memo = {}

        def ok(a, b):
            k = (a, b)
            if k not in memo:
                memo[k] = self.clear(a, b, half, obs)
            return memo[k]
        best[0][None] = (0, None)
        for i in range(N):
            if not best[i]:
                continue
            for j in range(i + 1, N):
                if dist(cand[i], cand[j]) < 1e-4:
                    continue
                for way in connectors(cand[i], cand[j]):
                    way = [p for k, p in enumerate(way) if k == 0 or dist(p, way[k - 1]) > 1e-5]
                    dirs = [unit(a, b) for a, b in zip(way, way[1:])]
                    cost = sum(dist(a, b) + 0.02 for a, b in zip(way, way[1:]))
                    # a very short leg cannot carry a useful bend radius
                    cost += sum(0.5 for a, b in zip(way, way[1:]) if dist(a, b) < 0.25)
                    cost += sum(bend_cost(turn(a, b)) for a, b in zip(dirs, dirs[1:]))
                    if i == 0:
                        cost += self.end_cost(dirs[0], start)
                    if j == N - 1:
                        cost += self.end_cost((-dirs[-1][0], -dirs[-1][1]), end)
                    out = (round(dirs[-1][0], 3), round(dirs[-1][1], 3))
                    c0, prev = min(((c + (bend_cost(turn(d, dirs[0])) if d else 0), d)
                                    for d, (c, _) in best[i].items()), key=lambda t: t[0])
                    cost += c0
                    if out in best[j] and best[j][out][0] <= cost:
                        continue
                    if all(ok(a, b) for a, b in zip(way, way[1:])):
                        best[j][out] = (cost, (i, prev, way))
        if not best[-1]:
            return False
        d = min(best[-1], key=lambda k: best[-1][k][0])
        path, j = [], N - 1
        while j:
            _, (i, prev, way) = best[j][d]
            path = way[:-1] + path
            j, d = i, prev
        path.append(cand[-1])
        clean = [path[0]]
        for k in range(1, len(path) - 1):
            if turn(unit(clean[-1], path[k]), unit(path[k], path[k + 1])) > 0.05:
                clean.append(path[k])
        clean.append(path[-1])
        changed = [key(p) for p in clean] != [key(p) for p in pts]
        ch['pts'] = clean
        return changed

    def relax_jogs(self, ch):
        """Stretch a short sidestep between two parallel runs into a long, shallow S-curve."""
        pts, half = ch['pts'], ch['w'] / 2
        for k in range(1, len(pts) - 2):
            p, q = pts[k], pts[k + 1]
            u, v = unit(pts[k - 1], p), unit(q, pts[k + 2])
            if dist(p, q) > 0.5 or turn(u, v) > 0.5:
                continue
            m = ((p[0] + q[0]) / 2, (p[1] + q[1]) / 2)
            h = (q[0] - p[0]) * -u[1] + (q[1] - p[1]) * u[0]
            obs = self.obstacles(ch, (m[0] - 2, m[1] - 2, m[0] + 2, m[1] + 2), 0.16)
            for deg in (8, 12, 16, 20, 25, 30, 36):
                a = math.radians(deg) * (1 if h > 0 else -1)
                d = (u[0] * math.cos(a) - u[1] * math.sin(a), u[0] * math.sin(a) + u[1] * math.cos(a))
                t = abs(h) / (2 * math.sin(abs(a)))
                p2, q2 = (m[0] - d[0] * t, m[1] - d[1] * t), (m[0] + d[0] * t, m[1] + d[1] * t)
                fits = all((f[0] - e[0]) * g[0] + (f[1] - e[1]) * g[1] > lim for e, f, g, lim in (
                    (pts[k - 1], p2, u, t * (1.05 if k == 1 else 2.1)),
                    (q2, pts[k + 2], v, t * (1.05 if k == len(pts) - 3 else 2.1))))
                if fits and self.clear(pts[k - 1], p2, half, obs) and self.clear(p2, q2, half, obs) \
                        and self.clear(q2, pts[k + 2], half, obs):
                    pts[k], pts[k + 1] = p2, q2
                    break

    def fillet(self, ch):
        """Pieces of the finished trace: ('line', a, b) and ('arc', a, mid, b)."""
        pts, half, out = ch['pts'], ch['w'] / 2, []
        xs, ys = [p[0] for p in pts], [p[1] for p in pts]
        obs = self.obstacles(ch, (min(xs), min(ys), max(xs), max(ys)), 0.16)
        cur = pts[0]
        for k in range(1, len(pts) - 1):
            p = pts[k]
            u, v = unit(pts[k - 1], p), unit(p, pts[k + 1])
            half_turn = math.radians(turn(u, v)) / 2
            room_in = dist(pts[k - 1], p) * (1 if k == 1 else 0.5)
            room_out = dist(p, pts[k + 1]) * (1 if k == len(pts) - 2 else 0.5)
            t = min(room_in * 0.98, room_out * 0.98, MAX_RADIUS * math.tan(half_turn))
            while t > 0.01:
                r = t / math.tan(half_turn)
                a, b = (p[0] - u[0] * t, p[1] - u[1] * t), (p[0] + v[0] * t, p[1] + v[1] * t)
                w = unit((0, 0), (v[0] - u[0], v[1] - u[1]))
                sag = r / math.cos(half_turn) - r
                mid = (p[0] + w[0] * sag, p[1] + w[1] * sag)
                if self.clear(a, mid, half, obs) and self.clear(mid, b, half, obs):
                    break
                t *= 0.7
            else:
                raise SystemExit(f'no room for an arc on {ch["net"]} at {p}')
            if dist(cur, a) > 1e-3:
                out.append(('line', cur, a))
            else:
                a = cur
            out.append(('arc', a, mid, b))
            ch.setdefault('radii', []).append(r)
            cur = b
        if dist(cur, pts[-1]) > 1e-5:
            out.append(('line', cur, pts[-1]))
        return out

    def flares(self):
        """Small arcs that round the inner corners of T-junctions away from pads and vias."""
        ends = collections.defaultdict(list)
        for ch in self.chains:
            for q in (ch['pts'], ch['pts'][::-1]):
                ends[(ch['layer'], ch['net'], key(q[0]))].append((unit(q[0], q[1]), dist(q[0], q[1]), ch))
        out = []
        for (l, net, p), legs in ends.items():
            if len(legs) < 3 or any(o.net == net and o.gap(p, p, 0) < 0 for o in self.fixed[l]):
                continue
            for i in range(len(legs)):
                for j in range(i):
                    (u, lu, cu), (v, lv, cv) = legs[i], legs[j]
                    open_angle = turn(u, v)
                    if not 20 < open_angle < 100:
                        continue
                    w = min(cu['w'], cv['w'])
                    half_open = math.radians(open_angle) / 2
                    # radius small enough that no pocket is left between the arc and the corner
                    r = min(1.9 * w, 0.45 * min(lu, lv) * math.tan(half_open))
                    t = r / math.tan(half_open)
                    c = unit((0, 0), (u[0] + v[0], u[1] + v[1]))
                    s = r / math.sin(half_open) - r
                    a, m, b = [(p[0] + d[0] * k, p[1] + d[1] * k) for d, k in ((u, t), (c, s), (v, t))]
                    obs = self.obstacles(cu, (p[0] - 2, p[1] - 2, p[0] + 2, p[1] + 2), 0.16)
                    if self.clear(a, m, w / 2, obs) and self.clear(m, b, w / 2, obs):
                        out.append((dict(cu, w=w), [('arc', a, m, b)]))
        print(f'{len(out)} T-junction corners rounded')
        return out

    def run(self):
        order = sorted(self.chains, key=lambda c: sum(dist(a, b) for a, b in zip(c['pts'], c['pts'][1:])))
        def near(a, b, margin=1.0):
            box = lambda c: [f(p[i] for p in c['pts']) for f in (min, max) for i in (0, 1)]
            p, q = box(a), box(b)
            return a['layer'] == b['layer'] and p[0] < q[2] + margin and q[0] < p[2] + margin \
                and p[1] < q[3] + margin and q[1] < p[3] + margin

        todo = order
        for n in range(PASSES):
            moved = [ch for ch in todo if self.reroute(ch, CLEARANCE)]
            print(f'pass {n + 1}: {len(moved)} of {len(todo)} traces changed')
            if not moved:
                break
            # only traces next to a moved one can find a better path now
            todo = [ch for ch in order if any(near(ch, m) for m in moved)]
        for ch in self.chains:
            self.relax_jogs(ch)
        pieces = [(ch, self.fillet(ch)) for ch in self.chains] + self.flares()
        V = lambda p: pcbnew.VECTOR2I(round(p[0] * 1e6), round(p[1] * 1e6))
        nets = {ch['net']: self.board.FindNet(ch['net']) for ch in self.chains}
        for t in self.old:
            self.board.Delete(t)
        for ch, parts in pieces:
            for kind, *q in parts:
                t = pcbnew.PCB_ARC(self.board) if kind == 'arc' else pcbnew.PCB_TRACK(self.board)
                t.SetStart(V(q[0]))
                t.SetEnd(V(q[-1]))
                if kind == 'arc':
                    t.SetMid(V(q[1]))
                t.SetWidth(pcbnew.FromMM(ch['w']))
                t.SetLayer(ch['layer'])
                t.SetNet(nets[ch['net']])
                self.board.Add(t)
        radii = sorted(r for ch in self.chains for r in ch.get('radii', []))
        print(f'{len(radii)} bends rounded, radius {radii[0]:.2f}-{radii[-1]:.2f} mm, median {radii[len(radii) // 2]:.2f} mm')


def main():
    path = sys.argv[1] if len(sys.argv) > 1 else BOARD
    board = pcbnew.LoadBoard(path)
    Router(board).run()
    pcbnew.ZONE_FILLER(board).Fill(board.Zones())
    board.Save(path)
    print('smoothed:', os.path.abspath(path))


if __name__ == '__main__':
    main()
