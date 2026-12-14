"""LM2596S DC-DC buck converter module (43.2 x 21.0 mm), modeled with build123d.

Dimensions from ref.jpg & ref2.jpg:
blue FR4 PCB 43.2 x 21.0 x 1.6 mm, 2 diagonal Ø3.2 mm mounting holes (30.0 mm
horizontal pitch), 4 corner IN+/IN-/OUT+/OUT- solder pads, LM2596S (TO-263-5),
SS34 Schottky diode, 3296W blue multi-turn trimmer with brass screw, 12x12 mm
shielded SMD power inductor, and two Ø8x10 mm SMD electrolytic capacitors.

Origin: board center, PCB bottom at Z = 0, top face at Z = PCB_T.
-X = input (IN+/IN-), +X = output (OUT+/OUT-).
Joints: "bottom" (Z = 0), "top" (Z = PCB_T).
"""
import os
import sys

from build123d import *
from bd_materials import finishes, glass, metals, plastics, resins

# ---------------- key dimensions (mm) ----------------
PCB_X, PCB_Y, PCB_T = 43.2, 21.0, 1.6
TOP = PCB_T

MOUNT_HOLES = [(-15.0, 6.75), (15.0, -6.75)]    # 30.0 mm X pitch, Ø3.2 mm
MOUNT_D = 3.2
MOUNT_PAD_D = 5.6

PAD_POS = [(-19.6, 8.5), (-19.6, -8.5), (19.6, 8.5), (19.6, -8.5)]
PAD_W = 3.2
PAD_HOLE_D = 1.5

COLORS = {
    "pcb": "#145294",
    "pads": "#d4d8dc",
    "silk": "#f2f2f2",
    "ic": "#1e1e1e",
    "metal": "#cfd3d8",
    "cap_can": "#d8dce0",
    "inductor": "#3a3d42",
    "trimmer": "#2074cc",
    "brass": "#d4a838",
    "passive_c": "#a07850",
    "passive_r": "#181818",
    "led": "#e03030",
}

_TIN = finishes.tin_plate()
MATERIALS = {
    "pcb": plastics.fr4(color=COLORS["pcb"]),
    "pads": metals.copper(finish=_TIN),
    "silk": resins.custom_resin("Epoxy ink", 1500, color=COLORS["silk"]),
    "ic": resins.custom_resin("Epoxy mold compound", 1900, color=COLORS["ic"]),
    "metal": metals.copper(finish=_TIN),
    "cap_can": metals.aluminum(),
    "inductor": metals.custom_metal("MnZn Ferrite + Cu coil", 5200, family="steel"),
    "trimmer": plastics.nylon(color=COLORS["trimmer"]),
    "brass": metals.brass(),
    "passive_c": glass.custom_glass("BaTiO3 ceramic (MLCC)", 5500, transparent=False, color=COLORS["passive_c"]),
    "passive_r": glass.custom_glass("Alumina ceramic", 3900, transparent=False, color=COLORS["passive_r"]),
    "led": resins.custom_resin("Epoxy LED", 1400, color=COLORS["led"]),
}
MATERIAL = MATERIALS["pcb"]


def box_on(x, y, l, w, h, z=TOP):
    return Pos(x, y, z) * Box(l, w, h, align=(Align.CENTER, Align.CENTER, Align.MIN))


# ---------------- PCB & pads ----------------
def make_pcb():
    with BuildSketch() as sk:
        Rectangle(PCB_X, PCB_Y)
        for x, y in MOUNT_HOLES:
            with Locations((x, y)):
                Circle(MOUNT_D / 2, mode=Mode.SUBTRACT)
        for x, y in PAD_POS:
            with Locations((x, y)):
                Circle(PAD_HOLE_D / 2, mode=Mode.SUBTRACT)
    return extrude(sk.sketch, PCB_T)


def make_pads():
    t = 0.035
    pads = []
    for x, y in MOUNT_HOLES:
        for z in (TOP, -t):
            ring = (Pos(x, y, z) * Cylinder(MOUNT_PAD_D / 2, t, align=(Align.CENTER, Align.CENTER, Align.MIN))
                    - Pos(x, y, z) * Cylinder(MOUNT_D / 2, t, align=(Align.CENTER, Align.CENTER, Align.MIN)))
            pads.append(ring)
    for x, y in PAD_POS:
        for z in (TOP, -t):
            p = box_on(x, y, PAD_W, PAD_W, t, z)
            p -= Pos(x, y, z) * Cylinder(PAD_HOLE_D / 2, t, align=(Align.CENTER, Align.CENTER, Align.MIN))
            pads.append(p)
    return Compound(pads)


# ---------------- components ----------------
def make_electrolytic_cap(x, y, d=7.8, h=10.0):
    """SMD aluminum electrolytic capacitor: black base + aluminum can + polarity stripe."""
    base_w = d + 0.3
    base = box_on(x, y, base_w, base_w, 1.0)
    # chamfer -Y corners to show polarity side
    can = Pos(x, y, TOP + 1.0) * Cylinder(d / 2, h - 1.0, align=(Align.CENTER, Align.CENTER, Align.MIN))
    can = fillet(can.edges().filter_by(GeomType.CIRCLE).group_by(Axis.Z)[-1], 0.4)
    # thin dark polarity crescent on the -Y side of the top face
    stripe_cyl = Pos(x, y, TOP + h - 0.02) * Cylinder(d / 2 - 0.45, 0.06, align=(Align.CENTER, Align.CENTER, Align.MIN))
    stripe_cut = Pos(x, y - d / 2 + 1.4, TOP + h - 0.05) * Box(d, 2.8, 0.2, align=(Align.CENTER, Align.CENTER, Align.MIN))
    stripe = stripe_cyl & stripe_cut
    return base + stripe, can


def make_lm2596(x=-5.6, y=2.6):
    """LM2596S in TO-263-5 (D2PAK-5): tab at +Y, 5 gull-wing leads at -Y."""
    body = box_on(x, y, 10.1, 8.8, 4.4, TOP + 0.15)
    body = chamfer(body.edges().group_by(Axis.Z)[-1], 0.3)

    tab = box_on(x, y + 4.4 + 0.85, 10.0, 1.7, 1.3, TOP)
    leads = [tab]
    for i in range(-2, 3):
        lx = x + i * 1.70
        # horizontal exit from body -> angled drop -> flat foot on PCB
        leads.append(box_on(lx, y - 4.4 - 0.7, 0.85, 1.5, 0.45, TOP + 1.4))
        leads.append(box_on(lx, y - 4.4 - 1.5, 0.85, 0.5, 1.8, TOP + 0.05))
        leads.append(box_on(lx, y - 4.4 - 2.3, 0.85, 1.8, 0.35, TOP))
    return body, Compound(leads)


def make_diode(x=-5.6, y=-8.2):
    """SS34 SMB Schottky diode."""
    body = box_on(x, y, 4.4, 2.6, 2.0, TOP + 0.1)
    leads = Compound([box_on(x + s * 2.4, y, 0.9, 2.0, 0.5, TOP) for s in (-1, 1)])
    return body, leads


def make_inductor(x=5.6, y=-2.4):
    """12 x 12 x 6.8 mm shielded SMD power inductor (330/470 uH)."""
    with BuildSketch() as sk:
        fillet(Rectangle(12.0, 12.0).vertices(), 2.0)
    core = Pos(x, y, TOP + 0.2) * extrude(sk.sketch, 6.6)
    core = chamfer(core.edges().group_by(Axis.Z)[-1], 0.4)
    # subtle circular drum relief on top
    drum = Pos(x, y, TOP + 6.75) * Cylinder(4.6, 0.25, align=(Align.CENTER, Align.CENTER, Align.MIN))
    body = core + drum
    tabs = Compound([box_on(x, y + s * 5.2, 4.0, 2.0, 0.25, TOP) for s in (-1, 1)])
    return body, tabs


def make_trimmer(x=5.5, y=6.5):
    """3296W blue multi-turn trimmer potentiometer with brass adjustment screw."""
    body = box_on(x, y, 9.5, 4.8, 10.0)
    screw = Pos(x - 3.3, y, TOP + 10.0) * Cylinder(1.15, 1.4, align=(Align.CENTER, Align.CENTER, Align.MIN))
    slot = Pos(x - 3.3, y, TOP + 10.8) * Box(2.5, 0.45, 0.7, align=(Align.CENTER, Align.CENTER, Align.MIN))
    screw -= slot
    return body, screw


def make_smd(x, y, l, w, h, rot=0.0):
    end = min(0.35, l * 0.25)
    body = Pos(x, y, TOP) * Rot(0, 0, rot) * Box(l - 2 * end, w, h, align=(Align.CENTER, Align.CENTER, Align.MIN))
    ends = Compound([
        Pos(x, y, TOP) * Rot(0, 0, rot) * Pos(s * (l / 2 - end / 2), 0, 0)
        * Box(end, w + 0.02, h + 0.02, align=(Align.CENTER, Align.CENTER, Align.MIN))
        for s in (-1, 1)
    ])
    return body, ends


def make_silk():
    t = 0.02
    z = TOP + 0.036
    return Compound([
        Pos(-19.5, 5.4, z) * extrude(Text("IN+", 1.35), t),
        Pos(-19.2, -6.1, z) * extrude(Text("IN-", 1.35), t),
        Pos(16.6, 6.8, z) * extrude(Text("OUT+", 1.25), t),
        Pos(19.4, -5.0, z) * extrude(Text("OUT-", 1.25), t),
    ])


def build():
    parts = {k: [] for k in COLORS}
    parts["pcb"].append(make_pcb())
    parts["pads"].append(make_pads())
    parts["silk"].append(make_silk())

    # Input & output SMD electrolytic capacitors
    for cx, cy in ((-15.6, -1.5), (16.4, 1.6)):
        c_base, c_can = make_electrolytic_cap(cx, cy)
        parts["ic"].append(c_base)
        parts["cap_can"].append(c_can)

    # LM2596S regulator
    ic_body, ic_leads = make_lm2596()
    parts["ic"].append(ic_body)
    parts["metal"].append(ic_leads)

    # SS34 Schottky diode
    d_body, d_leads = make_diode()
    parts["ic"].append(d_body)
    parts["metal"].append(d_leads)

    # Power inductor
    ind_body, ind_tabs = make_inductor()
    parts["inductor"].append(ind_body)
    parts["metal"].append(ind_tabs)

    # Blue 3296W trimmer
    tr_body, tr_screw = make_trimmer()
    parts["trimmer"].append(tr_body)
    parts["brass"].append(tr_screw)

    # Small SMD passives & power LED
    for x, y, rot in ((0.0, 5.2, 90), (0.0, 7.6, 90)):
        cb, ce = make_smd(x, y, 1.6, 0.8, 0.7, rot)
        parts["passive_c"].append(cb)
        parts["metal"].append(ce)
    rb, re = make_smd(11.8, 7.6, 1.6, 0.8, 0.5, 90)
    parts["passive_r"].append(rb)
    parts["metal"].append(re)
    lb, le = make_smd(13.5, 7.6, 1.6, 0.8, 0.6, 90)
    parts["led"].append(lb)
    parts["metal"].append(le)

    out = {}
    for k, v in parts.items():
        if v:
            c = Compound([s for x in v for s in x.solids()])
            c.label, c.material = k, MATERIALS[k]
            c.color = Color(COLORS[k])
            out[k] = c
    return out


def make_lm2596_module():
    """Build the LM2596 buck converter module as a labeled Compound with joints."""
    parts = build()
    mod = Compound(children=list(parts.values()), label="LM2596_buck_module")
    RigidJoint("bottom", mod, Location())
    RigidJoint("top", mod, Location((0, 0, PCB_T)))
    return mod


if __name__ == "__main__":
    here = os.path.dirname(os.path.abspath(__file__))
    mod = make_lm2596_module()
    export_step(mod, os.path.join(here, f"{mod.label}.step"))
    bb = mod.bounding_box()
    print(mod.label, "bbox", bb.size, "min", bb.min, "max", bb.max)
    for c in mod.children:
        print(f"  {c.label:12s} {c.mass():7.3f} g")
    print(f"  {'TOTAL':12s} {mod.mass():7.3f} g")
    if "--show" in sys.argv:
        from ocp_viewer import set_port, show
        set_port(3939)
        show(mod)
