"""Main assembly: encoder mount + 2 bearings + 40 mm axle shaft + magnet holder/magnet
+ AS5600 + 4x M3 screws + L joint (with bearing boss) + 100 mm pendulum shaft.

Frame: axle along X (encoder end at +X), pendulum hangs toward -Z.

Run:  python main_assembly.py            -> exports assembly.step
      python main_assembly.py --show     -> also sends it to the OCP viewer (port 3939)
"""
import os, sys

ROOT = os.path.dirname(os.path.abspath(__file__))
for sub in ("shaft", "l_joint", "bearing", "m3_screw", "encoder_mount", "AS5600", "magnet_holder", "magnet"):
    sys.path.insert(0, os.path.join(ROOT, sub))

from build123d import *
from shaft import make_shaft
from l_joint import make_l_joint
from bearing import make_bearing
from m3_screw import make_screw
import encoder_mount as em
import as5600
from magnet_holder import make_magnet_holder
from magnet import make_magnet

AXLE_LEN = em.SHAFT_LEN      # 40: L joint -> bearings -> magnet holder
PENDULUM_LEN = 100.0         # hangs from the L joint
SCREW_LEN = 8.0              # M3x8: 1.6 board + 6.4 engagement
WITH_HEADERS = True         # AS5600 header pins soldered, pointing away from the housing


def build_assembly():
    parts = []

    housing = em.make_encoder_mount()
    parts.append(housing)

    along_x = (0, 90, 0)     # rotates a part's +Z onto global +X
    for i, x in enumerate((em.BEARING1_X, em.BEARING2_X), 1):
        b = make_bearing()
        b.label = f"bearing_{i}"
        b.location = Location((x, 0, 0), along_x)
        parts.append(b)

    axle = make_shaft(AXLE_LEN)
    axle.label = "axle"
    axle.location = Location((em.SHAFT_L_X, 0, 0), along_x)
    parts.append(axle)

    holder = make_magnet_holder()
    holder.location = Location((em.HUB_X, 0, 0), along_x)
    parts.append(holder)

    mag = make_magnet()
    holder.joints["magnet_seat"].connect_to(mag.joints["back"])
    parts.append(mag)

    enc_parts = as5600.build(with_headers=WITH_HEADERS)
    encoder = Compound(children=list(enc_parts.values()), label="AS5600")
    encoder.location = em.encoder_location()
    parts.append(encoder)

    head_x = em.ENC_FACE_X + as5600.PCB_T
    for i, (y, z) in enumerate(em.encoder_hole_points(), 1):
        s = make_screw(SCREW_LEN)
        s.label = f"M3x{SCREW_LEN:g}_{i}"
        s.location = Location((head_x, y, z), along_x)   # shank points -X into the housing
        parts.append(s)

    # L joint: its horizontal bore takes the axle's free end, vertical bore opens downward
    lj = make_l_joint()
    bore_h = lj.joints["bore_h"].relative_location.position
    axle_end = axle.joints["bottom"].location.position
    lj.location = Location(tuple(axle_end - bore_h))
    parts.append(lj)

    pend = make_shaft(PENDULUM_LEN)
    pend.label = "pendulum"
    lj.joints["bore_v"].connect_to(pend.joints["bottom"])
    parts.append(pend)

    return Compound(children=parts, label="encoder_pendulum_assembly")


def check_interference(assy):
    """Report volume overlaps between solids (press fits show up as tiny overlaps)."""
    solids = []
    for c in assy.children:
        for s in c.solids():
            solids.append((c.label, s))
    issues = []
    for i in range(len(solids)):
        for j in range(i + 1, len(solids)):
            (la, a), (lb, b) = solids[i], solids[j]
            if la == lb or not a.bounding_box().overlaps(b.bounding_box()):
                continue
            common = a & b
            v = common.volume if common else 0.0
            if v > 1e-3:
                issues.append((la, lb, v))
    return issues


if __name__ == "__main__":
    assy = build_assembly()
    export_step(assy, os.path.join(ROOT, "assembly.step"))
    bb = assy.bounding_box()
    print("assembly bbox", bb.size, bb.min, bb.max)
    for c in assy.children:
        b = c.bounding_box()
        print(f"  {c.label:22s} min {b.min.X:7.2f} {b.min.Y:7.2f} {b.min.Z:7.2f}  max {b.max.X:7.2f} {b.max.Y:7.2f} {b.max.Z:7.2f}")
    print("mass (bd_materials density x volume; PLA parts solid / 100 % infill):")
    for c in assy.children:
        mat = c.material.material.name if c.material else "mixed"
        print(f"  {c.label:22s} {mat:40s} {c.mass():8.3f} g")
    print(f"  {'TOTAL':22s} {'':40s} {assy.mass():8.3f} g")
    if "--check" in sys.argv:
        issues = check_interference(assy)
        print("interferences:", issues or "none")
    if "--show" in sys.argv:
        from ocp_viewer import show, set_port
        set_port(3939)
        show(assy)

