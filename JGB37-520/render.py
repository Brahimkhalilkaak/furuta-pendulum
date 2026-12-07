"""Offscreen renders of the JGB37-520 model for visual comparison with the photos."""
import os, tempfile
import pyvista as pv
from build123d import export_stl
from jgb37_520 import build

parts, wires = build()
tmp = tempfile.mkdtemp()
meshes = []
for i, s in enumerate(list(parts.values()) + wires):
    p = os.path.join(tmp, f"{i}.stl")
    export_stl(s, p, tolerance=0.02, angular_tolerance=0.15)
    r, g, b, _ = tuple(s.color)
    meshes.append((pv.read(p), (r, g, b)))

views = {
    "iso_front": [(70, -60, 80), (0, 0, -15), (0, 0, 1)],
    "iso_rear": [(-60, 70, -90), (0, 0, -25), (0, 0, 1)],
    "front": [(0, 0, 150), (0, 0, 0), (0, 1, 0)],
    "side": [(150, 0, -15), (0, 0, -15), (0, 1, 0)],
}
os.makedirs("renders", exist_ok=True)
for name, cam in views.items():
    pl = pv.Plotter(off_screen=True, window_size=(1000, 1000))
    pl.set_background("white")
    for m, c in meshes:
        pl.add_mesh(m, color=c, specular=0.4)
    pl.camera_position = cam
    pl.reset_camera()
    pl.camera.zoom(1.2)
    pl.screenshot(f"renders/{name}.png")
    pl.close()
print("done")
