"""Magnet holder (shaft-end disc) for the AS5600 magnet, build123d.

Pressed on the Ø3 shaft end. A small hub bears on the inner race of the
encoder-mount bearing (axial retention, opposite the L-joint boss). The magnet
(separate part, ../magnet) sits flush in the front pocket, facing the chip.

Origin: hub contact face center, axis +Z toward the magnet/chip.
Joints:
  "hub"         - hub contact face (origin), +Z toward the chip
  "shaft"       - bottom of the shaft bore (where the shaft end sits)
  "magnet_seat" - bottom of the magnet pocket (connect the magnet's "back")
"""
import os, sys
from build123d import *

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "magnet"))
import magnet

from bd_materials import metals, plastics, finishes

MATERIAL = plastics.pla(color="#f0f0f0")

DISC_D = 9.0
HUB_D, HUB_L = 4.2, 0.5           # touches only the bearing inner race
SHAFT_BORE_D, SHAFT_BORE_DEPTH = 3.0, 3.0   # measured from the hub face
POCKET_D = magnet.D + 0.1         # magnet pocket (glue / light press)
WEB = 0.5                         # material between shaft bore and magnet pocket
TOTAL_L = SHAFT_BORE_DEPTH + WEB + magnet.T          # hub face -> front face (6.0)
SEAT_Z = TOTAL_L - magnet.T
DISC_T = TOTAL_L - HUB_L


def make_magnet_holder():
    hub = Cylinder(HUB_D / 2, HUB_L, align=(Align.CENTER, Align.CENTER, Align.MIN))
    disc = Pos(0, 0, HUB_L) * Cylinder(DISC_D / 2, DISC_T, align=(Align.CENTER, Align.CENTER, Align.MIN))
    disc = chamfer(disc.edges().group_by(Axis.Z)[-1], 0.4)
    h = hub + disc
    h -= Cylinder(SHAFT_BORE_D / 2, SHAFT_BORE_DEPTH, align=(Align.CENTER, Align.CENTER, Align.MIN))
    h -= Pos(0, 0, SEAT_Z) * Cylinder(POCKET_D / 2, magnet.T, align=(Align.CENTER, Align.CENTER, Align.MIN))
    h.label, h.material = "magnet_holder", MATERIAL
    RigidJoint("hub", h, Location())
    RigidJoint("shaft", h, Location((0, 0, SHAFT_BORE_DEPTH)))
    RigidJoint("magnet_seat", h, Location((0, 0, SEAT_Z)))
    return h


if __name__ == "__main__":
    h = make_magnet_holder()
    export_step(h, "magnet_holder.step")
    print("bbox", h.bounding_box().size, "total length", TOTAL_L, "volume %.1f" % h.volume)
    if "--show" in sys.argv:
        from ocp_viewer import show, set_port
        m = magnet.make_magnet()
        h.joints["magnet_seat"].connect_to(m.joints["back"])
        set_port(3939)
        show(h, m)
