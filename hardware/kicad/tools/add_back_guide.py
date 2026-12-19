"""Write the quick-start guide on the back silkscreen of the Nano R4 board.

Run with KiCad's own Python, from the repository root, then restore the project file that
pcbnew rewrites:

    "%LOCALAPPDATA%\\Programs\\KiCad\\10.0\\bin\\python.exe" hardware/kicad/tools/add_back_guide.py
    git checkout -- hardware/kicad/CAN_isoSPI_adapter.kicad_pro

It refuses to run on a board that already has the guide: to change the text, restore the board
without it (for example from git) and run it again. Coordinates are board (top-view) millimetres.
Seen from the back the board is mirrored, so a block's left edge in back view is its largest
top-view X. Each block is checked against its free area; DRC checks silk against pads and edges.
"""
import os

import pcbnew

BOARD = os.path.join(os.path.dirname(__file__), '..', 'CAN_isoSPI_adapter.kicad_pcb')
TAG = 'back-guide'  # every text made here belongs to a group of this name

# (left edge in back view = max top-view X, top Y, free area (x0, y0, x1, y1), lines)
# Each line is (text, height mm, stroke mm).
T, H, B = (1.4, 0.22), (1.1, 0.17), (1.0, 0.15)
BLOCKS = [
    # Bottom strip, below the Nano sockets.
    (124.6, 95.3, (63.5, 94.5, 124.8, 115.4), [
        ('QUICK START', *T),
        ('1  Load the adapter firmware onto an Arduino Nano R4.', *H),
        ('2  Plug the Nano into the two sockets, USB-C at the board', *H),
        ('    edge, every pin in. Never plug it in shifted by a pin.', *H),
        ('3  Wire CAN and isoSPI (notes above), set the 120R switch.', *H),
        ('4  Plug the Nano USB-C into the PC. USB powers everything.', *H),
        ('5  Mount on M3 standoffs. Hole next to AUX: NYLON ONLY.', *H),
        ('!  isoSPI wires can carry battery HIGH VOLTAGE.', *H),
        ('    Unplug the pack before touching any terminal.', *H),
    ]),
    # Beside the CAN terminal (top-view left side; right side in back view).
    (88.0, 66.0, (69.0, 65.5, 88.3, 93.5), [
        ('CAN', *T),
        ('3-pin terminal, top', *B),
        ('to bottom: H, L, GND', *B),
        ('GND = isolated CAN', *B),
        ('ground, not USB GND', *B),
        ('120R switch:', *B),
        ('bus end  -> 120R', *B),
        ('mid-bus -> OFF', *B),
        ('Up to 1 Mbit/s,', *B),
        ('low-voltage CAN only', *B),
    ]),
    # Beside the isoSPI terminals (top-view right side; left side in back view).
    (124.0, 66.0, (107.5, 65.5, 124.3, 93.5), [
        ('isoSPI', *T),
        ('Upper terminal: MAIN', *B),
        ('Lower terminal: AUX', *B),
        ('Top pin +, bottom -', *B),
        ('+ to +, - to -', *B),
        ('Twisted pair only', *B),
        ('Pairs float: never', *B),
        ('connect to any GND', *B),
    ]),
]
# Pin labels beside the terminal pads: (text, anchor x, y). CAN labels sit to the back-view
# left of J3's pads; isoSPI labels to the back-view right of J4/J5's pads.
PIN_LABELS = [
    ('H', 63.2, 70.0), ('L', 63.2, 75.08), ('GND', 63.2, 80.16),
    ('+', 129.2, 79.46), ('MAIN', 129.2, 82.0), ('-', 129.2, 84.54),
    ('+', 129.2, 97.46), ('AUX', 129.2, 100.0), ('-', 129.2, 102.54),
]


def text(board, s, x, y, h, w, align):
    t = pcbnew.PCB_TEXT(board)
    t.SetText(s)
    t.SetLayer(pcbnew.B_SilkS)
    t.SetMirrored(True)
    t.SetTextSize(pcbnew.VECTOR2I(pcbnew.FromMM(h), pcbnew.FromMM(h)))
    t.SetTextThickness(pcbnew.FromMM(w))
    t.SetHorizJustify(align)
    t.SetVertJustify(pcbnew.GR_TEXT_V_ALIGN_TOP)
    t.SetPosition(pcbnew.VECTOR2I(pcbnew.FromMM(x), pcbnew.FromMM(y)))
    board.Add(t)
    return t


def bbox_mm(t):
    bb = t.GetBoundingBox()
    return [pcbnew.ToMM(v) for v in (bb.GetX(), bb.GetY(), bb.GetRight(), bb.GetBottom())]


def main():
    board = pcbnew.LoadBoard(BOARD)
    if any(g.GetName() == TAG for g in board.Groups()):
        raise SystemExit(f'The board already has the "{TAG}" group; restore it without the guide first.')
    group = pcbnew.PCB_GROUP(board)
    group.SetName(TAG)
    board.Add(group)

    for left, top, (x0, y0, x1, y1), lines in BLOCKS:
        y = top
        for s, h, w in lines:
            # Mirrored text with left alignment runs toward smaller top-view X.
            t = text(board, s, left, y, h, w, pcbnew.GR_TEXT_H_ALIGN_LEFT)
            bx0, by0, bx1, by1 = bbox_mm(t)
            assert x0 <= bx0 and bx1 <= x1 and y0 <= by0 and by1 <= y1, (s, (bx0, by0, bx1, by1))
            group.AddItem(t)
            y += h * 1.62
    for s, x, y in PIN_LABELS:
        align = pcbnew.GR_TEXT_H_ALIGN_RIGHT if x < 100 else pcbnew.GR_TEXT_H_ALIGN_LEFT
        t = text(board, s, x, y, *B, align)
        t.SetVertJustify(pcbnew.GR_TEXT_V_ALIGN_CENTER)
        group.AddItem(t)
    group.SetLocked(True)
    pcbnew.SaveBoard(BOARD, board)
    print(f'{len(group.GetItems())} texts on B.Silkscreen')


if __name__ == '__main__':
    main()
