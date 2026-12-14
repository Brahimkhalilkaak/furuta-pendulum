"""Parametric ISO 53 / DIN 867 standard involute spur gear generator (build123d).

Supports:
  - Standard metric modules, tooth counts, pressure angles, profile shift, backlash
  - Body styles:
      * "solid"     - flat solid disc (Type A)
      * "hub"       - single-sided (Type B) or double-sided (Type C) cylindrical hub
      * "webbed"    - recessed web on both faces with rim and hub
      * "spoked"    - curved lightening spokes (for larger gears)
      * "lightened" - circular lightening holes on a bolt circle
  - Bore types:
      * "none", "round", "d_bore", "double_d", "keyway" (DIN 6885), "hex"
  - Optional radial set-screw hole(s) with captive hex-nut drop-in slot from top/bottom
  - 3D-printing friendly clearances (tooth backlash, bore clearance, nut/screw clearance)

CLI usage:
    python cad/scripts/spur_gear.py --module 1.5 --teeth 24 --width 8 --style hub ^
        --hub-d 20 --hub-h 8 --bore-type d_bore --bore-d 6.0 --d-flat 5.5 ^
        --bore-clearance 0.25 --backlash 0.18 --out gear.step --stl
"""
from __future__ import annotations

import argparse
import math
from dataclasses import dataclass
from typing import Literal, Optional

from build123d import (
    Align,
    Axis,
    Box,
    BuildSketch,
    Circle,
    Cylinder,
    Edge,
    Face,
    Locations,
    Mode,
    Part,
    Plane,
    PolarLocations,
    Polygon,
    Pos,
    Rectangle,
    RegularPolygon,
    RigidJoint,
    Rot,
    Vector,
    Wire,
    chamfer,
    export_step,
    export_stl,
    extrude,
    fillet,
)
from bd_materials import plastics

# Standard ISO 4032 hex nut & screw dimensions (mm):
#   screw_d: nominal thread diameter
#   clear_d: close/medium clearance hole diameter (before print_clearance)
#   nut_af:  hex nut width across flats (s)
#   nut_h:   hex nut thickness (m)
METRIC_HARDWARE: dict[str, dict[str, float]] = {
    "M2":   {"screw_d": 2.0, "clear_d": 2.2, "nut_af": 4.0, "nut_h": 1.6},
    "M2.5": {"screw_d": 2.5, "clear_d": 2.7, "nut_af": 5.0, "nut_h": 2.0},
    "M3":   {"screw_d": 3.0, "clear_d": 3.2, "nut_af": 5.5, "nut_h": 2.4},
    "M4":   {"screw_d": 4.0, "clear_d": 4.3, "nut_af": 7.0, "nut_h": 3.2},
    "M5":   {"screw_d": 5.0, "clear_d": 5.3, "nut_af": 8.0, "nut_h": 4.0},
}


@dataclass
class SetScrewSpec:
    """Radial set-screw + optional captive hex-nut drop-in slot."""

    screw_size: str = "M3"                  # key in METRIC_HARDWARE
    nut_size: Optional[str] = "M3"          # None = no nut trap (plain radial hole)
    screw_hole_d: Optional[float] = None    # override radial hole diameter (mm)
    nut_af: Optional[float] = None          # override nut across-flats (mm)
    nut_thickness: Optional[float] = None   # override nut thickness (mm)
    print_clearance: float = 0.25           # extra clearance for FDM 3D printing (mm)
    z_pos: Optional[float] = None           # axial height of screw axis (default: hub mid)
    angle: float = 90.0                     # radial angle deg (90 = +Y, onto D-flat)
    nut_slot_from: Literal["top", "bottom"] = "top"
    nut_radial_offset: Optional[float] = None  # radius of nut center (default: mid hub wall)
    count: int = 1                          # 1 or 2 set screws
    angle_step: float = 180.0               # angular spacing if count > 1


@dataclass
class SpurGearSpec:
    """Full parametric specification of a standard involute spur gear."""

    # Tooth parameters (ISO 53 / DIN 867)
    module: float = 1.5                     # metric module m (mm)
    teeth: int = 24                         # number of teeth z (>= 6)
    width: float = 8.0                      # gear face width b (mm)
    pressure_angle: float = 20.0            # pressure angle alpha (deg)
    profile_shift: float = 0.0              # addendum modification coefficient x
    backlash: float = 0.0                   # tooth thickness reduction at pitch circle (mm)
    clearance_factor: float = 0.25          # dedendum = (1 + clearance_factor) * m
    tooth_chamfer: float = 0.0              # optional chamfer on top/bottom gear faces (mm)
    involute_points: int = 10               # spline samples per involute flank

    # Body style
    style: Literal["solid", "hub", "webbed", "spoked", "lightened"] = "solid"
    hub_diameter: Optional[float] = None    # boss OD (mm); auto-sized if None
    hub_height: float = 8.0                 # boss protrusion above Z=width (mm)
    hub_sides: Literal[1, 2] = 1            # 1 = top (+Z) only, 2 = symmetric both sides
    hub_fillet: float = 0.6                 # fillet at hub-to-gear junction (mm)
    rim_thickness: Optional[float] = None   # radial rim thickness below root for web/spoke
    web_thickness: Optional[float] = None   # axial web thickness for "webbed"
    spoke_count: int = 5                    # number of spokes for "spoked"
    spoke_width: Optional[float] = None     # spoke width for "spoked"
    light_holes: int = 6                    # number of holes for "lightened"
    light_hole_d: Optional[float] = None    # hole diameter for "lightened"

    # Bore parameters
    bore_type: Literal["none", "round", "d_bore", "double_d", "keyway", "hex"] = "round"
    bore_diameter: float = 6.0              # nominal shaft OD (or hex AF for "hex")
    bore_clearance: float = 0.0             # diametral clearance for fit / 3D printing (mm)
    d_flat: Optional[float] = None          # flat-to-opposite-arc distance for "d_bore" / "double_d"
    d_angle: float = 90.0                   # outward normal angle of D-flat (deg, 90 = +Y)
    key_width: float = 2.0                  # DIN 6885 keyway width (mm)
    key_depth: float = 1.0                  # DIN 6885 keyway radial depth into hub (mm)
    bore_chamfer: float = 0.4               # lead-in chamfer on bore ends (mm)

    # Set-screw & captive-nut trap
    set_screw: Optional[SetScrewSpec] = None

    # Metadata / appearance
    label: Optional[str] = None
    color: str = "#38424d"


def gear_info(
    module: float,
    teeth: int,
    pressure_angle: float = 20.0,
    profile_shift: float = 0.0,
    clearance_factor: float = 0.25,
) -> dict[str, float]:
    """Return standard ISO 53 gear diameters and pitch metrics (mm)."""
    alpha = math.radians(pressure_angle)
    d = module * teeth
    db = d * math.cos(alpha)
    da = d + 2.0 * module * (1.0 + profile_shift)
    df = d - 2.0 * module * (1.0 + clearance_factor - profile_shift)
    return {
        "module": module,
        "teeth": teeth,
        "pitch_diameter": d,
        "base_diameter": db,
        "tip_diameter": da,
        "root_diameter": df,
        "circular_pitch": math.pi * module,
        "addendum": module * (1.0 + profile_shift),
        "dedendum": module * (1.0 + clearance_factor - profile_shift),
    }


def center_distance(module: float, teeth_1: int, teeth_2: int) -> float:
    """Standard meshing center distance a = m * (z1 + z2) / 2 (mm)."""
    return 0.5 * module * (teeth_1 + teeth_2)


def _inv(angle_rad: float) -> float:
    return math.tan(angle_rad) - angle_rad


def _rot2d(x: float, y: float, angle: float) -> tuple[float, float]:
    c, s = math.cos(angle), math.sin(angle)
    return (x * c - y * s, x * s + y * c)


def _gear_profile_face(spec: SpurGearSpec) -> Face:
    """Build an exact closed 2D Face for an ISO 53 involute spur gear."""
    if spec.teeth < 6:
        raise ValueError(f"teeth must be >= 6, got {spec.teeth}")
    if spec.module <= 0:
        raise ValueError(f"module must be > 0, got {spec.module}")

    m = spec.module
    z = spec.teeth
    x = spec.profile_shift
    alpha = math.radians(spec.pressure_angle)

    rp = 0.5 * m * z
    rb = rp * math.cos(alpha)
    ra = rp + m * (1.0 + x)
    rf = max(0.5, rp - m * (1.0 + spec.clearance_factor - x))

    # Half angular tooth thickness at pitch & base circles
    theta_p = (0.5 * math.pi + 2.0 * x * math.tan(alpha) - spec.backlash / m) / z
    if theta_p <= 0:
        raise ValueError("backlash is too large for this module/tooth count")
    theta_b = theta_p + _inv(alpha)

    # Involute radius range
    r_start = max(rb, rf)
    phi_max = math.acos(min(1.0, rb / ra))
    if theta_b - _inv(phi_max) < 1e-4:
        # Pointed tooth protection: clamp tip radius slightly before flanks cross
        lo, hi = r_start, ra
        for _ in range(30):
            mid = 0.5 * (lo + hi)
            if theta_b - _inv(math.acos(min(1.0, rb / mid))) > 1e-3:
                lo = mid
            else:
                hi = mid
        ra = lo

    n = max(4, spec.involute_points)
    flank_pos: list[tuple[float, float]] = []
    for i in range(n + 1):
        # Slightly denser sampling near base circle where curvature is highest
        t = (i / n) ** 1.3
        r = r_start + t * (ra - r_start)
        phi = math.acos(max(-1.0, min(1.0, rb / r)))
        ang = theta_b - _inv(phi)
        flank_pos.append((r * math.cos(ang), r * math.sin(ang)))

    # Angle at the root circle for each tooth flank
    if rf < rb:
        # Straight radial root segment from rf up to rb
        root_ang = theta_b
        root_pos = (rf * math.cos(root_ang), rf * math.sin(root_ang))
        root_neg = (rf * math.cos(-root_ang), rf * math.sin(-root_ang))
    else:
        root_ang = math.atan2(flank_pos[0][1], flank_pos[0][0])
        root_pos = flank_pos[0]
        root_neg = (root_pos[0], -root_pos[1])

    flank_neg = [(px, -py) for px, py in flank_pos]
    tip_ang = math.atan2(flank_pos[-1][1], flank_pos[-1][0])
    pitch_ang = 2.0 * math.pi / z

    edges: list[Edge] = []
    for k in range(z):
        a0 = k * pitch_ang
        a_next = (k + 1) * pitch_ang

        # 1. Negative flank: root -> tip (CCW)
        if rf < rb:
            p0 = Vector(*_rot2d(*root_neg, a0), 0.0)
            p1 = Vector(*_rot2d(*flank_neg[0], a0), 0.0)
            edges.append(Edge.make_line(p0, p1))
        pts_neg = [Vector(*_rot2d(px, py, a0), 0.0) for px, py in flank_neg]
        edges.append(Edge.make_spline(pts_neg))

        # 2. Tip arc: -tip_ang -> +tip_ang
        tip_p0 = pts_neg[-1]
        tip_mid = Vector(ra * math.cos(a0), ra * math.sin(a0), 0.0)
        tip_p1 = Vector(*_rot2d(*flank_pos[-1], a0), 0.0)
        if (tip_p1 - tip_p0).length > 1e-5:
            edges.append(Edge.make_three_point_arc(tip_p0, tip_mid, tip_p1))

        # 3. Positive flank: tip -> root
        pts_pos = [Vector(*_rot2d(px, py, a0), 0.0) for px, py in reversed(flank_pos)]
        edges.append(Edge.make_spline(pts_pos))
        if rf < rb:
            p0 = pts_pos[-1]
            p1 = Vector(*_rot2d(*root_pos, a0), 0.0)
            edges.append(Edge.make_line(p0, p1))

        # 4. Root arc to next tooth's negative root
        r_p0 = Vector(*_rot2d(*root_pos, a0), 0.0)
        r_p1 = Vector(*_rot2d(*root_neg, a_next), 0.0)
        mid_ang = a0 + 0.5 * pitch_ang
        r_mid = Vector(rf * math.cos(mid_ang), rf * math.sin(mid_ang), 0.0)
        if (r_p1 - r_p0).length > 1e-5:
            edges.append(Edge.make_three_point_arc(r_p0, r_mid, r_p1))

    return Face(Wire(edges))


def _bore_sketch(spec: SpurGearSpec) -> Optional[Face]:
    """Create the 2D bore cross-section Face to subtract through the gear."""
    if spec.bore_type == "none":
        return None

    d = spec.bore_diameter + spec.bore_clearance
    r = 0.5 * d

    with BuildSketch() as sk:
        if spec.bore_type == "round":
            Circle(r)
        elif spec.bore_type == "d_bore":
            flat = (spec.d_flat if spec.d_flat is not None else spec.bore_diameter * 0.9) + spec.bore_clearance
            if flat >= d:
                Circle(r)
            else:
                Circle(r)
                # Cut off the circular segment beyond the flat plane (normal at d_angle)
                dist_from_center = flat - r
                cut_h = r - dist_from_center + 1.0
                with Locations(Rot(0, 0, spec.d_angle - 90.0)):
                    with Locations((0, dist_from_center + 0.5 * cut_h)):
                        Rectangle(d + 2.0, cut_h, mode=Mode.SUBTRACT)
        elif spec.bore_type == "double_d":
            flat = (spec.d_flat if spec.d_flat is not None else spec.bore_diameter * 0.8) + spec.bore_clearance
            Circle(r)
            if flat < d:
                with Locations(Rot(0, 0, spec.d_angle - 90.0)):
                    Rectangle(d + 2.0, flat, mode=Mode.INTERSECT)
        elif spec.bore_type == "keyway":
            Circle(r)
            kw = spec.key_width + 0.5 * spec.bore_clearance
            kd = spec.key_depth + 0.5 * spec.bore_clearance
            with Locations(Rot(0, 0, spec.d_angle - 90.0)):
                with Locations((0, r + 0.5 * kd - 0.5)):
                    Rectangle(kw, kd + 1.0)
        elif spec.bore_type == "hex":
            # bore_diameter is across-flats; circumradius = AF / sqrt(3)
            RegularPolygon(d / math.sqrt(3.0), 6)
        else:
            raise ValueError(f"Unknown bore_type: {spec.bore_type}")
    return sk.sketch.faces()[0]


def _apply_set_screws(
    gear: Part,
    spec: SpurGearSpec,
    hub_d: float,
    z_bottom: float,
    z_top: float,
) -> Part:
    """Cut radial set-screw hole(s) and optional captive hex-nut drop-in slot(s)."""
    ss = spec.set_screw
    if ss is None:
        return gear

    hw_s = METRIC_HARDWARE[ss.screw_size]
    screw_d = ss.screw_hole_d if ss.screw_hole_d is not None else (hw_s["clear_d"] + ss.print_clearance)

    # Default Z: centered in the hub protrusion if present, otherwise mid gear width
    if ss.z_pos is not None:
        z_axis = ss.z_pos
    elif spec.style in ("hub", "webbed", "spoked", "lightened") and spec.hub_height > 0:
        z_axis = spec.width + 0.5 * spec.hub_height
    else:
        z_axis = 0.5 * spec.width

    # Effective inner wall radius (at D-flat if d_bore, else bore radius)
    r_bore = 0.5 * (spec.bore_diameter + spec.bore_clearance)
    if spec.bore_type == "d_bore" and spec.d_flat is not None:
        r_inner = (spec.d_flat + spec.bore_clearance) - r_bore
    elif spec.bore_type == "none":
        r_inner = 0.0
    else:
        r_inner = r_bore

    r_outer = 0.5 * hub_d
    r_nut = ss.nut_radial_offset if ss.nut_radial_offset is not None else 0.5 * (r_inner + r_outer)

    for i in range(ss.count):
        ang = ss.angle + i * ss.angle_step
        rot_z = Rot(0, 0, ang - 90.0)  # local +Y points along radial direction `ang`

        # 1. Radial through-hole from hub exterior into bore along local +Y
        hole_len = r_outer + 2.0
        hole = (
            Pos(0, 0, z_axis)
            * rot_z
            * Rot(-90, 0, 0)
            * Cylinder(0.5 * screw_d, hole_len, align=(Align.CENTER, Align.CENTER, Align.MIN))
        )
        gear -= hole

        # 2. Captive hex-nut pocket + vertical drop-in slot from top (or bottom) face
        if ss.nut_size is not None:
            hw_n = METRIC_HARDWARE[ss.nut_size]
            nut_af = (ss.nut_af if ss.nut_af is not None else hw_n["nut_af"]) + ss.print_clearance
            nut_t = (ss.nut_thickness if ss.nut_thickness is not None else hw_n["nut_h"]) + ss.print_clearance + 0.1
            nut_r_corner = nut_af / math.sqrt(3.0)  # circumradius of hex nut

            # Hex nut sits with axis along local +Y (coaxial with screw),
            # two parallel flats vertical (along ±X) so it slides straight down the slot!
            # Bottom of the hex pocket is a V-point at z_axis - nut_r_corner (or flat at z_axis - 0.5*nut_af).
            # Rotating the RegularPolygon by 30 deg puts vertical flats at x = ±nut_af/2
            # and V-seat at bottom z = z_axis - nut_r_corner — self-centering the nut on the screw axis!
            with BuildSketch(Plane.XZ) as nut_sk:
                with Locations((0, z_axis)):
                    RegularPolygon(nut_r_corner, 6, rotation=30.0)
                    # Open vertical drop-in channel from nut center to top (or bottom) face
                    if ss.nut_slot_from == "top":
                        slot_h = (z_top + 1.0) - z_axis
                        with Locations((0, 0.5 * slot_h)):
                            Rectangle(nut_af, slot_h)
                    else:
                        slot_h = z_axis - (z_bottom - 1.0)
                        with Locations((0, -0.5 * slot_h)):
                            Rectangle(nut_af, slot_h)

            # Plane.XZ extrudes along -Y; shift so pocket is centered at local y = r_nut
            pocket = rot_z * Pos(0, r_nut + 0.5 * nut_t, 0) * extrude(nut_sk.sketch, nut_t)
            gear -= pocket

    return gear


def make_spur_gear(spec: SpurGearSpec) -> Part:
    """Build a standard ISO involute spur gear Part with RigidJoints.

    Origin: gear axis at (0, 0), bottom of gear teeth at Z = 0, teeth extend to Z = spec.width.
    Joints:
      - "bottom": Z = 0 (print bed / gear base)
      - "top":    Z = top of hub (or gear top if solid)
      - "center": Z = spec.width / 2 (gear midplane)
    """
    info = gear_info(
        spec.module, spec.teeth, spec.pressure_angle, spec.profile_shift, spec.clearance_factor
    )
    rf = 0.5 * info["root_diameter"]

    # 1. Gear tooth blank
    face = _gear_profile_face(spec)
    gear = extrude(face, spec.width)

    if spec.tooth_chamfer > 0:
        try:
            top_e = gear.edges().group_by(Axis.Z)[-1]
            bot_e = gear.edges().group_by(Axis.Z)[0]
            gear = chamfer(top_e, spec.tooth_chamfer)
            gear = chamfer(bot_e, spec.tooth_chamfer)
        except Exception:
            pass

    # 2. Body style (hub, web, spokes, lightening holes)
    default_hub_d = max(spec.bore_diameter * 2.2, spec.bore_diameter + 8.0)
    hub_d = spec.hub_diameter if spec.hub_diameter is not None else min(default_hub_d, info["root_diameter"] - 2.0)
    hub_r = 0.5 * hub_d
    z_bottom = 0.0
    z_top = spec.width

    if spec.style in ("hub", "webbed", "spoked", "lightened") and spec.hub_height > 0:
        top_hub = Pos(0, 0, spec.width) * Cylinder(
            hub_r, spec.hub_height, align=(Align.CENTER, Align.CENTER, Align.MIN)
        )
        gear += top_hub
        z_top = spec.width + spec.hub_height
        if spec.hub_sides == 2:
            bot_hub = Pos(0, 0, -spec.hub_height) * Cylinder(
                hub_r, spec.hub_height, align=(Align.CENTER, Align.CENTER, Align.MIN)
            )
            gear += bot_hub
            z_bottom = -spec.hub_height

    rim_t = spec.rim_thickness if spec.rim_thickness is not None else max(2.2 * spec.module, 2.5)
    r_web_outer = rf - rim_t
    r_web_inner = hub_r + 1.5

    if spec.style == "webbed" and r_web_outer > r_web_inner + 2.0:
        web_t = spec.web_thickness if spec.web_thickness is not None else 0.45 * spec.width
        recess = 0.5 * (spec.width - web_t)
        if recess > 0.3:
            for z0 in (0.0, spec.width - recess):
                ring = (
                    Pos(0, 0, z0) * Cylinder(r_web_outer, recess, align=(Align.CENTER, Align.CENTER, Align.MIN))
                    - Pos(0, 0, z0) * Cylinder(r_web_inner, recess, align=(Align.CENTER, Align.CENTER, Align.MIN))
                )
                gear -= ring

    elif spec.style == "spoked" and r_web_outer > r_web_inner + 3.0:
        n_sp = max(3, spec.spoke_count)
        sp_w = spec.spoke_width if spec.spoke_width is not None else max(3.0, 0.14 * info["root_diameter"])
        with BuildSketch() as sk:
            Circle(r_web_outer)
            Circle(r_web_inner, mode=Mode.SUBTRACT)
            for k in range(n_sp):
                with Locations(Rot(0, 0, k * 360.0 / n_sp)):
                    Rectangle(2.0 * r_web_outer + 2.0, sp_w, mode=Mode.SUBTRACT)
            try:
                fillet(sk.vertices(), min(2.0, 0.25 * (r_web_outer - r_web_inner)))
            except Exception:
                pass
        gear -= Pos(0, 0, -0.5) * extrude(sk.sketch, spec.width + 1.0)

    elif spec.style == "lightened" and r_web_outer > r_web_inner + 3.0:
        pcd_r = 0.5 * (r_web_outer + r_web_inner)
        hole_d = spec.light_hole_d if spec.light_hole_d is not None else 0.65 * (r_web_outer - r_web_inner)
        with BuildSketch() as sk:
            with PolarLocations(pcd_r, spec.light_holes):
                Circle(0.5 * hole_d)
        gear -= Pos(0, 0, -0.5) * extrude(sk.sketch, spec.width + 1.0)

    # 3. Central bore
    bore_f = _bore_sketch(spec)
    if bore_f is not None:
        bore_h = (z_top - z_bottom) + 2.0
        gear -= Pos(0, 0, z_bottom - 1.0) * extrude(bore_f, bore_h)

    # 4. Radial set-screw & captive hex-nut slot
    if spec.set_screw is not None:
        effective_od = hub_d if spec.style != "solid" and spec.hub_height > 0 else info["tip_diameter"]
        gear = _apply_set_screws(gear, spec, effective_od, z_bottom, z_top)

    gear.label = spec.label or f"spur_gear_m{spec.module:g}_z{spec.teeth}"
    gear.material = plastics.petg(color=spec.color)
    RigidJoint("bottom", gear, Pos(0, 0, z_bottom))
    RigidJoint("center", gear, Pos(0, 0, 0.5 * spec.width))
    RigidJoint("top", gear, Pos(0, 0, z_top))
    return gear


def _parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Generate a standard ISO involute spur gear.")
    p.add_argument("--module", "-m", type=float, default=1.5, help="Metric module (mm)")
    p.add_argument("--teeth", "-z", type=int, default=24, help="Number of teeth")
    p.add_argument("--width", "-w", type=float, default=8.0, help="Gear face width (mm)")
    p.add_argument("--pressure-angle", type=float, default=20.0, help="Pressure angle (deg)")
    p.add_argument("--backlash", type=float, default=0.0, help="Backlash at pitch circle (mm)")
    p.add_argument("--style", choices=["solid", "hub", "webbed", "spoked", "lightened"], default="solid")
    p.add_argument("--hub-d", type=float, default=None, help="Hub diameter (mm)")
    p.add_argument("--hub-h", type=float, default=8.0, help="Hub protrusion height (mm)")
    p.add_argument("--hub-sides", type=int, choices=[1, 2], default=1)
    p.add_argument("--bore-type", choices=["none", "round", "d_bore", "double_d", "keyway", "hex"], default="round")
    p.add_argument("--bore-d", type=float, default=6.0, help="Nominal bore diameter (mm)")
    p.add_argument("--bore-clearance", type=float, default=0.0, help="Bore clearance (mm)")
    p.add_argument("--d-flat", type=float, default=None, help="D-bore flat dimension (mm)")
    p.add_argument("--set-screw", choices=list(METRIC_HARDWARE), default=None, help="Add radial set screw")
    p.add_argument("--nut", choices=list(METRIC_HARDWARE), default=None, help="Captive nut size (defaults to set-screw)")
    p.add_argument("--out", "-o", type=str, default=None, help="Output STEP path")
    p.add_argument("--stl", action="store_true", help="Also export STL mesh for 3D printing")
    p.add_argument("--show", action="store_true", help="Show in OCP viewer (port 3939)")
    return p.parse_args()


if __name__ == "__main__":
    args = _parse_args()
    ss = None
    if args.set_screw:
        ss = SetScrewSpec(screw_size=args.set_screw, nut_size=args.nut or args.set_screw)
    spec = SpurGearSpec(
        module=args.module,
        teeth=args.teeth,
        width=args.width,
        pressure_angle=args.pressure_angle,
        backlash=args.backlash,
        style=args.style,
        hub_diameter=args.hub_d,
        hub_height=args.hub_h,
        hub_sides=args.hub_sides,
        bore_type=args.bore_type,
        bore_diameter=args.bore_d,
        bore_clearance=args.bore_clearance,
        d_flat=args.d_flat,
        set_screw=ss,
    )
    gear = make_spur_gear(spec)
    info = gear_info(spec.module, spec.teeth, spec.pressure_angle)
    print(f"{gear.label}: d={info['pitch_diameter']:.2f} da={info['tip_diameter']:.2f} "
          f"df={info['root_diameter']:.2f} mm, mass={gear.mass():.2f} g")
    if args.out:
        export_step(gear, args.out)
        if args.stl:
            export_stl(gear, args.out.rsplit(".", 1)[0] + ".stl")
    if args.show:
        from ocp_viewer import set_port, show
        set_port(3939)
        show(gear)
