"""Deep-groove ball bearing (default 3 x 8 x 3.5 mm, measured), build123d.

Origin: bearing center, axis along Z, faces at Z = +/- WIDTH/2.
Joint "center" at the origin (axis = Z).
"""
from build123d import *

from bd_materials import metals, plastics, finishes

MATERIAL = metals.alloy_steel(metals.AlloySteel.G52100_HARDENED_LOW_TEMPERED)   # rings
SHIELD_MATERIAL = metals.stainless()                                            # ZZ shields

BORE = 3.0
OD = 10.0
WIDTH = 3.5


def make_bearing(bore=BORE, od=OD, width=WIDTH):
    t = (od - bore) / 2
    r_in_out = bore / 2 + 0.28 * t       # inner ring outer radius
    r_out_in = od / 2 - 0.28 * t         # outer ring inner radius

    def ring(r_o, r_i, w):
        r = Cylinder(r_o, w) - Cylinder(r_i, w)
        return chamfer(r.edges().filter_by(GeomType.CIRCLE), min(0.15, (r_o - r_i) / 4))

    outer = ring(od / 2, r_out_in, width)
    inner = ring(r_in_out, bore / 2, width)
    shield = Cylinder(r_out_in, width - 0.4) - Cylinder(r_in_out + 0.1, width - 0.4)
    outer.label, outer.material = "outer_ring", MATERIAL
    inner.label, inner.material = "inner_ring", MATERIAL
    shield.label, shield.material = "shields", SHIELD_MATERIAL
    b = Compound(children=[outer, inner, shield], label=f"bearing_{bore:g}x{od:g}x{width:g}", material=MATERIAL)
    RigidJoint("center", b, Location())
    return b


if __name__ == "__main__":
    import sys
    b = make_bearing()
    export_step(b, "bearing_3x10x3.5.step")
    print(b.label, "bbox", b.bounding_box().size)
    if "--show" in sys.argv:
        from ocp_viewer import show, set_port
        set_port(3939)
        show(b)
