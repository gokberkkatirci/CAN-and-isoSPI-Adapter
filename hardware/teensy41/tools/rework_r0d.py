"""R0D isoSPI transformer pin fix, applied once to the routed R0C board (run with KiCad's Python):

    python rework_r0d.py ../CAN6_isoSPI6_T41.kicad_pcb

The HM1238NLTP has its centre taps on pins 1 and 6; the winding ends are 2-3 (chip side)
and 5-4 (cable side). R0C drove the centre taps (IP on pin 1, P on pin 6), so each side
used half a winding and the isoSPI pulses were too weak. This is the same fix as the Nano
adapter V2 (hardware/kicad-V2/tools/make_v2.py), on all six ports:

    IP -> pin 2, IM -> pin 3, P -> pin 5, N -> pin 4, pins 1 and 6 unconnected.

The tracks between the 100 ohm resistor and the transformer (IP, IM) and between the
transformer and the terminal (P) are redrawn with straight and 45 degree segments only.
route45.py then does the same for every remaining odd-angle track and cuts every open 90
degree bend into two 45 degree ones, on the whole board. A wiggle in the
ISO6_IM track on In2.Cu is straightened. No other via moves; N stays as it was.

The six isoSPI terminals change from the Phoenix 1715721 (2 left at JLCPCB) to the Kefa
KF128-5.08-2P-AA used on V2, on the same footprint: only the part number fields change.

The six ADBMS6822 INTR lines to the Teensy are removed with their vias. INTR can reach 5 V,
the Teensy 4.1 takes 3.3 V at most, and the bridges' mode does not use INTR.
"""
import os
import sys

import pcbnew

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import design as D  # noqa: E402
import generate_t41 as G  # noqa: E402
import route45  # noqa: E402

PCB = sys.argv[1]
MM = pcbnew.FromMM
TOL = MM(0.02)
b = pcbnew.LoadBoard(PCB)
if b.FindNet("unconnected-(T701-PRI_CT-Pad1)") is not None:
    raise SystemExit("board is already R0D")
tracks = [t for t in b.GetTracks() if t.Type() == pcbnew.PCB_TRACE_T and t.GetLayer() == pcbnew.F_Cu]
remove, add = [], []


def near(p, q):
    return abs(p.x - q.x) <= TOL and abs(p.y - q.y) <= TOL


def drop(net, a, c):
    """Queue exactly one existing F.Cu track for removal; stop if the board is not as expected."""
    hits = [t for t in tracks if t.GetNetname() == net
            and ((near(t.GetStart(), a) and near(t.GetEnd(), c)) or (near(t.GetStart(), c) and near(t.GetEnd(), a)))]
    if len(hits) != 1:
        raise SystemExit("%d tracks found on %s, expected 1" % (len(hits), net))
    remove.append(hits[0])


def draw(net, points, w, layer=pcbnew.F_Cu):
    for a, c in zip(points, points[1:]):
        t = pcbnew.PCB_TRACK(b)
        t.SetStart(a)
        t.SetEnd(c)
        t.SetWidth(MM(w))
        t.SetLayer(layer)
        t.SetNet(b.FindNet(net))
        add.append(t)


def new_net(name):
    net = pcbnew.NETINFO_ITEM(b, name)
    b.Add(net)
    return net


for p in range(1, 7):
    base = 700 + 100 * ((p - 1) // 2)
    j = (p - 1) % 2
    ref, xp = "T%d" % (base + 1 + j), D.PORT_X[p - 1]
    ip, cp = "/ISO%d_IP" % p, "/ISO%dC_P" % p
    fp = b.FindFootprintByReference(ref)
    pads = {q.GetNumber(): q for q in fp.Pads()}
    have = {n: q.GetNetname() for n, q in pads.items()}
    if (have["1"], have["3"], have["4"], have["6"]) != (ip, "/ISO%d_IM" % p, "/ISO%dC_N" % p, cp):
        raise SystemExit("%s is not wired as in R0C: %s" % (ref, have))

    # chip side: R0C ran R -> 45 degrees out -> up -> pad 1
    r = b.FindFootprintByReference("R%d" % (base + 3 + j)).FindPadByNumber("1")
    if r.GetNetname() != ip:
        raise SystemExit("unexpected resistor net on " + ref)
    r = pcbnew.VECTOR2I(r.GetPosition())
    pos = {n: pcbnew.VECTOR2I(q.GetPosition()) for n, q in pads.items()}
    k1, k2 = G.pt(xp - 2.54, 28.9225), G.pt(xp - 2.54, 26.35)
    drop(ip, r, k1)
    drop(ip, k1, k2)
    drop(ip, k2, pos["1"])
    # cable side: R0C ran pad 6 -> jog -> + terminal
    t1 = G.pt(xp - 2.54, D.ISO_T_Y - 5.46)
    drop(cp, pos["6"], t1)
    drop(cp, t1, G.pt(xp - 2.54, D.TERM_Y))

    pads["1"].SetNet(new_net("unconnected-(%s-PRI_CT-Pad1)" % ref))
    pads["2"].SetNet(b.FindNet(ip))
    pads["5"].SetNet(b.FindNet(cp))
    pads["6"].SetNet(new_net("unconnected-(%s-SEC_CT-Pad6)" % ref))

    # IP: straight up from the resistor, one 45 degree crossing, straight into pin 2.
    y = r.y - MM(2.1)
    dx = pos["2"].x - r.x
    draw(ip, [r, pcbnew.VECTOR2I(r.x, y), pcbnew.VECTOR2I(pos["2"].x, y - dx), pos["2"]], 0.2)
    # IM: down from the via column, 45 degree jog, straight into pin 3 (was one slanted stub).
    im, m1, m2 = "/ISO%d_IM" % p, G.pt(xp + 2.54, 28.9225), G.pt(xp + 2.54, 26.35)
    drop(im, m1, m2)
    drop(im, m2, pos["3"])
    y = pos["3"].y + MM(1.3)
    draw(im, [m1, pcbnew.VECTOR2I(m1.x, y + pos["3"].x - m1.x), pcbnew.VECTOR2I(pos["3"].x, y), pos["3"]], 0.2)
    draw(cp, [G.pt(*q) for q in G.cable_paths(p, xp)[cp]], 0.8)

# ISO6_IM on In2.Cu: one level run and one diagonal instead of six short jogs.
wiggle = [t for t in b.GetTracks() if t.Type() == pcbnew.PCB_TRACE_T
          and t.GetNetname() == "/ISO6_IM" and t.GetLayer() == pcbnew.In2_Cu]
if len(wiggle) != 8:
    raise SystemExit("ISO6_IM is not routed as in R0C")
remove += wiggle
vias = sorted((pcbnew.VECTOR2I(t.GetPosition()) for t in b.GetTracks()
               if t.Type() == pcbnew.PCB_VIA_T and t.GetNetname() == "/ISO6_IM"), key=lambda v: v.x)
v0, v1 = vias
draw("/ISO6_IM", [v0, pcbnew.VECTOR2I(v1.x - (v0.y - v1.y), v0.y), v1], 0.2, pcbnew.In2_Cu)

# INTR: drop the tracks and vias and open both ends of each line.
names = {p["ref"]: G.symbol_pin_names(p["sym"]) for p in D.parts}
intr = {"/ISO_INT%d" % p for p in range(1, 7)}
opened = 0
for fp in b.GetFootprints():
    for pad in fp.Pads():
        if pad.GetNetname() in intr:
            num = pad.GetNumber()
            pad.SetNet(new_net(G.unconnected_name(fp.GetReference(), names[fp.GetReference()][num], num)))
            opened += 1
if opened != 12:
    raise SystemExit("%d INTR pads found, expected 12" % opened)
remove += [t for t in b.GetTracks() if t.GetNetname() in intr]

for t in remove:
    b.Delete(t)
for t in add:
    b.Add(t)

print("squared up", route45.square(b), "odd-angle tracks; cut bends, no room:", route45.chamfer(b))

val, mpn, mfr, lcsc, lib, fpn, asm = D.PARTS["TERM2P"]
for k in range(1, 4):
    for j in (1, 2):
        term = b.FindFootprintByReference("J%d" % (600 + 100 * k + j))
        term.SetField("MPN", mpn)
        term.SetField("JLCPCB Part #", lcsc)

for d in b.GetDrawings():
    if d.GetClass() == "PCB_TEXT" and d.GetText().startswith(D.PROJECT + " R0"):
        d.SetText("%s %s  %s" % (D.PROJECT, D.REV, D.DATE))
tb = b.GetTitleBlock()
tb.SetRevision(D.REV)
tb.SetDate(D.DATE)
pcbnew.ZONE_FILLER(b).Fill(b.Zones())
pcbnew.SaveBoard(PCB, b)
print("R0D fix applied to", PCB)
