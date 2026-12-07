"""AS5600 magnetic angle encoder breakout, modeled with build123d.

Origin: board center, PCB bottom at Z=0, top face at Z=PCB_T.
+X toward the DIR/SCL/SDA/GPO header, +Y toward C1/C2/R1.
The AS5600 sensing center is at (CHIP_X, CHIP_Y) - align the magnet there.
"""
from build123d import *
from bd_materials import metals, plastics, resins, glass, finishes

# ---------------- key dimensions (mm) ----------------
PCB_X, PCB_Y, PCB_T = 23.3, 22.8, 1.6
CORNER_R = 2.0
HOLE_PITCH = 17.0            # mounting holes, center to center (both axes)
HOLE_D = 3.5
PIN_PITCH = 2.54
PIN_HOLE_D = 1.0
PIN_PAD_D = 1.7

# header positions (pin 1 = square pad)
LEFT_X, LEFT_Y0 = -7.0, 3.04           # VCC, OUT, GND
RIGHT_X, RIGHT_Y0 = 7.0, 4.31          # DIR, SCL, SDA, GPO
LEFT_PINS = ["VCC", "OUT", "GND"]
RIGHT_PINS = ["DIR", "SCL", "SDA", "GPO"]

CHIP_X, CHIP_Y = 0.0, 0.4              # SOIC-8 center (sensor axis)
PASSIVE_X = (-3.4, 0.0, 3.4)
TOP_ROW_Y, BOT_ROW_Y = 6.2, -7.4

WITH_HEADERS = False                    # module ships with loose headers

TOP = PCB_T


def box_on(x, y, l, w, h, z=TOP):
    return Pos(x, y, z) * Box(l, w, h, align=(Align.CENTER, Align.CENTER, Align.MIN))


def pin_positions():
    left = [(LEFT_X, LEFT_Y0 - i * PIN_PITCH) for i in range(len(LEFT_PINS))]
    right = [(RIGHT_X, RIGHT_Y0 - i * PIN_PITCH) for i in range(len(RIGHT_PINS))]
    return left, right


# ---------------- PCB ----------------
def make_pcb():
    sk = fillet(Rectangle(PCB_X, PCB_Y).vertices(), CORNER_R)
    pcb = extrude(sk, PCB_T)
    h = HOLE_PITCH / 2
    for x in (-h, h):
        for y in (-h, h):
            pcb -= Pos(x, y, 0) * Cylinder(HOLE_D / 2, PCB_T, align=(Align.CENTER, Align.CENTER, Align.MIN))
    left, right = pin_positions()
    for x, y in left + right:
        pcb -= Pos(x, y, 0) * Cylinder(PIN_HOLE_D / 2, PCB_T, align=(Align.CENTER, Align.CENTER, Align.MIN))
    return pcb


def make_pads():
    t = 0.035
    pads = []
    left, right = pin_positions()
    for grp in (left, right):
        for i, (x, y) in enumerate(grp):
            for z in (PCB_T, -t):
                if i == 0:
                    p = box_on(x, y, PIN_PAD_D, PIN_PAD_D, t, z)
                else:
                    p = Pos(x, y, z) * Cylinder(PIN_PAD_D / 2, t, align=(Align.CENTER, Align.CENTER, Align.MIN))
                p -= Pos(x, y, z) * Cylinder(PIN_HOLE_D / 2, t, align=(Align.CENTER, Align.CENTER, Align.MIN))
                pads.append(p)
    return Compound(pads)


def make_silk():
    t, w = 0.02, 0.2
    z = TOP + 0.035
    items = []

    def outline(cx, cy, l, h):
        frame = box_on(cx, cy, l, h, t, z) - box_on(cx, cy, l - 2 * w, h - 2 * w, t, z)
        items.append(frame)

    left, right = pin_positions()
    ly = sum(p[1] for p in left) / len(left)
    ry = sum(p[1] for p in right) / len(right)
    outline(LEFT_X, ly, 2.6, len(left) * PIN_PITCH + 0.2)
    outline(RIGHT_X, ry, 2.6, len(right) * PIN_PITCH + 0.2)
    # pin-1 boxes
    outline(LEFT_X, left[0][1], 2.2, 2.2)
    outline(RIGHT_X, right[0][1], 2.2, 2.2)
    for x in PASSIVE_X:
        for y in (TOP_ROW_Y, BOT_ROW_Y):
            outline(x, y, 1.9, 3.2)
    # pin labels
    for (x, y), name in zip(left, LEFT_PINS):
        items.append(Pos(x - 2.4, y, z) * extrude(Text(name, 0.95, align=(Align.MAX, Align.CENTER)), t))
    for (x, y), name in zip(right, RIGHT_PINS):
        items.append(Pos(x + 1.7, y, z) * extrude(Text(name, 0.95, align=(Align.MIN, Align.CENTER)), t))
    for x, name in zip(PASSIVE_X, ("C1", "C2", "R1")):
        items.append(Pos(x, TOP_ROW_Y + 2.4, z) * extrude(Text(name, 1.0), t))
    for x, name in zip(PASSIVE_X, ("R3", "R2", "R4")):
        items.append(Pos(x, BOT_ROW_Y - 2.4, z) * extrude(Text(name, 1.0), t))
    return Compound(items)


# ---------------- components ----------------
def make_soic8(x, y):
    """AS5600 SOIC-8: body 3.9 (X) x 4.9 (Y), leads on the +/-X sides."""
    body = box_on(x, y, 3.9, 4.9, 1.45, TOP + 0.1)
    body = chamfer(body.edges().group_by(Axis.Z)[-1], 0.15)
    dot = Pos(x - 1.2, y + 1.7, TOP + 1.55) * Cylinder(0.3, 0.05)
    body -= dot
    leads = []
    for i in range(4):
        ly = y + (1.5 - i) * 1.27
        for s in (-1, 1):
            leads.append(Pos(x + s * 2.3, ly, TOP + 0.8) * Box(0.8, 0.42, 0.2))
            leads.append(Pos(x + s * 2.65, ly, TOP + 0.45) * Box(0.2, 0.42, 0.8))
            leads.append(Pos(x + s * 2.85, ly, TOP + 0.1) * Box(0.6, 0.42, 0.2))
    return body, Compound(leads)


def make_0805(x, y, cap=False):
    l, w, h = 2.0, 1.25, 0.6 if not cap else 0.85
    body = Pos(x, y, 0) * box_on(0, 0, w, l - 0.8, h)
    ends = Compound([
        Pos(x, y + s * (l / 2 - 0.2), 0) * box_on(0, 0, w + 0.02, 0.4, h + 0.02) for s in (-1, 1)
    ])
    pads = Compound([
        Pos(x, y + s * 1.0, 0) * box_on(0, 0, 1.4, 1.0, 0.035) for s in (-1, 1)
    ])
    return body, ends, pads


def make_headers():
    """Straight 2.54 male headers, plastic under the board, long pins down."""
    left, right = pin_positions()
    plastic, pins = [], []
    for grp in (left, right):
        n = len(grp)
        cy = sum(p[1] for p in grp) / n
        x = grp[0][0]
        plastic.append(Pos(x, cy, -2.5) * Box(2.5, n * PIN_PITCH, 2.5, align=(Align.CENTER, Align.CENTER, Align.MIN)))
        for px, py in grp:
            pins.append(Pos(px, py, -2.5 - 6.0) * Box(0.64, 0.64, 6.0 + 2.5 + PCB_T + 1.5, align=(Align.CENTER, Align.CENTER, Align.MIN)))
    return Compound(plastic), Compound(pins)


# ---------------- assembly ----------------
COLORS = {
    "pcb": "#f4f4f2",
    "pads": "#d0d0d0",
    "silk": "#111111",
    "ic": "#1a1a1a",
    "metal": "#c8c8c8",
    "passive_r": "#151515",
    "passive_c": "#a08060",
    "header_plastic": "#e8c020",
    "header_pins": "#d0d0d0",
}


_TIN = finishes.tin_plate()
MATERIALS = {          # bd_materials per group (mass + render look); colors kept from COLORS
    "pcb": plastics.fr4(color=COLORS["pcb"]),
    "pads": metals.copper(finish=_TIN),                                      # HASL pads
    "silk": resins.custom_resin("Epoxy ink", 1500, color=COLORS["silk"]),
    "ic": resins.custom_resin("Epoxy mold compound", 1900, color=COLORS["ic"]),
    "metal": metals.copper(finish=_TIN),                                     # leads / terminations
    "passive_r": glass.custom_glass("Alumina ceramic", 3900, transparent=False, color=COLORS["passive_r"]),
    "passive_c": glass.custom_glass("BaTiO3 ceramic (MLCC)", 5500, transparent=False, color=COLORS["passive_c"]),
    "header_plastic": plastics.nylon(color=COLORS["header_plastic"]),
    "header_pins": metals.brass(finish=_TIN),
}


def build(with_headers=WITH_HEADERS):
    parts = {k: [] for k in COLORS}
    parts["pcb"].append(make_pcb())
    parts["pads"].append(make_pads())
    parts["silk"].append(make_silk())
    b, l = make_soic8(CHIP_X, CHIP_Y)
    parts["ic"].append(b)
    parts["metal"].append(l)
    for i, x in enumerate(PASSIVE_X):
        for y, is_cap in ((TOP_ROW_Y, i < 2), (BOT_ROW_Y, False)):
            body, ends, pads = make_0805(x, y, cap=is_cap)
            parts["passive_c" if is_cap else "passive_r"].append(body)
            parts["metal"].append(ends)
            parts["pads"].append(pads)
    if with_headers:
        p, m = make_headers()
        parts["header_plastic"].append(p)
        parts["header_pins"].append(m)
    out = {}
    for k, v in parts.items():
        if v:
            c = Compound([s for x in v for s in x.solids()])     # flat, so mass() sees every solid
            c.label, c.material = k, MATERIALS[k]
            c.color = Color(COLORS[k])
            out[k] = c
    return out


if __name__ == "__main__":
    import sys
    parts = build()
    export_step(Compound(list(parts.values()), label="AS5600"), "as5600.step")
    hp = build(with_headers=True)
    export_step(Compound(list(hp.values()), label="AS5600_headers"), "as5600_headers.step")
    bb = Compound(list(parts.values())).bounding_box()
    print("bbox", bb.size, bb.min, bb.max)
    if "--show" in sys.argv:
        from ocp_viewer import show, set_port
        set_port(3939)
        shown = hp if "--headers" in sys.argv else parts
        show(*shown.values(), names=list(shown.keys()))
