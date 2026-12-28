"""Small geometry helpers shared by the check scripts (distances between copper outlines, in mm)."""
import math

import pcbnew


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
