"""Decathlon 0.5 kg cast-iron weight plate (ballast, Ø28 mm bore), build123d.

Dimensions (from ref1/ref2 + 28 mm bore):
outer diameter Ø100 mm, center bore Ø28 mm, overall thickness 13.0 mm,
raised outer rim and hub collar with symmetric recessed webs on both faces,
raised cast lettering ("0.5 / KG", "1.1 / LB", "DECATHLON").

Origin: center of the bottom face (Z = 0), bore axis along +Z, top at Z = THICKNESS.
Joints: "bottom" (Z = 0), "center" (Z = THICKNESS/2), "top" (Z = THICKNESS).
"""
import os
import sys

from build123d import *
from bd_materials import finishes, metals

# ---------------- key dimensions (mm) ----------------
OD = 100.0
BORE_D = 28.0
THICKNESS = 13.0
RIM_W = 6.5                            # outer raised rim radial width
HUB_W = 4.5                            # inner collar radial width
RECESS_D = 2.65                        # recess depth on each face (tuned for ~500 g)
TEXT_H = 1.0                           # raised lettering height above web

COLOR = "#222222"
MATERIAL = metals.custom_metal(
    "Cast iron (GG25)", 7200, family="steel", finish=finishes.black_oxide()
)


def _profile_plate():
    """Symmetric revolved cast-iron weight plate profile in the XZ plane."""
    r_in = BORE_D / 2
    r_hub = r_in + HUB_W
    r_rim = OD / 2 - RIM_W
    r_out = OD / 2
    z0, z1 = 0.0, THICKNESS
    zm_lo, zm_hi = RECESS_D, THICKNESS - RECESS_D
    draft = 1.2                        # cast draft slope on recess walls

    pts = [
        (r_in, z0),
        (r_hub, z0),
        (r_hub + draft, zm_lo),
        (r_rim - draft, zm_lo),
        (r_rim, z0),
        (r_out, z0),
        (r_out, z1),
        (r_rim, z1),
        (r_rim - draft, zm_hi),
        (r_hub + draft, zm_hi),
        (r_hub, z1),
        (r_in, z1),
    ]
    with BuildSketch(Plane.XZ) as sk:
        with BuildLine():
            Polyline(*pts, close=True)
        make_face()
        fillet(sk.vertices(), 1.2)
    return revolve(sk.sketch, Axis.Z)


def _embossed_text(z_web):
    """Raised cast lettering on the top recessed web."""
    items = [
        Pos(-30.5, 2.5, z_web) * extrude(Text("0.5", 9.5, font_style=FontStyle.BOLD), TEXT_H),
        Pos(-30.5, -6.5, z_web) * extrude(Text("KG", 7.2, font_style=FontStyle.BOLD), TEXT_H),
        Pos(30.5, 2.5, z_web) * extrude(Text("1.1", 9.5, font_style=FontStyle.BOLD), TEXT_H),
        Pos(30.5, -6.5, z_web) * extrude(Text("LB", 7.2, font_style=FontStyle.BOLD), TEXT_H),
        Pos(0.0, -28.0, z_web) * extrude(Text("DECATHLON", 4.6, font_style=FontStyle.BOLD), TEXT_H),
    ]
    return items


def make_ballast():
    plate = _profile_plate()
    letters = _embossed_text(THICKNESS - RECESS_D - 0.1)
    part = plate + letters
    part.label = f"ballast_0.5kg_D{OD:g}_B{BORE_D:g}"
    part.material = MATERIAL
    part.color = Color(COLOR)
    RigidJoint("bottom", part, Location())
    RigidJoint("center", part, Location((0, 0, THICKNESS / 2)))
    RigidJoint("top", part, Location((0, 0, THICKNESS)))
    return part


if __name__ == "__main__":
    here = os.path.dirname(os.path.abspath(__file__))
    b = make_ballast()
    export_step(b, os.path.join(here, f"{b.label}.step"))
    bb = b.bounding_box()
    print(b.label, "bbox", bb.size, "mass", f"{b.compute_mass():.1f} g")
    if "--show" in sys.argv:
        from ocp_viewer import set_port, show
        set_port(3939)
        show(b)
