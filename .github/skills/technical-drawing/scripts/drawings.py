"""Generic 2D technical drawing generator (A4, PDF + PNG) for any build123d / STEP part.

Each sheet: orthographic views in ISO first-angle projection (front, top below,
side views left/right), optional section A-A with hatching, an isometric view,
dimensions, notes and a title block. Views come from build123d's hidden-line
projection (visible = solid, hidden = dashed).

Usage:
    python <skill>/scripts/drawings.py path/to/part.step     # any STEP/BREP file
    python <skill>/scripts/drawings.py path/to/part.py       # any build123d script (make_*() or shape)
    python <skill>/scripts/drawings.py a.py b.py c.step      # several at once
        [--func make_x] [--args "40, d=3"] [--views front,top,left,right]
        [--section|--no-section] [--scale 2] [--title ..] [--material ..] [--out dir]
    .py scripts: make_<file stem>() is used first, then any other make_*() whose
    parameters all have defaults; --args passes arguments (e.g. make_shaft(length)).
    Sheet name / part no.: shape.label if set, else the file stem.
    Material (title block + mass): the part's bd_materials material (shape.material);
    --material <bd_materials name, e.g. pla / stainless> overrides it. Mass = density x volume.
Views follow the model axes as modelled: FRONT is seen from -Y (X right, Z up),
TOP from +Z, VIEW FROM LEFT from -X, VIEW FROM RIGHT from +X.
Sheets get overall dimensions plus automatic hole / diameter / radius callouts and an
automatic section A-A when a bore crosses the Y mid-plane.
Output: <part folder>/drawings/<name>.pdf and .png
"""
import datetime
import math
import os
import re
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import PathPatch, Rectangle as MRect
from matplotlib.path import Path as MPath
from build123d import *
from build123d import Shape

# ---------------------------------------------------------------- sheet setup
SHEET_W, SHEET_H = 297.0, 210.0          # A4 landscape, mm
BORDER = 10.0
TB_W, TB_H = 130.0, 34.0                 # title block
AREA = (BORDER + 4, BORDER + TB_H + 4, SHEET_W - BORDER - 4, SHEET_H - BORDER - 4)  # x0,y0,x1,y1
PAD = 6.0                                # clearance between view footprints
LABEL_GAP = 3.0                          # view label above its annotations
SCALES = [10, 5, 4, 3, 2, 1.5, 1, 0.5]
MM = 72 / 25.4                           # points per mm (line widths)
LW_VIS, LW_HID, LW_THIN = 0.5 * MM, 0.25 * MM, 0.18 * MM
TXT = 3.0                                # text height on paper, mm
FONT = TXT * MM / 0.7                    # approx. point size for cap height

# view name -> (viewer direction, up, 2D mapping of a 3D point relative to center)
VIEWS = {
    "front": ((0, -1, 0), (0, 0, 1), lambda p: (p[0], p[2])),
    "top":   ((0, 0, 1), (0, 1, 0), lambda p: (p[0], p[1])),
    "left":  ((-1, 0, 0), (0, 0, 1), lambda p: (-p[1], p[2])),   # seen from -X
    "right": ((1, 0, 0), (0, 0, 1), lambda p: (p[1], p[2])),     # seen from +X
}
ISO_DIR = (1, -1.3, 0.9)


# ---------------------------------------------------------------- annotations
def D(view, p1, p2, orient, off, text=None, side=1):
    """Linear dimension between two 3D points, measured along 'h' or 'v' of the view."""
    return dict(kind="dim", view=view, p1=p1, p2=p2, orient=orient, off=off, text=text, side=side)


def N(view, p, text, dx=12, dy=10):
    """Leader note pointing at a 3D point (offset dx, dy in paper mm)."""
    return dict(kind="note", view=view, p=p, text=text, dx=dx, dy=dy)


def C(view, p1, p2, ext=2.0):
    """Center line between two 3D points (extended by ext paper-mm)."""
    return dict(kind="center", view=view, p1=p1, p2=p2, ext=ext)


# ---------------------------------------------------------------- geometry helpers
def edge_points(e, n=40):
    if e.geom_type == GeomType.LINE:
        ts = (0.0, 1.0)
    else:
        ts = [i / n for i in range(n + 1)]
    return [(v.X, v.Y) for v in (e.position_at(t) for t in ts)]


def wire_points(w, n=40):
    pts = []
    for e in w.order_edges() if hasattr(w, "order_edges") else w.edges():
        ep = edge_points(e, n)
        if pts and math.dist(pts[-1], ep[-1]) < math.dist(pts[-1], ep[0]):
            ep = ep[::-1]
        pts.extend(ep if not pts else ep[1:])
    return pts


def project(shape, view, center, hidden=True):
    d, up, _ = VIEWS[view]
    c = Vector(center)
    vis, hid = shape.project_to_viewport(c + Vector(d) * 1000, up, c)
    return [edge_points(e) for e in vis], ([edge_points(e) for e in hid] if hidden else [])


def project_iso(shape, center):
    c = Vector(center)
    vis, _ = shape.project_to_viewport(c + Vector(ISO_DIR).normalized() * 1000, (0, 0, 1), c)
    return [edge_points(e) for e in vis]


def section_half(shape, center):
    """Half of the part behind the cut plane Y = center.Y (seen from -Y) + cut faces."""
    plane = Plane(origin=(0, center[1], 0), z_dir=(0, 1, 0))
    half = split(shape, bisect_by=plane, keep=Keep.TOP)
    cut = [f for f in half.faces()
           if abs(f.normal_at().Y) > 0.999 and abs(f.center().Y - center[1]) < 1e-4]
    return half, cut


def bounds(polys):
    xs = [x for pl in polys for x, _ in pl]
    ys = [y for pl in polys for _, y in pl]
    return min(xs), min(ys), max(xs), max(ys)


# ---------------------------------------------------------------- drawing
CHAR_W = 0.58 / 0.7       # average glyph width / cap height (DejaVu Sans)


class Sheet:
    """Paper in mm. With measure=True nothing is drawn, only the bbox is tracked."""

    def __init__(self, title, measure=False):
        self.measure = measure
        self.bb = None
        self.title = title
        if not measure:
            self.fig = plt.figure(figsize=(SHEET_W / 25.4, SHEET_H / 25.4))
            self.ax = self.fig.add_axes([0, 0, 1, 1])
            self.ax.set_xlim(0, SHEET_W)
            self.ax.set_ylim(0, SHEET_H)
            self.ax.set_aspect("equal")
            self.ax.axis("off")

    def _grow(self, pts):
        xs = [p[0] for p in pts]
        ys = [p[1] for p in pts]
        if self.bb is None:
            self.bb = [min(xs), min(ys), max(xs), max(ys)]
        else:
            self.bb = [min(self.bb[0], *xs), min(self.bb[1], *ys),
                       max(self.bb[2], *xs), max(self.bb[3], *ys)]

    def line(self, pts, lw=LW_VIS, ls="-", color="k"):
        self._grow(pts)
        if self.measure:
            return
        xs, ys = zip(*pts)
        self.ax.plot(xs, ys, color=color, lw=lw, ls=ls, solid_capstyle="round")

    def text(self, x, y, s, size=TXT, ha="center", va="center", rot=0, weight="normal"):
        w, h = len(s) * size * CHAR_W * (1.15 if weight == "bold" else 1), size * 1.45
        if rot:
            w, h = h, w
        x0 = {"left": x, "center": x - w / 2, "right": x - w}[ha]
        y0 = {"bottom": y, "center": y - h / 2, "top": y - h}[va]
        self._grow([(x0, y0), (x0 + w, y0 + h)])
        if self.measure:
            return
        self.ax.text(x, y, s, fontsize=size * MM / 0.7, ha=ha, va=va, rotation=rot,
                     family="DejaVu Sans", weight=weight)

    def fit_text(self, x, y, s, maxw, size=TXT, **kw):
        k = 1.15 if kw.get("weight") == "bold" else 1
        size = min(size, maxw / max(1, len(s) * CHAR_W * k))
        self.text(x, y, s, size=size, **kw)

    def arrow(self, tip, frm):
        self._grow([tip, frm])
        if self.measure:
            return
        self.ax.annotate("", xy=tip, xytext=frm,
                         arrowprops=dict(arrowstyle="-|>,head_length=0.6,head_width=0.18",
                                         lw=LW_THIN, color="k", shrinkA=0, shrinkB=0))

    def patch(self, p, pts=()):
        if pts:
            self._grow(pts)
        if not self.measure:
            self.ax.add_patch(p)

    def frame(self):
        self.patch(MRect((BORDER, BORDER), SHEET_W - 2 * BORDER, SHEET_H - 2 * BORDER,
                         fill=False, lw=0.7 * MM))
        self.patch(MRect((5, 5), SHEET_W - 10, SHEET_H - 10, fill=False, lw=LW_THIN))

    def title_block(self, rows):
        x0, y0 = SHEET_W - BORDER - TB_W, BORDER
        self.patch(MRect((x0, y0), TB_W, TB_H, fill=False, lw=0.5 * MM))
        self.fit_text(x0 + 4, y0 + TB_H - 5.5, self.title, TB_W - 34, size=4.2, ha="left",
                      weight="bold")
        split = TB_W * 0.62
        nrow = (len(rows) + 1) // 2
        h = min(5.5, (TB_H - 15 - 3) / max(nrow - 1, 1))   # last row stays 3 mm above the frame
        for i, (k, v) in enumerate(rows):
            right = i % 2
            cx = x0 + 4 + (split - 2 if right else 0)
            colw = (TB_W - split - 4) if right else (split - 4)
            cy = y0 + TB_H - 15 - (i // 2) * h
            if not k:
                continue
            self.text(cx, cy, f"{k}:", size=2.0, ha="left")
            self.fit_text(cx + 17, cy, v, colw - 18, size=2.5, ha="left")
        self.line([(x0, y0 + TB_H - 11), (x0 + TB_W, y0 + TB_H - 11)], lw=LW_THIN)
        self.line([(x0 + split, y0), (x0 + split, y0 + TB_H - 11)], lw=LW_THIN)

    def save(self, path_noext):
        self.fig.savefig(path_noext + ".pdf")
        self.fig.savefig(path_noext + ".png", dpi=200)
        plt.close(self.fig)


def draw_dim(sh, a, b, orient, off, text, side=1):
    """a, b: paper points. off: signed offset (paper mm) of the dim line."""
    if orient == "h":
        y = max(a[1], b[1]) + off if off > 0 else min(a[1], b[1]) + off
        sgn = 1 if off > 0 else -1
        for p in (a, b):
            sh.line([(p[0], p[1] + sgn * 1.0), (p[0], y + sgn * 1.5)], lw=LW_THIN)
        pa, pb = (a[0], y), (b[0], y)
        tx, ty, rot = (a[0] + b[0]) / 2, y + 2.0, 0
    else:
        x = max(a[0], b[0]) + off if off > 0 else min(a[0], b[0]) + off
        sgn = 1 if off > 0 else -1
        for p in (a, b):
            sh.line([(p[0] + sgn * 1.0, p[1]), (x + sgn * 1.5, p[1])], lw=LW_THIN)
        pa, pb = (x, a[1]), (x, b[1])
        tx, ty, rot = x - 2.0, (a[1] + b[1]) / 2, 90
    if math.dist(pa, pb) < 1e-6:
        return
    length = math.dist(pa, pb)
    if length > 7:                                # arrows inside
        sh.line([pa, pb], lw=LW_THIN)
        mid = ((pa[0] + pb[0]) / 2, (pa[1] + pb[1]) / 2)
        sh.arrow(pa, mid)
        sh.arrow(pb, mid)
    else:                                         # arrows outside
        ux, uy = (pb[0] - pa[0]) / length, (pb[1] - pa[1]) / length
        sh.line([(pa[0] - 5 * ux, pa[1] - 5 * uy), (pb[0] + 5 * ux, pb[1] + 5 * uy)], lw=LW_THIN)
        sh.arrow(pa, (pa[0] - 4 * ux, pa[1] - 4 * uy))
        sh.arrow(pb, (pb[0] + 4 * ux, pb[1] + 4 * uy))
        if orient == "h":
            end = pb if side > 0 else pa
            tx = end[0] + side * (6 + len(text) * TXT * CHAR_W / 2)
        else:
            ty = pb[1] + 6 + len(text) * TXT * CHAR_W / 2
    sh.text(tx, ty, text, rot=rot)


def fmt(v):
    v = round(v, 2)
    return f"{v:g}"


def make_sheet(spec, out_dir):
    shape = spec["shape"]
    if spec.get("orient") is not None:
        shape = spec["orient"] * shape
    bb = shape.bounding_box()
    center = ((bb.min.X + bb.max.X) / 2, (bb.min.Y + bb.max.Y) / 2, (bb.min.Z + bb.max.Z) / 2)
    views = spec["views"]
    section = spec.get("section", False)

    # --- project all views (model units, relative to the part center)
    proj = {}
    hatch = []
    for v in views:
        if v == "front" and section:
            half, cut = section_half(shape, center)
            vis, _ = project(half, "front", center, hidden=False)
            proj[v] = (vis, [])
            m = VIEWS["front"][2]
            for f in cut:
                loops = [f.outer_wire()] + list(f.inner_wires())
                hatch.append([[m(tuple(Vector(q) - Vector(center))) for q in _wire3d(w)]
                              for w in loops])
        else:
            proj[v] = project(shape, v, center)
    proj["iso"] = (project_iso(shape, center), [])
    ext = {v: bounds(proj[v][0] + proj[v][1]) for v in proj}

    labels = {"front": "SECTION A-A" if section else "FRONT", "top": "TOP",
              "left": "VIEW FROM LEFT", "right": "VIEW FROM RIGHT", "iso": "ISOMETRIC"}

    auto = []
    if "front" in proj:
        e = ext["front"]
        auto.append(("front", (e[0], e[1]), (e[2], e[1]), "h", -9))
        auto.append(("front", (e[0], e[1]), (e[0], e[3]), "v", -9))
    if "top" in proj:
        e = ext["top"]
        auto.append(("top", (e[0], e[1]), (e[0], e[3]), "v", -14 if section else -9))
    elif "left" in proj or "right" in proj:
        vv = "left" if "left" in proj else "right"
        e = ext[vv]
        auto.append((vv, (e[0], e[1]), (e[2], e[1]), "h", -9))
    if not spec.get("auto_dims", True):
        auto = []

    def to2d(v, p3):
        return VIEWS[v][2](tuple(Vector(p3) - Vector(center)))

    def draw_view(sh, v, o, scale):
        """Draw view v with its 2D origin (part center) at paper point o."""
        def paper(p2):
            return (o[0] + p2[0] * scale, o[1] + p2[1] * scale)

        vis, hid = proj[v]
        for pl in hid:
            sh.line([paper(p) for p in pl], lw=LW_HID, ls=(0, (3, 1.5)), color="0.25")
        for pl in vis:
            sh.line([paper(p) for p in pl], lw=LW_VIS * (0.8 if v == "iso" else 1))
        if v == "front":
            for loops in hatch:
                verts, codes = [], []
                for loop in loops:
                    pts = [paper(p) for p in loop]
                    verts += pts + [pts[0]]
                    codes += [MPath.MOVETO] + [MPath.LINETO] * (len(pts) - 1) + [MPath.CLOSEPOLY]
                sh.patch(PathPatch(MPath(verts, codes), facecolor="none", edgecolor="0.3",
                                   hatch="////", lw=0))
        if section and v == "top":
            # cutting plane A-A (along X at Y = center)
            e = ext["top"]
            y = o[1]
            x0, x1 = o[0] + e[0] * scale - 3, o[0] + e[2] * scale + 3
            sh.line([(x0, y), (x1, y)], lw=LW_THIN, ls=(0, (8, 2, 1, 2)))
            for xx in (x0, x1):
                sh.line([(xx, y), (xx, y + 1.2)], lw=LW_VIS * 1.5)
                sh.arrow((xx, y + 6), (xx, y + 1))
                sh.text(xx + (-2.5 if xx == x0 else 2.5), y + 4, "A", size=3, weight="bold")
        for vv, a, b, ori, off in auto:
            if vv == v:
                d = abs(b[0] - a[0]) if ori == "h" else abs(b[1] - a[1])
                draw_dim(sh, paper(a), paper(b), ori, off, fmt(d))
        for a in spec.get("annotations", []):
            if a["view"] != v:
                continue
            if a["kind"] == "dim":
                p1, p2 = to2d(v, a["p1"]), to2d(v, a["p2"])
                d = abs(p2[0] - p1[0]) if a["orient"] == "h" else abs(p2[1] - p1[1])
                draw_dim(sh, paper(p1), paper(p2), a["orient"], a["off"], a["text"] or fmt(d),
                         a.get("side", 1))
            elif a["kind"] == "note":
                p = paper(to2d(v, a["p"]))
                q = (p[0] + a["dx"], p[1] + a["dy"])
                tw_ = len(a["text"]) * TXT * CHAR_W + 1
                end = (q[0] + (tw_ if a["dx"] >= 0 else -tw_), q[1])
                sh.line([q, end], lw=LW_THIN)
                sh.arrow(p, q)
                sh.text((q[0] + end[0]) / 2, q[1] + 0.6, a["text"], va="bottom")
            elif a["kind"] == "center":
                p1, p2 = paper(to2d(v, a["p1"])), paper(to2d(v, a["p2"]))
                L = math.dist(p1, p2) or 1
                ux, uy = (p2[0] - p1[0]) / L, (p2[1] - p1[1]) / L
                e_ = a["ext"]
                sh.line([(p1[0] - ux * e_, p1[1] - uy * e_), (p2[0] + ux * e_, p2[1] + uy * e_)],
                        lw=LW_THIN, ls=(0, (10, 2, 1.5, 2)), color="0.2")
        _draw_callouts(sh, v, paper, o, scale)
        # label above everything belonging to this view
        e = ext[v]
        top = sh.bb[3] if sh.measure else None
        return paper(((e[0] + e[2]) / 2, e[3])), top

    def _draw_callouts(sh, v, paper, o, scale):
        cos = [a for a in spec.get("annotations", []) if a["kind"] == "callout" and a["view"] == v]
        if not cos:
            return
        e = ext[v]
        bx0, by1 = o[0] + e[0] * scale, o[1] + e[3] * scale
        bx1 = o[0] + e[2] * scale
        cx = (bx0 + bx1) / 2
        items = [(paper(to2d(v, a["p"])), a["text"]) for a in cos]
        for side in (1, -1):
            row = sorted([it for it in items if (it[0][0] >= cx) == (side > 0)],
                         key=lambda it: -it[0][1])
            last = None
            for p, text in row:
                y = max(p[1] + 5, by1 + 2)
                if last is not None:
                    y = min(y, last - 6.5)
                last = y
                tw_ = len(text) * TXT * CHAR_W + 1
                x = bx1 + (11 if spec.get("section") and v == "top" else 6) if side > 0 else bx0 - 26
                end = (x + tw_, y) if side > 0 else (x - tw_, y)
                sh.line([(x, y), end], lw=LW_THIN)
                sh.arrow(p, (x, y))
                sh.text((x + end[0]) / 2, y + 0.6, text, va="bottom")

    def footprint(v, scale):
        m = Sheet(None, measure=True)
        (lx, _), top = draw_view(m, v, (0.0, 0.0), scale)
        m.text(lx, top + LABEL_GAP, labels[v], size=2.8, weight="bold", va="bottom")
        return m.bb, top

    def layout(scale, iso_pos):
        fp = {}
        tops = {}
        for v in proj:
            fp[v], tops[v] = footprint(v, scale)
        org = {}
        row = [v for v in ("right", "front", "left") if v in proj]
        org["front"] = (0.0, 0.0)
        if "right" in proj:
            org["right"] = (fp["front"][0] - PAD - fp["right"][2], 0.0)
        if "left" in proj:
            org["left"] = (fp["front"][2] + PAD - fp["left"][0], 0.0)
        row_bottom = min(fp[v][1] for v in row)
        row_top = max(fp[v][3] for v in row)
        if "top" in proj:
            org["top"] = (0.0, row_bottom - PAD - fp["top"][3])
        main = [v for v in proj if v != "iso"]
        xmax = max(org[v][0] + fp[v][2] for v in main)
        ymin = min(org[v][1] + fp[v][1] for v in main)
        if iso_pos == "right" or "top" not in proj:
            # right of everything, vertically centred on the main block
            cy = (row_top + ymin) / 2
            org["iso"] = (xmax + PAD - fp["iso"][0], cy - (fp["iso"][1] + fp["iso"][3]) / 2)
        else:
            # below the main row, right of the top view
            tx1 = org["top"][0] + fp["top"][2]
            org["iso"] = (tx1 + PAD - fp["iso"][0], row_bottom - PAD - fp["iso"][3])
        allx0 = min(org[v][0] + fp[v][0] for v in proj)
        ally0 = min(org[v][1] + fp[v][1] for v in proj)
        allx1 = max(org[v][0] + fp[v][2] for v in proj)
        ally1 = max(org[v][1] + fp[v][3] for v in proj)
        return org, (allx0, ally0, allx1, ally1), tops

    ax0, ay0, ax1, ay1 = AREA
    cands = [spec["scale"]] if spec.get("scale") else SCALES
    fit = False
    for scale in cands:
        for iso_pos in ("right", "below"):
            org, tot, tops = layout(scale, iso_pos)
            if tot[2] - tot[0] <= ax1 - ax0 and tot[3] - tot[1] <= ay1 - ay0:
                fit = True
                break
        if fit:
            break
    dx = ax0 + (ax1 - ax0 - (tot[2] - tot[0])) / 2 - tot[0]
    dy = ay0 + (ay1 - ay0 - (tot[3] - tot[1])) / 2 - tot[1]

    sh = Sheet(spec["title"])
    sh.frame()
    for v in proj:
        o = (org[v][0] + dx, org[v][1] + dy)
        (lx, _), _ = draw_view(sh, v, o, scale)
        sh.text(lx, tops[v] + o[1] + LABEL_GAP, labels[v], size=2.8, weight="bold", va="bottom")

    # --- notes & title block
    notes = spec.get("notes", [])
    ny = BORDER + TB_H - 4
    sh.text(BORDER + 6, ny, "NOTES", size=2.8, ha="left", weight="bold")
    notes_w = SHEET_W - 2 * BORDER - TB_W - 10
    for i, n in enumerate(notes):
        sh.fit_text(BORDER + 6, ny - 5 - i * 4.4, f"{i + 1}. {n}", notes_w, size=2.4, ha="left")
    scale_txt = f"{scale:g}:1" if scale >= 1 else f"1:{1 / scale:g}"
    mat_txt, mass_txt = resolve_material(spec["shape"], spec.get("material"))
    sh.title_block([
        ("Part", spec["part_no"]), ("Scale", scale_txt),
        ("Material", mat_txt), ("Units", "mm"),
        ("Mass", mass_txt), ("Tolerance", spec.get("tol", "ISO 2768-m")),
        ("Projection", "ISO E (1st angle)"), ("", ""),
        ("Source", spec["source"]), ("Date", datetime.date.today().isoformat()),
    ])
    # first-angle symbol
    sx, sy = SHEET_W - BORDER - 24, BORDER + TB_H - 5.5
    sh.patch(plt.Circle((sx + 14, sy), 2.2, fill=False, lw=LW_THIN))
    sh.patch(plt.Circle((sx + 14, sy), 1.0, fill=False, lw=LW_THIN))
    sh.line([(sx + 2, sy - 2.2), (sx + 8, sy - 1.2), (sx + 8, sy + 1.2), (sx + 2, sy + 2.2),
             (sx + 2, sy - 2.2)], lw=LW_THIN)

    os.makedirs(out_dir, exist_ok=True)
    path = os.path.join(out_dir, spec["file"])
    sh.save(path)
    return path, scale


def _wire3d(w, n=60):
    pts = []
    for e in w.order_edges() if hasattr(w, "order_edges") else w.edges():
        if e.geom_type == GeomType.LINE:
            ep = [e.position_at(0), e.position_at(1)]
        else:
            ep = [e.position_at(i / n) for i in range(n + 1)]
        ep = [(p.X, p.Y, p.Z) for p in ep]
        if pts and math.dist(pts[-1], ep[-1]) < math.dist(pts[-1], ep[0]):
            ep = ep[::-1]
        pts.extend(ep if not pts else ep[1:])
    return pts


# ---------------------------------------------------------------- generic parts
# Views always follow the model's own axes: FRONT looks along +Y (X right, Z up),
# TOP looks down -Z, VIEW FROM LEFT looks along +X, VIEW FROM RIGHT along -X.
VIEW_UV = {"front": ((1, 0, 0), (0, 0, 1)), "top": ((1, 0, 0), (0, 1, 0)),
           "left": ((0, -1, 0), (0, 0, 1)), "right": ((0, 1, 0), (0, 0, 1))}


def find_cylinders(shape):
    """Merge cylindrical faces into features: dicts with r, axis dir, axial range, kind."""
    feats = {}
    for f in shape.faces():
        if f.geom_type != GeomType.CYLINDER:
            continue
        try:
            ax = f.axis_of_rotation
        except Exception:
            continue
        d = Vector(ax.direction).normalized()
        k = max(range(3), key=lambda i: abs(tuple(d)[i]))
        if tuple(d)[k] < 0:
            d = -d
        p0 = Vector(ax.position)
        ts = [(Vector(vx) - p0).dot(d) for vx in f.vertices()]
        if not ts:
            continue
        t0, t1 = min(ts), max(ts)
        L = t1 - t0
        r = f.radius
        if not r or L < 1e-3 or r < 1e-3:
            continue
        foot = p0 + d * t0
        pc = f.center()
        foot_c = p0 + d * ((pc - p0).dot(d))
        radial = pc - foot_c
        if radial.length < 1e-9:
            continue
        radial = radial.normalized()
        internal = f.normal_at(pc).dot(radial) < 0
        frac = f.area / (2 * math.pi * r * L)
        key = (round(r, 3), tuple(round(c, 3) for c in tuple(d)),
               tuple(round(c, 2) for c in tuple(foot)), round(L, 2), internal)
        ft = feats.setdefault(key, dict(r=r, d=d, foot=foot, L=L, internal=internal,
                                        frac=0.0, mid=pc, radial=radial, axis_k=k))
        ft["frac"] += frac
    return list(feats.values())


def auto_callouts(shape, views, max_per_view=6):
    """Leader callouts for holes (Ø.. thru / Ø.. x depth), shafts (Ø..) and radii (R..)."""
    axis_view = {0: "left" if "left" in views else "right", 1: "front", 2: "top"}
    groups = {}
    for ft in find_cylinders(shape):
        v = axis_view[ft["axis_k"]]
        if v not in views:
            continue
        r, d, L = ft["r"], ft["d"], ft["L"]
        full = ft["frac"] > 0.98
        if full and ft["internal"]:
            ends_open = []
            for t, sgn in ((0, -1), (L, 1)):
                q = ft["foot"] + d * (t + sgn * 0.05) + ft["radial"] * (0.9 * r)
                ends_open.append(not shape.is_inside(q))
            label = f"Ø{fmt(2 * r)} thru" if all(ends_open) else f"Ø{fmt(2 * r)} x {fmt(L)}"
            prio = 0
        elif full:
            label, prio = f"Ø{fmt(2 * r)}", 1
        else:
            label, prio = f"R{fmt(r)}", 2
        # pointer: rim of the circle as seen in that view (or the arc itself for radii)
        U, V = (Vector(*a) for a in VIEW_UV[v])
        c = ft["foot"] + d * (L / 2)
        if full:
            pts = [c + (U * math.cos(a) + V * math.sin(a)) * r for a in (math.pi / 4, 3 * math.pi / 4)]
        else:
            pts = [ft["mid"]]
        g = groups.setdefault((v, label), dict(view=v, label=label, prio=prio, axes=set(), pts=[], r=r))
        # coaxial segments of one diameter (e.g. modelled thread grooves) count once
        line = ft["foot"] - d * ft["foot"].dot(d)
        g["axes"].add(tuple(round(c, 2) for c in tuple(line)))
        g["pts"] += pts
    out = []
    for v in views:
        gs = sorted([g for g in groups.values() if g["view"] == v], key=lambda g: (g["prio"], -g["r"]))
        for g in gs[:max_per_view]:
            bb = shape.bounding_box()
            cu = Vector(bb.center())
            U, V = (Vector(*w) for w in VIEW_UV[v])
            # outermost instance, top-most among equals (text stacks from the top)
            p = max(g["pts"], key=lambda q: (round(abs((q - cu).dot(U)), 1), (q - cu).dot(V)))
            n = len(g["axes"])
            txt = (f"{n}x " if n > 1 else "") + g["label"]
            out.append(dict(kind="callout", view=v, p=tuple(p), text=txt))
    return out


def _words(tok):
    return re.sub(r"(?<=[a-z])(?=[A-Z])", " ", tok)


def material_label(fm):
    """FinishedMaterial -> 'Alloy steel 4140, black oxide' (family + grade + finish)."""
    name = str(fm.material.name)
    if " " in name or not re.search(r"[._]", name):
        out = name                                   # custom material: keep verbatim
    else:
        toks = [t for t in re.split(r"[._]", name) if t and t.upper() != "GENERIC"]
        head = _words(toks[0])
        head = head if head.isupper() else head.capitalize()
        grade = [t[1:] if re.fullmatch(r"G\d+[A-Z]?", t) else t for t in toks[1:2]]
        out = " ".join([head] + grade)
    if fm.finish is not None:
        fins = fm.finish if isinstance(fm.finish, (list, tuple)) else [fm.finish]
        out += ", " + ", ".join(getattr(f.finish, "name", str(f)).lower() for f in fins)
    return out


def resolve_material(shape, override=None):
    """-> (label, mass_text). Applies an override (FinishedMaterial / bd_materials name /
    free text) to the shape so that mass follows; otherwise uses shape.material."""
    from bd_materials import FinishedMaterial, resolve
    fm = override
    if isinstance(override, str):
        try:
            fm = resolve(override)
        except Exception:
            return override, "-"                     # free text, no density known
    if isinstance(fm, FinishedMaterial):
        shape.material = fm
    fm = shape.material
    if fm is None:
        return "-", "-"
    try:
        m = shape.mass() if isinstance(shape, Compound) else shape.compute_mass()
        mass = f"{m:.2f} g" if m < 1000 else f"{m / 1000:.3f} kg"
        if getattr(fm.material, "category", "") in ("plastic", "resin"):
            mass += " (solid)"
    except Exception:
        mass = "-"
    return material_label(fm), mass


def wants_section(shape):
    """Section A-A (plane Y = centre) when an internal bore along X or Z crosses that plane."""
    cy = shape.bounding_box().center().Y
    for ft in find_cylinders(shape):
        if ft["internal"] and ft["frac"] > 0.98 and ft["axis_k"] in (0, 2):
            if abs(ft["foot"].Y - cy) < ft["r"] * 0.9:
                return True
    return False


def parse_args_str(text):
    """'40, d=3' -> ([40], {'d': 3}); values are Python literals, else plain strings."""
    import ast
    args, kwargs = [], {}
    for tok in filter(None, (t.strip() for t in (text or "").split(","))):
        k, eq, v = tok.partition("=")
        key, val = (k.strip(), v.strip()) if eq else (None, tok)
        try:
            val = ast.literal_eval(val)
        except (ValueError, SyntaxError):
            pass
        if key:
            kwargs[key] = val
        else:
            args.append(val)
    return args, kwargs


def load_shape(path, func=None, args=None):
    """-> (shape, material). STEP / BREP file, or a Python script exposing make_*() or a
    module-level shape; material comes from the script's MATERIAL constant if defined."""
    import importlib.util
    import inspect
    ext = os.path.splitext(path)[1].lower()
    stem = os.path.splitext(os.path.basename(path))[0]
    if ext in (".step", ".stp"):
        return import_step(path), None
    if ext == ".brep":
        return import_brep(path), None
    if ext != ".py":
        raise SystemExit(f"unsupported file type: {path}")
    sys.path.insert(0, os.path.dirname(os.path.abspath(path)))
    spec = importlib.util.spec_from_file_location(f"_drawing_src_{stem}", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    mat = getattr(mod, "MATERIAL", None)

    def as_shape(o):
        o = getattr(o, "part", o)          # BuildPart -> Part
        return o if isinstance(o, Shape) and o.solids() else None

    a, kw = parse_args_str(args)
    if func:
        return as_shape(getattr(mod, func)(*a, **kw)), mat
    makers = {n: o for n, o in vars(mod).items()
              if n.startswith("make_") and inspect.isfunction(o) and o.__module__ == mod.__name__}

    def callable_with(f):
        try:
            inspect.signature(f).bind(*a, **kw)
            return True
        except TypeError:
            return False

    for name in [f"make_{stem}"] + sorted(makers):
        if name in makers and callable_with(makers[name]) \
                and (sh := as_shape(makers[name](*a, **kw))) is not None:
            return sh, mat
    for n, o in vars(mod).items():
        if not n.startswith("_") and (sh := as_shape(o)) is not None:
            return sh, mat
    raise SystemExit(f"{path}: no make_*() function or shape object found (use --func / --args)")


def generic_spec(shape, path, views=None, section=None, title=None, material=None,
                 out=None, scale=None, notes=None):
    stem = os.path.splitext(os.path.basename(path))[0]
    name = re.sub(r"[^\w.\-]+", "_", getattr(shape, "label", "") or "") or stem
    views = views or ["front", "top", "left"]
    if section is None:
        section = "front" in views and wants_section(shape)
    try:
        src = os.path.relpath(path).replace("\\", "/")
    except ValueError:
        src = os.path.basename(path)
    return dict(
        title=title or re.sub(r"(?<=\d)X(?=\d)", "x", name.replace("_", " ").upper()), part_no=name, shape=shape,
        views=views, section=section, scale=scale, file=name,
        out=out or os.path.join(os.path.dirname(os.path.abspath(path)), "drawings"),
        material=material, source=src,
        annotations=auto_callouts(shape, views),
        notes=notes or ["Views follow the model axes (front = -Y side, top = +Z side).",
                        "Auto-generated callouts; check critical dimensions."],
    )


def main(argv=None):
    import argparse
    ap = argparse.ArgumentParser(description="2D technical drawings (A4 PDF + PNG).")
    ap.add_argument("files", nargs="+", help=".step/.stp/.brep/.py part files")
    ap.add_argument("--func", help="function in the .py file that returns the part")
    ap.add_argument("--args", help='arguments for the make function, e.g. "40" or "length=40, d=3"')
    ap.add_argument("--views", help="comma list of front,top,left,right (default front,top,left)")
    sec = ap.add_mutually_exclusive_group()
    sec.add_argument("--section", dest="section", action="store_true", default=None)
    sec.add_argument("--no-section", dest="section", action="store_false")
    ap.add_argument("--scale", type=float)
    ap.add_argument("--title")
    ap.add_argument("--material", help="bd_materials name (e.g. pla, stainless) or free text")
    ap.add_argument("--out", help="output folder (default: <file folder>/drawings)")
    a = ap.parse_args(argv)
    views = a.views.split(",") if a.views else None
    for item in a.files:
        if not os.path.isfile(item):
            raise SystemExit(f"file not found: {item}")
        shape, mat = load_shape(item, a.func, a.args)
        spec = generic_spec(shape, item, views, a.section, a.title, a.material or mat, a.out, a.scale)
        path, scale = make_sheet(spec, spec["out"])
        print(f"{os.path.basename(path):18s} scale {scale:g}  -> {path}.pdf/.png")

if __name__ == "__main__":
    main()
