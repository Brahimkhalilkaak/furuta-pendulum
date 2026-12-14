"""3D-printable driven spur gear for Ø10 mm shaft with collet-style clamping hub.

Generated via cad/scripts/spur_gear.py (no set screw or nut slot on the gear):
  - ISO 53 involute spur gear: m = 1.5 mm, z = 32 (d = 48.0 mm, da = 51.0 mm)
    -> 1:1 ratio with jgb37_motor_gear (m = 1.5, z = 32), center distance = 48.0 mm
  - 3D-print tooth backlash: 0.18 mm, face width: 8.0 mm (matches motor gear)
  - Solid gear disc with Ø34.0 mm flat collar seat (inside Ø44.25 mm root circle)
  - Ø16.0 x 11.0 mm 4-slot flexing clamping hub around the Ø10.0 mm (+0.20 mm) bore:
    slip the Ø16 mm split shaft collar over this hub and tighten its 2x M3 bolts
    to clamp the gear firmly onto the Ø10 mm shaft (360 deg keyless lock).

Origin: gear axis at (0, 0), gear bottom (print bed) at Z = 0, hub top at Z = 19.0.
Joints: "bottom" (Z = 0), "center" (Z = 4.0), "collar_seat" (Z = 8.0), "top" (Z = 19.0).
"""
import os
import sys

_CAD_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _CAD_DIR not in sys.path:
    sys.path.insert(0, _CAD_DIR)

from build123d import (
    Align,
    Box,
    Cylinder,
    Pos,
    RigidJoint,
    Rot,
    export_step,
    export_stl,
)
from bd_materials import plastics

from scripts.spur_gear import (
    SpurGearSpec,
    center_distance,
    gear_info,
    make_spur_gear,
)

# ---------------- driven gear parameters (mm) ----------------
MODULE = 1.5                    # matches cad/motor_gear (m = 1.5)
TEETH = 32                      # 1:1 ratio with 32T motor gear (center dist = 48.0 mm)
GEAR_WIDTH = 8.0                # matches motor gear face width
PRESSURE_ANGLE = 20.0
BACKLASH = 0.18                 # FDM 3D-print tooth clearance

SHAFT_D = 10.0                  # Ø10 mm main shaft
BORE_CLEARANCE = 0.20           # snug FDM slip-fit before clamping

COLLAR_SEAT_D = 34.0            # matches Ø34.0 mm split shaft collar OD
CLAMP_HUB_D = 16.0              # matches Ø16.0 mm split shaft collar bore
CLAMP_HUB_H = 11.0              # matches 11.0 mm split shaft collar height
CLAMP_SLOTS = 4                 # 4 flexing collet petals
CLAMP_SLOT_W = 1.5              # flexure slot width (mm)
CLAMP_SLOT_BASE_Z = GEAR_WIDTH + 1.0  # slot stops 1 mm above gear face for strength

COLOR = "#2f3a45"
MATERIAL = plastics.petg(color=COLOR)

SPEC = SpurGearSpec(
    module=MODULE,
    teeth=TEETH,
    width=GEAR_WIDTH,
    pressure_angle=PRESSURE_ANGLE,
    backlash=BACKLASH,
    style="solid",              # solid disc gives strong rim outside Ø34 mm collar seat
    bore_type="round",
    bore_diameter=SHAFT_D,
    bore_clearance=BORE_CLEARANCE,
    set_screw=None,             # clamped by external split shaft collar
    label=f"driven_gear_m{MODULE:g}_z{TEETH}_b{int(SHAFT_D)}",
    color=COLOR,
)


def make_shaft_gear():
    """Build the 3D-printable Ø10 mm driven spur gear with 4-slot collet clamping hub."""
    gear = make_spur_gear(SPEC)

    # Add Ø16 x 11 mm clamping boss on top of the Ø34 mm collar seat
    r_bore = 0.5 * (SHAFT_D + BORE_CLEARANCE)
    boss = (
        Pos(0, 0, GEAR_WIDTH) * Cylinder(CLAMP_HUB_D / 2.0, CLAMP_HUB_H,
                                         align=(Align.CENTER, Align.CENTER, Align.MIN))
        - Pos(0, 0, GEAR_WIDTH - 0.5) * Cylinder(r_bore, CLAMP_HUB_H + 1.5,
                                                 align=(Align.CENTER, Align.CENTER, Align.MIN))
    )
    gear += boss

    # Cut 4 axial flexure slots (90 deg apart) so the split collar squeezes the hub onto the shaft
    slot_h = CLAMP_HUB_H + 1.0
    for k in range(CLAMP_SLOTS // 2):
        ang = k * (180.0 / (CLAMP_SLOTS // 2)) + 45.0
        gear -= (
            Pos(0, 0, CLAMP_SLOT_BASE_Z)
            * Rot(0, 0, ang)
            * Box(CLAMP_HUB_D + 2.0, CLAMP_SLOT_W, slot_h,
                  align=(Align.CENTER, Align.CENTER, Align.MIN))
        )

    gear.label = SPEC.label
    gear.material = MATERIAL
    RigidJoint("bottom", gear, Pos(0, 0, 0))
    RigidJoint("center", gear, Pos(0, 0, 0.5 * GEAR_WIDTH))
    RigidJoint("collar_seat", gear, Pos(0, 0, GEAR_WIDTH))
    RigidJoint("top", gear, Pos(0, 0, GEAR_WIDTH + CLAMP_HUB_H))
    return gear


if __name__ == "__main__":
    here = os.path.dirname(os.path.abspath(__file__))
    gear = make_shaft_gear()
    info = gear_info(MODULE, TEETH, PRESSURE_ANGLE)

    step_path = os.path.join(here, f"{gear.label}.step")
    stl_path = os.path.join(here, f"{gear.label}.stl")
    export_step(gear, step_path)
    export_stl(gear, stl_path)

    bb = gear.bounding_box()
    print(f"{gear.label}:")
    print(f"  pitch d={info['pitch_diameter']:.2f} mm, tip da={info['tip_diameter']:.2f} mm, root df={info['root_diameter']:.2f} mm")
    print(f"  meshing center distance with 32T motor gear (1:1): {center_distance(MODULE, 32, TEETH):.2f} mm")
    print(f"  bbox: {bb.size} (min={bb.min}, max={bb.max})")
    print(f"  mass (PETG): {gear.mass():.2f} g")
    print(f"  exported: {os.path.basename(step_path)}, {os.path.basename(stl_path)}")

    if "--show" in sys.argv:
        from ocp_viewer import set_port, show
        set_port(3939)
        show(gear)
