"""Turn the R0E Nano board copy into V2: fix the HM1238NLTP pin map on T1/T2 and re-route.

The HM1238NLTP has its centre taps on pins 1 and 6; the winding ends are 2-3 (chip side)
and 5-4 (cable side). R0E drove the centre taps (IP on pin 1, P on pin 6), so each side
used half a winding and the isoSPI data pulses were too weak (bench result 2026-12-21).

V2: IP -> pin 2, IM -> pin 3, P -> pin 5, N -> pin 4, pins 1 and 6 unconnected.
Only F.Cu tracks at the transformers change. Run once with KiCad's Python from the
repository root:

    "%LOCALAPPDATA%\\Programs\\KiCad\\10.0\\bin\\python.exe" hardware/kicad-V2/tools/make_v2.py
"""
import os

import pcbnew

BOARD = os.path.join(os.path.dirname(__file__), '..', 'CAN_isoSPI_adapter.kicad_pcb')
MM = pcbnew.FromMM
TOL = MM(0.02)
W = MM(0.2)


def pt(x, y):
    return pcbnew.VECTOR2I(MM(x), MM(y))


def near(a, b):
    return abs(a.x - b.x) <= TOL and abs(a.y - b.y) <= TOL


def get_net(board, name):
    net = board.FindNet(name)
    if net is None:
        net = pcbnew.NETINFO_ITEM(board, name)
        board.Add(net)
    return net


def remove_track(board, net, a, b):
    """Queue an F.Cu track for removal; all queued tracks are deleted together in main()."""
    for t in board.v2_tracks:
        if t.GetLayer() != pcbnew.F_Cu or t.GetNetname() != net:
            continue
        s, e = t.GetStart(), t.GetEnd()
        if (near(s, pt(*a)) and near(e, pt(*b))) or (near(s, pt(*b)) and near(e, pt(*a))):
            board.v2_remove.append(t)
            return
    raise SystemExit(f'track not found: {net} {a} -> {b}')


def add_path(board, net, points):
    n = board.FindNet(net)
    for a, b in zip(points, points[1:]):
        t = pcbnew.PCB_TRACK(board)
        t.SetStart(pt(*a))
        t.SetEnd(pt(*b))
        t.SetWidth(W)
        t.SetLayer(pcbnew.F_Cu)
        t.SetNet(n)
        board.v2_add.append(t)


def fix_transformer(board, ref, port, dy):
    """dy = 0 for T1/MAIN, 18 mm for T2/AUX (same footprint and routing, shifted down)."""
    fp = board.FindFootprintByReference(ref)
    pads = {p.GetNumber(): p for p in fp.Pads()}
    ip, im, p, n = (f'/{port}_{s}' for s in ('IP', 'IM', 'P', 'N'))
    pads['1'].SetNet(get_net(board, f'unconnected-({ref}-PRI_CT-Pad1)'))
    pads['2'].SetNet(board.FindNet(ip))
    pads['5'].SetNet(board.FindNet(p))
    pads['6'].SetNet(get_net(board, f'unconnected-({ref}-SEC_CT-Pad6)'))

    y = lambda v: v + dy
    pad1, pad2, pad3 = (114.15, y(78.83)), (114.15, y(82.64)), (114.15, y(85.17))
    pad4, pad5, pad6 = (123.8, y(85.17)), (123.8, y(82.64)), (123.8, y(78.83))
    term_p, term_n = (131.4, y(79.46)), (131.4, y(84.54))

    # Cable side: P leaves pin 5 straight, turns 45 degrees up to the + terminal row.
    remove_track(board, p, (123.5, y(79.5)), (131.4, y(79.5)))
    remove_track(board, p, (123.5, y(79.5)), pad6)
    add_path(board, p, [pad5, (125.66, y(82.64)), (128.84, y(79.46)), term_p])
    # N keeps its row, entering pin 4 with a short 45 degree lead instead of the old jog.
    remove_track(board, n, (123.5, y(84.5)), (131.4, y(84.5)))
    remove_track(board, n, (123.5, y(84.5)), pad4)
    add_path(board, n, [pad4, (124.43, y(84.54)), term_n])

    if port == 'MAIN':
        # IP: R3 -> pin 2, a straight run parallel to IM.
        for a, b in [((109.4, 86.9), (109.4, 81.4)), ((109.4, 81.4), (110.8, 80.0)),
                     ((110.8, 80.0), (110.8, 79.5)), ((110.8, 79.5), pad1)]:
            remove_track(board, ip, a, b)
        add_path(board, ip, [(109.4, 86.9), (109.4, 83.6), (110.36, 82.64), pad2])
        # IM: square entry into pin 3 at the pad's own height.
        remove_track(board, im, (110.8, 87.1), (110.8, 84.5))
        remove_track(board, im, (110.8, 84.5), pad3)
        add_path(board, im, [(110.8, 87.1), (110.8, 85.17), pad3])
    else:
        # IP: from the via beside U1 straight down-right into pin 2.
        remove_track(board, ip, (110.8, y(80.0)), (110.8, y(79.5)))
        remove_track(board, ip, (110.8, y(79.5)), pad1)
        add_path(board, ip, [(112.2, 99.4), (113.44, pad2[1]), pad2])
        # IM already lands on pin 3 and stays as routed in R0E: a level run into pin 3
        # would cross the CS_MAIN via at 112.8,103.3.


def main():
    board = pcbnew.LoadBoard(BOARD)
    if board.FindNet('unconnected-(T1-PRI_CT-Pad1)') is not None:
        raise SystemExit('board is already V2')
    board.v2_tracks = [t for t in board.GetTracks() if t.Type() == pcbnew.PCB_TRACE_T]
    board.v2_remove = []
    board.v2_add = []
    fix_transformer(board, 'T1', 'MAIN', 0.0)
    fix_transformer(board, 'T2', 'AUX', 18.0)
    for t in board.v2_remove:
        board.Delete(t)
    for t in board.v2_add:
        board.Add(t)
    tb = board.GetTitleBlock()
    tb.SetRevision('V2')
    tb.SetDate('2026-12-21')
    pcbnew.ZONE_FILLER(board).Fill(board.Zones())
    board.Save(BOARD)
    print('V2 written:', os.path.abspath(BOARD))


if __name__ == '__main__':
    main()
