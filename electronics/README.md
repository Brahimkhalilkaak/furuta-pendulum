# Furuta Pendulum — Electronics Schematic (Rev B)

Complete module-level wiring and interface schematic for the Furuta pendulum in **KiCad 10** (`A3` single sheet, **0 ERC errors / 0 warnings**).

Standard passives, diodes, switches, connectors, and power symbols use native KiCad 10 libraries (`Device`, `Switch`, `Connector`, `Connector_Generic`, `power`). Only the five off-the-shelf modules without a built-in KiCad symbol live in the local project library (`furuta.kicad_sym`), making the project self-contained.

![Furuta Pendulum Schematic](furuta.png)

## Files

| File | Description |
|---|---|
| `furuta.kicad_sch` | KiCad 10 schematic (A3, wired functional blocks) |
| `furuta.kicad_sym` | Local symbol library (`Pico_H`, `LM2596_Buck`, `BTS7960_IBT2`, `AS5600`, `SlipRing_6`) |
| `sym-lib-table` | Project symbol library table |
| `furuta.kicad_pro` | KiCad 10 project file |
| `furuta.pdf` | Plotted A3 schematic (PDF) |
| `furuta.png` | High-resolution preview (180 DPI) |
| `export/furuta.svg` | Vector plot (SVG) |
| `furuta.net` | KiCad s-expression netlist |
| `bom.csv` | Bill of Materials (40 components, contiguous designators) |
| `erc.rpt` | Electrical Rules Check report (**0 errors, 0 warnings**) |
| `gen_schematic.py` | Reproducible Python (`kiutils`) schematic generator |

## Summary of Fixes & Improvements (Rev A → Rev B)

### Electrical Corrections
1. **Fixed `3V3_EN` boot deadlock (removed pull-up to `+3V3`):** Pulling Pico `3V3_EN` (pin 37) to `+3V3` via 10 kΩ fought the Pico's internal 100 kΩ pull-up to `VSYS` at startup, holding `3V3_EN` near 0.45 V. Left `3V3_EN` unconnected (`NC`) per the RP2040/Pico datasheet.
2. **Added USB/VSYS back-feed protection (`D4`, 1N5819):** Isolates the LM2596 `+5V` output from Pico `VSYS` so plugging in USB while 12 V is off cannot back-feed the buck converter.
3. **Fixed IBT-2 `74HC244` logic-level mismatch:** Powered `U3` (`BTS7960` IBT-2) `VCC` from `+3V3` (with `C10` 100 nF decoupling). The 74HC244 operates at 2.0–6.0 V; at 3.3 V its `VIH` drops to 2.31 V (in-spec for Pico GPIOs) while `VOH ≈ 3.3 V` comfortably exceeds the BTS7960's 2.15 V input threshold.
4. **Added safe-boot software motor enable (`GP13` → `MOTOR_EN` + `R2` 10 kΩ pull-down):** Replaces hard-wiring `L_EN`/`R_EN` to `+5V`, ensuring the H-bridge stays disabled during Pico reset/boot and allowing firmware fault shutoff.
5. **Simplified BTS7960 current-sense pins (`L_IS`, `R_IS` left NC):** Rely on the BTS7960's built-in over-current, short-circuit, over-temperature, and UVLO protection (the IBT-2 already includes internal 1 kΩ sense resistors to GND), removing external OR diodes/RC/Zener clamp and freeing `GP26/ADC0`.
6. **Added 12 V input protection (`D2` 1N5404 crowbar + `D3` SMBJ15CA TVS):** Protects against reverse-polarity DC adapters (blows `F1` with 0 V normal drop) and clamps regenerative motor-braking voltage spikes.
7. **Fixed encoder RC filter & added Hall pull-ups (`C12`/`C13` = 1 nF, `R5`/`R6` = 10 kΩ):** Replaced heavy `100 nF` caps (which attenuated open-drain Hall encoder edges above ~30 RPM) with `1 nF` + `10 kΩ` pull-ups (`fc ≈ 16 kHz`).
8. **Added rotor-side bulk ride-through cap (`C17`, 10 µF):** Stabilizes `AS_3V3` across slip-ring brush micro-interruptions.
9. **Fixed Pico H physical DIP-40 pinout & removed external pushbuttons:** Right-side pins run `40 (VBUS)` at top down to `21 (GP16)` at bottom; dropped `SW2` (RESET) and `SW3` (USER) + their pull-ups/debounce caps (`GP12` and `RUN` left NC) since control and reset are handled over USB.

### Schematic Presentation & Hygiene
- Replaced floating label-per-pin stubs on A2 with **fully wired functional blocks** inside dashed engineering frames on a clean **A3** sheet.
- Replaced plain text power labels with native KiCad power symbols (`+12V`, `+5V`, `+3V3`, `GND`, `PWR_FLAG`).
- Cleaned up sequential reference designators (`U1–U4`, `J1–J3`, `F1`, `SW1`, `D1–D4`, `R1–R10`, `C1–C17`) with zero gaps and removed the unused `JGB37_520` library symbol.

## Connector Pinouts

### J2 — JGB37-520 Motor / Encoder (JST-PH 6, standard ASLONG pinout)

| Pin | Signal | Typical Wire Colour |
|---|---|---|
| 1 | `MOTOR_P` (M1+) | Red |
| 2 | `GND` (Encoder GND) | Black |
| 3 | `ENC_A_RAW` (C1 / Hall A) | Yellow |
| 4 | `ENC_B_RAW` (C2 / Hall B) | Green |
| 5 | `+3V3` (Encoder VCC) | Blue |
| 6 | `MOTOR_N` (M2−) | White |

*(Verify the silkscreen on the back of your physical JGB37-520 encoder PCB before powering on, as some clones reverse pin 1↔6 or swap VCC/GND.)*

### J3 — 6-Circuit Slip Ring

| Stator | Net | Rotor | Net |
|---|---|---|---|
| S1 | `+3V3` | R1 | `AS_3V3` |
| S2 | `GND` | R2 | `AS_GND` |
| S3 | `SLIP_SDA` | R3 | `AS_SDA` |
| S4 | `SLIP_SCL` | R4 | `AS_SCL` |
| S5–S6 | NC (spare) | R5–R6 | NC (spare) |

## Regenerate & Verify

```powershell
python electronics\gen_schematic.py
kicad-cli sch erc --severity-all --format report --output electronics\erc.rpt electronics\furuta.kicad_sch
kicad-cli sch export pdf --output electronics\furuta.pdf electronics\furuta.kicad_sch
kicad-cli sch export svg --output electronics\export electronics\furuta.kicad_sch
kicad-cli sch export netlist --format kicadsexpr --output electronics\furuta.net electronics\furuta.kicad_sch
kicad-cli sch export bom --fields Reference,Value,Description --output electronics\bom.csv electronics\furuta.kicad_sch
```
