"""M3 hex socket head cap screw (ISO 4762 / DIN 912), build123d.

Origin: under-head bearing face center. Head toward +Z, shank toward -Z.
Joint "seat" at the origin; its +Z points out of the head (shank goes -Z).
Threads are cosmetic grooves (no helix).
"""
from build123d import *

from bd_materials import metals, plastics, finishes

MATERIAL = metals.alloy_steel(finish=finishes.black_oxide())   # class 12.9, black oxide

D = 3.0
HEAD_D, HEAD_H = 5.5, 3.0
SOCKET_AF, SOCKET_DEPTH = 2.5, 1.3
PITCH = 0.5


def make_screw(length=8.0, d=D):
    head = Cylinder(HEAD_D / 2, HEAD_H, align=(Align.CENTER, Align.CENTER, Align.MIN))
    head = fillet(head.edges().group_by(Axis.Z)[-1], 0.3)
    hex_ = Pos(0, 0, HEAD_H - SOCKET_DEPTH) * extrude(
        RegularPolygon(SOCKET_AF / 2, 6, major_radius=False), SOCKET_DEPTH
    )
    head -= hex_
    shank = Cylinder(d / 2, length, align=(Align.CENTER, Align.CENTER, Align.MAX))
    shank = chamfer(shank.edges().group_by(Axis.Z)[0], 0.3)
    # cosmetic thread grooves over the threaded part (full length for short screws)
    z = -1.0
    while z > -length + 0.5:
        shank -= Pos(0, 0, z) * (Cylinder(d / 2 + 0.5, 0.18) - Cylinder(d / 2 - 0.15, 0.18))
        z -= PITCH
    screw = head + shank
    screw.label = f"M3x{length:g}"
    screw.material = MATERIAL
    RigidJoint("seat", screw, Location())
    return screw


if __name__ == "__main__":
    import sys
    s = make_screw(8)
    export_step(s, "m3x8_shcs.step")
    print(s.label, "bbox", s.bounding_box().size, "volume %.1f" % s.volume)
    if "--show" in sys.argv:
        from ocp_viewer import show, set_port
        set_port(3939)
        show(s)
