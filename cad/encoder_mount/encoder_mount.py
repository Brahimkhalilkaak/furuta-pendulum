"""Encoder mount / bearing housing for the AS5600 (per encoder_mount/draw.jpg), build123d.

Section along the shaft (X), left -> right:
  L-joint boss | bearing 1 | center wall (shoulder) | bearing 2 | magnet holder | AS5600
  - the L-joint boss presses on bearing 1's inner race, the magnet holder hub on
    bearing 2's inner race; the center wall holds both outer races -> the 40 mm
    shaft is captured axially.
  - housing length is derived from the 40 mm shaft so everything closes up.

Base flange: a plate along the bottom, wider than the body on both sides, with
4x M3 through holes (2 per side) to bolt the mount onto a base. Bottom face is
flat (print orientation). Body corners use the AS5600 board corner radius.

Global frame (used by the assembly): shaft axis = X axis (Y=0, Z=0), housing
from X=0 (L-joint side) to X=LENGTH (encoder face). The cross-section matches the
AS5600 board (23.3 x 22.8); the body is offset +0.4 in Z so the chip (0.4 off the
board center) lands on the shaft axis.
"""
import os, sys
from build123d import *

_HERE = os.path.dirname(os.path.abspath(__file__))
for _p in ("AS5600", "l_joint", "magnet_holder"):
    sys.path.insert(0, os.path.join(_HERE, "..", _p))
import as5600 as enc
import l_joint as lj
import magnet_holder as mh

from bd_materials import metals, plastics, finishes

MATERIAL = plastics.pla(color="#3070d0")

# ---------------- inputs ----------------
SHAFT_LEN = 40.0
LJ_GAP = 0.5                 # clearance between the rotating L-joint arm and the housing
BEARING_OD, BEARING_W = 8.0, 3.5      # measured 3 x 8 x 3.5
SEAT_D = BEARING_OD          # press fit; use 8.1-8.2 for a looser printed fit
WALL_BORE_D = 5.5            # center wall: clears the inner race, holds the outer races
CHAMBER_D = 10.5             # magnet-holder chamber (holder is Ø9)
CHIP_H = 0.1 + 1.45          # AS5600 SOIC top above the board top face
LENGTH = 34.0                # housing length (gives ~1 mm magnet-chip air gap)

WIDTH = enc.PCB_X            # 23.3 (Y)
HEIGHT = enc.PCB_Y           # 22.8 (Z)
BODY_Z = enc.CHIP_Y          # body offset so the chip lands on the shaft axis

CORNER_R = enc.CORNER_R      # 2.0, same as the AS5600 board corners
POCKET_DEPTH = 2.5           # clearance for the components on the AS5600
TAP_D, TAP_DEPTH = 2.5, 8.0  # M3 tap drill (or self-tapping in plastic)

# base flange (bolts onto a base)
FLANGE_T = 4.0               # plate thickness
FLANGE_OUT = 7.0             # extension beyond the body on each side (Y)
FLANGE_R = 2.0               # outer corner radius (top view)
MOUNT_HOLE_D = 3.4           # M3 clearance
MOUNT_HOLES_X = (5.0, LENGTH - 5.0)
MOUNT_HOLES_Y = WIDTH / 2 + FLANGE_OUT / 2      # mid-flange
BOTTOM_Z = BODY_Z - HEIGHT / 2

# ---------------- derived layout (X positions) ----------------
LJ_FACE_X = -LJ_GAP                          # L-joint arm face
BEARING1_L = LJ_FACE_X + lj.BOSS_L           # boss face = bearing 1 left face (1.5)
SHAFT_L_X = LJ_FACE_X - lj.BORE_DEPTH        # shaft end in the L-joint bore bottom
SHAFT_R_X = SHAFT_L_X + SHAFT_LEN            # shaft end in the magnet holder
HUB_X = SHAFT_R_X - mh.SHAFT_BORE_DEPTH      # magnet-holder hub face = bearing 2 right face
BEARING2_L = HUB_X - BEARING_W
WALL_L, WALL_R = BEARING1_L + BEARING_W, BEARING2_L
BEARING1_X = BEARING1_L + BEARING_W / 2
BEARING2_X = BEARING2_L + BEARING_W / 2
MAGNET_FACE_X = HUB_X + mh.TOTAL_L
ENC_FACE_X = LENGTH
AIR_GAP = ENC_FACE_X - CHIP_H - MAGNET_FACE_X
assert WALL_R - WALL_L > 2, "shaft too short for this layout"
assert 0.5 <= AIR_GAP <= 3.0, f"magnet-chip air gap {AIR_GAP:.2f} out of AS5600 range"

# kept for older callers
SHAFT_END_X = SHAFT_R_X


def encoder_location():
    """Location of the AS5600 model (board-local frame) on the right face."""
    return Location(Plane(
        origin=(ENC_FACE_X + enc.PCB_T, 0, BODY_Z),
        x_dir=(0, 1, 0),
        z_dir=(-1, 0, 0),                       # chip side faces the housing
    ))


def encoder_hole_points():
    """Global (y, z) of the AS5600 mounting holes on the right face."""
    h = enc.HOLE_PITCH / 2
    return [(x, BODY_Z - y) for x in (-h, h) for y in (-h, h)]


def _bore(x0, x1, d):
    return Location((x0, 0, 0), (0, 90, 0)) * Cylinder(
        d / 2, x1 - x0, align=(Align.CENTER, Align.CENTER, Align.MIN))


def make_encoder_mount():
    body = Pos(LENGTH / 2, 0, BODY_Z) * Box(LENGTH, WIDTH, HEIGHT)
    body = fillet(body.edges().filter_by(Axis.X), CORNER_R)
    flange = Pos(LENGTH / 2, 0, BOTTOM_Z) * Box(
        LENGTH, WIDTH + 2 * FLANGE_OUT, FLANGE_T, align=(Align.CENTER, Align.CENTER, Align.MIN))
    flange = fillet(flange.edges().filter_by(Axis.Z), FLANGE_R)
    body += flange

    body -= _bore(0, WALL_L, SEAT_D)               # bearing 1 seat (from the left)
    body -= _bore(WALL_L, WALL_R, WALL_BORE_D)     # center wall
    body -= _bore(WALL_R, HUB_X, SEAT_D)           # bearing 2 seat (from the right)
    body -= _bore(HUB_X, LENGTH, CHAMBER_D)        # magnet-holder chamber

    # single component pocket on the encoder face (plus shape, no thin walls):
    #   vertical band  -> chip + passive columns
    #   horizontal band -> header pin rows (solder joints)
    left, right = enc.pin_positions()
    py = [BODY_Z - y for y in (enc.TOP_ROW_Y + 2.0, enc.BOT_ROW_Y - 2.0)]
    pins_z = [BODY_Z - y for _, y in left + right]
    hz0, hz1 = min(pins_z) - 1.3, max(pins_z) + 1.3
    hy = abs(enc.RIGHT_X) + 1.4
    with BuildSketch(Plane.YZ.offset(LENGTH)) as sk:
        with Locations((0, sum(py) / 2)):
            Rectangle(11.0, abs(py[0] - py[1]))
        with Locations((0, (hz0 + hz1) / 2)):
            Rectangle(2 * hy, hz1 - hz0)
    body -= extrude(sk.sketch, -POCKET_DEPTH)

    for y, z in encoder_hole_points():
        body -= Location((LENGTH, y, z), (0, -90, 0)) * Cylinder(
            TAP_D / 2, TAP_DEPTH, align=(Align.CENTER, Align.CENTER, Align.MIN))

    for x in MOUNT_HOLES_X:
        for y in (-MOUNT_HOLES_Y, MOUNT_HOLES_Y):
            body -= Pos(x, y, BOTTOM_Z) * Cylinder(
                MOUNT_HOLE_D / 2, FLANGE_T, align=(Align.CENTER, Align.CENTER, Align.MIN))

    body.label = "encoder_mount"
    body.material = MATERIAL
    return body


if __name__ == "__main__":
    m = make_encoder_mount()
    export_step(m, os.path.join(_HERE, "encoder_mount.step"))
    bb = m.bounding_box()
    print("bbox", bb.size, "volume %.1f" % m.volume)
    print(f"bearing1 {BEARING1_L}..{BEARING1_L + BEARING_W}  wall {WALL_L}..{WALL_R}  "
          f"bearing2 {BEARING2_L}..{HUB_X}  shaft {SHAFT_L_X}..{SHAFT_R_X}  "
          f"magnet face {MAGNET_FACE_X}  air gap {AIR_GAP:.2f}")
    if "--show" in sys.argv:
        from ocp_viewer import show, set_port
        set_port(3939)
        show(m)
