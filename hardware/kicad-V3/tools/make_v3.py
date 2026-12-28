"""Lay out the Nano R4 adapter V3: same circuit and parts as V2, new outline, placement and routing.

The script opens a V2 board, removes its outline, traces, vias, zones and texts, moves the
existing footprints and draws everything again from the tables below. No footprint, pad or net
is created or changed, so the netlist stays the V2 netlist.

    KICAD_PYTHON hardware/kicad-V3/tools/make_v3.py hardware/kicad-V2/CAN_isoSPI_adapter.kicad_pcb

All coordinates are millimetres from the top-left board corner, Y down.

Layers:  F.Cu   parts, short signals, ground pour
         In1    ground plane (USB_GND and CAN_GND, separated by the CAN barrier)
         In2    5 V plane (USB_5V and CAN_5V, separated by the CAN barrier)
         B.Cu   vertical signal runs, ground pour
"""
import math
import os
import re
import subprocess
import sys

import pcbnew

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, '..', 'CAN_isoSPI_adapter.kicad_pcb')
X0, Y0 = 55.0, 52.0            # board corner on the KiCad page
W, H = 93.5, 46.0              # outline
CORNER = 2.5                   # outline corner radius
MM = pcbnew.FromMM
F, B, IN1, IN2 = pcbnew.F_Cu, pcbnew.B_Cu, pcbnew.In1_Cu, pcbnew.In2_Cu

# Edges of the copper areas (x). The CAN barrier is the empty band between CAN_R and USB_L,
# the isoSPI barrier starts at USB_R and is empty except for the two floating pairs.
EDGE = 0.7
CAN_R, USB_L, USB_R = 20.6, 29.2, 72.25

J1X, J2X = 38.7, 53.94         # Nano socket rows
U1X, U1Y = 62.3, 21.5          # isoSPI bridge
TX = 76.35                     # isoSPI transformers

PLACE = {
    'H1': (4, 4, 0), 'H2': (W - 4, 4, 0), 'H3': (W - 4, H - 4, 0), 'H4': (4, H - 4, 0),
    # CAN port
    'J3': (5.69, 17.92, -90), 'SW1': (8.3, 10.9, 0), 'R5': (16.0, 6.6, 270), 'R6': (18.6, 6.6, 270),
    'D1': (14.5, 18.5, 180), 'U2': (25.5, 15.5, 180), 'C6': (18.3, 12.12, 90), 'C7': (18.3, 20.125, 90),
    'C5': (32.7, 20.125, 90), 'R7': (35.4, 18.867, 90),
    # isolated CAN supply, right to left: switch, driver, transformer, rectifier, regulator
    'U3': (43.2, 33.0, 180), 'C8': (47.6, 34.5, 0), 'R10': (43.1, 29.8, 0), 'R8': (43.1, 26.6, 180), 'R9': (48.1, 29.8, 0),
    'U4': (32.3, 33.5, 180), 'C10': (35.65, 32.025, 90), 'C9': (33.3, 37.8, 180), 'T3': (24.2, 33.5, 180),
    'D3': (15.0, 30.96, 0), 'D2': (15.0, 36.04, 0), 'C11': (9.1, 33.0, 180), 'C14': (9.1, 35.7, 180),
    'U5': (13.95, 24.9, 270), 'C13': (18.15, 23.9, 0), 'C12': (18.15, 26.6, 0),
    # Nano
    'J1': (J1X, 4.45, 0), 'J2': (J2X, 4.45, 0), 'R1': (49.4, 9.53, 180), 'R2': (49.4, 12.07, 180),
    # isoSPI
    'U1': (U1X, U1Y, 90), 'C1': (U1X - 4.4, U1Y + 2.625, 270), 'C2': (U1X + 1.15, U1Y + 6.1, 270),
    'C3': (U1X + 4.4, U1Y - 1.675, 90), 'C4': (U1X - 1.675, U1Y - 4.4, 180),
    'R3': (TX - 6.95, 14.8, 270), 'R4': (TX - 6.95, 31.2, 270), 'T1': (TX, 12.9, 0), 'T2': (TX, 29.3, 0),
    'J4': (W - 5.6, 17.34, 90), 'J5': (W - 5.6, 33.74, 90),
    # test points
    'TP1': (60.5, 5.0, 0), 'TP2': (67.0, 5.0, 0), 'TP3': (18.0, 42.0, 0), 'TP4': (11.0, 42.0, 0),
    'TP5': (33.6, 8.7, 0), 'TP6': (33.6, 4.0, 0),
}


def pt(x, y):
    return pcbnew.VECTOR2I(MM(X0 + x), MM(Y0 + y))


def strip(source, target):
    """Copy the board file without traces, vias, zones, drawings and groups."""
    text = open(source, encoding='utf-8').read()
    head, *items = re.split(r'\n(?=\t\()', text)
    drop = re.compile(r'\t\((segment|arc|via|zone|group|gr_\w+)\b')
    tail = items[-1][items[-1].rindex('\n)'):]            # closes the kicad_pcb form
    items[-1] = items[-1][:-len(tail)]
    with open(target, 'w', encoding='utf-8') as f:
        f.write('\n'.join([head] + [i for i in items if not drop.match(i)]) + tail)


class Layout:
    def __init__(self, board):
        self.b = board
        self.fp = {f.GetReference(): f for f in board.GetFootprints()}
        self.vias = []
        self.bad = []            # legs off the 45 degree grid

    # ---- helpers -------------------------------------------------------------------------------
    def net(self, name):
        n = self.b.FindNet(name)
        assert n, name
        return n

    def pad(self, ref):
        """Pad centre, for example 'U1.12'."""
        r, n = ref.split('.')
        p = self.fp[r].FindPadByNumber(n).GetPosition()
        return pcbnew.ToMM(p.x) - X0, pcbnew.ToMM(p.y) - Y0

    def points(self, items):
        """Turn pad names and points into points. In a tuple, None or a pad name takes one
        coordinate from the previous point or from that pad."""
        out = []
        for it in items:
            if isinstance(it, str):
                out.append(self.pad(it))
            else:
                x, y = it
                x = out[-1][0] if x is None else self.pad(x)[0] if isinstance(x, str) else x
                y = out[-1][1] if y is None else self.pad(y)[1] if isinstance(y, str) else y
                out.append((x, y))
        return out

    def track(self, net, items, width=0.2, layer=F, radius=0.8):
        """Draw a polyline with rounded bends. Every leg must run at a multiple of 45 degrees."""
        p = [q for i, q in enumerate(self.points(items))]
        p = [q for i, q in enumerate(p) if i == 0 or math.dist(q, p[i - 1]) > 1e-6]
        for a, c in zip(p, p[1:]):
            ang = math.degrees(math.atan2(c[1] - a[1], c[0] - a[0])) % 45
            if min(ang, 45 - ang) > 0.6:
                self.bad.append(f'{net}: ({a[0]:.3f}, {a[1]:.3f}) -> ({c[0]:.3f}, {c[1]:.3f}) off by {min(ang, 45 - ang):.1f} deg')
        legs = [math.dist(a, c) for a, c in zip(p, p[1:])]
        cur = p[0]
        for i in range(1, len(p) - 1):
            a, v, c = p[i - 1], p[i], p[i + 1]
            u1 = ((v[0] - a[0]) / legs[i - 1], (v[1] - a[1]) / legs[i - 1])
            u2 = ((c[0] - v[0]) / legs[i], (c[1] - v[1]) / legs[i])
            turn = math.acos(max(-1, min(1, u1[0] * u2[0] + u1[1] * u2[1])))
            if turn < 0.02:
                continue
            t = min(radius * math.tan(turn / 2), 0.48 * legs[i - 1], 0.48 * legs[i])
            r = t / math.tan(turn / 2)
            s, e = (v[0] - u1[0] * t, v[1] - u1[1] * t), (v[0] + u2[0] * t, v[1] + u2[1] * t)
            bis = (u2[0] - u1[0], u2[1] - u1[1])
            n = math.hypot(*bis)
            d = r / math.cos(turn / 2) - r
            m = (v[0] + bis[0] / n * d, v[1] + bis[1] / n * d)
            self._line(net, cur, s, width, layer)
            arc = pcbnew.PCB_ARC(self.b)
            arc.SetStart(pt(*s)), arc.SetMid(pt(*m)), arc.SetEnd(pt(*e))
            arc.SetWidth(MM(width)), arc.SetLayer(layer), arc.SetNet(self.net(net))
            self.b.Add(arc)
            cur = e
        self._line(net, cur, p[-1], width, layer)

    def _line(self, net, a, c, width, layer):
        if math.dist(a, c) < 1e-4:
            return
        t = pcbnew.PCB_TRACK(self.b)
        t.SetStart(pt(*a)), t.SetEnd(pt(*c)), t.SetWidth(MM(width)), t.SetLayer(layer), t.SetNet(self.net(net))
        self.b.Add(t)

    def via(self, net, x, y, dia=0.6, drill=0.3):
        v = pcbnew.PCB_VIA(self.b)
        v.SetPosition(pt(x, y)), v.SetDrill(MM(drill)), v.SetWidth(MM(dia)), v.SetNet(self.net(net))
        self.b.Add(v)
        self.vias.append((x, y, net))

    def drop(self, net, pad, *vias, width=0.4):
        """Connect a pad to an inner plane through one or more vias beside it."""
        x, y = self.pad(pad)
        for vx, vy in vias:
            vx, vy = x if vx is None else vx, y if vy is None else vy
            dx, dy = vx - x, vy - y
            k = min(abs(dx), abs(dy))
            if min(k, abs(abs(dx) - abs(dy))) < 0.01:
                path = [(x, y), (vx, vy)]
            elif abs(dx) > abs(dy):
                path = [(x, y), (vx - math.copysign(k, dx), y), (vx, vy)]
            else:
                path = [(x, y), (x, vy - math.copysign(k, dy)), (vx, vy)]
            self.track(net, path, width, radius=0.3)
            self.via(net, vx, vy)

    def zone(self, net, layers, outline, priority=0, clearance=0.2, solid=False, holes=()):
        z = pcbnew.ZONE(self.b)
        ls = pcbnew.LSET()
        for l in layers:
            ls.AddLayer(l)
        z.SetLayerSet(ls)
        z.SetNet(self.net(net))
        poly = pcbnew.SHAPE_LINE_CHAIN()
        for x, y in outline:
            poly.Append(pt(x, y))
        poly.SetClosed(True)
        z.AddPolygon(poly)
        z.SetAssignedPriority(priority)
        z.SetLocalClearance(MM(clearance))
        z.SetMinThickness(MM(0.2))
        z.SetThermalReliefGap(MM(0.25))
        z.SetThermalReliefSpokeWidth(MM(0.4))
        z.SetPadConnection(pcbnew.ZONE_CONNECTION_FULL if solid else pcbnew.ZONE_CONNECTION_THERMAL)
        z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
        self.b.Add(z)
        return z

    def keepout(self, x, y, r):
        """No copper under an M3 screw head."""
        z = pcbnew.ZONE(self.b)
        z.SetIsRuleArea(True)
        z.SetLayerSet(pcbnew.LSET.AllCuMask(4))
        z.SetDoNotAllowZoneFills(True), z.SetDoNotAllowTracks(True), z.SetDoNotAllowVias(True)
        z.SetDoNotAllowPads(False), z.SetDoNotAllowFootprints(False)
        z.SetZoneName('M3 screw head')
        poly = pcbnew.SHAPE_LINE_CHAIN()
        for i in range(48):
            poly.Append(pt(x + r * math.cos(i * math.pi / 24), y + r * math.sin(i * math.pi / 24)))
        poly.SetClosed(True)
        z.AddPolygon(poly)
        self.b.Add(z)

    def text(self, s, x, y, size=1.0, layer=pcbnew.F_SilkS, stroke=0.15, aspect=None, left=False, group=None):
        t = pcbnew.PCB_TEXT(self.b)
        t.SetText(s), t.SetPosition(pt(x, y)), t.SetLayer(layer)
        t.SetTextSize(pcbnew.VECTOR2I(MM(size * (aspect or 1)), MM(size)))
        t.SetTextThickness(MM(stroke))
        back = layer == pcbnew.B_SilkS
        t.SetMirrored(back)
        t.SetHorizJustify(pcbnew.GR_TEXT_H_ALIGN_LEFT if left else pcbnew.GR_TEXT_H_ALIGN_CENTER)
        t.SetVertJustify(pcbnew.GR_TEXT_V_ALIGN_CENTER)
        self.b.Add(t)
        if group is not None:
            group.AddItem(t)
        return t

    # ---- the board -----------------------------------------------------------------------------
    def outline(self):
        r = CORNER
        k = r * (1 - math.sqrt(0.5))
        lines = [((r, 0), (W - r, 0)), ((W, r), (W, H - r)), ((W - r, H), (r, H)), ((0, H - r), (0, r))]
        arcs = [((0, r), (k, k), (r, 0)), ((W - r, 0), (W - k, k), (W, r)),
                ((W, H - r), (W - k, H - k), (W - r, H)), ((r, H), (k, H - k), (0, H - r))]
        for a, c in lines:
            s = pcbnew.PCB_SHAPE(self.b, pcbnew.SHAPE_T_SEGMENT)
            s.SetStart(pt(*a)), s.SetEnd(pt(*c)), s.SetLayer(pcbnew.Edge_Cuts), s.SetWidth(MM(0.1))
            self.b.Add(s)
        for a, m, c in arcs:
            s = pcbnew.PCB_SHAPE(self.b, pcbnew.SHAPE_T_ARC)
            s.SetArcGeometry(pt(*a), pt(*m), pt(*c)), s.SetLayer(pcbnew.Edge_Cuts), s.SetWidth(MM(0.1))
            self.b.Add(s)
        self.b.GetDesignSettings().SetAuxOrigin(pt(0, H))

    def place(self):
        assert set(PLACE) == set(self.fp), set(PLACE) ^ set(self.fp)
        for ref, (x, y, rot) in PLACE.items():
            self.fp[ref].SetPosition(pt(x, y))
            self.fp[ref].SetOrientationDegrees(rot)

    def can_port(self):
        t, v, d = self.track, self.via, self.drop
        # CAN_L stays on the top layer; CAN_H goes under it once, straight from the J3 pin.
        t('/CAN_L', ['J3.2', (self.pad('J3.2')[0] + 23.0 - self.pad('D1.2')[1], 'D1.2'), 'D1.2', (15.8, 17.19), (15.8, 9.0), (16.0, 8.8), 'R5.2'], 0.25)
        t('/CAN_L', [(15.8, 15.6), (16.535, 'U2.12'), 'U2.12'], 0.25)
        t('/CAN_L', ['R5.2', 'R6.2'], 0.25)
        t('/CAN_H', ['J3.1', (8.6, None), (11.43, 20.75), (14.9, None)], 0.25, B)
        v('/CAN_H', 14.9, 20.75)
        t('/CAN_H', [(14.9, 20.75), (14.9, 19.99), 'D1.1'], 0.25)
        t('/CAN_H', ['D1.1', (16.2, None), (16.7, 18.95), (16.7, 16.7), (17.265, 'U2.13'), 'U2.13'], 0.25)
        t('/CAN_H', ['SW1.2', (None, 15.31), 'J3.1'], 0.25)
        t('/CAN_TERM', ['SW1.1', (None, 9.0), (9.66, 'R5.1'), 'R5.1', 'R6.1'], 0.25)
        # transceiver supply and its two bypass capacitors
        t('/CAN_5V', ['U2.11', 'C6.1'], 0.4)
        d('/CAN_5V', 'C6.1', (16.72, None))
        t('/CAN_GND', ['U2.10', (19.6, None), (19.2, 11.925), (18.9, 11.625)], 0.4)
        t('/CAN_GND', ['U2.9', (19.4, None), (18.99, 'C6.2'), 'C6.2'], 0.4)
        d('/CAN_GND', 'C6.2', (None, 9.3))
        t('/CAN_GND', ['U2.15', 'C7.2'], 0.4)
        d('/CAN_GND', 'C7.2', (None, 20.125))
        t('/CAN_5V', ['U2.16', (19.75, None), (18.6, 21.095), (18.6, 21.6)], 0.4)
        d('/CAN_GND', 'D1.3', (13.2, 19.45))
        # logic side
        t('/USB_GND', ['U2.2', 'C5.2'], 0.4)
        d('/USB_GND', 'C5.2', (None, 20.125))
        t('/USB_5V', ['U2.1', (31.25, None), (32.4, 21.095), (32.4, 21.6)], 0.4)
        d('/USB_5V', 'C5.1', (None, 23.0))
        d('/USB_5V', 'R7.1', (None, 21.75), width=0.3)
        d('/USB_GND', 'U2.8', (32.2, None))
        t('/CAN_RX', ['J2.8', (48.0, None), (41.65, 15.88), (37.0, None), (35.985, 'U2.5'), 'U2.5'])
        t('/CAN_TX', ['J2.9', (47.7, None), (41.35, 18.42), (37.0, None), (35.985, 'U2.3'), 'U2.3'])

    def can_supply(self):
        t, v, d = self.track, self.via, self.drop
        # load switch under the Nano
        d('/USB_5V', 'C8.1', (45.65, 35.95), (46.55, 35.95))
        t('/USB_5V', ['U3.1', (45.575, None), 'C8.1'], 0.5)
        d('/USB_GND', 'C8.2', (48.65, 35.95), (49.55, 35.95))
        d('/USB_GND', 'U3.2', (45.75, 32.85), width=0.3)
        t('/ILIM', ['U3.5', (41.5, None), (40.75, 32.25), (40.75, 30.69), 'R10.1'], 0.2)
        t('/CAN_FAULT', ['U3.4', (42.25, None), (42.95, 31.35), (42.95, 27.91), 'R8.2'], 0.2)
        t('/CAN_FAULT', ['R8.2', (40.6, 25.56), (40.6, 21.59), 'J1.7'], 0.2)
        d('/USB_GND', 'R10.2', (None, 28.2), width=0.3)
        d('/USB_5V', 'R8.1', (None, 24.95), width=0.3)
        d('/USB_GND', 'R9.2', (51.0, None), width=0.3)
        t('/CAN_ENABLE', ['U3.3', (45.1, None), (46.638, 30.512), 'R9.1'], 0.2)
        d('/CAN_ENABLE', 'R9.1', (None, 28.3), width=0.2)
        t('/CAN_ENABLE', [('R9.1', 28.3), (None, 14.61)], 0.2, B)
        v('/CAN_ENABLE', self.pad('R9.1')[0], 14.61)
        t('/CAN_ENABLE', ['J2.5', (45.5, None), (44.23, 13.34), (37.0, None), (33.6, 9.94), 'TP5.1'], 0.2)
        # FAULT to its test point, from the socket pin
        t('/CAN_FAULT', ['J1.7', (36.5, 17.49), (36.5, 5.0), (35.5, 4.0)], 0.2, B)
        v('/CAN_FAULT', 35.5, 4.0)
        t('/CAN_FAULT', [(35.5, 4.0), 'TP6.1'], 0.2)
        # switched 5 V: switch -> C10 / C9 -> driver -> centre tap
        t('/CAN_PWR_EN_5V', ['U3.6', (41.0, None), (40.71, 33.66), (35.81, None), 'C10.1'], 0.4)
        t('/CAN_PWR_EN_5V', ['C10.1', 'U4.2', 'U4.5', 'T3.2'], 0.4)
        t('/CAN_PWR_EN_5V', ['C10.1', (None, 36.925), 'C9.1'], 0.8)
        d('/USB_GND', 'C10.2', (35.2, 29.1), (36.1, 29.1))
        d('/USB_GND', 'C9.2', (31.4, 39.35), (32.3, 39.35))
        for pad, y in (('U4.4', 32.23), ('U4.6', 34.77)):
            v('/USB_GND', 29.92, y)
            px, py = self.pad(pad)
            t('/USB_GND', [pad, (29.92 + abs(py - y), None), (29.92, y)], 0.3)
        t('/PP_D2', ['U4.3', (None, 31.56), (32.84, 'T3.3'), 'T3.3'], 0.5)
        t('/PP_D1', ['U4.1', (None, 35.44), (32.84, 'T3.1'), 'T3.1'], 0.5)
        # rectifier: straight from the transformer pins to the diodes
        t('/RECT_B', ['T3.4', 'D3.2'], 0.8)
        t('/RECT_A', ['T3.6', 'D2.2'], 0.8)
        d('/CAN_GND', 'T3.5', (18.2, None), (17.35, None), width=0.6)
        t('/CAN_RECT', ['U5.8', (None, 30.6)], 0.4)
        t('/CAN_RECT', ['U5.5', (None, 30.6)], 0.4)
        self.zone('/CAN_RECT', [F], [(9.95, 32.0), (11.95, 30.0), (15.2, 30.0), (15.2, 37.1),
                                      (12.1, 37.1), (12.1, 34.3), (9.95, 34.3)],
                  priority=2, solid=True)
        d('/CAN_GND', 'C11.2', (6.35, 32.55), (6.35, 33.45))
        d('/CAN_GND', 'C14.2', (6.35, 35.25), (6.35, 36.15))
        # regulator and output
        for x in (12.45, 15.45):
            for y in (24.45, 25.35):
                v('/CAN_GND', x, y)
                t('/CAN_GND', [(x, y), (13.95, y)], 0.4)
        t('/CAN_GND', ['U5.6', (None, 25.5)], 0.3)
        t('/CAN_GND', ['U5.4', (None, 23.7), (13.3, 24.025), (13.3, 24.3)], 0.3)
        d('/CAN_GND', 'U5.4', (None, 21.4), width=0.3)
        t('/CAN_5V', ['U5.2', 'U5.1'], 0.3)
        t('/CAN_5V', ['U5.1', (15.515, None), 'C13.1'], 0.4)
        t('/CAN_RECT', ['U5.8', (16.215, None), 'C12.1'], 0.4)
        t('/CAN_5V', ['C13.1', (None, 23.225), 'C7.1'], 0.5)
        d('/CAN_5V', 'C7.1', (16.84, None), width=0.5)
        t('/CAN_5V', [(16.84, 21.6), (None, 20.7)], 0.5)
        v('/CAN_5V', 16.84, 20.7)
        d('/CAN_GND', 'C12.2', (19.2, 28.35), (20.05, 28.35))
        d('/CAN_5V', 'C14.1', (10.15, 37.4), (11.0, 37.4))
        d('/CAN_GND', 'C13.2', (20.2, 22.3))
        d('/CAN_5V', 'TP3.1', (19.6, None))
        d('/CAN_GND', 'TP4.1', (12.6, None))

    def isospi(self):
        t, v, d = self.track, self.via, self.drop
        ux, uy = U1X, U1Y
        g = lambda x, y: (ux + x, uy + y)
        # MAIN pair: top layer only
        t('/MAIN_IP', ['U1.11', (TX - 8.85, None), (TX - 8.15, uy + 0.05), (TX - 8.15, self.pad('R3.1')[1] + 1.2), 'R3.1'], 0.2)
        t('/MAIN_IM', ['U1.10', (TX - 8.7, None), (TX - 7.7, uy + 0.25), (TX - 7.7, self.pad('R3.2')[1] + 0.75), 'R3.2'], 0.2)
        # AUX pair: crosses under MAIN on the bottom layer, one via at each end of each line
        ipx, imx = ux + 1.05, ux + 1.9
        t('/AUX_IP', ['U1.19', (None, uy - 3.65), (ipx, uy - 3.95)], 0.2)
        t('/AUX_IM', ['U1.18', (None, uy - 3.3), (imx, uy - 3.95)], 0.2)
        a, c, y = TX - 9.0, TX - 8.4, uy - 3.95
        r1, r2 = self.pad('R4.1')[1], self.pad('R4.2')[1]
        t('/AUX_IP', [(ipx, y), (ipx + 0.8, y + 0.8), (a - 0.8, None), (a, y + 1.6), (a, r1)], 0.2, B)
        t('/AUX_IM', [(imx, y), (c - 0.8, None), (c, y + 0.8), (c, r2)], 0.2, B)
        for net, x, y in (('/AUX_IP', ipx, uy - 3.95), ('/AUX_IM', imx, uy - 3.95), ('/AUX_IP', a, r1), ('/AUX_IM', c, r2)):
            v(net, x, y)
        t('/AUX_IP', [(a, r1), 'R4.1'], 0.2)
        t('/AUX_IM', [(c, r2), 'R4.2'], 0.2)
        # terminating resistor to transformer, transformer to terminal: the same shape on both ports
        for n, r, tr, j in (('MAIN', 'R3', 'T1', 'J4'), ('AUX', 'R4', 'T2', 'J5')):
            for net, rp, tp in (('IP', '1', '2'), ('IM', '2', '3')):
                y1, y2 = self.pad(f'{r}.{rp}')[1], self.pad(f'{tr}.{tp}')[1]
                t(f'/{n}_{net}', [f'{r}.{rp}', (TX - 6.0, None), (TX - 6.0 + abs(y1 - y2), y2), f'{tr}.{tp}'], 0.2, radius=0.4)
            for net, tp, jp in (('P', '5', '2'), ('N', '4', '1')):
                y1, y2 = self.pad(f'{tr}.{tp}')[1], self.pad(f'{j}.{jp}')[1]
                t(f'/{n}_{net}', [f'{tr}.{tp}', (TX + 6.6, None), (TX + 6.6 + abs(y1 - y2), y2), f'{j}.{jp}'], 0.25, radius=1.5)
        # supply pins: each pair of pins runs straight into its own capacitor
        for p in ('U1.12', 'U1.13'):
            t('/USB_5V', [p, ('C3.1', None)], 0.25)
        for p in ('U1.20', 'U1.21'):
            t('/USB_5V', [p, (None, 'C4.1')], 0.25)
        t('/USB_5V', ['U1.30', ('C1.1', None)], 0.25)
        t('/USB_5V', ['U1.6', (None, 'C2.1')], 0.25)
        d('/USB_5V', 'C3.1', (None, uy - 1.675), width=0.4)
        cx, cy = self.pad('C3.2')
        d('/USB_GND', 'C3.2', (cx - 0.45, cy - 1.75), (cx + 0.45, cy - 1.75), width=0.4)
        cx, cy = self.pad('C4.1')
        d('/USB_5V', 'C4.1', (cx - 0.45, cy - 1.45), (cx + 0.45, cy - 1.45), width=0.4)
        cx, cy = self.pad('C4.2')
        d('/USB_GND', 'C4.2', (cx - 0.45, cy - 1.45), (cx + 0.45, cy - 1.45), width=0.4)
        d('/USB_5V', 'C1.1', (ux - 6.1, None), width=0.4)
        d('/USB_GND', 'C1.2', (ux - 6.1, None), width=0.4)
        d('/USB_5V', 'C2.1', (ux + 2.61, None), width=0.4)
        d('/USB_GND', 'C2.2', (None, uy + 8.85), width=0.4)
        # straps MSTR and MSTR2 to 5 V
        v('/USB_5V', *g(-2.65, 3.6))
        t('/USB_5V', ['U1.1', g(-1.75, 2.7), g(-2.65, 3.6)], 0.2)
        v('/USB_5V', *g(-3.45, -2.5))
        t('/USB_5V', ['U1.25', g(-2.7, -1.75), g(-3.45, -2.5)], 0.2)
        # ground pins: to four vias in the free corners between the pins and the exposed pad
        for sx in (-1, 1):
            for sy in (-1, 1):
                v('/USB_GND', *g(1.45 * sx, 1.45 * sy))
                t('/USB_GND', [g(1.45 * sx, 1.45 * sy), g(0.8 * sx, 0.8 * sy)], 0.3)
        t('/USB_GND', ['U1.9', g(1.75, 1.75), g(1.45, 1.45)], 0.2)
        t('/USB_GND', ['U1.16', g(1.75, -1.75), g(1.45, -1.45)], 0.2)
        t('/USB_GND', ['U1.17', g(1.75, -1.75)], 0.2)
        t('/USB_GND', ['U1.15', g(1.65, -1.25), g(1.45, -1.45)], 0.2)
        t('/USB_GND', ['U1.14', g(0.8, -0.75)], 0.2)
        t('/USB_GND', ['U1.24', g(-1.75, -1.75), g(-1.45, -1.45)], 0.2)
        t('/USB_GND', ['U1.23', g(-1.25, -1.65), g(-1.45, -1.45)], 0.2)
        t('/USB_GND', ['U1.22', g(-0.75, -0.8)], 0.2)

    def spi(self):
        """SPI and status lines: horizontal legs on top, vertical legs on the bottom layer."""
        t, v, d = self.track, self.via, self.drop
        ux, uy = U1X, U1Y
        g = lambda x, y: (ux + x, uy + y)
        # shared SPI bus: down the bottom layer, a via to each port of U1
        bus = [  # net, start, column, row at the left pins, left pin, column and row at the bottom pins, bottom pin
            ('/SPI_COPI', 'J2.2', -5.45, -1.55, 'U1.26', -2.1, 5.7, 'U1.2', 2.8),
            ('/SPI_CIPO', 'J2.1', -4.85, -0.95, 'U1.27', -1.5, 5.1, 'U1.3', 2.9),
            ('/SPI_SCK', 'J1.1', -4.25, -0.35, 'U1.28', -0.9, 4.5, 'U1.4', 3.0)]
        for net, start, cx, ry, lp, bx, by, bp, k in bus:
            x, y = ux + cx, self.pad(start)[1]
            head = [start] if start != 'J1.1' else [start, (J1X + 1.4, y - 1.4)]
            y = y if start != 'J1.1' else y - 1.4
            t(net, head + [(x - 0.85, y), (x, y + 0.85), (x, uy + by - 0.85), (x + 0.85, uy + by), g(bx, by)], 0.2, B)
            v(net, x, uy + ry)
            v(net, ux + bx, uy + by)
            lx, ly = self.pad(lp)
            t(net, [lp, (ux - 3.05, None), (ux - 3.05 - abs(ly - uy - ry), uy + ry), (x, uy + ry)], 0.2, radius=0.4)
            px, py = self.pad(bp)
            t(net, [bp, (None, uy + k), (ux + bx, uy + k + px - ux - bx), g(bx, by)], 0.2, radius=0.5)
        # chip selects
        t('/CS_MAIN', ['R1.1', 'J2.3'], 0.2)
        t('/CS_AUX', ['R2.1', 'J2.4'], 0.2)
        d('/USB_5V', 'R1.2', (46.6, None), width=0.3)
        d('/USB_5V', 'R2.2', (46.6, None), width=0.3)
        x = J2X + 2.16
        t('/CS_AUX', ['J2.4', (x - 0.8, None), (x, self.pad('J2.4')[1] + 0.8), (x, uy - 0.55), (x + 0.8, uy + 0.25), 'U1.29'], 0.2)
        x = J2X - 2.24
        t('/CS_MAIN', ['J2.3', (x + 0.8, None), (x, self.pad('J2.3')[1] + 0.8), (x, 30.32), (x + 0.8, 31.12),
                       (ux - 1.1, 31.12), (ux - 0.3, 30.32), (ux - 0.3, uy + 8.0)], 0.2, B)
        v('/CS_MAIN', ux - 0.3, uy + 8.0)
        t('/CS_MAIN', ['U1.5', (None, uy + 3.1), g(-0.3, 3.65), g(-0.3, 8.0)], 0.2, radius=0.5)
        # wake and interrupt status, AUX
        x = J2X + 1.21
        t('/WAKE_AUX', ['J2.6', (x - 0.6, None), (x, self.pad('J2.6')[1] + 0.6), (x, uy + 2.55), (x + 0.4, uy + 2.95),
                        g(-3.2, 2.95), g(-2.65, 2.4), g(-2.65, 2.0), 'U1.32'][:-1] + [(ux - 2.4, uy + 1.75)], 0.2, radius=0.4)
        x = J2X + 1.81
        t('/INTR_AUX', ['J2.10', (x - 0.55, self.pad('J2.10')[1] - 1.26), (x - 0.55, uy + 2.8), (x, uy + 2.25)], 0.2, B, radius=0.5)
        v('/INTR_AUX', x, uy + 2.25)
        t('/INTR_AUX', [(x, uy + 2.25), g(-3.5, 2.25), g(-3.05, 1.8), g(-3.05, 1.4), g(-2.9, 1.25), 'U1.31'], 0.2, radius=0.3)
        # wake and interrupt status, MAIN
        x = J2X - 1.64
        t('/WAKE_MAIN', ['J2.7', (x + 0.4, self.pad('J2.7')[1]), (x, self.pad('J2.7')[1] + 0.4), (x, 27.78), (x + 0.8, 28.58),
                         (ux + 3.05, 28.58), (ux + 3.85, 27.78), (ux + 3.85, uy + 3.1)], 0.2, B)
        v('/WAKE_MAIN', ux + 3.85, uy + 3.1)
        t('/WAKE_MAIN', ['U1.8', (None, uy + 2.8), g(2.05, 3.1), g(3.85, 3.1)], 0.2, radius=0.3)
        t('/INTR_MAIN', ['U1.7', (None, uy + 3.35), g(1.55, 3.65), g(2.92, 3.65), g(3.22, 3.95), g(3.22, 8.68), g(2.4, 9.5),
                         (J2X + 1.65, uy + 9.5), (J2X + 0.5, self.pad('J2.11')[1]), 'J2.11'], 0.2)

    def planes(self):
        L, T, R_, BT = EDGE, EDGE, W - EDGE, H - EDGE
        can = [(L, T), (CAN_R, T), (CAN_R, BT), (L, BT)]
        usb = [(USB_L, T), (USB_R, T), (USB_R, BT), (USB_L, BT)]
        for x, y, _ in (PLACE['H1'], PLACE['H4'], PLACE['H2'], PLACE['H3']):
            self.keepout(x, y, 3.6)
        self.zone('/CAN_GND', [F, IN1, B], can)
        self.zone('/CAN_5V', [IN2], can)
        self.zone('/USB_GND', [F, IN1, B], usb)
        self.zone('/USB_5V', [IN2], usb)
        d = self.drop
        d('/USB_5V', 'TP1.1', (58.9, None))
        d('/USB_GND', 'TP2.1', (65.4, None))
        self.via('/USB_GND', 57.5, 29.85)      # ties in the pour between WAKE_MAIN and CS_MAIN

    def stitch(self, pitch=5.0, pad_gap=0.5, gap=0.25):
        """Ground stitching vias on a grid, only where nothing is near on any layer."""
        obstacles = []
        for t in self.b.GetTracks():
            w = t.GetWidth(F) if t.Type() == pcbnew.PCB_VIA_T else t.GetWidth()
            obstacles.append((t, w / 2, t.Type() == pcbnew.PCB_VIA_T))
        pads = [p for f in self.b.GetFootprints() for p in f.Pads()]
        poly = {}
        for i, p in enumerate(pads):
            s = pcbnew.SHAPE_POLY_SET()
            p.TransformShapeToPolygon(s, F if p.IsOnLayer(F) else B, 0, 2000, pcbnew.ERROR_INSIDE)
            poly[i] = s
        added = 0
        for net, x1, x2 in (('/CAN_GND', EDGE, CAN_R), ('/USB_GND', USB_L, USB_R)):
            nx = int((x2 - x1 - 1.6) / pitch)
            ny = int((H - 2 * EDGE - 1.6) / pitch)
            for i in range(nx + 1):
                for j in range(ny + 1):
                    x = x1 + 0.8 + i * (x2 - x1 - 1.6) / nx
                    y = EDGE + 0.8 + j * (H - 2 * EDGE - 1.6) / ny
                    c = pt(x, y)
                    ok = all(math.hypot(x - h[0], y - h[1]) > 4.1 for h in (PLACE['H1'], PLACE['H4']))
                    ok = ok and not any(z.GetNetname() == '/CAN_RECT' and z.Outline().Contains(c) for z in self.b.Zones())
                    for t, r, isvia in obstacles:
                        if not ok:
                            break
                        lim = MM(0.3 + (0.5 if isvia else gap))
                        ok = not t.HitTest(c, int(lim))
                    for k, p in enumerate(pads):
                        if not ok:
                            break
                        if (p.GetPosition() - c).EuclideanNorm() < MM(5):
                            ok = not poly[k].Contains(c) and poly[k].SquaredDistance(c) > MM(0.3 + pad_gap) ** 2
                    if ok:
                        self.via(net, x, y)
                        added += 1
        return added

    def silk(self):
        t = self.text
        t('CAN and isoSPI Adapter V3', 70.7, 40.4, 1.4)
        t('H2, H3: NYLON M3 ONLY', 70.7, 43.2, 1.0, aspect=0.8)
        t('120R', 5.8, 8.0), t('OFF', 11.0, 8.0)
        t('CAN GND', 11.0, 39.9, aspect=0.8), t('CAN 5V', 18.0, 39.9, aspect=0.8)
        t('CAN FLT', 33.6, 2.0, aspect=0.8), t('CAN EN', 33.6, 6.7, aspect=0.8)
        t('USB 5V', 60.5, 3.0, aspect=0.8), t('USB GND', 67.0, 3.0, aspect=0.8)
        t('USB-C', (J1X + J2X) / 2, 2.0), t('NANO R4', (J1X + J2X) / 2, 20.6)
        t('T1', TX, 7.4), t('T2', TX, 23.8), t('T3', 24.2, 28.6)
        t('CAN', 5.69, 14.1), t('H', 12.0, 17.92), t('L', 11.9, 23.0, aspect=0.7), t('GND', 13.2, 28.57, aspect=0.8)
        for jy, name in ((14.8, 'MAIN'), (31.2, 'AUX')):
            t(name, W - 5.6, jy - 6.6, 1.1)
            t('+', TX + 5.6, jy - 3.2), t('-', TX + 5.6, jy + 3.0)


GUIDE = [   # back silkscreen: x of the left edge as read from the back, first line, heading, lines
    (81.5, 4.2, 'QUICK START', [
        '1  Load the adapter firmware',
        '    onto an Arduino Nano R4.',
        '2  Plug the Nano into the two',
        '    sockets, USB-C at the edge,',
        '    every pin in, not shifted.',
        '3  Wire CAN and isoSPI, then',
        '    set the 120R switch.',
        '4  Plug the Nano USB-C into the',
        '    PC. USB powers everything.',
        '5  Mount on M3 standoffs. Holes',
        '    H2 and H3: NYLON ONLY.']),
    (81.5, 27.0, 'isoSPI', [
        'Upper terminal: MAIN',
        'Lower terminal: AUX',
        'Top pin +, bottom -',
        '+ to +, - to -',
        'Twisted pair only',
        'Pairs float: never',
        'connect to any GND']),
    (36.3, 4.2, 'CAN', [
        '3-pin terminal, top',
        'to bottom: H, L, GND',
        'GND = isolated CAN',
        'ground, not USB GND',
        '120R switch:',
        'bus end  -> 120R',
        'mid-bus -> OFF',
        'Up to 1 Mbit/s,',
        'low-voltage CAN only']),
    (36.3, 27.0, 'LOW VOLTAGE ONLY', [
        'Lab prototype for bench use.',
        'Insulation is not tested: do',
        'not connect this board to',
        'high-voltage systems.'])]


def back_guide(lay):
    group = pcbnew.PCB_GROUP(lay.b)
    group.SetName('back-guide')
    lay.b.Add(group)
    side = pcbnew.B_SilkS
    for x, y, head, lines in GUIDE:
        lay.text(head, x, y, 1.4, side, 0.22, left=True, group=group)
        for i, line in enumerate(lines):
            lay.text(line, x, y + 2.2 + 1.6 * i, 1.0, side, left=True, group=group)
    for ref, name in (('J4', 'MAIN'), ('J5', 'AUX')):
        x, y1 = lay.pad(ref + '.1')
        y2 = lay.pad(ref + '.2')[1]
        lay.text(name, x, y2 - 2.5, 1.0, side, group=group)
        for s, y in (('+', y2), ('-', y1)):
            lay.text(s, x - 2.2, y, 1.0, side, left=True, group=group)
    for s, p in (('H', 'J3.1'), ('L', 'J3.2'), ('GND', 'J3.3')):
        x, y = lay.pad(p)
        t = lay.text(s, x + 2.2, y, 1.0, side, group=group)
        t.SetHorizJustify(pcbnew.GR_TEXT_H_ALIGN_RIGHT)


def main(source):
    strip(source, OUT)
    board = pcbnew.LoadBoard(OUT)
    lay = Layout(board)
    lay.outline()
    lay.place()
    lay.can_port()
    lay.can_supply()
    lay.isospi()
    lay.spi()
    lay.planes()
    n = lay.stitch()
    lay.silk()
    back_guide(lay)
    tb = board.GetTitleBlock()
    tb.SetRevision('V3')
    tb.SetDate('2026-12-28')
    board.SetTitleBlock(tb)
    pcbnew.SaveBoard(OUT, board)
    for line in lay.bad:
        print('OFF GRID', line)
    print(f'{len(lay.vias)} vias ({n} stitching), {len(board.GetTracks())} track items')


def fill():
    board = pcbnew.LoadBoard(OUT)
    pcbnew.ZONE_FILLER(board).Fill(board.Zones())
    pcbnew.SaveBoard(OUT, board)


if __name__ == '__main__':
    if sys.argv[1] == '--fill':
        fill()
    else:
        main(sys.argv[1])
        sys.stdout.flush()
        subprocess.run([sys.executable, os.path.abspath(__file__), '--fill'], check=True)   # needs a fresh process
