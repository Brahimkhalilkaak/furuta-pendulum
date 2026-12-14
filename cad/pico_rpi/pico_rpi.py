"""Raspberry Pi Pico / Pico H, modeled with build123d.

Dimensions from the reference drawing (Raspberry-Pi-Pico-H-details-size-550x550w.jpg):
PCB 21.00 x 51.00 x 1.00 mm, 4x Ø2.1 mm mounting holes (11.40 x 47.00 mm pitch,
4.80 mm from side edges, 2.00 mm from top/bottom edges), 2x20 GPIO headers
(17.78 mm row pitch, 2.54 mm pin pitch, 48.26 mm span, 1.61 mm from side edges,
1.60 mm castellated pads), 3-pin DEBUG header at bottom (2.54 mm pitch, 1.60 mm
from bottom edge), Micro-USB receptacle 8.00 mm wide overhanging 1.30 mm at +Y.

Origin: board center, PCB bottom at Z=0, top face at Z=PCB_T.
+Y toward the Micro-USB port, +X to the right (pin 40/39 side).
"""
import os
import sys

from build123d import *
from bd_materials import finishes, glass, metals, plastics, resins

# ---------------- key dimensions (mm) ----------------
PCB_X, PCB_Y, PCB_T = 21.00, 51.00, 1.00
TOP = PCB_T

HOLE_PITCH_X = 11.40                   # 4.80 from each side edge
HOLE_EDGE_Y = 2.00                     # from top and bottom edges -> 47.00 pitch
HOLE_D = 2.10                          # M2 clearance
HOLE_PAD_D = 3.80

PIN_ROW_PITCH = 17.78                  # 1.61 from each side edge
PIN_PITCH = 2.54
N_PINS_SIDE = 20                       # 19 * 2.54 = 48.26 span
PIN_HOLE_D = 1.00
PIN_PAD_W = 1.60
CAST_D = 0.90                          # castellated edge notch diameter

DEBUG_Y = -PCB_Y / 2 + 1.60            # 1.60 from bottom edge
DEBUG_XS = (-PIN_PITCH, 0.0, PIN_PITCH)

USB_W = 8.00
USB_D = 5.60
USB_H = 2.80
USB_OVERHANG = 1.30                    # past +Y board edge

WITH_HEADERS = True


def box_on(x, y, l, w, h, z=TOP):
    return Pos(x, y, z) * Box(l, w, h, align=(Align.CENTER, Align.CENTER, Align.MIN))


def hole_positions():
    hx = HOLE_PITCH_X / 2
    hy = PCB_Y / 2 - HOLE_EDGE_Y
    return [(-hx, hy), (hx, hy), (-hx, -hy), (hx, -hy)]


def pin_positions():
    """Return (left_20, right_20, debug_3) pin hole centers."""
    rx = PIN_ROW_PITCH / 2
    y0 = (N_PINS_SIDE - 1) * PIN_PITCH / 2         # +24.13
    left = [(-rx, y0 - i * PIN_PITCH) for i in range(N_PINS_SIDE)]
    right = [(rx, y0 - i * PIN_PITCH) for i in range(N_PINS_SIDE)]
    debug = [(x, DEBUG_Y) for x in DEBUG_XS]
    return left, right, debug


# ---------------- PCB & pads ----------------
def make_pcb():
    pcb = Pos(0, 0, 0) * Box(PCB_X, PCB_Y, PCB_T, align=(Align.CENTER, Align.CENTER, Align.MIN))
    cuts = []
    for x, y in hole_positions():
        cuts.append(Pos(x, y, 0) * Cylinder(HOLE_D / 2, PCB_T, align=(Align.CENTER, Align.CENTER, Align.MIN)))
    left, right, debug = pin_positions()
    for x, y in left + right + debug:
        cuts.append(Pos(x, y, 0) * Cylinder(PIN_HOLE_D / 2, PCB_T, align=(Align.CENTER, Align.CENTER, Align.MIN)))
    # castellated half-holes along +/-X edges and bottom DEBUG edge
    for _, y in left:
        cuts.append(Pos(-PCB_X / 2, y, 0) * Cylinder(CAST_D / 2, PCB_T, align=(Align.CENTER, Align.CENTER, Align.MIN)))
        cuts.append(Pos(PCB_X / 2, y, 0) * Cylinder(CAST_D / 2, PCB_T, align=(Align.CENTER, Align.CENTER, Align.MIN)))
    for x, _ in debug:
        cuts.append(Pos(x, -PCB_Y / 2, 0) * Cylinder(CAST_D / 2, PCB_T, align=(Align.CENTER, Align.CENTER, Align.MIN)))
    return pcb - cuts


def make_pads():
    t = 0.035
    pads = []
    # mounting hole gold rings (top & bottom)
    for x, y in hole_positions():
        for z in (TOP, -t):
            ring = (Pos(x, y, z) * Cylinder(HOLE_PAD_D / 2, t, align=(Align.CENTER, Align.CENTER, Align.MIN))
                    - Pos(x, y, z) * Cylinder(HOLE_D / 2, t, align=(Align.CENTER, Align.CENTER, Align.MIN)))
            pads.append(ring)

    left, right, debug = pin_positions()
    pad_len = PCB_X / 2 - PIN_ROW_PITCH / 2 + 0.80  # from board edge past through-hole
    for side, grp in ((-1, left), (1, right)):
        cx = side * (PCB_X / 2 - pad_len / 2)
        for x, y in grp:
            for z in (TOP, -t):
                p = box_on(cx, y, pad_len, PIN_PAD_W, t, z)
                p -= Pos(x, y, z) * Cylinder(PIN_HOLE_D / 2, t, align=(Align.CENTER, Align.CENTER, Align.MIN))
                p -= Pos(side * PCB_X / 2, y, z) * Cylinder(CAST_D / 2, t, align=(Align.CENTER, Align.CENTER, Align.MIN))
                pads.append(p)

    # bottom DEBUG castellated pads
    d_len = 1.60 + 0.80
    cy = -PCB_Y / 2 + d_len / 2
    for x, y in debug:
        for z in (TOP, -t):
            p = box_on(x, cy, PIN_PAD_W, d_len, t, z)
            p -= Pos(x, y, z) * Cylinder(PIN_HOLE_D / 2, t, align=(Align.CENTER, Align.CENTER, Align.MIN))
            p -= Pos(x, -PCB_Y / 2, z) * Cylinder(CAST_D / 2, t, align=(Align.CENTER, Align.CENTER, Align.MIN))
            pads.append(p)
    return Compound(pads)


# ---------------- components ----------------
def make_micro_usb():
    """Micro-USB Type-B receptacle centered at +Y edge with 1.30 mm overhang."""
    y_front = PCB_Y / 2 + USB_OVERHANG
    y_center = y_front - USB_D / 2
    shell = box_on(0, y_center, USB_W, USB_D, USB_H)
    shell = chamfer(shell.edges().filter_by(Axis.Y).group_by(Axis.Z)[-1], 0.35)
    # cavity opening at front (+Y)
    cavity = Pos(0, y_front - 1.8, TOP + 0.45) * Box(
        USB_W - 1.0, 3.6, USB_H - 0.9, align=(Align.CENTER, Align.CENTER, Align.MIN)
    )
    shell -= cavity
    # inner plastic tongue
    tongue = Pos(0, y_front - 2.2, TOP + 1.15) * Box(
        USB_W - 2.6, 3.0, 0.55, align=(Align.CENTER, Align.CENTER, Align.MIN)
    )
    return shell, tongue


def make_bootsel(x=-3.5, y=13.5):
    """BOOTSEL tactile push-button (white body + oval button)."""
    base = box_on(x, y, 3.4, 4.4, 1.2)
    btn = Pos(x, y, TOP + 1.2) * Cylinder(1.15, 0.55, align=(Align.CENTER, Align.CENTER, Align.MIN))
    return base, btn


def make_rp2040(x=0.0, y=-0.5):
    """RP2040 QFN-56 (7.0 x 7.0 x 0.9 mm)."""
    body = box_on(x, y, 7.0, 7.0, 0.9)
    body = chamfer(body.edges().group_by(Axis.Z)[-1], 0.15)
    dot = Pos(x - 2.5, y + 2.5, TOP + 0.9) * Cylinder(0.35, 0.05)
    return body - dot


def make_smd(x, y, l, w, h, rot=0.0):
    """Generic 2-terminal SMD passive (body + metal end caps)."""
    end = min(0.35, l * 0.25)
    body = Pos(x, y, TOP) * Rot(0, 0, rot) * Box(l - 2 * end, w, h, align=(Align.CENTER, Align.CENTER, Align.MIN))
    ends = Compound([
        Pos(x, y, TOP) * Rot(0, 0, rot) * Pos(s * (l / 2 - end / 2), 0, 0)
        * Box(end, w + 0.02, h + 0.02, align=(Align.CENTER, Align.CENTER, Align.MIN))
        for s in (-1, 1)
    ])
    return body, ends


def make_silk():
    """Key silkscreen labels and simplified Raspberry Pi berry mark."""
    t = 0.02
    z = TOP + 0.036
    items = [
        Pos(-6.2, -11.0, z) * Rot(0, 0, 90) * extrude(Text("Raspberry Pi Pico", 1.25, align=(Align.MIN, Align.CENTER)), t),
        Pos(-5.8, 13.5, z) * Rot(0, 0, 90) * extrude(Text("BOOTSEL", 0.95), t),
        Pos(-5.7, 18.8, z) * extrude(Text("LED", 0.85), t),
        Pos(0.0, 19.8, z) * extrude(Text("USB", 0.9), t),
        Pos(0.0, -21.6, z) * extrude(Text("DEBUG", 0.95), t),
    ]
    # simplified berry icon (centered at x=0, y=-15.5)
    bx, by = 0.0, -15.5
    outer = Pos(bx, by, z) * (Cylinder(3.1, t, align=(Align.CENTER, Align.CENTER, Align.MIN))
                              - Cylinder(2.75, t, align=(Align.CENTER, Align.CENTER, Align.MIN)))
    items.append(outer)
    for lx in (-1.4, 1.4):
        leaf = Pos(bx + lx, by + 3.4, z) * (Cylinder(1.2, t, align=(Align.CENTER, Align.CENTER, Align.MIN))
                                            - Cylinder(0.9, t, align=(Align.CENTER, Align.CENTER, Align.MIN)))
        items.append(leaf)
    return Compound(items)


def make_headers():
    """Pico H headers: 2x20 downward male header with 3 crossbars + top 3-pin JST-SH debug."""
    left, right, _ = pin_positions()
    plastic, pins = [], []
    # 2x20 black plastic rails under PCB
    for grp in (left, right):
        n = len(grp)
        x = grp[0][0]
        cy = sum(p[1] for p in grp) / n
        plastic.append(Pos(x, cy, -2.5) * Box(2.5, n * PIN_PITCH, 2.5, align=(Align.CENTER, Align.CENTER, Align.MIN)))
        for px, py in grp:
            # 6.0 mm exposed below plastic + 2.5 mm plastic + 1.0 mm PCB + 0.35 mm solder tip on top
            pins.append(Pos(px, py, -8.5) * Box(0.64, 0.64, 9.85, align=(Align.CENTER, Align.CENTER, Align.MIN)))
    # 3 black plastic crossbars linking the two 20-pin rails (clearing M2 holes at y=+/-23.5)
    for y, dy in ((-18.5, 2.5), (0.0, 4.5), (18.5, 2.5)):
        plastic.append(Pos(0, y, -2.5) * Box(PIN_ROW_PITCH, dy, 2.5, align=(Align.CENTER, Align.CENTER, Align.MIN)))

    # top 3-pin JST-SH 1.0 mm right-angle debug connector (white housing, opening toward -Y)
    jw, jd, jh = 5.0, 4.2, 2.9
    jy = -PCB_Y / 2 + jd / 2 + 0.3
    jst = box_on(0, jy, jw, jd, jh)
    jst -= Pos(0, jy - 0.6, TOP + 0.45) * Box(jw - 1.0, jd - 0.8, jh - 0.9, align=(Align.CENTER, Align.CENTER, Align.MIN))
    jst_pins = [Pos(px, jy - 0.4, TOP + 1.3) * Box(0.3, 2.2, 0.3) for px in (-1.0, 0.0, 1.0)]
    return Compound(plastic), Compound(pins + jst_pins), jst


# ---------------- materials & assembly ----------------
COLORS = {
    "pcb": "#0c6b37",
    "pads": "#d4af37",
    "silk": "#f2f2f2",
    "ic": "#1e1e1e",
    "metal": "#c8c8c8",
    "button": "#f0f0ec",
    "led": "#60d060",
    "passive_c": "#a07850",
    "passive_r": "#181818",
    "header_plastic": "#1a1a1a",
    "header_pins": "#c8c8c8",
}

_GOLD = finishes.gold_plate()
_TIN = finishes.tin_plate()
MATERIALS = {
    "pcb": plastics.fr4(color=COLORS["pcb"]),
    "pads": metals.copper(finish=_GOLD),                                     # ENIG gold pads
    "silk": resins.custom_resin("Epoxy ink", 1500, color=COLORS["silk"]),
    "ic": resins.custom_resin("Epoxy mold compound", 1900, color=COLORS["ic"]),
    "metal": metals.stainless(),                                             # USB shell, crystal, ends
    "button": plastics.nylon(color=COLORS["button"]),
    "led": resins.custom_resin("Epoxy LED", 1400, color=COLORS["led"]),
    "passive_c": glass.custom_glass("BaTiO3 ceramic (MLCC)", 5500, transparent=False, color=COLORS["passive_c"]),
    "passive_r": glass.custom_glass("Alumina ceramic", 3900, transparent=False, color=COLORS["passive_r"]),
    "header_plastic": plastics.nylon(color=COLORS["header_plastic"]),
    "header_pins": metals.brass(finish=_TIN),
}


def build(with_headers=WITH_HEADERS):
    parts = {k: [] for k in COLORS}
    parts["pcb"].append(make_pcb())
    parts["pads"].append(make_pads())
    parts["silk"].append(make_silk())

    # Micro-USB receptacle
    usb_shell, usb_tongue = make_micro_usb()
    parts["metal"].append(usb_shell)
    parts["ic"].append(usb_tongue)

    # BOOTSEL button
    b_base, b_btn = make_bootsel()
    parts["button"].append(b_base)
    parts["button"].append(b_btn)

    # Green onboard LED (0603)
    led_body, led_ends = make_smd(-5.7, 20.5, 1.6, 0.8, 0.55)
    parts["led"].append(led_body)
    parts["metal"].append(led_ends)

    # Main ICs: RP2040, Flash (W25Q16), Buck-Boost (RT6150B), Power Inductor
    parts["ic"].append(make_rp2040(0.0, -0.5))
    parts["ic"].append(box_on(-3.6, 6.2, 2.4, 3.0, 0.8))                      # W25Q16 flash
    parts["ic"].append(box_on(2.6, 15.0, 2.5, 2.5, 0.85))                    # RT6150B regulator
    parts["ic"].append(box_on(5.8, 15.0, 2.8, 2.8, 1.5))                     # power inductor
    parts["ic"].append(box_on(4.4, 9.2, 1.6, 2.2, 0.7))                      # Schottky / MOSFET

    # 12 MHz crystal (silver metal lid)
    parts["metal"].append(box_on(-2.3, -9.2, 3.2, 2.5, 0.7))

    # Decoupling capacitors (MLCC)
    for x, y, l, w, h, rot in [
        (2.0, 12.2, 1.6, 0.8, 0.8, 90),
        (3.2, 12.2, 1.6, 0.8, 0.8, 90),
        (-0.8, 4.2, 1.0, 0.5, 0.5, 90),
        (0.2, 4.2, 1.0, 0.5, 0.5, 90),
        (1.2, 4.2, 1.0, 0.5, 0.5, 90),
        (2.4, 4.2, 1.0, 0.5, 0.5, 90),
        (0.0, -5.8, 1.0, 0.5, 0.5, 90),
        (0.9, -5.8, 1.0, 0.5, 0.5, 90),
    ]:
        cb, ce = make_smd(x, y, l, w, h, rot)
        parts["passive_c"].append(cb)
        parts["metal"].append(ce)

    # Small SMD resistors
    for x, y, rot in [(-2.0, 4.2, 90), (3.8, 4.2, 90), (5.2, -0.5, 0)]:
        rb, re = make_smd(x, y, 1.0, 0.5, 0.4, rot)
        parts["passive_r"].append(rb)
        parts["metal"].append(re)

    if with_headers:
        hp, hm, jst = make_headers()
        parts["header_plastic"].append(hp)
        parts["header_pins"].append(hm)
        parts["button"].append(jst)

    out = {}
    for k, v in parts.items():
        if v:
            c = Compound([s for x in v for s in x.solids()])     # flat, so mass() sees every solid
            c.label, c.material = k, MATERIALS[k]
            c.color = Color(COLORS[k])
            out[k] = c
    return out


MATERIAL = MATERIALS["pcb"]


def make_pico_rpi(with_headers=WITH_HEADERS):
    """Build the Raspberry Pi Pico as a single labeled Compound with joints."""
    parts = build(with_headers=with_headers)
    label = "Raspberry_Pi_Pico_H" if with_headers else "Raspberry_Pi_Pico"
    assy = Compound(children=list(parts.values()), label=label)
    RigidJoint("bottom", assy, Location())
    RigidJoint("top", assy, Location((0, 0, PCB_T)))
    RigidJoint("usb", assy, Location((0, PCB_Y / 2 + USB_OVERHANG, TOP + USB_H / 2)))
    return assy


if __name__ == "__main__":
    here = os.path.dirname(os.path.abspath(__file__))
    pico = make_pico_rpi(with_headers=False)
    export_step(pico, os.path.join(here, "pico_rpi.step"))
    pico_h = make_pico_rpi(with_headers=True)
    export_step(pico_h, os.path.join(here, "pico_rpi_headers.step"))

    shown = pico if "--no-headers" in sys.argv else pico_h
    bb = shown.bounding_box()
    print(shown.label, "bbox", bb.size, "min", bb.min, "max", bb.max)
    for c in shown.children:
        print(f"  {c.label:16s} {c.mass():7.3f} g")
    print(f"  {'TOTAL':16s} {shown.mass():7.3f} g")
    if "--show" in sys.argv:
        from ocp_viewer import set_port, show
        set_port(3939)
        show(shown)
