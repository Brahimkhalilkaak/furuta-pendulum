"""
Generate the complete, wired KiCad 10 schematic for the Furuta pendulum electronics.

Standard parts use native KiCad 10 library symbols (Device, Switch, Connector,
Connector_Generic, power). Only the custom off-the-shelf modules without a
standard KiCad symbol are defined in the local project library (furuta.kicad_sym):
  - Pico_H (Raspberry Pi Pico H, true physical DIP-40 pinout: 1..20 L, 40..21 R)
  - LM2596_Buck (12 V -> 5 V buck converter module)
  - BTS7960_IBT2 (dual half-bridge motor driver module)
  - AS5600 (12-bit magnetic pendulum angle sensor breakout)
  - SlipRing_6 (6-circuit stator/rotor signal slip ring)

Run:
    python electronics/gen_schematic.py
"""

from __future__ import annotations

import copy
import json
import math
import os
import uuid
from dataclasses import dataclass, field

from kiutils.symbol import Symbol, SymbolPin, SyRect, SymbolLib
from kiutils.schematic import (
    Schematic, SchematicSymbol, Connection, Junction, LocalLabel, Property,
    Effects, Position, SymbolProjectInstance, SymbolProjectPath, NoConnect,
    Text, TitleBlock, Rectangle,
)
from kiutils.items.common import Font, Stroke, Fill, Justify, PageSettings, ColorRGBA

HERE = os.path.dirname(os.path.abspath(__file__))
KICAD_SYMBOLS = r"C:\Program Files\KiCad\10.0\share\kicad\symbols"

FONT_LABEL = Font(height=1.27, width=1.27)
FONT_PROP = Font(height=1.15, width=1.15)
FONT_PIN = Font(height=1.0, width=1.0)
FONT_TITLE = Font(height=2.2, width=2.2, bold=True)
FONT_NOTE = Font(height=1.1, width=1.1)
FONT_SUB = Font(height=1.27, width=1.27, bold=True)

PIN_LEN = 2.54
GRID = 2.54


def snap(v: float) -> float:
    return round(v / 1.27) * 1.27


# ---------------------------------------------------------------------------
# Custom module symbols
# ---------------------------------------------------------------------------
def _sym_props(ref: str, value: str, desc: str) -> list[Property]:
    def p(key: str, val: str, hide: bool = True) -> Property:
        return Property(
            key=key, value=val,
            position=Position(X=0, Y=0, angle=0),
            effects=Effects(font=FONT_PIN, hide=hide),
        )
    return [
        p("Reference", ref),
        p("Value", value),
        p("Footprint", ""),
        p("Datasheet", "~"),
        p("Description", desc),
    ]


def make_module(
    name: str,
    ref: str,
    pins: list[tuple[str, str, str, str]],
    width: float,
    desc: str,
    pin_spacing: float = GRID,
) -> Symbol:
    """Rectangular module symbol; pins are (number, name, side 'L'|'R', etype)."""
    left = [p for p in pins if p[2] == "L"]
    right = [p for p in pins if p[2] == "R"]
    rows = max(len(left), len(right), 1)
    height = (rows + 1) * pin_spacing
    sym = Symbol(
        libraryNickname="furuta", entryName=name, unitId=1, styleId=1,
        inBom=True, onBoard=True, pinNames=True, pinNamesOffset=0.508,
    )
    sym.properties = _sym_props(ref, name, desc)
    unit = Symbol(entryName=name, unitId=1, styleId=1)
    unit.graphicItems.append(
        SyRect(
            start=Position(X=-width / 2, Y=-height / 2, angle=0),
            end=Position(X=width / 2, Y=height / 2, angle=0),
            stroke=Stroke(width=0.254),
            fill=Fill(type="background"),
        )
    )

    def add_side(side_pins: list[tuple[str, str, str, str]], side: str) -> None:
        n = len(side_pins)
        for i, (num, pname, _side, etype) in enumerate(side_pins):
            # Keep pins on the 1.27 mm grid
            y = snap((n - 1) * pin_spacing / 2.0 - i * pin_spacing)
            if side == "L":
                x = snap(-(width / 2.0 + PIN_LEN))
                ang = 0
            else:
                x = snap(width / 2.0 + PIN_LEN)
                ang = 180
            unit.pins.append(
                SymbolPin(
                    electricalType=etype,
                    graphicalStyle="line",
                    position=Position(X=x, Y=y, angle=ang),
                    length=PIN_LEN,
                    name=pname,
                    number=num,
                    nameEffects=Effects(font=FONT_PIN),
                    numberEffects=Effects(font=FONT_PIN),
                )
            )

    add_side(left, "L")
    add_side(right, "R")
    sym.units.append(unit)
    return sym


SYMBOLS: dict[str, Symbol] = {}
MODULE_SYMBOLS: dict[str, Symbol] = {}


def add_sym(sym: Symbol) -> Symbol:
    key = f"{sym.libraryNickname}:{sym.entryName}"
    SYMBOLS[key] = sym
    if sym.libraryNickname == "furuta":
        MODULE_SYMBOLS[key] = sym
    return sym


def load_std(lib: str, name: str) -> Symbol:
    library = SymbolLib.from_file(os.path.join(KICAD_SYMBOLS, lib + ".kicad_sym"))
    sym = copy.deepcopy([x for x in library.symbols if x.entryName == name][0])
    sym.libraryNickname = lib
    return sym


# --- Custom modules (true physical pinouts) --------------------------------
# Raspberry Pi Pico H: DIP-40 physical order (1..20 top-to-bottom on Left,
# 40..21 top-to-bottom on Right so power pins VBUS/VSYS/3V3 sit at top-right).
add_sym(make_module("Pico_H", "U", [
    ("1", "GP0", "L", "bidirectional"),
    ("2", "GP1", "L", "bidirectional"),
    ("3", "GND", "L", "power_in"),
    ("4", "GP2", "L", "bidirectional"),
    ("5", "GP3", "L", "bidirectional"),
    ("6", "GP4", "L", "bidirectional"),
    ("7", "GP5", "L", "bidirectional"),
    ("8", "GND", "L", "power_in"),
    ("9", "GP6", "L", "bidirectional"),
    ("10", "GP7", "L", "bidirectional"),
    ("11", "GP8", "L", "bidirectional"),
    ("12", "GP9", "L", "bidirectional"),
    ("13", "GND", "L", "power_in"),
    ("14", "GP10", "L", "bidirectional"),
    ("15", "GP11", "L", "bidirectional"),
    ("16", "GP12", "L", "bidirectional"),
    ("17", "GP13", "L", "bidirectional"),
    ("18", "GND", "L", "power_in"),
    ("19", "GP14", "L", "bidirectional"),
    ("20", "GP15", "L", "bidirectional"),
    # Right side: Pin 40 at top down to Pin 21 at bottom (physical DIP-40)
    ("40", "VBUS", "R", "power_in"),
    ("39", "VSYS", "R", "power_in"),
    ("38", "GND", "R", "power_in"),
    ("37", "3V3_EN", "R", "input"),
    ("36", "3V3", "R", "power_out"),
    ("35", "ADC_VREF", "R", "passive"),
    ("34", "GP28/ADC2", "R", "bidirectional"),
    ("33", "GND", "R", "power_in"),
    ("32", "GP27/ADC1", "R", "bidirectional"),
    ("31", "GP26/ADC0", "R", "bidirectional"),
    ("30", "RUN", "R", "input"),
    ("29", "GP22", "R", "bidirectional"),
    ("28", "GND", "R", "power_in"),
    ("27", "GP21", "R", "bidirectional"),
    ("26", "GP20", "R", "bidirectional"),
    ("25", "GP19", "R", "bidirectional"),
    ("24", "GP18", "R", "bidirectional"),
    ("23", "GND", "R", "power_in"),
    ("22", "GP17", "R", "bidirectional"),
    ("21", "GP16", "R", "bidirectional"),
], width=30.48, desc="Raspberry Pi Pico H (RP2040, physical DIP-40 pinout)"))

add_sym(make_module("LM2596_Buck", "U", [
    ("1", "IN+", "L", "power_in"),
    ("2", "IN-", "L", "power_in"),
    ("3", "OUT+", "R", "power_out"),
    ("4", "OUT-", "R", "passive"),
], width=20.32, desc="LM2596 12 V -> 5 V DC-DC buck converter module (>= 1 A)",
    pin_spacing=5.08))

add_sym(make_module("BTS7960_IBT2", "U", [
    ("1", "B+", "L", "power_in"),
    ("2", "B-", "L", "power_in"),
    ("4", "GND", "L", "power_in"),
    ("3", "VCC", "L", "power_in"),
    ("5", "L_EN", "L", "input"),
    ("6", "R_EN", "L", "input"),
    ("7", "L_PWM", "L", "input"),
    ("8", "R_PWM", "L", "input"),
    ("9", "M+", "R", "output"),
    ("10", "M-", "R", "output"),
    ("11", "L_IS", "R", "output"),
    ("12", "R_IS", "R", "output"),
], width=25.4, desc="BTS7960 IBT-2 dual half-bridge motor driver module",
    pin_spacing=2.54))

add_sym(make_module("AS5600", "U", [
    ("1", "VDD", "L", "power_in"),
    ("2", "GND", "L", "power_in"),
    ("3", "DIR", "L", "input"),
    ("4", "SDA", "L", "bidirectional"),
    ("5", "SCL", "L", "input"),
    ("6", "OUT", "R", "output"),
], width=20.32, desc="AS5600 12-bit magnetic pendulum angle sensor breakout"))

add_sym(make_module("SlipRing_6", "J", [
    ("1", "S1", "L", "passive"),
    ("2", "S2", "L", "passive"),
    ("3", "S3", "L", "passive"),
    ("4", "S4", "L", "passive"),
    ("5", "S5", "L", "passive"),
    ("6", "S6", "L", "passive"),
    ("7", "R1", "R", "passive"),
    ("8", "R2", "R", "passive"),
    ("9", "R3", "R", "passive"),
    ("10", "R4", "R", "passive"),
    ("11", "R5", "R", "passive"),
    ("12", "R6", "R", "passive"),
], width=17.78, desc="6-circuit signal slip ring, stator (S1-S6) / rotor (R1-R6)"))

# --- Standard KiCad 10 library symbols -------------------------------------
for lib, name in [
    ("Device", "R"),
    ("Device", "C"),
    ("Device", "C_Polarized"),
    ("Device", "LED"),
    ("Device", "D"),
    ("Device", "D_Schottky"),
    ("Device", "D_TVS"),
    ("Device", "Fuse"),
    ("Switch", "SW_SPST"),
    ("Connector", "Barrel_Jack"),
    ("Connector_Generic", "Conn_01x06"),
    ("power", "GND"),
    ("power", "+12V"),
    ("power", "+5V"),
    ("power", "+3V3"),
    ("power", "PWR_FLAG"),
]:
    add_sym(load_std(lib, name))


# ---------------------------------------------------------------------------
# Schematic helpers
# ---------------------------------------------------------------------------
sch = Schematic.create_new()
sch.version = "20250114"
sch.generator = "eeschema"
sch.uuid = str(uuid.uuid4())
sch.paper = PageSettings(paperSize="A3")
sch.titleBlock = TitleBlock(
    title="Furuta Pendulum - Control & Power Electronics",
    date="2026-12-13",
    revision="B",
    company="Furuta Pendulum Project",
    comments={
        1: "Pico H, LM2596, BTS7960 (IBT-2), JGB37-520, AS5600, Slip Ring",
        2: "3.3V logic (IBT-2 VCC=+3V3); D4 Schottky isolates USB/VSYS",
        3: "F1 5A, D2 crowbar, D3 15V TVS, R2 safe-EN; BTS7960 internal protection",
    },
)
sch.libSymbols = list(SYMBOLS.values())

_pwr_counters: dict[str, int] = {"PWR": 0, "FLG": 0}


def symbol_pins(sym_key: str, unit: int = 1) -> dict[str, SymbolPin]:
    sym = SYMBOLS[sym_key]
    out: dict[str, SymbolPin] = {p.number: p for p in sym.pins}
    for u in sym.units:
        if u.unitId == unit or u.unitId == 0:
            for p in u.pins:
                out[p.number] = p
    return out


@dataclass
class Placed:
    ref: str
    sym: str
    x: float
    y: float
    rot: float = 0.0
    unit: int = 1

    def pin(self, number: str) -> tuple[float, float]:
        p = symbol_pins(self.sym, self.unit)[number]
        a = math.radians(self.rot)
        lx, ly = p.position.X, p.position.Y
        rx = lx * math.cos(a) - ly * math.sin(a)
        ry = lx * math.sin(a) + ly * math.cos(a)
        return (snap(self.x + rx), snap(self.y - ry))


def wire(a: tuple[float, float], b: tuple[float, float]) -> None:
    ax, ay = snap(a[0]), snap(a[1])
    bx, by = snap(b[0]), snap(b[1])
    if (ax, ay) == (bx, by):
        return
    sch.graphicalItems.append(
        Connection(
            points=[Position(X=ax, Y=ay, angle=0), Position(X=bx, Y=by, angle=0)],
            stroke=Stroke(width=0.1524),
            uuid=str(uuid.uuid4()),
        )
    )


def polywire(*pts: tuple[float, float]) -> None:
    for a, b in zip(pts, pts[1:]):
        wire(a, b)


def junction(pt: tuple[float, float]) -> None:
    sch.junctions.append(
        Junction(
            position=Position(X=snap(pt[0]), Y=snap(pt[1]), angle=0),
            diameter=0,
            color=ColorRGBA(R=0, G=0, B=0, A=0),
            uuid=str(uuid.uuid4()),
        )
    )


def label(text: str, pt: tuple[float, float], side: str = "L") -> None:
    """Attach a local net label; side='L' extends text left, 'R' extends right."""
    x, y = snap(pt[0]), snap(pt[1])
    ang = 180 if side == "L" else 0
    just = Justify(horizontally="right") if side == "L" else Justify(horizontally="left")
    sch.labels.append(
        LocalLabel(
            text=text,
            position=Position(X=x, Y=y, angle=ang),
            effects=Effects(font=FONT_LABEL, justify=just),
            uuid=str(uuid.uuid4()),
        )
    )


def nc(pt: tuple[float, float]) -> None:
    sch.noConnects.append(
        NoConnect(position=Position(X=snap(pt[0]), Y=snap(pt[1]), angle=0),
                  uuid=str(uuid.uuid4()))
    )


def place(
    ref: str,
    sym_key: str,
    x: float,
    y: float,
    value: str,
    desc: str = "",
    rot: float = 0.0,
    ref_pos: tuple[float, float] | None = None,
    val_pos: tuple[float, float] | None = None,
    ref_just: str = "center",
    val_just: str = "center",
    hide_ref: bool = False,
    hide_val: bool = False,
    in_bom: bool = True,
) -> Placed:
    x, y = snap(x), snap(y)
    lib, name = sym_key.split(":", 1)
    inst = SchematicSymbol(
        libraryNickname=lib, entryName=name,
        position=Position(X=x, Y=y, angle=rot),
        inBom=in_bom, onBoard=in_bom, unit=1, dnp=False,
    )
    inst.uuid = str(uuid.uuid4())
    inst.pins = {p.number: str(uuid.uuid4()) for p in symbol_pins(sym_key).values()}

    if ref_pos is None:
        ref_pos = (x, y - 5.08)
    if val_pos is None:
        val_pos = (x, y + 5.08)

    prop_ang = (360 - int(round(rot))) % 360 if int(round(rot)) % 180 == 90 else 0

    def mk_prop(k: str, v: str, px: float, py: float, hide: bool, just: str = "center") -> Property:
        j = Justify() if just == "center" else Justify(horizontally=just)
        return Property(
            key=k, value=v,
            position=Position(X=snap(px), Y=snap(py), angle=prop_ang),
            effects=Effects(font=FONT_PROP, justify=j, hide=hide),
        )

    inst.properties = [
        mk_prop("Reference", ref, ref_pos[0], ref_pos[1], hide_ref, ref_just),
        mk_prop("Value", value, val_pos[0], val_pos[1], hide_val, val_just),
        mk_prop("Footprint", "", x, y, True),
        mk_prop("Datasheet", "~", x, y, True),
        mk_prop("Description", desc or value, x, y, True),
    ]
    inst.instances = [
        SymbolProjectInstance(
            name="furuta",
            paths=[SymbolProjectPath(sheetInstancePath="/" + sch.uuid, reference=ref, unit=1)],
        )
    ]
    sch.schematicSymbols.append(inst)
    return Placed(ref=ref, sym=sym_key, x=x, y=y, rot=rot)


def pwr(rail: str, pt: tuple[float, float], rot: float = 0.0) -> Placed:
    """Place a real KiCad power symbol (GND, +12V, +5V, +3V3) at pt."""
    _pwr_counters["PWR"] += 1
    ref = f"#PWR{_pwr_counters['PWR']:02d}"
    x, y = snap(pt[0]), snap(pt[1])
    if rail == "GND":
        vpos = (x, y + 3.81)
    else:
        vpos = (x, y - 3.81)
    return place(
        ref, f"power:{rail}", x, y, rail, desc=f"{rail} power symbol",
        rot=rot, ref_pos=(x, y), val_pos=vpos,
        hide_ref=True, hide_val=False, in_bom=False,
    )


def pwr_flag(pt: tuple[float, float], rot: float = 0.0) -> Placed:
    _pwr_counters["FLG"] += 1
    ref = f"#FLG{_pwr_counters['FLG']:02d}"
    x, y = snap(pt[0]), snap(pt[1])
    vpos = (x, y - 3.81) if rot == 0 else (x, y + 3.81)
    return place(
        ref, "power:PWR_FLAG", x, y, "PWR_FLAG", desc="ERC power flag",
        rot=rot, ref_pos=(x, y), val_pos=vpos,
        hide_ref=True, hide_val=False, in_bom=False,
    )


def draw_box(x1: float, y1: float, x2: float, y2: float, header: str) -> None:
    """Draw a clean dashed engineering section frame with a bold header."""
    sch.graphicalItems.append(
        Rectangle(
            start=Position(X=snap(x1), Y=snap(y1), angle=0),
            end=Position(X=snap(x2), Y=snap(y2), angle=0),
            stroke=Stroke(width=0.254, type="dash", color=ColorRGBA(R=40, G=80, B=140, A=1.0)),
            fill=Fill(type="none"),
            uuid=str(uuid.uuid4()),
        )
    )
    sch.texts.append(
        Text(
            text=header,
            position=Position(X=snap(x1 + 2.54), Y=snap(y1 + 3.81), angle=0),
            effects=Effects(
                font=FONT_TITLE,
                justify=Justify(horizontally="left"),
            ),
            uuid=str(uuid.uuid4()),
        )
    )


def add_text(text: str, x: float, y: float, font: Font = FONT_NOTE) -> None:
    sch.texts.append(
        Text(
            text=text,
            position=Position(X=snap(x), Y=snap(y), angle=0),
            effects=Effects(font=font, justify=Justify(horizontally="left")),
            uuid=str(uuid.uuid4()),
        )
    )


# Helper to place a vertical 2-pin passive between y_top and y_bot on column x
def place_v_passive(
    ref: str, sym_key: str, x: float, y_mid: float, value: str, desc: str,
    rot: float = 0.0, text_side: str = "R",
) -> Placed:
    dx = 2.54 if text_side == "R" else -2.54
    just = "left" if text_side == "R" else "right"
    return place(
        ref, sym_key, x, y_mid, value, desc=desc, rot=rot,
        ref_pos=(x + dx, y_mid - 1.27), val_pos=(x + dx, y_mid + 1.27),
        ref_just=just, val_just=just,
    )


def place_h_passive(
    ref: str, sym_key: str, x_mid: float, y: float, value: str, desc: str,
    rot: float = 90.0,
) -> Placed:
    return place(
        ref, sym_key, x_mid, y, value, desc=desc, rot=rot,
        ref_pos=(x_mid, y - 2.54), val_pos=(x_mid, y + 2.54),
    )


# ===========================================================================
# BLOCK 1: POWER INPUT & 5 V REGULATION  (Top-Left: x=15..198, y=15..122)
# ===========================================================================
draw_box(15.24, 15.24, 198.12, 121.92, "1. POWER INPUT & 5 V REGULATION")

Y_12V = 50.80
Y_GND1 = 101.60

# J1: 12 V 5 A Barrel Jack (pins on right: pin1 at y-2.54, pin2 at y+2.54)
j1 = place(
    "J1", "Connector:Barrel_Jack", 25.40, Y_12V + 2.54, "12V 5A",
    desc="5.5/2.1 mm DC barrel jack (center positive)",
    ref_pos=(25.40, Y_12V - 6.35), val_pos=(25.40, Y_12V + 10.16),
)
# J1 pin 1 is at (33.02, 50.80), pin 2 is at (33.02, 55.88)

# F1: 5 A slow-blow fuse (horizontal: rot=90 -> pin1 left, pin2 right)
f1 = place_h_passive("F1", "Device:Fuse", 45.72, Y_12V, "5A", "5 A slow-blow fuse", rot=90)
wire(j1.pin("1"), f1.pin("1"))

# D2: 1N5404 Reverse-Polarity Crowbar Diode (after F1, before SW1)
# Device:D has pin1=K at (-3.81,0), pin2=A at (3.81,0). rot=270 puts K UP (y-3.81), A DOWN (y+3.81)
X_D2 = 58.42
d2 = place_v_passive("D2", "Device:D", X_D2, 76.20, "1N5404",
                     "Reverse-polarity crowbar diode", rot=270, text_side="R")

# SW1: Main Power Switch (pins at x-5.08, x+5.08)
sw1 = place(
    "SW1", "Switch:SW_SPST", 73.66, Y_12V, "MAIN", desc="Main power switch",
    ref_pos=(73.66, Y_12V - 5.08), val_pos=(73.66, Y_12V + 3.81),
)
wire(f1.pin("2"), (X_D2, Y_12V))
wire((X_D2, Y_12V), sw1.pin("1"))
junction((X_D2, Y_12V))
wire((X_D2, Y_12V), d2.pin("1"))
wire(d2.pin("2"), (X_D2, Y_GND1))
junction((X_D2, Y_GND1))

# J1 pin 2 -> GND bus
polywire(j1.pin("2"), (35.56, j1.pin("2")[1]), (35.56, Y_GND1), (X_D2, Y_GND1))

# +12V rail after SW1
X_D3 = 86.36
X_C1 = 101.60
X_C2 = 116.84
X_LED = 129.54

wire(sw1.pin("2"), (X_D3, Y_12V))
# Stagger +12V and PWR_FLAG taps so every junction is a clean 3-way T-junction
X_12V_FLG = X_D3 - 3.81
X_12V_PWR = X_C1 - 5.08
pwr_flag((X_12V_FLG, Y_12V - 7.62))
wire((X_12V_FLG, Y_12V - 7.62), (X_12V_FLG, Y_12V))
junction((X_12V_FLG, Y_12V))
pwr("+12V", (X_12V_PWR, Y_12V - 7.62))
wire((X_12V_PWR, Y_12V), (X_12V_PWR, Y_12V - 7.62))
junction((X_12V_PWR, Y_12V))

# D3: SMBJ15CA Bidirectional TVS (clamps motor braking spikes)
d3 = place_v_passive("D3", "Device:D_TVS", X_D3, 76.20, "SMBJ15CA",
                     "15 V TVS motor-spike clamp", rot=90, text_side="R")
wire((X_D3, Y_12V), d3.pin("2"))
wire(d3.pin("1"), (X_D3, Y_GND1))
junction((X_D3, Y_GND1))

# C1: 470uF/25V bulk input cap
c1 = place_v_passive("C1", "Device:C_Polarized", X_C1, 76.20, "470uF/25V",
                     "12 V input bulk capacitor", rot=0, text_side="R")
wire((X_D3, Y_12V), (X_C1, Y_12V))
junction((X_C1, Y_12V))
wire((X_C1, Y_12V), c1.pin("1"))
wire(c1.pin("2"), (X_C1, Y_GND1))
junction((X_C1, Y_GND1))

# C2: 100nF decoupling
c2 = place_v_passive("C2", "Device:C", X_C2, 76.20, "100nF",
                     "12 V input decoupling", rot=0, text_side="R")
wire((X_C1, Y_12V), (X_C2, Y_12V))
junction((X_C2, Y_12V))
wire((X_C2, Y_12V), c2.pin("1"))
wire(c2.pin("2"), (X_C2, Y_GND1))
junction((X_C2, Y_GND1))

# R1 (2.2k) + D1 (RED Power LED)
# Device:LED pin1=K at (-3.81,0), pin2=A at (3.81,0). rot=90 puts K DOWN (y+3.81), A UP (y-3.81)
r1 = place_v_passive("R1", "Device:R", X_LED, 66.04, "2.2k",
                     "Power LED series resistor", rot=0, text_side="R")
d1 = place_v_passive("D1", "Device:LED", X_LED, 86.36, "RED",
                     "12 V power indicator LED", rot=90, text_side="R")
wire((X_C2, Y_12V), (X_LED, Y_12V))
junction((X_LED, Y_12V))
wire((X_LED, Y_12V), r1.pin("1"))
wire(r1.pin("2"), d1.pin("2"))
wire(d1.pin("1"), (X_LED, Y_GND1))
junction((X_LED, Y_GND1))

# U2: LM2596 12 V -> 5 V Buck Module
u2 = place(
    "U2", "furuta:LM2596_Buck", 152.40, 53.34, "LM2596 5V",
    desc="LM2596 12 V -> 5 V DC-DC buck module (>= 1 A)",
    ref_pos=(152.40, 40.64), val_pos=(152.40, 66.04),
)
# U2 pin 1 (IN+) is at y=50.80, pin 2 (IN-) is at y=55.88
wire((X_LED, Y_12V), u2.pin("1"))
polywire(u2.pin("2"), (137.16, u2.pin("2")[1]), (137.16, Y_GND1))
junction((137.16, Y_GND1))

# +5V Buck Output + C3, C4 + D4 (Schottky VSYS OR-ing diode)
X_C3 = 172.72
X_C4 = 189.23
X_5V_PWR = 167.64
wire(u2.pin("3"), (X_C3, Y_12V))
wire((X_C3, Y_12V), (X_C4, Y_12V))
junction((X_C3, Y_12V))
pwr("+5V", (X_5V_PWR, Y_12V - 7.62))
wire((X_5V_PWR, Y_12V), (X_5V_PWR, Y_12V - 7.62))
junction((X_5V_PWR, Y_12V))

polywire(u2.pin("4"), (167.64, u2.pin("4")[1]), (167.64, Y_GND1))
junction((167.64, Y_GND1))

c3 = place_v_passive("C3", "Device:C_Polarized", X_C3, 76.20, "100uF/16V",
                     "5 V buck output bulk capacitor", rot=0, text_side="R")
wire((X_C3, Y_12V), c3.pin("1"))
wire(c3.pin("2"), (X_C3, Y_GND1))
junction((X_C3, Y_GND1))

c4 = place_v_passive("C4", "Device:C", X_C4, 76.20, "100nF",
                     "5 V buck output decoupling", rot=0, text_side="R")
wire((X_C4, Y_12V), c4.pin("1"))
wire(c4.pin("2"), (X_C4, Y_GND1))

# Continuous GND bus across Block 1 + staggered GND symbol & PWR_FLAG (3-way T-junctions)
wire((X_D2, Y_GND1), (X_C4, Y_GND1))
X_GND1_SYM = 93.98
X_GND1_FLG = 78.74
pwr("GND", (X_GND1_SYM, Y_GND1 + 5.08))
wire((X_GND1_SYM, Y_GND1), (X_GND1_SYM, Y_GND1 + 5.08))
junction((X_GND1_SYM, Y_GND1))
pwr_flag((X_GND1_FLG, Y_GND1 + 7.62), rot=180)
wire((X_GND1_FLG, Y_GND1), (X_GND1_FLG, Y_GND1 + 7.62))
junction((X_GND1_FLG, Y_GND1))

# D4: 1N5819 Schottky diode isolating +5V buck from Pico VSYS (prevents USB back-feed)
# Device:D_Schottky: pin1=K at (-3.81,0), pin2=A at (3.81,0).
# rot=180 puts A on LEFT (-3.81) and K on RIGHT (+3.81)!
d4 = place_h_passive("D4", "Device:D_Schottky", 172.72, 33.02, "1N5819",
                     "VSYS back-feed isolation Schottky diode", rot=180)
pwr("+5V", (162.56, 33.02 - 5.08))
polywire((162.56, 33.02 - 5.08), (162.56, 33.02), d4.pin("2"))
wire(d4.pin("1"), (187.96, 33.02))
pwr_flag((182.88, 33.02 - 5.08))
wire((182.88, 33.02 - 5.08), (182.88, 33.02))
junction((182.88, 33.02))
label("VSYS_EXT", (187.96, 33.02), side="R")


# ===========================================================================
# BLOCK 2: RASPBERRY PI PICO H  (Bottom-Left: x=15..198, y=127..284)
# ===========================================================================
draw_box(15.24, 127.00, 198.12, 284.48, "2. RASPBERRY PI PICO H (CONTROLLER)")

u1 = place(
    "U1", "furuta:Pico_H", 96.52, 200.66, "Pico H",
    desc="Raspberry Pi Pico H (RP2040)",
    ref_pos=(96.52, 167.64), val_pos=(96.52, 233.68),
)

# Left-side signal stubs & GND bus
X_PICO_L_GND = 71.12
pico_left_signals = {
    "6": "ENC_A",
    "7": "ENC_B",
    "9": "I2C_SDA",
    "10": "I2C_SCL",
    "17": "MOTOR_EN",
    "19": "PWM_L",
    "20": "PWM_R",
}
pico_left_nc = ["1", "2", "4", "5", "11", "12", "14", "15", "16"]
pico_left_gnd = ["3", "8", "13", "18"]

for pnum, net in pico_left_signals.items():
    pt = u1.pin(pnum)
    end = (pt[0] - 15.24, pt[1])
    wire(pt, end)
    label(net, end, side="L")

for pnum in pico_left_nc:
    nc(u1.pin(pnum))

# Bus all left-side GND pins (3, 8, 13, 18) together cleanly
l_gnd_pts = [u1.pin(p) for p in pico_left_gnd]
for i, pt in enumerate(l_gnd_pts):
    wire(pt, (X_PICO_L_GND, pt[1]))
    if i > 0:
        junction((X_PICO_L_GND, pt[1]))
wire((X_PICO_L_GND, l_gnd_pts[0][1]), (X_PICO_L_GND, 238.76))
pwr("GND", (X_PICO_L_GND, 238.76))

# Right-side Pico pins (Physical DIP-40: 40 at top down to 21 at bottom)
pico_right_nc = ["40", "37", "34", "32", "31", "30", "29", "27", "26", "25", "24", "22", "21"]
for pnum in pico_right_nc:
    nc(u1.pin(pnum))

# Right-side GND pins (38, 33, 28, 23) bussed cleanly
X_PICO_R_GND = 124.46
r_gnd_pts = [u1.pin(p) for p in ["38", "33", "28", "23"]]
for i, pt in enumerate(r_gnd_pts):
    wire(pt, (X_PICO_R_GND, pt[1]))
    if i > 0:
        junction((X_PICO_R_GND, pt[1]))
wire((X_PICO_R_GND, r_gnd_pts[0][1]), (X_PICO_R_GND, 238.76))
pwr("GND", (X_PICO_R_GND, 238.76))

# Pin 39 (VSYS) -> VSYS_EXT + C5 (10uF bulk cap to GND)
pt_vsys = u1.pin("39")
X_C5 = 147.32
Y_VSYS_TOP = 162.56
polywire(pt_vsys, (132.08, pt_vsys[1]), (132.08, Y_VSYS_TOP), (X_C5 + 12.70, Y_VSYS_TOP))
label("VSYS_EXT", (X_C5 + 12.70, Y_VSYS_TOP), side="R")
c5 = place_v_passive("C5", "Device:C", X_C5, Y_VSYS_TOP + 10.16, "10uF",
                     "Pico VSYS bulk capacitor", rot=0, text_side="R")
wire((X_C5, Y_VSYS_TOP), c5.pin("1"))
junction((X_C5, Y_VSYS_TOP))
pwr("GND", (X_C5, c5.pin("2")[1] + 2.54))
wire(c5.pin("2"), (X_C5, c5.pin("2")[1] + 2.54))

# Pin 36 (3V3) -> +3V3 power symbol + C6 (100nF decoupling)
pt_3v3 = u1.pin("36")
X_C6 = 172.72
wire(pt_3v3, (X_C6, pt_3v3[1]))
pwr("+3V3", (X_C6, pt_3v3[1] - 7.62))
wire((X_C6, pt_3v3[1]), (X_C6, pt_3v3[1] - 7.62))
junction((X_C6, pt_3v3[1]))
c6 = place_v_passive("C6", "Device:C", X_C6, pt_3v3[1] + 10.16, "100nF",
                     "Pico 3V3 decoupling", rot=0, text_side="R")
wire((X_C6, pt_3v3[1]), c6.pin("1"))
pwr("GND", (X_C6, c6.pin("2")[1] + 2.54))
wire(c6.pin("2"), (X_C6, c6.pin("2")[1] + 2.54))

# Pin 35 (ADC_VREF) -> C7 (100nF decoupling)
pt_vref = u1.pin("35")
X_C7 = 147.32
Y_C7 = 213.36
polywire(pt_vref, (132.08, pt_vref[1]), (132.08, Y_C7 - 10.16), (X_C7, Y_C7 - 10.16))
c7 = place_v_passive("C7", "Device:C", X_C7, Y_C7, "100nF",
                     "Pico ADC_VREF decoupling", rot=0, text_side="R")
wire((X_C7, Y_C7 - 10.16), c7.pin("1"))
pwr("GND", (X_C7, c7.pin("2")[1] + 2.54))
wire(c7.pin("2"), (X_C7, c7.pin("2")[1] + 2.54))

add_text("Note: 3V3_EN and RUN left NC (Pico has internal pull-ups on both).", 20.32, 266.70)
add_text("Control, reset, and calibration are handled over USB serial.", 20.32, 270.51)
add_text("GP25 drives on-board status LED; USB VBUS is isolated from +5V by D4.", 20.32, 274.32)


# ===========================================================================
# BLOCK 3: MOTOR DRIVER (BTS7960 / IBT-2)  (Top-Right: x=203..406, y=15..122)
# ===========================================================================
draw_box(203.20, 15.24, 406.40, 121.92, "3. MOTOR DRIVER (BTS7960 / IBT-2)")

u3 = place(
    "U3", "furuta:BTS7960_IBT2", 287.02, 66.04, "BTS7960",
    desc="BTS7960 IBT-2 dual half-bridge motor driver module",
    ref_pos=(287.02, 48.26), val_pos=(287.02, 83.82),
)

# B+ (pin 1) -> +12V + C8 (470uF/25V) + C9 (100nF)  [zero crossings, 3-way T-junctions only]
pt_bp = u3.pin("1")
X_C11 = 259.08
X_C10 = 243.84
Y_DRV_12V = 33.02
Y_DRV_GND = 57.15

polywire(pt_bp, (266.70, pt_bp[1]), (266.70, Y_DRV_12V), (X_C10, Y_DRV_12V))
X_DRV_12V_SYM = 251.46
pwr("+12V", (X_DRV_12V_SYM, Y_DRV_12V - 5.08))
wire((X_DRV_12V_SYM, Y_DRV_12V), (X_DRV_12V_SYM, Y_DRV_12V - 5.08))
junction((X_DRV_12V_SYM, Y_DRV_12V))

c8 = place_v_passive("C8", "Device:C_Polarized", X_C10, 45.72, "470uF/25V",
                     "BTS7960 12 V bulk capacitor", rot=0, text_side="L")
wire((X_C10, Y_DRV_12V), c8.pin("1"))
wire(c8.pin("2"), (X_C10, Y_DRV_GND))

c9 = place_v_passive("C9", "Device:C", X_C11, 45.72, "100nF",
                     "BTS7960 12 V decoupling", rot=0, text_side="L")
wire((X_C11, Y_DRV_12V), c9.pin("1"))
junction((X_C11, Y_DRV_12V))
wire(c9.pin("2"), (X_C11, Y_DRV_GND))

# B- (pin 2) & GND (pin 4, adjacent below B-) -> unified GND bus with ZERO crossings
pt_bm = u3.pin("2")
pt_dgnd = u3.pin("4")
wire((X_C10, Y_DRV_GND), (264.16, Y_DRV_GND))
junction((X_C11, Y_DRV_GND))
polywire(pt_bm, (264.16, pt_bm[1]), (264.16, Y_DRV_GND))
polywire(pt_dgnd, (264.16, pt_dgnd[1]), (264.16, pt_bm[1]))
junction((264.16, pt_bm[1]))
pwr("GND", (X_C10, Y_DRV_GND + 5.08))
wire((X_C10, Y_DRV_GND), (X_C10, Y_DRV_GND + 5.08))

# VCC (pin 3, logic 74HC244) -> straight left to +3V3 + C10 (100nF), ZERO crossings!
pt_vcc = u3.pin("3")
X_C12 = 220.98
Y_DRV_3V3 = pt_vcc[1]
wire(pt_vcc, (X_C12, Y_DRV_3V3))
pwr("+3V3", (X_C12, Y_DRV_3V3 - 7.62))
wire((X_C12, Y_DRV_3V3), (X_C12, Y_DRV_3V3 - 7.62))
junction((X_C12, Y_DRV_3V3))
c10 = place_v_passive("C10", "Device:C", X_C12, Y_DRV_3V3 + 12.70, "100nF",
                      "BTS7960 3.3 V logic decoupling", rot=0, text_side="R")
wire((X_C12, Y_DRV_3V3), c10.pin("1"))
pwr("GND", (X_C12, c10.pin("2")[1] + 2.54))
wire(c10.pin("2"), (X_C12, c10.pin("2")[1] + 2.54))

# L_EN (pin 5) & R_EN (pin 6) -> MOTOR_EN + R2 (10k pull-down for safe startup), ZERO crossings!
pt_len = u3.pin("5")
pt_ren = u3.pin("6")
X_EN_BUS = 259.08
wire(pt_len, (X_EN_BUS, pt_len[1]))
wire(pt_ren, (X_EN_BUS, pt_ren[1]))
wire((X_EN_BUS, pt_len[1]), (X_EN_BUS, pt_ren[1]))
junction((X_EN_BUS, pt_ren[1]))

X_R4 = 248.92
wire((X_EN_BUS, pt_ren[1]), (236.22, pt_ren[1]))
label("MOTOR_EN", (236.22, pt_ren[1]), side="L")

r2 = place_v_passive("R2", "Device:R", X_R4, 91.44, "10k",
                     "Safe-boot motor enable pull-down", rot=0, text_side="R")
wire((X_R4, pt_ren[1]), r2.pin("1"))
junction((X_R4, pt_ren[1]))
pwr("GND", (X_R4, r2.pin("2")[1] + 2.54))
wire(r2.pin("2"), (X_R4, r2.pin("2")[1] + 2.54))

# L_PWM (pin 7) & R_PWM (pin 8)
for pnum, net in [("7", "PWM_L"), ("8", "PWM_R")]:
    pt = u3.pin(pnum)
    end = (pt[0] - 12.70, pt[1])
    wire(pt, end)
    label(net, end, side="L")

# Right side of U3: M+ (pin 9), M- (pin 10); L_IS (11) & R_IS (12) left NC
for pnum, net in [("9", "MOTOR_P"), ("10", "MOTOR_N")]:
    pt = u3.pin(pnum)
    end = (pt[0] + 15.24, pt[1])
    wire(pt, end)
    label(net, end, side="R")

nc(u3.pin("11"))  # L_IS unused (IBT-2 has internal 1k sense resistor to GND)
nc(u3.pin("12"))  # R_IS unused (BTS7960 internal OCP/OTP/UVLO protection active)

add_text("IBT-2 VCC powered at +3V3: 74HC244 VIH = 2.31 V (in-spec for Pico 3.3 V).",
         208.28, 115.57)
add_text("L_IS & R_IS left NC: IBT-2 has internal 1k IS resistors & built-in OCP/OTP protection.",
         208.28, 119.38)


# ===========================================================================
# BLOCK 4: ARM MOTOR & QUADRATURE ENCODER  (Mid-Right: x=203..406, y=127..188)
# ===========================================================================
draw_box(203.20, 127.00, 406.40, 187.96, "4. ARM MOTOR & QUADRATURE ENCODER (JGB37-520)")

# J2: JST-PH/XH 6-pin connector on right side of block (Standard JGB37-520 pinout)
j2 = place(
    "J2", "Connector_Generic:Conn_01x06", 358.14, 152.40, "JST-PH 6",
    desc="JGB37-520 6-wire motor/encoder connector (std pinout)",
    ref_pos=(358.14, 140.97), val_pos=(358.14, 166.37),
)
# J2 pins (all on LEFT at x=353.06), standard ASLONG JGB37-520 order:
# pin1=147.32 (M1 / Red), pin2=149.86 (GND / Black), pin3=152.40 (C1 Enc A / Yellow),
# pin4=154.94 (C2 Enc B / Green), pin5=157.48 (VCC 3.3V / Blue), pin6=160.02 (M2 / White)

# Pin 1 (MOTOR_P) -> up-left cleanly above GND
pt_j2_mp = j2.pin("1")
polywire(pt_j2_mp, (345.44, pt_j2_mp[1]), (345.44, 139.70), (332.74, 139.70))
label("MOTOR_P", (332.74, 139.70), side="L")

# Pin 2 (Encoder GND) -> left to dedicated GND symbol (clear of Pin 3)
pt_j2_gnd = j2.pin("2")
polywire(pt_j2_gnd, (337.82, pt_j2_gnd[1]), (337.82, 144.78), (320.04, 144.78), (320.04, 146.05))
pwr("GND", (320.04, 146.05))

# Pin 5 (Encoder +3V3) + C11 (100nF decoupling)
pt_j2_3v3 = j2.pin("5")
X_C11 = 327.66
Y_ENC_3V3 = 165.10
Y_ENC_GND = 180.34
polywire(pt_j2_3v3, (335.28, pt_j2_3v3[1]), (335.28, Y_ENC_3V3), (X_C11, Y_ENC_3V3))
pwr("+3V3", (X_C11, Y_ENC_3V3 - 5.08))
wire((X_C11, Y_ENC_3V3), (X_C11, Y_ENC_3V3 - 5.08))
junction((X_C11, Y_ENC_3V3))
c11 = place_v_passive("C11", "Device:C", X_C11, 172.72, "100nF",
                      "Encoder 3.3 V supply decoupling", rot=0, text_side="L")
wire((X_C11, Y_ENC_3V3), c11.pin("1"))
wire(c11.pin("2"), (X_C11, Y_ENC_GND))
pwr("GND", (X_C11, Y_ENC_GND))

# Pin 6 (MOTOR_N) -> down-left cleanly below C11 & JST-PH 6
pt_j2_mn = j2.pin("6")
polywire(pt_j2_mn, (345.44, pt_j2_mn[1]), (345.44, 177.80), (350.52, 177.80))
label("MOTOR_N", (350.52, 177.80), side="R")

# Encoder A (Pin 3) & Encoder B (Pin 4) -> Pull-ups R5/R6 + RC Filters R3/C12, R4/C13
pt_enca_raw = j2.pin("3")
pt_encb_raw = j2.pin("4")
Y_ENCA = 152.40
Y_ENCB = 165.10
X_PU_A = 294.64
X_PU_B = 281.94
X_R_SER = 264.16
X_C_FLT_A = 246.38
X_C_FLT_B = 233.68
X_ENC_LBL = 220.98

# Route Pin 3 (ENC_A_RAW) straight left to X_PU_A -> R3 (100) -> C12 (1nF) -> ENC_A
wire(pt_enca_raw, (X_PU_A, Y_ENCA))
r5 = place_v_passive("R5", "Device:R", X_PU_A, Y_ENCA - 7.62, "10k",
                     "Encoder A pull-up (open-drain Hall safe)", rot=0, text_side="R")
pwr("+3V3", (X_PU_A, r5.pin("1")[1] - 1.27))
wire((X_PU_A, r5.pin("1")[1] - 1.27), r5.pin("1"))
wire(r5.pin("2"), (X_PU_A, Y_ENCA))
junction((X_PU_A, Y_ENCA))

r3 = place_h_passive("R3", "Device:R", X_R_SER, Y_ENCA, "100",
                     "Encoder A series resistor", rot=90)
wire((X_PU_A, Y_ENCA), r3.pin("2"))
wire(r3.pin("1"), (X_ENC_LBL, Y_ENCA))
label("ENC_A", (X_ENC_LBL, Y_ENCA), side="L")

c12 = place_v_passive("C12", "Device:C", X_C_FLT_A, Y_ENCA + 10.16, "1nF",
                      "Encoder A RC filter (fc ~ 16 kHz w/ 10k)", rot=0, text_side="R")
wire((X_C_FLT_A, Y_ENCA), c12.pin("1"))
junction((X_C_FLT_A, Y_ENCA))
wire(c12.pin("2"), (X_C_FLT_A, Y_ENC_GND))

# Route Pin 4 (ENC_B_RAW) left to X_PU_B -> R4 (100) -> C13 (1nF) -> ENC_B
polywire(pt_encb_raw, (309.88, pt_encb_raw[1]), (309.88, Y_ENCB), (X_PU_B, Y_ENCB))
r6 = place_v_passive("R6", "Device:R", X_PU_B, Y_ENCB - 15.24, "10k",
                     "Encoder B pull-up (open-drain Hall safe)", rot=0, text_side="L")
pwr("+3V3", (X_PU_B, r6.pin("1")[1] - 2.54))
wire((X_PU_B, r6.pin("1")[1] - 2.54), r6.pin("1"))
wire(r6.pin("2"), (X_PU_B, Y_ENCB))
junction((X_PU_B, Y_ENCB))

r4 = place_h_passive("R4", "Device:R", X_R_SER, Y_ENCB, "100",
                     "Encoder B series resistor", rot=90)
wire((X_PU_B, Y_ENCB), r4.pin("2"))
wire(r4.pin("1"), (X_ENC_LBL, Y_ENCB))
label("ENC_B", (X_ENC_LBL, Y_ENCB), side="L")

c13 = place_v_passive("C13", "Device:C", X_C_FLT_B, Y_ENCB + 7.62, "1nF",
                      "Encoder B RC filter", rot=0, text_side="L")
wire((X_C_FLT_B, Y_ENCB), c13.pin("1"))
junction((X_C_FLT_B, Y_ENCB))
wire(c13.pin("2"), (X_C_FLT_B, Y_ENC_GND))

# Tie filter GNDs together
wire((X_C_FLT_B, Y_ENC_GND), (X_C_FLT_A, Y_ENC_GND))
junction((X_C_FLT_A, Y_ENC_GND))
pwr("GND", (X_C_FLT_A, Y_ENC_GND + 2.54))
wire((X_C_FLT_A, Y_ENC_GND), (X_C_FLT_A, Y_ENC_GND + 2.54))

# Cable pinout callout on right of J2 (standard ASLONG JGB37-520 order)
add_text("JGB37-520 Cable:", 368.30, 142.24, FONT_SUB)
add_text("1: M1+ (Red)", 368.30, 146.05)
add_text("2: GND (Black)", 368.30, 149.86)
add_text("3: Enc A (Yellow)", 368.30, 153.67)
add_text("4: Enc B (Green)", 368.30, 157.48)
add_text("5: VCC 3.3V (Blue)", 368.30, 161.29)
add_text("6: M2- (White)", 368.30, 165.10)
add_text("*Verify motor PCB silkscreen!", 368.30, 170.18)


# ===========================================================================
# BLOCK 5: PENDULUM ANGLE SENSOR & SLIP RING  (Bot-Right: x=203..406, y=193..249)
# ===========================================================================
draw_box(203.20, 193.04, 406.40, 248.92, "5. PENDULUM ANGLE SENSOR (AS5600) & SLIP RING")

# J3: 6-circuit slip ring (stator S1-S6 left, rotor R1-R6 right)
j3 = place(
    "J3", "furuta:SlipRing_6", 314.96, 223.52, "6-CIRCUIT",
    desc="6-circuit signal slip ring (stator/rotor)",
    ref_pos=(314.96, 208.28), val_pos=(314.96, 238.76),
)
# Stator pins (left, x=303.53): S1=217.17, S2=219.71, S3=222.25, S4=224.79, S5=227.33, S6=229.87
# Rotor pins (right, x=326.39): R1=217.17, R2=219.71, R3=222.25, R4=224.79, R5=227.33, R6=229.87

# Spare channels S5, S6, R5, R6 -> NoConnect
for pnum in ("5", "6", "11", "12"):
    nc(j3.pin(pnum))

# Stator side: S1 -> +3V3, S2 -> GND
pt_s1 = j3.pin("1")
pt_s2 = j3.pin("2")
polywire(pt_s1, (297.18, pt_s1[1]), (297.18, 205.74))
pwr("+3V3", (297.18, 205.74))
polywire(pt_s2, (292.10, pt_s2[1]), (292.10, 241.30))
pwr("GND", (292.10, 241.30))

# Stator I2C Conditioning: I2C_SDA / I2C_SCL -> Pull-ups R11/R12 -> Series R13/R14 -> C17/C18 -> S3/S4
pt_s3 = j3.pin("3")
pt_s4 = j3.pin("4")
Y_SDA = 222.25
Y_SCL = 232.41
X_I2C_LBL = 220.98
X_I2C_PU_A = 236.22
X_I2C_PU_B = 248.92
X_I2C_SER = 264.16
X_I2C_C_A = 276.86
X_I2C_C_B = 284.48
Y_I2C_GND = 241.30

# SDA path
wire((X_I2C_LBL, Y_SDA), (X_I2C_PU_A, Y_SDA))
label("I2C_SDA", (X_I2C_LBL, Y_SDA), side="L")
r7 = place_v_passive("R7", "Device:R", X_I2C_PU_A, Y_SDA - 10.16, "2.2k",
                     "I2C SDA pull-up (100 kHz)", rot=0, text_side="L")
pwr("+3V3", (X_I2C_PU_A, r7.pin("1")[1] - 2.54))
wire((X_I2C_PU_A, r7.pin("1")[1] - 2.54), r7.pin("1"))
wire(r7.pin("2"), (X_I2C_PU_A, Y_SDA))
junction((X_I2C_PU_A, Y_SDA))

r9 = place_h_passive("R9", "Device:R", X_I2C_SER, Y_SDA, "100",
                     "I2C SDA series damping resistor", rot=90)
wire((X_I2C_PU_A, Y_SDA), r9.pin("1"))
wire(r9.pin("2"), pt_s3)

c14 = place_v_passive("C14", "Device:C", X_I2C_C_A, Y_SDA + 12.70, "100pF",
                      "I2C SDA edge filter", rot=0, text_side="L")
wire((X_I2C_C_A, Y_SDA), c14.pin("1"))
junction((X_I2C_C_A, Y_SDA))
wire(c14.pin("2"), (X_I2C_C_A, Y_I2C_GND))

# SCL path
wire((X_I2C_LBL, Y_SCL), (X_I2C_PU_B, Y_SCL))
label("I2C_SCL", (X_I2C_LBL, Y_SCL), side="L")
r8 = place_v_passive("R8", "Device:R", X_I2C_PU_B, Y_SCL - 17.78, "2.2k",
                     "I2C SCL pull-up (100 kHz)", rot=0, text_side="R")
pwr("+3V3", (X_I2C_PU_B, r8.pin("1")[1] - 2.54))
wire((X_I2C_PU_B, r8.pin("1")[1] - 2.54), r8.pin("1"))
wire(r8.pin("2"), (X_I2C_PU_B, Y_SCL))
junction((X_I2C_PU_B, Y_SCL))

r10 = place_h_passive("R10", "Device:R", X_I2C_SER, Y_SCL, "100",
                      "I2C SCL series damping resistor", rot=90)
wire((X_I2C_PU_B, Y_SCL), r10.pin("1"))
polywire(r10.pin("2"), (X_I2C_C_B, Y_SCL), (X_I2C_C_B, pt_s4[1]), pt_s4)

c15 = place_v_passive("C15", "Device:C", X_I2C_C_B, Y_SCL + 5.08, "100pF",
                      "I2C SCL edge filter", rot=0, text_side="R")
wire((X_I2C_C_B, Y_SCL), c15.pin("1"))
junction((X_I2C_C_B, Y_SCL))
wire(c15.pin("2"), (X_I2C_C_B, Y_I2C_GND))

wire((X_I2C_C_A, Y_I2C_GND), (X_I2C_C_B, Y_I2C_GND))
junction((X_I2C_C_A, Y_I2C_GND))
pwr("GND", (X_I2C_C_A, Y_I2C_GND + 2.54))
wire((X_I2C_C_A, Y_I2C_GND), (X_I2C_C_A, Y_I2C_GND + 2.54))

# Rotor side: J3 (R1..R4) wired directly to U4 (AS5600) + C19 (100nF) + C20 (10uF)
u4 = place(
    "U4", "furuta:AS5600", 386.08, 222.25, "AS5600",
    desc="AS5600 12-bit magnetic pendulum angle sensor",
    ref_pos=(386.08, 209.55), val_pos=(386.08, 234.95),
)
nc(u4.pin("6"))  # OUT unused (I2C mode)

pt_r1 = j3.pin("7")   # AS_3V3
pt_r2 = j3.pin("8")   # AS_GND
pt_r3 = j3.pin("9")   # AS_SDA
pt_r4 = j3.pin("10")  # AS_SCL

# Direct rotor-side wiring (zero crossings: AS_3V3 arches OVER C20/C19 to U4 VDD!)
X_C20 = 340.36
X_C19 = 353.06
Y_ROT_3V3 = 205.74
Y_ROT_GND = 241.30

# AS_3V3: J3 R1 -> up to Y_ROT_3V3 -> across C20 & C19 -> down to U4 VDD
polywire(pt_r1, (331.47, pt_r1[1]), (331.47, Y_ROT_3V3), (368.30, Y_ROT_3V3),
         (368.30, u4.pin("1")[1]), u4.pin("1"))
label("AS_3V3", (358.14, Y_ROT_3V3), side="R")
pwr_flag((331.47, Y_ROT_3V3 - 2.54))
wire((331.47, Y_ROT_3V3 - 2.54), (331.47, Y_ROT_3V3))
junction((331.47, Y_ROT_3V3))

# AS_GND: J3 R2 -> straight to U4 GND (with DIR tied to AS_GND)
wire(pt_r2, u4.pin("2"))
label("AS_GND", (358.14, pt_r2[1]), side="R")
polywire(u4.pin("3"), (368.30, u4.pin("3")[1]), (368.30, pt_r2[1]))
junction((368.30, pt_r2[1]))

# C17 (10uF bulk) and C16 (100nF HF) cleanly between AS_3V3 (top) and AS_GND (bottom)
c17 = place_v_passive("C17", "Device:C", X_C20, 212.09, "10uF",
                      "AS5600 rotor bulk (slip-ring ride-through)", rot=0, text_side="L")
wire((X_C20, Y_ROT_3V3), c17.pin("1"))
junction((X_C20, Y_ROT_3V3))
wire(c17.pin("2"), (X_C20, pt_r2[1]))
junction((X_C20, pt_r2[1]))

c16 = place_v_passive("C16", "Device:C", X_C19, 212.09, "100nF",
                      "AS5600 rotor HF decoupling", rot=0, text_side="R")
wire((X_C19, Y_ROT_3V3), c16.pin("1"))
junction((X_C19, Y_ROT_3V3))
wire(c16.pin("2"), (X_C19, pt_r2[1]))
junction((X_C19, pt_r2[1]))

# PWR_FLAG on AS_GND (routed cleanly below AS_SCL via x=332.74)
polywire((332.74, pt_r2[1]), (332.74, Y_ROT_GND))
junction((332.74, pt_r2[1]))
pwr_flag((332.74, Y_ROT_GND), rot=180)

# AS_SDA and AS_SCL: J3 R3/R4 -> U4 SDA/SCL
polywire(pt_r3, (358.14, pt_r3[1]), (358.14, u4.pin("4")[1]), u4.pin("4"))
label("AS_SDA", (340.36, pt_r3[1]), side="R")

polywire(pt_r4, (355.60, pt_r4[1]), (355.60, u4.pin("5")[1]), u4.pin("5"))
label("AS_SCL", (340.36, pt_r4[1]), side="R")


# ===========================================================================
# ENGINEERING NOTES BOX (Bottom-Center, beside Title Block: x=203..294, y=254..284)
# ===========================================================================
draw_box(203.20, 254.00, 294.64, 284.48, "DESIGN NOTES")
add_text("1. Power: 12V 5A DC -> F1 (5A) -> D2 (crowbar) -> SW1 -> LM2596 (5V).", 205.74, 261.62)
add_text("2. D4 Schottky isolates +5V buck from Pico VSYS during USB flashing.", 205.74, 265.43)
add_text("3. BTS7960 VCC at +3V3 keeps 74HC244 in-spec; GP13 enables H-bridge.", 205.74, 269.24)
add_text("4. Encoder R5/R6 pull-ups + 1nF caps support open-drain Hall outputs.", 205.74, 273.05)
add_text("5. I2C runs at 100 kHz via J3 slip ring; C17 rides through brush bounce.", 205.74, 276.86)
add_text("6. Spare slip-ring circuits S5/S6 & R5/R6 left NC for future expansion.", 205.74, 280.67)


# ---------------------------------------------------------------------------
# Write KiCad 10 project files
# ---------------------------------------------------------------------------
os.makedirs(HERE, exist_ok=True)
sch_path = os.path.join(HERE, "furuta.kicad_sch")
sch.to_file(sch_path)

lib_syms = []
for s in MODULE_SYMBOLS.values():
    sc = copy.deepcopy(s)
    sc.libraryNickname = None
    sc.unitId = None
    sc.styleId = None
    lib_syms.append(sc)
lib = SymbolLib(
    version="20250114", generator="eeschema",
    symbols=lib_syms,
)
lib.to_file(os.path.join(HERE, "furuta.kicad_sym"))

with open(os.path.join(HERE, "sym-lib-table"), "w", encoding="utf-8") as f:
    f.write(
        '(sym_lib_table\n'
        '  (lib (name "furuta")(type "KiCad")'
        '(uri "${KIPRJMOD}/furuta.kicad_sym")(options "")(descr ""))\n'
        ')\n'
    )

pro = {
    "meta": {"filename": "furuta.kicad_pro", "version": 3},
    "sheets": [[sch.uuid, "Root"]],
    "libraries": {"pinned_footprint_libs": [], "pinned_symbol_libs": []},
    "schematic": {"legacy_lib_dir": "", "legacy_lib_list": []},
    "board": {},
    "net_settings": {},
    "erc": {},
}
with open(os.path.join(HERE, "furuta.kicad_pro"), "w", encoding="utf-8") as f:
    json.dump(pro, f, indent=2)

print(
    f"Wrote {sch_path}: "
    f"{len(sch.schematicSymbols)} symbols, "
    f"{len(sch.graphicalItems)} graphical items, "
    f"{len(sch.junctions)} junctions, "
    f"{len(sch.labels)} labels, "
    f"{len(sch.noConnects)} no-connects"
)
