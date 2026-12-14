"""3D-printable JGB37-520 motor spur gear with D-bore and captive-nut set screw.

Generated via cad/scripts/spur_gear.py.
Designed for support-free FDM 3D printing (flat gear base on Z = 0):
  - ISO 53 involute spur gear: m = 1.5 mm, z = 32 (d = 48.0 mm, da = 51.0 mm)
    -> 1:1 ratio with driven shaft gear (m = 1.5, z = 32), center distance = 48.0 mm
  - 3D-print tooth backlash: 0.18 mm
  - JGB37-520 D-bore: Ø6.0 mm shaft, 5.5 mm flat (+0.25 mm print clearance)
  - Single-sided top hub (Ø20.0 x 8.0 mm, total height 16.0 mm vs 15.5 mm shaft)
  - Radial set-screw hole into the D-flat + top drop-in captive hex-nut slot
    (defaults to matched M3 screw + M3 hex nut; set SCREW_SIZE = NUT_SIZE = "M2"
    if using M2 hardware).

Origin: gear axis at (0, 0), gear bottom (print bed) at Z = 0, hub top at Z = 16.0.
Joints: "bottom" (Z = 0), "center" (Z = 4.0), "top" (Z = 16.0).
"""
import os
import sys

_CAD_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _CAD_DIR not in sys.path:
    sys.path.insert(0, _CAD_DIR)

from build123d import export_step, export_stl
from bd_materials import plastics

from scripts.spur_gear import SetScrewSpec, SpurGearSpec, gear_info, make_spur_gear

# ---------------- JGB37-520 shaft & 3D-print parameters (mm) ----------------
MODULE = 1.5
TEETH = 32                      # 1:1 ratio with 32T driven shaft gear (a = 48.0 mm)
GEAR_WIDTH = 8.0
PRESSURE_ANGLE = 20.0
BACKLASH = 0.18                 # FDM 3D-print tooth clearance

HUB_DIAMETER = 20.0
HUB_HEIGHT = 8.0                # total height = 16.0 mm (JGB37 shaft = 15.5 mm)

SHAFT_D = 6.0                   # JGB37-520 nominal shaft OD
D_FLAT = 5.5                    # JGB37-520 nominal D-flat dimension
BORE_CLEARANCE = 0.25           # FDM slip-fit bore clearance

# Set-screw & captive nut hardware (matched M3 screw + M3 nut by default;
# switch both to "M2" if using M2 screw + M2 nut).
SCREW_SIZE = "M3"
NUT_SIZE = "M3"
HARDWARE_CLEARANCE = 0.25

COLOR = "#2f3a45"
MATERIAL = plastics.petg(color=COLOR)

SPEC = SpurGearSpec(
    module=MODULE,
    teeth=TEETH,
    width=GEAR_WIDTH,
    pressure_angle=PRESSURE_ANGLE,
    backlash=BACKLASH,
    style="hub",
    hub_diameter=HUB_DIAMETER,
    hub_height=HUB_HEIGHT,
    hub_sides=1,
    bore_type="d_bore",
    bore_diameter=SHAFT_D,
    bore_clearance=BORE_CLEARANCE,
    d_flat=D_FLAT,
    d_angle=90.0,               # D-flat faces +Y (matches jgb37_520.py)
    set_screw=SetScrewSpec(
        screw_size=SCREW_SIZE,
        nut_size=NUT_SIZE,
        print_clearance=HARDWARE_CLEARANCE,
        angle=90.0,             # radial screw presses onto +Y D-flat
        nut_slot_from="top",    # drop-in slot from top hub face down to screw axis
    ),
    label=f"jgb37_motor_gear_m{MODULE:g}_z{TEETH}",
    color=COLOR,
)


def make_motor_gear():
    """Build the 3D-printable JGB37-520 motor spur gear Part with joints."""
    return make_spur_gear(SPEC)


if __name__ == "__main__":
    here = os.path.dirname(os.path.abspath(__file__))
    gear = make_motor_gear()
    info = gear_info(MODULE, TEETH, PRESSURE_ANGLE)

    step_path = os.path.join(here, f"{gear.label}.step")
    stl_path = os.path.join(here, f"{gear.label}.stl")
    export_step(gear, step_path)
    export_stl(gear, stl_path)

    bb = gear.bounding_box()
    print(f"{gear.label}:")
    print(f"  pitch d={info['pitch_diameter']:.2f} mm, tip da={info['tip_diameter']:.2f} mm, root df={info['root_diameter']:.2f} mm")
    print(f"  bbox: {bb.size} (min={bb.min}, max={bb.max})")
    print(f"  mass (PETG): {gear.mass():.2f} g")
    print(f"  exported: {os.path.basename(step_path)}, {os.path.basename(stl_path)}")

    if "--show" in sys.argv:
        from ocp_viewer import set_port, show
        set_port(3939)
        show(gear)
