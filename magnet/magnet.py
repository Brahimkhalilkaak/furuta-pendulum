"""Diametric magnet for the AS5600 (default Ø6 x 2.5 mm), build123d.

Origin: center of the back face, axis +Z toward the sensor (front face at Z = T).
Shown as two half-cylinders (N red / S blue) for the diametric magnetization.
Joint "back" at the origin (sits on the magnet holder's "magnet_seat").
"""
from build123d import *

from bd_materials import metals, plastics, finishes

MATERIAL = metals.custom_metal("NdFeB N35", 7500, family="steel", finish=finishes.nickel_plate())

D, T = 6.0, 2.5


def make_magnet(d=D, t=T):
    full = Cylinder(d / 2, t, align=(Align.CENTER, Align.CENTER, Align.MIN))
    half = Pos(0, d / 2, 0) * Box(d, d, t, align=(Align.CENTER, Align.CENTER, Align.MIN))
    n, s = full & half, full - half
    n.label, n.material = "N", MATERIAL
    s.label, s.material = "S", MATERIAL
    m = Compound(children=[n, s], label=f"magnet_D{d:g}x{t:g}", material=MATERIAL)
    RigidJoint("back", m, Location())
    return m


if __name__ == "__main__":
    import sys
    m = make_magnet()
    export_step(m, "magnet_D6x2.5.step")
    print(m.label, "bbox", m.bounding_box().size)
    if "--show" in sys.argv:
        from ocp_viewer import show, set_port
        set_port(3939)
        show(m)
