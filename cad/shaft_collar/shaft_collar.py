"""3D-printable 2-piece split clamping shaft collar (build123d).

Modeled after ref.jpg, adapted for support-free FDM 3D printing to clamp over
the driven gear's Ø16 mm slotted clamping hub (fixing it onto the Ø10 mm shaft):
  - Bore: Ø16.0 mm (+0.15 mm print clearance, clamps tightly across 1.6 mm split)
  - OD: Ø34.0 mm, height: 11.0 mm, stepped inner face ring & chamfered outer edges
  - Fastened with 2x M3 socket-head cap screws (X = ±12.2 mm, axis along Y):
      * -Y half: M3 clearance holes + Ø6.2 mm SHCS head counterbores
      * +Y half: M3 clearance holes + top drop-in captive M3 hex-nut slots

Origin: collar axis at (0, 0), bottom face (print bed) at Z = 0, top at Z = HEIGHT.
Joints: "bottom" (Z = 0), "center" (Z = HEIGHT/2), "top" (Z = HEIGHT).
"""
import math
import os
import sys

from build123d import (
    Align,
    Axis,
    Box,
    BuildSketch,
    Color,
    Compound,
    Cylinder,
    Locations,
    Plane,
    Pos,
    Rectangle,
    RegularPolygon,
    RigidJoint,
    Rot,
    chamfer,
    export_step,
    export_stl,
    extrude,
)
from bd_materials import plastics

# ---------------- key dimensions (mm) ----------------
BORE_D = 16.0                   # clamps over driven gear's Ø16 mm slotted hub
BORE_CLEARANCE = 0.15           # FDM clearance (clamps tight via split gap)
OUTER_D = 34.0
HEIGHT = 11.0
SPLIT_GAP = 1.6                 # gap between the two clamping halves

# Decorative/functional stepped face ring (as in ref.jpg)
STEP_RING_D = 24.0
STEP_RING_W = 0.6
STEP_RING_DEPTH = 0.25

# 2x M3 clamping bolts & top drop-in captive M3 hex-nut slots
BOLT_X = 12.2                   # ±X bolt offset from shaft center
BOLT_Z = HEIGHT / 2.0
SCREW_CLEAR_D = 3.45            # M3 clearance hole for FDM
HEAD_CBORE_D = 6.2              # M3 SHCS head counterbore (Ø5.5 nom + clearance)
HEAD_CBORE_Y = -4.2             # counterbore seat plane in -Y half

NUT_AF = 5.5 + 0.30             # M3 ISO 4032 hex nut AF + FDM clearance
NUT_THICK = 2.4 + 0.35          # M3 hex nut thickness + FDM clearance
NUT_SLOT_Y = 3.8                # nut pocket center in +Y half (enclosed inside OD)

COLOR = "#3e3935"
MATERIAL = plastics.petg(color=COLOR)


def _make_blank():
    """Base hollow ring with chamfered edges and subtle stepped face groove."""
    r_out = OUTER_D / 2.0
    r_in = (BORE_D + BORE_CLEARANCE) / 2.0

    ring = (
        Cylinder(r_out, HEIGHT, align=(Align.CENTER, Align.CENTER, Align.MIN))
        - Cylinder(r_in, HEIGHT, align=(Align.CENTER, Align.CENTER, Align.MIN))
    )
    # Outer edge chamfers (top & bottom)
    outer_edges = [
        e for e in ring.edges().filter_by(Axis.Z, reverse=True)
        if abs(e.radius - r_out) < 0.2
    ]
    ring = chamfer(outer_edges, 0.5)

    # Shallow circular face groove matching ref.jpg
    for z0 in (0.0, HEIGHT - STEP_RING_DEPTH):
        groove = (
            Pos(0, 0, z0) * Cylinder(STEP_RING_D / 2.0 + STEP_RING_W / 2.0, STEP_RING_DEPTH,
                                     align=(Align.CENTER, Align.CENTER, Align.MIN))
            - Pos(0, 0, z0) * Cylinder(STEP_RING_D / 2.0 - STEP_RING_W / 2.0, STEP_RING_DEPTH,
                                       align=(Align.CENTER, Align.CENTER, Align.MIN))
        )
        ring -= groove
    return ring


def _apply_bolts_and_nut_slots(half_screw, half_nut):
    """Cut 2x M3 through-holes, SHCS counterbores (-Y half), and top nut slots (+Y half)."""
    nut_r_corner = NUT_AF / math.sqrt(3.0)

    for sx in (-1, 1):
        bx = sx * BOLT_X

        # Through-clearance hole along Y through both halves
        through = (
            Pos(bx, -OUTER_D, BOLT_Z)
            * Rot(-90, 0, 0)
            * Cylinder(SCREW_CLEAR_D / 2.0, 2.0 * OUTER_D, align=(Align.CENTER, Align.CENTER, Align.MIN))
        )
        half_screw -= through
        half_nut -= through

        # SHCS head counterbore on -Y exterior of screw half
        cbore = (
            Pos(bx, HEAD_CBORE_Y, BOLT_Z)
            * Rot(90, 0, 0)
            * Cylinder(HEAD_CBORE_D / 2.0, OUTER_D, align=(Align.CENTER, Align.CENTER, Align.MIN))
        )
        half_screw -= cbore

        # Top drop-in captive M3 hex-nut slot in +Y half (vertical flats + self-centering V-seat)
        with BuildSketch(Plane.XZ) as nut_sk:
            with Locations((bx, BOLT_Z)):
                RegularPolygon(nut_r_corner, 6, rotation=30.0)
                slot_h = (HEIGHT + 1.0) - BOLT_Z
                with Locations((0, 0.5 * slot_h)):
                    Rectangle(NUT_AF, slot_h)

        # Plane.XZ extrudes along -Y; offset so pocket is centered at Y = NUT_SLOT_Y
        pocket = Pos(0, NUT_SLOT_Y + 0.5 * NUT_THICK, 0) * extrude(nut_sk.sketch, NUT_THICK)
        half_nut -= pocket

    return half_screw, half_nut


def make_shaft_collar():
    """Build the 2-piece split clamping shaft collar as a labeled Compound with joints."""
    ring = _make_blank()

    # Split into -Y (screw) half and +Y (nut-slot) half with SPLIT_GAP clearance
    half_screw = ring & Pos(0, -SPLIT_GAP / 2.0, -1.0) * Box(
        OUTER_D + 4.0, OUTER_D, HEIGHT + 2.0, align=(Align.CENTER, Align.MAX, Align.MIN)
    )
    half_nut = ring & Pos(0, SPLIT_GAP / 2.0, -1.0) * Box(
        OUTER_D + 4.0, OUTER_D, HEIGHT + 2.0, align=(Align.CENTER, Align.MIN, Align.MIN)
    )

    half_screw, half_nut = _apply_bolts_and_nut_slots(half_screw, half_nut)

    half_screw.label = "half_screw"
    half_screw.material = MATERIAL
    half_screw.color = Color(COLOR)

    half_nut.label = "half_nut"
    half_nut.material = MATERIAL
    half_nut.color = Color(COLOR)

    collar = Compound(children=[half_screw, half_nut], label="shaft_collar_16mm")
    RigidJoint("bottom", collar, Pos(0, 0, 0))
    RigidJoint("center", collar, Pos(0, 0, HEIGHT / 2.0))
    RigidJoint("top", collar, Pos(0, 0, HEIGHT))
    return collar


if __name__ == "__main__":
    here = os.path.dirname(os.path.abspath(__file__))
    collar = make_shaft_collar()

    step_path = os.path.join(here, f"{collar.label}.step")
    stl_path = os.path.join(here, f"{collar.label}.stl")
    export_step(collar, step_path)
    export_stl(collar, stl_path)

    bb = collar.bounding_box()
    print(f"{collar.label}:")
    print(f"  bore Ø{BORE_D}+{BORE_CLEARANCE} mm, OD Ø{OUTER_D} mm, H={HEIGHT} mm, split={SPLIT_GAP} mm")
    print(f"  bbox: {bb.size} (min={bb.min}, max={bb.max})")
    for c in collar.children:
        print(f"  {c.label:12s} {c.mass():6.2f} g")
    print(f"  {'TOTAL':12s} {collar.mass():6.2f} g (PETG)")
    print(f"  exported: {os.path.basename(step_path)}, {os.path.basename(stl_path)}")

    if "--show" in sys.argv:
        from ocp_viewer import set_port, show
        set_port(3939)
        show(collar)
