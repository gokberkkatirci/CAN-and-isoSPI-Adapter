"""Compare two board layouts by simulation: copper resistance and four ngspice transients.

    KICAD_PYTHON hardware/kicad-V3/tools/simulate.py old_board.kicad_pcb new_board.kicad_pcb

Uses only what KiCad ships: its Python with numpy, and its ngspice library. About one minute.

1. DC resistance: every net is cut into 0.2 mm cells on all four layers (cells partly covered
   by copper count partly), vias join the layers, and the network is solved for a current that
   enters at one group of pads and leaves at another. Checked against the trace formula: 4 % low
   on a wide trace, 26 % high on a thin diagonal one. A 0.1 mm grid moved the values below by up
   to 0.3 milliohm on V3 and 10 % on V2.
2. Transients: trace length comes from the board, the parts are simple models. Values marked
   ASSUMED are not from a datasheet. The same models run for both boards, so the comparison is
   about the layout. This does not replace a measurement.
"""
import ctypes
import math
import os
import sys
from concurrent.futures import ProcessPoolExecutor

import numpy as np
import pcbnew

F, IN1, IN2, B = pcbnew.F_Cu, pcbnew.In1_Cu, pcbnew.In2_Cu, pcbnew.B_Cu
STACK = [F, IN1, IN2, B]
RHO = 1.72e-5                               # ohm mm, copper at 20 C
THICK = {F: 0.035, IN1: 0.0152, IN2: 0.0152, B: 0.035}      # mm, JLCPCB 1 oz outer, 0.5 oz inner
Z = {F: 0.0, IN1: 0.21, IN2: 1.39, B: 1.6}                  # mm, depth of the layers
PLATING = 0.020                             # mm in the via barrel
CELL = 0.2                                  # mm
SUB = 8                                     # scan lines per cell row
ER, H_OUT = 4.4, 0.21                       # outer prepreg 7628


class Board:
    def __init__(self, path):
        self.b = pcbnew.LoadBoard(path)
        self.name = os.path.basename(os.path.dirname(os.path.abspath(path))).replace('kicad-', '')
        self.pads = {f'{f.GetReference()}.{p.GetNumber()}': p for f in self.b.GetFootprints() for p in f.Pads() if p.GetNumber()}

    # ---- geometry ------------------------------------------------------------------------------
    def coverage(self, net, layer, box):
        """Share of every cell that is copper of this net, 0 to 1."""
        u = pcbnew.SHAPE_POLY_SET()
        for it in list(self.b.GetTracks()) + list(self.pads.values()):
            if it.GetNetname() == net and it.IsOnLayer(layer):
                it.TransformShapeToPolygon(u, layer, 0, 2000, pcbnew.ERROR_INSIDE)
        for z in self.b.Zones():
            if z.GetNetname() == net and not z.GetIsRuleArea() and z.IsOnLayer(layer):
                u.Append(z.GetFilledPolysList(layer))
        u.Simplify()
        u.Fracture()
        x0, y0, nx, ny = box
        cov = np.zeros((ny, nx))
        edges = []
        for i in range(u.OutlineCount()):
            o = u.Outline(i)
            p = np.array([(o.CPoint(k).x / 1e6, o.CPoint(k).y / 1e6) for k in range(o.PointCount())])
            edges.append(np.hstack([p, np.roll(p, -1, axis=0)]))
        if not edges:
            return cov
        e = np.vstack(edges)
        cells = np.arange(nx + 1) * CELL + x0
        for r in range(ny * SUB):
            y = y0 + (r + 0.5) * CELL / SUB
            hit = (e[:, 1] > y) != (e[:, 3] > y)
            if not hit.any():
                continue
            q = e[hit]
            xs = np.sort(q[:, 0] + (y - q[:, 1]) / (q[:, 3] - q[:, 1]) * (q[:, 2] - q[:, 0]))
            for a, c in zip(xs[::2], xs[1::2]):
                i0, i1 = max(0, int((a - x0) / CELL)), min(nx, int((c - x0) / CELL) + 1)
                if i1 > i0:
                    cov[r // SUB, i0:i1] += np.clip(np.minimum(cells[i0 + 1:i1 + 1], c) - np.maximum(cells[i0:i1], a), 0, CELL) / CELL / SUB
        return np.clip(cov, 0, 1)

    def resistance(self, net, start, end):
        """Resistance in milliohm from the pads in start to the pads in end."""
        e = self.b.GetBoardEdgesBoundingBox()
        x0, y0 = e.GetX() / 1e6, e.GetY() / 1e6
        nx, ny = int(e.GetWidth() / 1e6 / CELL) + 1, int(e.GetHeight() / 1e6 / CELL) + 1
        box = (x0, y0, nx, ny)
        cov = np.stack([self.coverage(net, l, box) for l in STACK])
        gs = np.array([THICK[l] / RHO for l in STACK])[:, None, None]
        # conductance between neighbours: harmonic mean of the two half cells
        mean = lambda a, c: 2 * a * c / np.maximum(a + c, 1e-12)
        gx = gs * mean(cov[:, :, :-1], cov[:, :, 1:])
        gy = gs * mean(cov[:, :-1, :], cov[:, 1:, :])
        gz = np.zeros((3, ny, nx))
        cell = lambda p: (int((p.y / 1e6 - y0) / CELL), int((p.x / 1e6 - x0) / CELL))
        barrels = [(v.GetPosition(), v.GetDrillValue() / 1e6) for v in self.b.GetTracks()
                   if v.Type() == pcbnew.PCB_VIA_T and v.GetNetname() == net]
        barrels += [(p.GetPosition(), p.GetDrillSize().x / 1e6) for p in self.pads.values()
                    if p.GetNetname() == net and p.GetAttribute() == pcbnew.PAD_ATTRIB_PTH]
        hole = np.zeros((4, ny, nx), bool)
        for pos, d in barrels:
            j, i = cell(pos)
            area = math.pi * (d + PLATING) * PLATING
            # spread the barrel over the four nearest cells
            for dj in (0, 1):
                for di in (0, 1):
                    for k in range(3):
                        gz[k, j + dj, i + di] += area / 4 / RHO / (Z[STACK[k + 1]] - Z[STACK[k]])
                    hole[:, j + dj, i + di] = True
        cov = np.where(hole & (cov < 0.05), 0.05, cov)
        src = np.zeros_like(cov)
        for group, sign in ((start, 1.0), (end, -1.0)):
            for name in group:
                p = self.pads[name]
                assert p.GetNetname() == net, (name, p.GetNetname())
                one = pcbnew.SHAPE_POLY_SET()
                p.TransformShapeToPolygon(one, F, 0, 2000, pcbnew.ERROR_INSIDE)
                bb = one.BBox()
                (j0, i0), (j1, i1) = cell(bb.GetPosition()), cell(bb.GetEnd())
                m = np.zeros((ny, nx))
                m[j0:j1 + 1, i0:i1 + 1] = cov[0, j0:j1 + 1, i0:i1 + 1]
                src[0] += sign / len(group) * m / m.sum()
        diag = np.zeros_like(cov)
        diag[:, :, :-1] += gx
        diag[:, :, 1:] += gx
        diag[:, :-1, :] += gy
        diag[:, 1:, :] += gy
        diag[:-1] += gz
        diag[1:] += gz
        live = diag > 1e-6
        inv = np.where(live, 1 / np.maximum(diag, 1e-6), 0)

        def mul(v):
            out = diag * v
            out[:, :, :-1] -= gx * v[:, :, 1:]
            out[:, :, 1:] -= gx * v[:, :, :-1]
            out[:, :-1, :] -= gy * v[:, 1:, :]
            out[:, 1:, :] -= gy * v[:, :-1, :]
            out[:-1] -= gz * v[1:]
            out[1:] -= gz * v[:-1]
            return out * live
        v, r = np.zeros_like(src), src * live
        z = inv * r
        p, rz, goal = z.copy(), (r * z).sum(), 1e-7 * np.abs(src).max()
        for step in range(20000):
            q = mul(p)
            a = rz / (p * q).sum()
            v += a * p
            r -= a * q
            if step % 25 == 0 and np.abs(r).max() < goal:
                break
            z = inv * r
            rz, old = (r * z).sum(), rz
            p = z + rz / old * p
        else:
            raise RuntimeError(f'{net}: no convergence')
        return float((v * src).sum() * 1000)

    def length(self, net):
        """Copper length and number of vias of a net."""
        t = [k for k in self.b.GetTracks() if k.GetNetname() == net]
        return sum(k.GetLength() for k in t if k.Type() != pcbnew.PCB_VIA_T) / 1e6, sum(k.Type() == pcbnew.PCB_VIA_T for k in t)

    def pin_to_cap(self, pin):
        """Closest capacitor on the net of a supply pin: edge-to-edge distance in mm."""
        def outline(p):
            s = pcbnew.SHAPE_POLY_SET()
            p.TransformShapeToPolygon(s, F, 0, 2000, pcbnew.ERROR_INSIDE)
            q = np.array([(s.Outline(0).CPoint(k).x, s.Outline(0).CPoint(k).y) for k in range(s.Outline(0).PointCount())]) / 1e6
            return q, np.roll(q, -1, axis=0) - q

        def gap(p, q):                      # corners of p against the edges of q
            (c, _), (a, d) = p, q
            t = np.clip(((c[:, None] - a) * d).sum(2) / np.maximum((d * d).sum(1), 1e-12), 0, 1)
            return np.linalg.norm(c[:, None] - a - t[..., None] * d, axis=2).min()
        a = outline(self.pads[pin])
        best = 99
        for n, p in self.pads.items():
            if n[0] == 'C' and p.GetNetname() == self.pads[pin].GetNetname():
                c = outline(p)
                best = min(best, gap(a, c), gap(c, a))
        return best


# ---- ngspice ------------------------------------------------------------------------------------
class VecInfo(ctypes.Structure):
    _fields_ = [('name', ctypes.c_char_p), ('type', ctypes.c_int), ('flags', ctypes.c_short),
                ('real', ctypes.POINTER(ctypes.c_double)), ('comp', ctypes.c_void_p), ('length', ctypes.c_int)]


class Spice:
    def __init__(self):
        lib = 'libngspice.0.dylib' if sys.platform == 'darwin' else 'ngspice.dll' if os.name == 'nt' else 'libngspice.so.0'
        for base in (os.path.join(sys.prefix, '..', '..', '..'), os.path.dirname(sys.executable), ''):
            path = os.path.join(base, lib) if base else lib
            if not base or os.path.exists(path):
                break
        self.lib = ctypes.CDLL(os.path.abspath(path) if base else path)
        self.log = []
        text = ctypes.CFUNCTYPE(ctypes.c_int, ctypes.c_char_p, ctypes.c_int, ctypes.c_void_p)
        end = ctypes.CFUNCTYPE(ctypes.c_int, ctypes.c_int, ctypes.c_bool, ctypes.c_bool, ctypes.c_int, ctypes.c_void_p)
        self.keep = [text(lambda s, i, u: self.log.append(s.decode(errors='replace')) or 0), text(lambda s, i, u: 0), end(lambda *a: 0)]
        self.lib.ngSpice_Init(*self.keep, None, None, None, None)
        self.lib.ngGet_Vec_Info.restype = ctypes.POINTER(VecInfo)

    def run(self, netlist, *names):
        lines = [l.strip() for l in netlist.strip().splitlines() if l.strip()]
        arr = (ctypes.c_char_p * (len(lines) + 1))(*[l.encode() for l in lines], None)
        self.log.clear()
        self.lib.ngSpice_Command(b'destroy all')
        self.lib.ngSpice_Circ(arr)
        self.lib.ngSpice_Command(b'run')
        out = []
        for n in ('time',) + names:
            v = self.lib.ngGet_Vec_Info(n.encode())
            if not v or not v.contents.length:
                raise RuntimeError('ngspice: ' + n + '\n' + '\n'.join(self.log[-12:]))
            out.append(np.ctypeslib.as_array(v.contents.real, (v.contents.length,)).copy())
        return out


def line(width=0.2):
    """Impedance (ohm) and delay (s/mm) of an outer trace over the plane, IPC-2141."""
    z0 = 87 / math.sqrt(ER + 1.41) * math.log(5.98 * H_OUT / (0.8 * width + THICK[F]))
    return z0, 85e-12 * math.sqrt(0.475 * ER + 0.67) / 25.4


Z0, TD = line()
L_MM, C_MM = Z0 * TD, TD / Z0               # per mm
L_VIA = 0.9e-9                              # H, one via through the board


U1_SUPPLY = [f'U1.{i}' for i in (1, 6, 12, 13, 20, 21, 25, 30)]
PATHS = [('USB 5 V: Nano pin J1.12 to isoSPI bridge U1', '/USB_5V', ['J1.12'], U1_SUPPLY),
         ('USB 5 V: Nano pin J1.12 to CAN supply switch U3', '/USB_5V', ['J1.12'], ['U3.1']),
         ('USB GND: bridge U1 pad to Nano pins J1.14 + J2.12', '/USB_GND', ['U1.33'], ['J1.14', 'J2.12']),
         ('USB GND: driver U4 to Nano pins J1.14 + J2.12', '/USB_GND', ['U4.4'], ['J1.14', 'J2.12']),
         ('switched 5 V: U3 to transformer centre tap T3', '/CAN_PWR_EN_5V', ['U3.6'], ['T3.2']),
         ('CAN 5 V: regulator U5 to transceiver U2', '/CAN_5V', ['U5.1'], ['U2.11', 'U2.16']),
         ('CAN GND: transceiver U2 to transformer centre tap T3', '/CAN_GND', ['U2.9', 'U2.10', 'U2.15'], ['T3.5'])]


def copper(job):
    """Worker: resistances of all paths on one net of one board."""
    path, net = job
    b = Board(path)
    return {t: b.resistance(n, a, c) for t, n, a, c in PATHS if n == net}


def main(paths):
    nets = sorted({p[1] for p in PATHS})
    jobs = [(p, n) for p in paths for n in nets]
    with ProcessPoolExecutor(4) as pool:
        done = list(pool.map(copper, jobs))
    res = [{t: r for (q, _), d in zip(jobs, done) if q == p for t, r in d.items()} for p in paths]
    boards = [Board(p) for p in paths]
    print('Copper resistance between pads, milliohm (20 C)')
    print(f'  {"path":58s}' + ''.join(f'{b.name:>9s}' for b in boards))
    for title, *_ in PATHS:
        print(f'  {title:58s}' + ''.join(f'{r[title]:9.1f}' for r in res))

    sp = Spice()
    print('\nisoSPI, one data pulse at the far end of a 2 m, 100 ohm pair')
    print('  board  port   trace IP / IM (mm)   peak + / - (V)     skew IP-IM (ps)')
    for b in boards:
        for port in ('MAIN', 'AUX'):
            time, far = isospi(sp, b, port)
            (l1, v1), (l2, v2) = b.length(f'/{port}_IP'), b.length(f'/{port}_IM')
            skew = abs((l1 - l2) * TD + (v1 - v2) * L_VIA / Z0) * 1e12
            print(f'  {b.name:5s}  {port:5s}  {l1:6.1f} / {l2:4.1f}        {far.max():+.3f} / {far.min():+.3f}   {skew:8.0f}')

    print('\nIsolated CAN supply, SN6505B push-pull, 74.5 mA (bus dominant all the time, LED on)')
    print('  board  USB 5 V   regulator input   ISO1042 VCC2 (minimum 4.5 V)')
    for b, r in zip(boards, res):
        r_sw, r_can, r_gnd = (r[PATHS[k][0]] / 1000 for k in (4, 5, 6))
        for usb in (5.0, 4.75):
            vin, vcc = can_supply(sp, b, usb, r_sw, r_can, r_gnd)
            print(f'  {b.name:5s}  {usb:.2f} V      {vin:.3f} V          {vcc:.3f} V')

    print('\nSPI clock at the bridge pin, 5 V logic, 50 ohm driver, 3 ns edge')
    print('  board  trace (mm)   vias   highest (V)   lowest (V)')
    for b in boards:
        mm, vias = b.length('/SPI_SCK')
        hi, lo = spi(sp, mm, vias)
        print(f'  {b.name:5s}  {mm:8.1f}   {vias:4d}   {hi:9.2f}   {lo:9.2f}')

    print('\nSupply dip at the bridge pins, 50 mA step in 2 ns')
    print('  board  pin           capacitor (mm)   dip (mV)')
    for b in boards:
        for pin, label in (('U1.12', 'VDD'), ('U1.21', 'VP2'), ('U1.6', 'VDDS'), ('U1.30', 'VDDS2')):
            d = b.pin_to_cap(pin)
            print(f'  {b.name:5s}  {pin:5s} {label:6s} {d:10.2f}      {dip(sp, d) * 1000:8.1f}')


def isospi(sp, bd, port):
    """One +1 data pulse (50 ns + 50 ns): bridge, traces, 100R, transformer, 2 m pair, 100R."""
    el = ''
    for k, n in (('p', 'IP'), ('m', 'IM')):
        mm, vias = bd.length(f'/{port}_{n}')
        el += f'L{k} d{k} r{k} {mm * L_MM + vias * L_VIA:.4e}\nC{k}1 d{k} 0 {mm * C_MM / 2:.4e}\nC{k}2 r{k} 0 {mm * C_MM / 2:.4e}\n'
    cable = bd.length(f'/{port}_P')[0]
    return sp.run(f'''isoSPI {bd.name}
* 20 mA drive (ASSUMED) into 100R in parallel with the 100 ohm line
Id dm dp PWL(0 0 20n 0 23n 20m 70n 20m 76n -20m 123n -20m 126n 0)
Rd dp dm 5k
{el}
R3 rp rm 100
Rg rm 0 1meg
* transformer 1:1, 300 uH, leakage 0.3 uH (ASSUMED), 10 pF between the windings (ASSUMED)
Lw1 rp rm 300u
Lw2 sp 0 300u
Kt Lw1 Lw2 0.9995
Cw rp sp 10p
Lt sp cp {2 * cable * L_MM:.4e}
Tcable cp 0 fp 0 Z0=100 TD=10n
Rfar fp 0 100
.tran 0.1n 250n 0 0.1n
.end''', 'v(fp)')


def can_supply(sp, bd, usb, r_sw, r_can, r_gnd):
    """Average regulator input and transceiver supply once settled."""
    lead = (bd.length('/PP_D1')[0] + bd.length('/PP_D2')[0]) / 2 * L_MM
    time, vin, vcc = sp.run(f'''CAN supply {bd.name}
Vusb usb 0 {usb}
* TPS2553 85 mohm, copper from the board
Rsw usb ct {0.085 + r_sw:.5f}
C9 ct 0 6u IC={usb}
* SN6505B 424 kHz, 0.25 ohm switches, 70 ns gap
S1 d1 0 g1 0 sw
S2 d2 0 g2 0 sw
.model sw SW(Ron=0.25 Roff=1meg Vt=0.5 Vh=0.1)
Vg1 g1 0 PULSE(0 1 0 10n 10n 1.10u 2.358u)
Vg2 g2 0 PULSE(0 1 1.179u 10n 10n 1.10u 2.358u)
Ll1 d1 p1 {lead:.4e}
Ll2 d2 p2 {lead:.4e}
* transformer 1:1.1, 340 uH per half, 0.3 ohm per half, coupling 0.999 (ASSUMED)
Rp1 p1 p1i 0.3
Rp2 p2 p2i 0.3
Lp1 ct p1i 340u
Lp2 p2i ct 340u
Ls1 s1i sct 411u
Ls2 sct s2i 411u
K1 Lp1 Lp2 0.999
K2 Lp1 Ls1 0.999
K3 Lp1 Ls2 0.999
K4 Lp2 Ls1 0.999
K5 Lp2 Ls2 0.999
K6 Ls1 Ls2 0.999
Rs1 s1i s1 0.3
Rs2 s2i s2 0.3
Rct sct 0 {max(r_gnd, 1e-5):.5f}
Cs1 s1 0 50p
Cs2 s2 0 50p
D1 s1 rect ss14
D2 s2 rect ss14
.model ss14 D(IS=2u N=1.05 RS=0.06 CJO=110p BV=60)
C11 rect 0 7u IC=4.9
* TPS7A16 in or near dropout: 3 ohm (60 mV at 20 mA), 5 V limit
Bldo rect out V=max(3*i(Vm), v(rect)-5)
Vm out o2 0
Rcu o2 vcc {max(r_can, 1e-5):.5f}
C13 vcc 0 12u IC=4.7
Iload vcc 0 74.5m
.options method=gear reltol=0.002
.tran 20n 900u 600u 20n uic
.end''', 'v(rect)', 'v(vcc)')
    return float(vin.mean()), float(vcc.mean())


def spi(sp, mm, vias):
    seg = 12
    el, n = '', 'a0'
    for i in range(seg):
        el += f'L{i} a{i} a{i + 1} {(mm * L_MM + vias * L_VIA) / seg:.4e}\nC{i} a{i + 1} 0 {mm * C_MM / seg:.4e}\n'
    time, v = sp.run(f'''SPI clock
Vs s 0 PULSE(0 5 5n 3n 3n 97n 200n)
Rs s a0 50
{el}
Cpin a{seg} 0 10p
Rpin a{seg} 0 1meg
.tran 0.05n 200n 0 0.05n
.end''', f'v(a{seg})')
    return float(v.max()), float(v.min())


def dip(sp, mm):
    # out and back: trace over the plane, two vias in parallel on the ground side, 1206 capacitor
    loop = mm * L_MM + 0.35e-9 + 1.0e-9
    time, v = sp.run(f'''supply pin
Vb b 0 5
Lb b c 5n
Rb b2 c 5m
Lb2 b b2 5n
C1 c m 5u IC=5
Rc m n 5m
Lc n 0 0.001n
Lp c pin {loop:.4e}
Rp c pin 20
Cd pin 0 200p IC=5
Ip pin 0 PULSE(0 50m 10n 2n 2n 60n 200n)
.tran 0.05n 60n 0 0.05n uic
.end''', 'v(pin)')
    return float(5 - v.min())


if __name__ == '__main__':
    main(sys.argv[1:])
