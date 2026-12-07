"""BTS7960 IBT-2 H-bridge driver module, modeled with build123d.

Origin: PCB center, PCB bottom face at Z=0, top face at Z=PCB_T.
+X along the terminal edge (49.3 mm), +Y toward the header edge (49.6 mm).
The screw terminals sit on the -Y edge, the heatsink hangs below (-Z).
"""
from build123d import *

# ---------------- key dimensions (mm) ----------------
PCB_X, PCB_Y, PCB_T = 49.3, 49.6, 1.6
HOLE_PITCH = 40.0            # mounting holes, center to center (both axes)
HOLE_D = 3.2                 # M3 clearance
PAD_D = 6.0
CORNER_CHAMFER = 3.5

HS_LEN = 31.9                # heatsink along Y (fin length)
HS_H = 22.8                  # heatsink height below PCB
HS_FINS = 8
HS_W = 45.6                  # heatsink width across fins (X)
HS_BASE_T = 4.0
FIN_TIP_T = 1.5
FIN_ROOT_T = 3.0
HS_Y0 = 14.6                 # heatsink edge on the header side (clears header pins + labels)

TOP = PCB_T


def at(x, y, z=TOP):
    return Pos(x, y, z)


# ---------------- PCB ----------------
def make_pcb():
    outline = Rectangle(PCB_X, PCB_Y)
    outline = chamfer(outline.vertices(), CORNER_CHAMFER)
    pcb = extrude(outline, PCB_T)
    hx = hy = HOLE_PITCH / 2
    for x in (-hx, hx):
        for y in (-hy, hy):
            pcb -= Pos(x, y, 0) * Cylinder(HOLE_D / 2, PCB_T, align=(Align.CENTER, Align.CENTER, Align.MIN))
    return pcb


def make_pads():
    hx = hy = HOLE_PITCH / 2
    pads = []
    for x in (-hx, hx):
        for y in (-hy, hy):
            for z0 in (PCB_T, -0.035):
                ring = Pos(x, y, z0) * (
                    Cylinder(PAD_D / 2, 0.035, align=(Align.CENTER, Align.CENTER, Align.MIN))
                    - Cylinder(HOLE_D / 2, 0.035, align=(Align.CENTER, Align.CENTER, Align.MIN))
                )
                pads.append(ring)
    return Compound(pads)


# ---------------- heatsink ----------------
def make_heatsink():
    pitch = (HS_W - FIN_TIP_T) / (HS_FINS - 1)
    x0 = -HS_W / 2 + FIN_TIP_T / 2
    with BuildSketch(Plane.XZ) as sk:
        with Locations((0, -HS_BASE_T / 2)):
            Rectangle(HS_W, HS_BASE_T)
        for i in range(HS_FINS):
            cx = x0 + i * pitch
            # outer fins keep a flat outside face
            lt = FIN_TIP_T / 2 if i == 0 else FIN_ROOT_T / 2
            rt = FIN_TIP_T / 2 if i == HS_FINS - 1 else FIN_ROOT_T / 2
            Polygon(
                (cx - lt, -HS_BASE_T + 0.01),
                (cx + rt, -HS_BASE_T + 0.01),
                (cx + FIN_TIP_T / 2, -HS_H),
                (cx - FIN_TIP_T / 2, -HS_H),
                align=None,
            )
    # Plane.XZ normal is -Y, so extrude toward -Y from the header side
    hs = Pos(0, HS_Y0, 0) * extrude(sk.sketch, HS_LEN)
    # rounded groove roots between fins
    for i in range(HS_FINS - 1):
        cx = x0 + (i + 0.5) * pitch
        hs -= Pos(cx, HS_Y0 - HS_LEN / 2, -HS_BASE_T) * Rot(90, 0, 0) * Cylinder(
            (pitch - FIN_ROOT_T) / 2, HS_LEN + 1
        )
    # fine longitudinal ridges on the two outer faces
    for side in (-1, 1):
        for k in range(12):
            z = -HS_BASE_T - 1.0 - k * 1.5
            groove = Pos(side * HS_W / 2, HS_Y0 - HS_LEN / 2, z) * Box(0.3, HS_LEN + 1, 0.4)
            hs -= groove
    return hs


# ---------------- components ----------------
def make_to263_7(x, y, rot=0):
    """BTS7960 (PG-TO263-7). Leads point to +Y before rotation."""
    body_w, body_l, body_h = 10.0, 9.2, 4.4
    tab = Pos(0, -body_l / 2 - 0.6, 0) * Box(10.0, 1.2, 0.5, align=(Align.CENTER, Align.CENTER, Align.MIN))
    body = Box(body_w, body_l, body_h, align=(Align.CENTER, Align.CENTER, Align.MIN))
    body = fillet(body.edges().group_by(Axis.Z)[-1], 0.3)
    leads = []
    for i in range(7):
        lx = (i - 3) * 1.27
        leads.append(Pos(lx, body_l / 2 + 1.0, 1.0) * Box(0.6, 2.0, 0.5))
        leads.append(Pos(lx, body_l / 2 + 2.2, 0.55) * Rot(-60, 0, 0) * Box(0.6, 1.4, 0.5))
        leads.append(Pos(lx, body_l / 2 + 3.6, 0.25) * Box(0.6, 1.6, 0.5))
    pkg_body = Rot(0, 0, rot) * body
    pkg_metal = Rot(0, 0, rot) * Compound([tab] + leads)
    return at(x, y) * pkg_body, at(x, y) * pkg_metal


def make_soic20(x, y, rot=0):
    """74HC244 SOIC-20 wide (7.5 x 12.8). Long axis along X before rotation."""
    body = Box(12.8, 7.5, 2.35, align=(Align.CENTER, Align.CENTER, Align.MIN))
    body = Pos(0, 0, 0.15) * body
    leads = []
    for i in range(10):
        lx = (i - 4.5) * 1.27
        for s in (-1, 1):
            leads.append(Pos(lx, s * 4.4, 1.0) * Box(0.45, 1.4, 0.25))
            leads.append(Pos(lx, s * 4.95, 0.12) * Box(0.45, 0.8, 0.25))
            leads.append(Pos(lx, s * 4.65, 0.55) * Box(0.45, 0.25, 0.9))
    return at(x, y) * Rot(0, 0, rot) * body, at(x, y) * Rot(0, 0, rot) * Compound(leads)


def make_terminal_2p(x, y):
    """5.08 mm 2-pole screw terminal (KF301 style); wire entries face -Y."""
    w, d, h = 10.16, 7.6, 10.0
    blk = Box(w, d, h, align=(Align.CENTER, Align.CENTER, Align.MIN))
    # stepped top: screw side lower toward the front
    blk -= Pos(0, -d / 2, h) * Box(w + 1, 3.2, 2.0, align=(Align.CENTER, Align.MIN, Align.MAX))
    metal = []
    for sx in (-2.54, 2.54):
        # wire entry window
        blk -= Pos(sx, -d / 2, 2.0) * Box(3.4, 6.0, 3.6, align=(Align.CENTER, Align.CENTER, Align.MIN))
        # screw well on top
        blk -= Pos(sx, 0.6, h) * Cylinder(1.9, 3.0, align=(Align.CENTER, Align.CENTER, Align.MAX))
        screw = Pos(sx, 0.6, h - 3.0) * Cylinder(1.6, 2.2, align=(Align.CENTER, Align.CENTER, Align.MIN))
        screw -= Pos(sx, 0.6, h - 0.8) * Box(3.4, 0.5, 1.0, align=(Align.CENTER, Align.CENTER, Align.MIN))
        metal.append(screw)
        metal.append(Pos(sx, 0.6, -PCB_T - 3.0) * Box(1.0, 0.6, 3.0, align=(Align.CENTER, Align.CENTER, Align.MIN)))
    return at(x, y) * blk, at(x, y) * Compound(metal)


def make_ecap(x, y, d=10.0, h=17.0):
    """330 uF / 50 V radial electrolytic."""
    can = Cylinder(d / 2, h, align=(Align.CENTER, Align.CENTER, Align.MIN))
    can = fillet(can.edges().group_by(Axis.Z)[-1], 0.6)
    # sleeve groove near the bottom
    can -= Pos(0, 0, 1.2) * (Cylinder(d / 2 + 1, 0.6) - Cylinder(d / 2 - 0.25, 0.6))
    top = Pos(0, 0, h - 0.05) * Cylinder(d / 2 - 0.8, 0.1, align=(Align.CENTER, Align.CENTER, Align.MIN))
    vent = Pos(0, 0, h) * (Box(d - 3, 0.5, 0.15) + Box(0.5, d - 3, 0.15))
    return at(x, y, TOP + 0.3) * can, at(x, y, TOP + 0.3) * (top - vent)


def make_header_2x4(x, y):
    """2x4 2.54 mm male pin header, vertical."""
    base = Box(4 * 2.54, 2 * 2.54, 2.5, align=(Align.CENTER, Align.CENTER, Align.MIN))
    pins = []
    for i in range(4):
        for j in range(2):
            px, py = (i - 1.5) * 2.54, (j - 0.5) * 2.54
            pins.append(Pos(px, py, -PCB_T - 3.0) * Box(0.64, 0.64, 3.0 + PCB_T + 8.5, align=(Align.CENTER, Align.CENTER, Align.MIN)))
    return at(x, y) * base, at(x, y) * Compound(pins)


def make_screw(x, y):
    """M3 pan-head screw fixing the board to the heatsink."""
    head = Cylinder(2.8, 1.8, align=(Align.CENTER, Align.CENTER, Align.MIN))
    head = fillet(head.edges().group_by(Axis.Z)[-1], 0.8)
    head -= Pos(0, 0, 1.4) * (Box(3.2, 0.6, 1) + Box(0.6, 3.2, 1))
    return at(x, y) * head


def make_chip(x, y, l=2.0, w=1.25, h=0.5, rot=0):
    body = Box(l, w, h, align=(Align.CENTER, Align.CENTER, Align.MIN))
    caps = [Pos(s * (l / 2 - 0.2), 0, 0) * Box(0.4, w + 0.02, h + 0.02, align=(Align.CENTER, Align.CENTER, Align.MIN)) for s in (-1, 1)]
    return at(x, y) * Rot(0, 0, rot) * body, at(x, y) * Rot(0, 0, rot) * Compound(caps)


# ---------------- assembly ----------------
def build():
    parts = {k: [] for k in ("pcb", "pads", "heatsink", "ic", "metal", "terminal", "ecap", "ecap_top", "plastic", "chip")}
    parts["pcb"].append(make_pcb())
    parts["pads"].append(make_pads())
    parts["heatsink"].append(make_heatsink())

    for px in (-3.0, 8.5):
        b, m = make_to263_7(px, -1.5)
        parts["ic"].append(b)
        parts["metal"].append(m)

    b, m = make_soic20(-15.5, 8.5)
    parts["ic"].append(b)
    parts["metal"].append(m)

    for tx in (-10.0, 0.6):
        b, m = make_terminal_2p(tx, -PCB_Y / 2 + 3.6)
        parts["terminal"].append(b)
        parts["metal"].append(m)

    can, top = make_ecap(12.3, -13.0)
    parts["ecap"].append(can)
    parts["ecap_top"].append(top)

    b, m = make_header_2x4(-8.0, 17.5)
    parts["plastic"].append(b)
    parts["metal"].append(m)

    parts["metal"].append(make_screw(16.5, 0.0))
    parts["metal"].append(make_screw(-11.5, 0.0))

    # resistor row + small caps
    for i in range(8):
        b, m = make_chip(-6.0 + i * 2.6, 9.8, rot=90)
        parts["chip"].append(b)
        parts["metal"].append(m)
    b, m = make_chip(-19.0, 1.5, rot=0)
    parts["chip"].append(b)
    parts["metal"].append(m)
    b, m = make_chip(16.5, 14.0, rot=0)
    parts["chip"].append(b)
    parts["metal"].append(m)

    return {k: Compound(v) for k, v in parts.items() if v}


COLORS = {
    "pcb": "#1f5fbf",
    "pads": "#d8d8d8",
    "heatsink": "#2a2a2e",
    "ic": "#151515",
    "metal": "#c8c8c8",
    "terminal": "#3cbf4a",
    "ecap": "#1a1a1a",
    "ecap_top": "#b0b0b0",
    "plastic": "#101010",
    "chip": "#2b2b2b",
}


if __name__ == "__main__":
    import sys
    parts = build()
    for name, shp in parts.items():
        shp.label = name
        shp.color = Color(COLORS[name])
    assy = Compound(list(parts.values()), label="IBT-2")
    export_step(assy, "ibt2.step")
    bb = assy.bounding_box()
    print("bbox", bb.size, bb.min, bb.max)
    if "--show" in sys.argv:
        from ocp_viewer import show, set_port
        set_port(3939)
        show(*parts.values(), names=list(parts.keys()), colors=[COLORS[k] for k in parts])
