"""DC-005 (JDC5.5-F4) 5.5 x 2.1 mm PCB-mount DC barrel power jack, build123d.

Standard DC-005 right-angle barrel jack:
9.0 (X) x 14.4 (Y) x 11.0 (Z) mm black PBT/nylon housing with square front face
and cylindrical-top rear barrel, Ø6.3 mm plug bore, Ø2.0 mm center pin at Z=6.5,
and 3 flat tin-plated brass solder lugs (rear center +, mid sleeve -, side switch)
extending 3.5 mm below the PCB seat.

Origin: centered in X and Y, Z = 0 at the PCB mounting face, +Y toward plug entry.
Joints: "pcb_seat" (Z = 0), "plug_entry" (0, +7.2, 6.5).
"""
import os
import sys

from build123d import *
from bd_materials import finishes, metals, plastics

# ---------------- key dimensions (mm) ----------------
BODY_W = 9.0                           # X
BODY_L = 14.4                          # Y (-7.2 rear .. +7.2 front)
BODY_H = 11.0                          # Z (0 .. 11.0)
FRONT_L = 3.5                          # square front collar thickness
AXIS_Z = 6.5                           # barrel centerline height above PCB

BORE_D = 6.3                           # outer barrel bore (takes 5.5 mm plug)
BORE_DEPTH = 11.5
PIN_D = 2.0                            # center contact pin (for 2.1 mm plug ID)
PIN_TIP_Y = BODY_L / 2 - 2.0           # slightly recessed from front face

PIN_DROP = 3.5                         # lug length below Z = 0
LUG_T = 0.6                            # flat lug thickness
LUG_HOLE_D = 1.1                       # solder eyelet hole

COLORS = {
    "housing": "#1c1c1c",
    "metal": "#cfd3d8",
}

_TIN = finishes.tin_plate()
_NICKEL = finishes.nickel_plate()
MATERIALS = {
    "housing": plastics.nylon(color=COLORS["housing"]),
    "metal": metals.brass(finish=_NICKEL),
}
MATERIAL = MATERIALS["housing"]


def _flat_lug(width, height, thickness, hole=True):
    """Flat vertical solder lug in XZ plane (width along X, height along Z, bottom at Z=0)."""
    r = min(0.7, width / 2 - 0.1)
    with BuildSketch(Plane.XZ) as sk:
        with Locations((0, height / 2)):
            Rectangle(width, height)
        bot_verts = sk.vertices().group_by(Axis.Z)[0]
        fillet(bot_verts, r)
        if hole:
            with Locations((0, 1.4)):
                Circle(LUG_HOLE_D / 2, mode=Mode.SUBTRACT)
    return Pos(0, thickness / 2, 0) * extrude(sk.sketch, thickness)


def make_housing():
    y_front = BODY_L / 2
    y_rear = -BODY_L / 2
    rear_l = BODY_L - FRONT_L

    # square front collar
    front = Pos(0, y_front - FRONT_L / 2, 0) * Box(
        BODY_W, FRONT_L, BODY_H, align=(Align.CENTER, Align.CENTER, Align.MIN)
    )
    front = fillet(front.edges().filter_by(Axis.Y), 0.45)

    # rear rounded-top barrel body (flat base to AXIS_Z + Ø9.0 cylinder on top)
    base = Pos(0, y_rear + rear_l / 2, 0) * Box(
        BODY_W, rear_l, AXIS_Z, align=(Align.CENTER, Align.CENTER, Align.MIN)
    )
    arch = Pos(0, y_rear + rear_l / 2, AXIS_Z) * Rot(90, 0, 0) * Cylinder(
        BODY_W / 2, rear_l, align=(Align.CENTER, Align.CENTER, Align.CENTER)
    )
    body = front + base + arch

    # slight recessed bottom step near the rear (matches JDC5.5-F4 underside)
    step = Pos(0, y_rear + 3.2, 0) * Box(
        BODY_W - 2.6, 5.6, 0.5, align=(Align.CENTER, Align.CENTER, Align.MIN)
    )
    body -= Pos(0, y_rear + 3.2, 0) * Box(
        BODY_W, 5.6, 0.5, align=(Align.CENTER, Align.CENTER, Align.MIN)
    )
    body += step

    # barrel plug bore opening at +Y
    bore = Pos(0, y_front - BORE_DEPTH / 2, AXIS_Z) * Rot(90, 0, 0) * Cylinder(
        BORE_D / 2, BORE_DEPTH + 0.1, align=(Align.CENTER, Align.CENTER, Align.CENTER)
    )
    body -= bore
    return body


def make_metal():
    y_rear = -BODY_L / 2
    parts = []

    # center contact pin (from rear wall forward into bore)
    pin_len = PIN_TIP_Y - y_rear
    pin = Pos(0, y_rear + pin_len / 2, AXIS_Z) * Rot(90, 0, 0) * Cylinder(
        PIN_D / 2, pin_len, align=(Align.CENTER, Align.CENTER, Align.CENTER)
    )
    pin = chamfer(pin.edges().filter_by(GeomType.CIRCLE).group_by(Axis.Y)[-1], 0.25)
    parts.append(pin)

    # rear rivet securing Pin 1 lug
    rivet = Pos(0, y_rear - LUG_T - 0.15, AXIS_Z) * Rot(90, 0, 0) * Cylinder(
        1.5, 0.5, align=(Align.CENTER, Align.CENTER, Align.CENTER)
    )
    parts.append(rivet)

    # Pin 1: rear center-pin lug (+V) at y = -7.2, riveted up to Z = AXIS_Z
    lug1 = Pos(0, y_rear - LUG_T / 2, -PIN_DROP) * _flat_lug(2.8, PIN_DROP + AXIS_Z + 1.4, LUG_T)
    parts.append(lug1)

    # Pin 2: middle sleeve/ground lug (GND) at y = -1.2 (6.0 mm forward of Pin 1)
    lug2 = Pos(0, y_rear + 6.0, -PIN_DROP) * _flat_lug(3.0, PIN_DROP + 1.5, LUG_T)
    parts.append(lug2)

    # Pin 3: side shunt/switch lug at x = +4.8, y = -4.2 (wraps along +X side face)
    lug3 = Pos(BODY_W / 2 + LUG_T / 2, y_rear + 3.0, -PIN_DROP) * Rot(0, 0, 90) * _flat_lug(
        3.0, PIN_DROP + 4.2, LUG_T
    )
    parts.append(lug3)

    return Compound(parts)


def build():
    raw = {
        "housing": make_housing(),
        "metal": make_metal(),
    }
    out = {}
    for k, shape in raw.items():
        c = Compound(shape.solids())
        c.label, c.material = k, MATERIALS[k]
        c.color = Color(COLORS[k])
        out[k] = c
    return out


def make_jack():
    """Build the DC-005 5.5x2.1 mm power jack as a labeled Compound with joints."""
    parts = build()
    jk = Compound(children=list(parts.values()), label="DC_jack_5.5x2.1_DC005")
    RigidJoint("pcb_seat", jk, Location())
    RigidJoint("plug_entry", jk, Location((0, BODY_L / 2, AXIS_Z)))
    return jk


if __name__ == "__main__":
    here = os.path.dirname(os.path.abspath(__file__))
    jk = make_jack()
    export_step(jk, os.path.join(here, f"{jk.label}.step"))
    bb = jk.bounding_box()
    print(jk.label, "bbox", bb.size, "min", bb.min, "max", bb.max)
    for c in jk.children:
        print(f"  {c.label:10s} {c.mass():7.3f} g")
    print(f"  {'TOTAL':10s} {jk.mass():7.3f} g")
    if "--show" in sys.argv:
        from ocp_viewer import set_port, show
        set_port(3939)
        show(jk)
