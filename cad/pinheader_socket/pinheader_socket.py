"""1x20 female pin header socket (2.54 mm pitch) for Raspberry Pi Pico, build123d.

Dimensions from pinheader_socket.jpg (adapted to 20 pins for the Pico):
pitch 2.54 mm (19 * 2.54 = 48.26 mm pin span, 50.80 mm body length),
housing width 2.40 mm, housing height 8.40 mm, downward gold solder tails 3.20 mm.

Origin: centered in X and Y (pin row along Y, matching pico_rpi.py),
Z = 0 at the bottom of the plastic housing (seats directly on the PCB top face),
housing extends to +Z (8.40 mm), solder tails extend to -Z (-3.20 mm).
Joints: "pcb_seat" at Z = 0, "socket_top" at Z = 8.40.
"""
import os
import sys

from build123d import *
from bd_materials import finishes, metals, plastics

# ---------------- key dimensions (mm) ----------------
N_PINS = 20
PITCH = 2.54
BODY_W = 2.40                          # X width (from ref: 2.4 mm)
BODY_H = 8.40                          # Z height (from ref: 8.4 mm)
TAIL_L = 3.20                          # Z tail length below housing (from ref: 3.2 mm)
PIN_W, PIN_T = 0.64, 0.40              # flat stamped tail cross-section
CAVITY_W = 0.95                        # square receptacle opening at top
CAVITY_DEPTH = 6.80

COLORS = {
    "housing": "#1a1a1a",
    "pins": "#d4af37",
}

_GOLD = finishes.gold_plate()
MATERIALS = {
    "housing": plastics.nylon(color=COLORS["housing"]),
    "pins": metals.brass(finish=_GOLD),
}
MATERIAL = MATERIALS["housing"]


def _pin_ys(n_pins=N_PINS, pitch=PITCH):
    return [(i - (n_pins - 1) / 2) * pitch for i in range(n_pins)]


def make_housing(n_pins=N_PINS):
    body_l = n_pins * PITCH
    ys = _pin_ys(n_pins)

    # outer body with top chamfer and 20 square socket cavities
    with BuildSketch() as sk:
        Rectangle(BODY_W, body_l)
        for y in ys:
            with Locations((0, y)):
                Rectangle(CAVITY_W, CAVITY_W, mode=Mode.SUBTRACT)
    upper = Pos(0, 0, BODY_H - CAVITY_DEPTH) * extrude(sk.sketch, CAVITY_DEPTH)
    lower = Pos(0, 0, 0) * Box(BODY_W, body_l, BODY_H - CAVITY_DEPTH, align=(Align.CENTER, Align.CENTER, Align.MIN))
    body = lower + upper

    # subtle chamfer along top outer rim
    top_edges = body.edges().group_by(Axis.Z)[-1]
    outer_top = [e for e in top_edges if abs(e.bounding_box().center().X) > BODY_W / 2 - 0.1
                 or abs(e.bounding_box().center().Y) > body_l / 2 - 0.1]
    if outer_top:
        body = chamfer(outer_top, 0.15)
    return body


def make_pins(n_pins=N_PINS):
    ys = _pin_ys(n_pins)
    # single pin: downward solder tail + internal contact stem inside cavity
    tail = Pos(0, 0, -TAIL_L) * Box(PIN_T, PIN_W, TAIL_L + 1.2, align=(Align.CENTER, Align.CENTER, Align.MIN))
    tail = chamfer(tail.edges().group_by(Axis.Z)[0], 0.12)
    return Compound([Pos(0, y, 0) * tail for y in ys])


def build(n_pins=N_PINS):
    raw = {
        "housing": make_housing(n_pins),
        "pins": make_pins(n_pins),
    }
    out = {}
    for k, shape in raw.items():
        c = Compound(shape.solids())
        c.label, c.material = k, MATERIALS[k]
        c.color = Color(COLORS[k])
        out[k] = c
    return out


def make_pinheader_socket(n_pins=N_PINS):
    """Build the 1xN female pin header socket as a labeled Compound with joints."""
    parts = build(n_pins)
    sock = Compound(children=list(parts.values()), label=f"pinheader_socket_1x{n_pins}")
    RigidJoint("pcb_seat", sock, Location())
    RigidJoint("socket_top", sock, Location((0, 0, BODY_H)))
    return sock


if __name__ == "__main__":
    here = os.path.dirname(os.path.abspath(__file__))
    sock = make_pinheader_socket()
    export_step(sock, os.path.join(here, f"{sock.label}.step"))
    bb = sock.bounding_box()
    print(sock.label, "bbox", bb.size, "min", bb.min, "max", bb.max)
    for c in sock.children:
        print(f"  {c.label:10s} {c.mass():7.3f} g")
    print(f"  {'TOTAL':10s} {sock.mass():7.3f} g")
    if "--show" in sys.argv:
        from ocp_viewer import set_port, show
        set_port(3939)
        show(sock)
