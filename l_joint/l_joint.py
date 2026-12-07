"""90-degree L joint connecting two Ø3 shafts (per l_joint/draw.jpg), build123d.

Front view (XZ plane): 20 x 20 L made of a Ø9 bent pipe (smooth elbow).
  - vertical arm  : X 0..9,  Z 0..20, blind bore from the bottom face (axis X=4.5)
  - horizontal arm: X 0..20, Z 11..20, blind bore from the right face (axis Z=15.5)
Origin: outer bottom-left corner of the front view, part centered in Y.

Bore Ø2.8 for a Ø3 shaft = press fit (typical for 3D printing; adjust BORE_D).

Boss: small Ø4.2 x 2 cylinder on the right face around the horizontal bore. It
bears only on the inner race of the encoder-mount bearing (axial retention) and
keeps the square arm 0.5 mm clear of the housing. The bore runs through it.

Joints (connect a shaft's "bottom" joint to them):
  "bore_v" - bottom of the vertical bore, pointing into the bore (+Z)
  "bore_h" - bottom of the horizontal bore, pointing into the bore (-X)
  "boss_face" - center of the boss end face, pointing outward (+X)
"""
from build123d import *

from bd_materials import metals, plastics, finishes

MATERIAL = plastics.pla(color="#e07020")

SIZE = 20.0                  # overall height and width of the L
ARM = 9.0                    # arm cross-section (square) and part depth
BORE_D = 2.8
BORE_DEPTH = SIZE - ARM      # 11: each bore stops at the other arm (from the arm face)
BOSS_D = 4.2                 # < bearing inner-race OD (~4.4), > Ø3 shaft
BOSS_L = 2.0
BEND_R = 5.0                 # elbow centerline radius (outer bend still touches X=0 / Z=20)


def make_l_joint(size=SIZE, arm=ARM, bore_d=BORE_D, bore_depth=BORE_DEPTH,
                 boss_d=BOSS_D, boss_l=BOSS_L):
    # pipe-like elbow: Ø`arm` circle swept along the two bore axes with a bend
    path = FilletPolyline(
        (arm / 2, 0, 0), (arm / 2, 0, size - arm / 2), (size, 0, size - arm / 2),
        radius=BEND_R,
    )
    with BuildPart() as p:
        with BuildSketch(Plane(origin=(arm / 2, 0, 0))):
            Circle(arm / 2)
        sweep(path=path)
        # bearing-retaining boss on the right face
        if boss_l > 0:
            with Locations(Location((size, 0, size - arm / 2), (0, 90, 0))):
                Cylinder(boss_d / 2, boss_l, align=(Align.CENTER, Align.CENTER, Align.MIN))
        # vertical bore from the bottom face
        with Locations(Location((arm / 2, 0, 0))):
            Cylinder(bore_d / 2, bore_depth, align=(Align.CENTER, Align.CENTER, Align.MIN), mode=Mode.SUBTRACT)
        # horizontal bore from the boss face
        with Locations(Location((size + boss_l, 0, size - arm / 2), (0, -90, 0))):
            Cylinder(bore_d / 2, bore_depth + boss_l, align=(Align.CENTER, Align.CENTER, Align.MIN), mode=Mode.SUBTRACT)
    part = p.part
    part.label = "l_joint"
    part.material = MATERIAL
    RigidJoint("bore_v", part, Location((arm / 2, 0, bore_depth)))
    RigidJoint("bore_h", part, Location((size - bore_depth, 0, size - arm / 2), (0, -90, 0)))
    RigidJoint("boss_face", part, Location((size + boss_l, 0, size - arm / 2), (0, 90, 0)))
    return part


if __name__ == "__main__":
    import sys, os
    lj = make_l_joint()
    export_step(lj, "l_joint.step")
    bb = lj.bounding_box()
    print("bbox", bb.size, bb.min, bb.max, "volume %.1f" % lj.volume, "joints", list(lj.joints))

    if "--show" in sys.argv:
        sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "shaft"))
        from shaft import make_shaft
        from ocp_viewer import show, set_port
        # demo: two 40 mm shafts pressed into the joint
        s1, s2 = make_shaft(40), make_shaft(40)
        lj.joints["bore_v"].connect_to(s1.joints["bottom"])
        lj.joints["bore_h"].connect_to(s2.joints["bottom"])
        for s in (s1, s2):
            s.color = Color("#c8ccd0", 0.6)
        set_port(3939)
        show(lj, s1, s2, names=["l_joint", "shaft_v", "shaft_h"])
