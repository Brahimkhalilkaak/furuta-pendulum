"""Double-sided FR4 prototype PCB (5x7 cm, 2.54 mm pitch), modeled with build123d.

Standard 50 x 70 x 1.6 mm green double-sided perfboard with 18 x 24 plated
through-holes (Ø1.0 mm on 2.54 mm pitch, Ø1.8 mm silver HASL pads on both sides),
4x Ø2.0 mm corner mounting holes (46 x 66 mm pitch), oval edge solder pads along
the short edges, and coordinate silkscreen (01..18, A..X, 5cm*7cm).

Origin: board center, PCB bottom at Z=0, top face at Z=PCB_T.
"""
import os
import sys

from build123d import *
from bd_materials import finishes, metals, plastics, resins

# ---------------- key dimensions (mm) ----------------
PCB_X, PCB_Y, PCB_T = 50.0, 70.0, 1.6
PITCH = 2.54
COLS, ROWS = 18, 24                    # 43.18 x 58.42 mm hole span

HOLE_D = 1.0                           # grid through-hole diameter
PAD_D = 1.8                            # round HASL pad OD
PAD_T = 0.035

MOUNT_INSET = 2.0                      # corner mounting hole center from edges
MOUNT_HOLE_D = 2.0
MOUNT_PAD_D = 3.4

EDGE_PAD_W = 1.7                       # oval edge solder pads along +/-Y edges
EDGE_PAD_L = 3.2
EDGE_PAD_INSET = 2.0                   # center distance from +/-Y edges

COLORS = {
    "pcb": "#168f48",
    "pads": "#d8dce0",
    "silk": "#e8f2ea",
}

_TIN = finishes.tin_plate()
MATERIALS = {
    "pcb": plastics.fr4(color=COLORS["pcb"]),
    "pads": metals.copper(finish=_TIN),                                      # HASL tin-plated copper
    "silk": resins.custom_resin("Epoxy ink", 1500, color=COLORS["silk"]),
}
MATERIAL = MATERIALS["pcb"]


def _grid_coords(cols, rows, pitch):
    xs = [(i - (cols - 1) / 2) * pitch for i in range(cols)]
    ys = [(j - (rows - 1) / 2) * pitch for j in range(rows)]
    return xs, ys


def mount_hole_positions(width=PCB_X, length=PCB_Y, inset=MOUNT_INSET):
    hx, hy = width / 2 - inset, length / 2 - inset
    return [(-hx, hy), (hx, hy), (-hx, -hy), (hx, -hy)]


def make_pcb(width=PCB_X, length=PCB_Y, thickness=PCB_T, cols=COLS, rows=ROWS):
    with BuildSketch() as sk:
        Rectangle(width, length)
        with GridLocations(PITCH, PITCH, cols, rows):
            Circle(HOLE_D / 2, mode=Mode.SUBTRACT)
        with Locations(*mount_hole_positions(width, length)):
            Circle(MOUNT_HOLE_D / 2, mode=Mode.SUBTRACT)
    return extrude(sk.sketch, thickness)


def make_pads(width=PCB_X, length=PCB_Y, thickness=PCB_T, cols=COLS, rows=ROWS):
    """Double-sided HASL pads: grid rings, corner mount rings, and short-edge oval pads."""
    xs, ys = _grid_coords(cols, rows, PITCH)
    zs = (thickness, -PAD_T)

    with BuildSketch() as r_sk:
        Circle(PAD_D / 2)
        Circle(HOLE_D / 2, mode=Mode.SUBTRACT)
    grid_ring = extrude(r_sk.sketch, PAD_T)

    with BuildSketch() as m_sk:
        Circle(MOUNT_PAD_D / 2)
        Circle(MOUNT_HOLE_D / 2, mode=Mode.SUBTRACT)
    mount_ring = extrude(m_sk.sketch, PAD_T)

    with BuildSketch() as e_sk:
        SlotOverall(EDGE_PAD_L, EDGE_PAD_W, rotation=90)
    edge_pad = extrude(e_sk.sketch, PAD_T)

    solids = []
    for z in zs:
        for x in xs:
            for y in ys:
                solids.append(Pos(x, y, z) * grid_ring)
        for mx, my in mount_hole_positions(width, length):
            solids.append(Pos(mx, my, z) * mount_ring)
        # edge solder pads between corner mounting holes (skip outermost 2 cols on each side)
        ey = length / 2 - EDGE_PAD_INSET
        for x in xs[2:-2]:
            solids.append(Pos(x, ey, z) * edge_pad)
            solids.append(Pos(x, -ey, z) * edge_pad)
    return Compound(solids)


def make_silk(width=PCB_X, length=PCB_Y, thickness=PCB_T, cols=COLS, rows=ROWS):
    """Coordinate markings (01..18, A..X) and board size label on top face."""
    xs, ys = _grid_coords(cols, rows, PITCH)
    t = 0.02
    z = thickness + 0.005
    items = []

    y_top = ys[-1] + 1.55
    y_bot = ys[0] - 1.55
    for idx, x in enumerate(xs, 1):
        lbl = f"{idx:02d}"
        items.append(Pos(x, y_top, z) * extrude(Text(lbl, 0.9), t))
        items.append(Pos(x, y_bot, z) * extrude(Text(lbl, 0.9), t))

    x_right = xs[-1] + 2.1
    for idx, y in enumerate(reversed(ys)):
        ch = chr(ord("A") + idx)
        items.append(Pos(x_right, y, z) * extrude(Text(ch, 1.0), t))

    x_left = xs[0] - 2.3
    size_txt = f"{int(round(width / 10))}cm*{int(round(length / 10))}cm"
    items.append(Pos(x_left, 0, z) * Rot(0, 0, 90) * extrude(Text(size_txt, 1.6), t))
    return Compound(items)


def build(width=PCB_X, length=PCB_Y, thickness=PCB_T, cols=COLS, rows=ROWS):
    raw = {
        "pcb": make_pcb(width, length, thickness, cols, rows),
        "pads": make_pads(width, length, thickness, cols, rows),
        "silk": make_silk(width, length, thickness, cols, rows),
    }
    out = {}
    for k, shape in raw.items():
        c = Compound(shape.solids())
        c.label, c.material = k, MATERIALS[k]
        c.color = Color(COLORS[k])
        out[k] = c
    return out


def make_prototype_board(width=PCB_X, length=PCB_Y, thickness=PCB_T, cols=COLS, rows=ROWS):
    """Build the double-sided prototype PCB as a labeled Compound with joints."""
    parts = build(width, length, thickness, cols, rows)
    label = f"prototype_board_{int(round(width / 10))}x{int(round(length / 10))}cm"
    board = Compound(children=list(parts.values()), label=label)
    RigidJoint("bottom", board, Location())
    RigidJoint("top", board, Location((0, 0, thickness)))
    return board


if __name__ == "__main__":
    here = os.path.dirname(os.path.abspath(__file__))
    board = make_prototype_board()
    export_step(board, os.path.join(here, f"{board.label}.step"))
    bb = board.bounding_box()
    print(board.label, "bbox", bb.size, "min", bb.min, "max", bb.max)
    for c in board.children:
        print(f"  {c.label:8s} {c.mass():7.3f} g")
    print(f"  {'TOTAL':8s} {board.mass():7.3f} g")
    if "--show" in sys.argv:
        from ocp_viewer import set_port, show
        set_port(3939)
        show(board)
