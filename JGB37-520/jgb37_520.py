"""JGB37-520 encoder gear motor, modeled with build123d.

Origin: gearbox axis, gearbox front (mounting) face at Z=0.
Output shaft points +Z, motor/encoder extend toward -Z.
The output shaft is eccentric (offset along -Y); the 6xM3 mounting
holes are on the gearbox axis (PCD 31).
"""
from build123d import *

# ---------------- key dimensions (mm) ----------------
GB_D = 37.0                  # gearbox diameter
GB_L = 24.0                  # "L": depends on ratio (approx. 19 / 21 / 24 / 26.5)
MOTOR_D = 32.0
MOTOR_L = 22.0
ENC_L = 11.75                # motor end -> back of encoder connector
ENC_D = 32.0

SHAFT_OFFSET = 7.0           # output shaft eccentricity (toward -Y)
BOSS_D, BOSS_L = 12.0, 6.0
SHAFT_D, SHAFT_L = 6.0, 15.5
D_FLAT, D_FLAT_L = 5.5, 12.0

HOLE_PCD = 31.0
HOLE_N = 6
HOLE_D = 2.5                 # M3 tap drill
HOLE_DEPTH = 4.0

WIRE_LEN = 40.0              # cable stub length modeled (real cable: 144 mm)
WIRE_COLORS = ["#d01010", "#151515", "#e0c020", "#20a040", "#2050d0", "#f0f0f0"]

SX, SY = 0.0, -SHAFT_OFFSET


def cyl(r, h, z0=0.0, x=0.0, y=0.0):
    return Pos(x, y, z0) * Cylinder(r, h, align=(Align.CENTER, Align.CENTER, Align.MIN))


# ---------------- gearbox ----------------
def make_gearbox():
    gb = cyl(GB_D / 2, GB_L, -GB_L)
    gb = chamfer(gb.edges().group_by(Axis.Z)[-1], 0.6)
    gb = chamfer(gb.edges().group_by(Axis.Z)[0], 0.4)
    # seam groove between front cover and gear housing
    gb -= cyl(GB_D / 2 + 1, 0.5, -7.0) - cyl(GB_D / 2 - 0.3, 0.5, -7.0)
    # shallow recessed ring on the front face (outside the PCD 31 holes)
    gb -= cyl(GB_D / 2 - 0.9, 0.3, -0.3) - cyl(GB_D / 2 - 1.5, 0.3, -0.3)
    # 6x M3 tapped holes on PCD 31
    for loc in PolarLocations(HOLE_PCD / 2, HOLE_N, start_angle=0):
        gb -= loc * Pos(0, 0, -HOLE_DEPTH) * Cylinder(
            HOLE_D / 2, HOLE_DEPTH, align=(Align.CENTER, Align.CENTER, Align.MIN)
        )
    return gb


def make_front_screws():
    heads = []
    for loc in PolarLocations(14.8, 3, start_angle=90):
        h = cyl(1.9, 0.8)
        h = fillet(h.edges().group_by(Axis.Z)[-1], 0.4)
        h -= Pos(0, 0, 0.6) * (Box(2.6, 0.4, 0.6) + Box(0.4, 2.6, 0.6))
        heads.append(loc * h)
    return Compound(heads)


def make_output():
    boss = cyl(BOSS_D / 2, BOSS_L, 0, SX, SY)
    boss = chamfer(boss.edges().group_by(Axis.Z)[-1], 0.4)
    shaft = cyl(SHAFT_D / 2, SHAFT_L, BOSS_L, SX, SY)
    shaft = chamfer(shaft.edges().group_by(Axis.Z)[-1], 0.4)
    # D-flat: 5.5 across, 12 long from the tip, flat facing +Y
    cut = SHAFT_D - D_FLAT
    shaft -= Pos(SX, SY + SHAFT_D / 2 - cut, BOSS_L + SHAFT_L - D_FLAT_L) * Box(
        SHAFT_D + 1, cut + 1, D_FLAT_L + 1, align=(Align.CENTER, Align.MIN, Align.MIN)
    )
    return boss, shaft


# ---------------- motor ----------------
def make_motor():
    z0 = -GB_L - MOTOR_L
    can = cyl(MOTOR_D / 2, MOTOR_L, z0)
    can = fillet(can.edges().group_by(Axis.Z)[0], 0.8)
    # rolled groove near the gearbox joint
    can -= cyl(MOTOR_D / 2 + 1, 0.7, -GB_L - 3.0) - cyl(MOTOR_D / 2 - 0.35, 0.7, -GB_L - 3.0)
    return can


# ---------------- encoder ----------------
def make_encoder():
    zm = -GB_L - MOTOR_L                 # motor rear face
    ring = cyl(ENC_D / 2 + 0.6, 2.2, zm - 2.2) - cyl(ENC_D / 2 - 1.5, 2.2, zm - 2.2)
    pcb_z = zm - 2.2 - 1.6
    pcb = cyl(ENC_D / 2, 1.6, pcb_z)
    magnet = cyl(6.5, 3.0, pcb_z - 3.0)
    # magnet sits on the motor shaft through the PCB
    hall = Compound([
        Pos(x, y, pcb_z - 0.8) * Box(2.9, 1.6, 0.8, align=(Align.CENTER, Align.CENTER, Align.MIN))
        for x, y in ((-8.5, 1.5), (8.5, 1.5))
    ])
    # motor terminal tabs passing through the PCB
    tabs = Compound([
        Pos(x, -12.0, pcb_z - 1.5) * Box(2.0, 0.4, 3.5, align=(Align.CENTER, Align.CENTER, Align.MIN))
        for x in (-6.0, 6.0)
    ])
    # PH2.0 6-pin connector at the +Y edge; wires exit radially (+Y)
    conn_back = zm - ENC_L               # connector back = ENC_L behind the motor
    c_len, c_dep, c_h = 13.9, 4.5, pcb_z - conn_back
    conn_y = ENC_D / 2 - c_dep / 2 - 0.5
    conn = Pos(0, conn_y, pcb_z) * Box(c_len, c_dep, c_h, align=(Align.CENTER, Align.CENTER, Align.MAX))
    # wire entry opening on the radial face
    conn -= Pos(0, conn_y + c_dep / 2, (conn_back + pcb_z) / 2) * Box(c_len - 1.6, 1.2, c_h - 1.6)
    return ring, pcb, magnet, hall, tabs, conn, conn_y + c_dep / 2, (conn_back + pcb_z) / 2


def make_wires(y_exit, z_mid):
    wires = []
    pitch = 2.0
    for i, col in enumerate(WIRE_COLORS):
        x = (i - 2.5) * pitch
        pts = [
            (x, y_exit - 1.0, z_mid),
            (x, y_exit + 6.0, z_mid),
            (x * 1.3, y_exit + 12.0, z_mid - 8.0),
            (x * 1.6, y_exit + 16.0, z_mid - WIRE_LEN * 0.6),
        ]
        path = Spline(*pts)
        prof = Plane(origin=path @ 0, z_dir=path % 0) * Circle(0.65)
        w = sweep(prof, path)
        w.color = Color(col)
        wires.append(w)
    return wires


# ---------------- assembly ----------------
COLORS = {
    "gearbox": "#c9ccd0",
    "screws": "#9a9ea3",
    "boss": "#b8bcc0",
    "shaft": "#e2e4e6",
    "motor": "#d7d9dc",
    "enc_ring": "#202020",
    "enc_pcb": "#121212",
    "magnet": "#2a2a2a",
    "hall": "#303030",
    "tabs": "#c8a050",
    "connector": "#f2f0e8",
}


def build():
    boss, shaft = make_output()
    ring, pcb, magnet, hall, tabs, conn, y_exit, z_mid = make_encoder()
    parts = {
        "gearbox": make_gearbox(),
        "screws": make_front_screws(),
        "boss": boss,
        "shaft": shaft,
        "motor": make_motor(),
        "enc_ring": ring,
        "enc_pcb": pcb,
        "magnet": magnet,
        "hall": hall,
        "tabs": tabs,
        "connector": conn,
    }
    for k, s in parts.items():
        s.label = k
        s.color = Color(COLORS[k])
    wires = make_wires(y_exit, z_mid)
    for i, w in enumerate(wires):
        w.label = f"wire_{i}"
    return parts, wires


if __name__ == "__main__":
    import sys
    parts, wires = build()
    body = Compound(list(parts.values()), label="body")
    assy = Compound([body, Compound(wires, label="wires")], label="JGB37-520")
    export_step(assy, "jgb37_520.step")
    bb = Compound(list(parts.values())).bounding_box()
    print("bbox (no wires)", bb.size, bb.min, bb.max)
    if "--show" in sys.argv:
        from ocp_viewer import show, set_port
        set_port(3939)
        objs = list(parts.values()) + wires
        show(*objs, names=[o.label for o in objs])
