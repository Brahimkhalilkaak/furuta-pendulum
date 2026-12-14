"""Offscreen renders of the main assembly: iso view and a section at Y=0."""
import os, tempfile
import pyvista as pv
from build123d import export_stl, Compound, Location
from main_assembly import build_assembly, ROOT

assy = build_assembly()
tmp = tempfile.mkdtemp()


def leaves(shape, parent=Location(), color=None):
    """Yield (globally placed shape, color) for every leaf in the hierarchy."""
    children = list(shape.children) if isinstance(shape, Compound) else []
    color = shape.color or color
    if not children:
        yield parent * shape, color
        return
    for ch in children:
        yield from leaves(ch, parent * shape.location, color)


meshes = []
for i, (s, c) in enumerate(leaves(assy)):
    p = os.path.join(tmp, f"{i}.stl")
    export_stl(s, p, tolerance=0.01, angular_tolerance=0.2)
    m = pv.read(p)
    if m.n_points:
        meshes.append((m, tuple(c)[:3] if c is not None else (0.7, 0.7, 0.7)))

out = os.path.join(ROOT, "renders")
os.makedirs(out, exist_ok=True)
views = {
    "assembly_iso": ([(110, -150, 60), (8, 0, -40), (0, 0, 1)], False, 70),
    "assembly_section_y0": ([(8, -300, -45), (8, 0, -45), (0, 0, 1)], True, 64),
    "housing_section_y0": ([(10, -300, -2), (10, 0, -2), (0, 0, 1)], True, 19),
    "assembly_encoder_side": ([(120, -90, 60), (20, 0, -3), (0, 0, 1)], False, 26),
}
for name, (cam, section, zoom) in views.items():
    pl = pv.Plotter(off_screen=True, window_size=(1400, 900))
    pl.set_background("white")
    for m, c in meshes:
        mm = m.clip(normal=(0, 1, 0), origin=(0, 0, 0), invert=False) if section else m
        if mm.n_points:
            pl.add_mesh(mm, color=c, specular=0.3, show_edges=False)
    pl.camera_position = cam
    pl.enable_parallel_projection()
    pl.camera.parallel_scale = zoom
    pl.reset_camera_clipping_range()
    pl.screenshot(os.path.join(out, f"{name}.png"))
    pl.close()
print("renders written to", out)
