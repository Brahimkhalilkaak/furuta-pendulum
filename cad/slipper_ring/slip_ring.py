"""Capsule slip ring SRC-22-06A (GOCO, 6 circuits, 2 A), build123d.

Dimensions from the datasheet drawing (ref images in this folder):
body Ø22 x 19 overall, flange Ø44.5 x 2.3 with 3x Ø5.2 holes on PCD Ø34.9,
flange 5 from the rotor-side end, rotor tube Ø7.8 protruding 9.

Origin: axis centre on the flange's stator-side face (the mounting face).
+Z = rotor side (rotor tube end at Z = 14), -Z = stator body (end at Z = -14).
Children: stator (body + flange), rotor, label, rotor_wires, stator_wires.
Joints: "mount" (flange stator face, Z=0), "flange_top" (Z=2.3), "rotor_end" (Z=14).
"""
from build123d import *

from bd_materials import metals, plastics

MATERIAL = plastics.abs_(color=Color(0.06, 0.06, 0.06))
LABEL_MATERIAL = metals.aluminum()
WIRE_MATERIAL = plastics.custom_plastic("PVC insulated copper wire", 2500, family="PVC")

BODY_D, BODY_L = 22.0, 19.0             # overall stator length incl. rotor-side boss
FLANGE_D, FLANGE_T = 44.5, 2.3
FLANGE_FROM_ROTOR_END = 5.0             # rotor-side body end -> flange stator face
HOLE_D, HOLE_PCD, HOLE_ANGLES = 5.2, 34.9, (60, 180, 300)
ROTOR_D, ROTOR_L = 7.8, 9.0
WIRE_D = 1.0                            # AWG26 insulation
WIRE_COLORS = ["red", "black", "yellow", "green", "orange", "brown"]

Z_ROTOR_SIDE = FLANGE_FROM_ROTOR_END                    # 5: boss end face
Z_STATOR_END = -(BODY_L - FLANGE_FROM_ROTOR_END)        # -14
Z_ROTOR_END = Z_ROTOR_SIDE + ROTOR_L                    # 14


def _stator():
    body = Pos(0, 0, Z_STATOR_END) * Cylinder(BODY_D / 2, BODY_L, align=(Align.CENTER, Align.CENTER, Align.MIN))
    body = fillet(body.edges().group_by(Axis.Z)[0], 0.6)
    flange = Cylinder(FLANGE_D / 2, FLANGE_T, align=(Align.CENTER, Align.CENTER, Align.MIN))
    flange = fillet(flange.edges().filter_by(GeomType.CIRCLE).group_by(Axis.Z)[-1], 0.4)
    holes = [Pos(*Vector(HOLE_PCD / 2, 0).rotate(Axis.Z, a)) * Cylinder(HOLE_D / 2, 20) for a in HOLE_ANGLES]
    s = body + flange - holes
    s.label = "stator"
    s.material = MATERIAL
    return s


def _rotor():
    r = Pos(0, 0, Z_ROTOR_SIDE) * Cylinder(ROTOR_D / 2, ROTOR_L, align=(Align.CENTER, Align.CENTER, Align.MIN))
    r = chamfer(r.edges().group_by(Axis.Z)[-1], 0.3)
    r.label = "rotor"
    r.material = MATERIAL
    return r


def _label():
    """Silver sticker wrapped around the stator body below the flange."""
    z0, h = Z_STATOR_END + 2.0, 10.0
    band = Pos(0, 0, z0) * (Cylinder(BODY_D / 2 + 0.05, h, align=(Align.CENTER, Align.CENTER, Align.MIN))
                            - Cylinder(BODY_D / 2, h, align=(Align.CENTER, Align.CENTER, Align.MIN)))
    band.label = "label"
    band.material = LABEL_MATERIAL
    return band


def _wire(p, direction, length, color):
    w = Location(p) * Cylinder(WIRE_D / 2, length, align=(Align.CENTER, Align.CENTER, Align.MIN),
                                rotation=(180, 0, 0) if direction < 0 else (0, 0, 0))
    w.material = WIRE_MATERIAL
    w.color = Color(color)
    return w


def _wires(length):
    rot = []
    for i, c in enumerate(WIRE_COLORS):                  # ring of 6 inside the rotor tube end
        p = Vector(1.15, 0).rotate(Axis.Z, 60 * i)
        w = _wire((p.X, p.Y, Z_ROTOR_END), +1, length, c)
        w.label = f"rotor_{c}"
        rot.append(w)
    sta = []
    for i, c in enumerate(WIRE_COLORS):                  # two rows of 3 out of the stator end face
        x, y = (i % 3 - 1) * 1.2, 7.4 if i < 3 else -7.4
        w = _wire((x, y, Z_STATOR_END), -1, length, c)
        w.label = f"stator_{c}"
        sta.append(w)
    return (Compound(children=rot, label="rotor_wires", material=WIRE_MATERIAL),
            Compound(children=sta, label="stator_wires", material=WIRE_MATERIAL))


def make_slip_ring(with_wires=True, wire_length=30.0):
    """with_wires: short straight wire stubs (real leads are ~250 mm)."""
    children = [_stator(), _rotor(), _label()]
    if with_wires:
        children += list(_wires(wire_length))
    sr = Compound(children=children, label="slip_ring_SRC-22-06A", material=MATERIAL)
    RigidJoint("mount", sr, Location())
    RigidJoint("flange_top", sr, Location((0, 0, FLANGE_T)))
    RigidJoint("rotor_end", sr, Location((0, 0, Z_ROTOR_END)))
    return sr


if __name__ == "__main__":
    import os
    import sys
    sr = make_slip_ring()
    export_step(sr, os.path.join(os.path.dirname(os.path.abspath(__file__)), "slip_ring_SRC-22-06A.step"))
    bb = sr.bounding_box()
    print(sr.label, "bbox", bb.size, "z", bb.min.Z, "..", bb.max.Z)
    for c in sr.children:
        print(f"  {c.label:14s} {c.mass():7.2f} g")
    print(f"  {'TOTAL':14s} {sr.mass():7.2f} g")
    if "--show" in sys.argv:
        from ocp_viewer import show, set_port
        set_port(3939)
        show(sr)
