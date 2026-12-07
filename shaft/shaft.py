"""Plain cylindrical shaft, modeled with build123d.

Origin: center of the bottom end face, shaft axis along +Z.
Joints "bottom" (Z=0) and "top" (Z=length) are provided for assembly;
both point outward along the shaft axis.

Variants exported: SHAFTS below (diameter, length).
"""
from build123d import *

from bd_materials import metals, plastics, finishes

MATERIAL = metals.stainless()   # Stainless 304, ground Ø3 rod

DIAMETER = 3.0
SHAFTS = [(3.0, 100.0), (3.0, 40.0)]
END_CHAMFER = 0.0            # e.g. 0.3 to break the edges


def make_shaft(length, diameter=DIAMETER, end_chamfer=END_CHAMFER):
    shaft = Cylinder(diameter / 2, length, align=(Align.CENTER, Align.CENTER, Align.MIN))
    if end_chamfer > 0:
        shaft = chamfer(shaft.edges().filter_by(GeomType.CIRCLE), end_chamfer)
    shaft.label = f"shaft_D{diameter:g}x{length:g}"
    shaft.material = MATERIAL
    RigidJoint("bottom", shaft, Location((0, 0, 0), (180, 0, 0)))
    RigidJoint("top", shaft, Location((0, 0, length)))
    return shaft


if __name__ == "__main__":
    import sys
    shafts = []
    for d, l in SHAFTS:
        s = make_shaft(l, d)
        export_step(s, f"{s.label}.step")
        print(s.label, "bbox", s.bounding_box().size, "joints", list(s.joints))
        shafts.append(s)
    if "--show" in sys.argv:
        from ocp_viewer import show, set_port
        set_port(3939)
        # display side by side
        shown = [Pos(i * 10, 0, 0) * s for i, s in enumerate(shafts)]
        show(*shown, names=[s.label for s in shafts])
