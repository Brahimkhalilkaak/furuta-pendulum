"""Offscreen renders of the IBT-2 model for visual comparison with the photos."""
import os, tempfile
import pyvista as pv
from build123d import export_stl
from ibt2 import build, COLORS

parts = build()
tmp = tempfile.mkdtemp()
meshes = {}
for k, s in parts.items():
    p = os.path.join(tmp, k + ".stl")
    export_stl(s, p, tolerance=0.02, angular_tolerance=0.2)
    meshes[k] = pv.read(p)

views = {
    "iso_front": [(-60, -75, 70), (0, 0, 0), (0, 0, 1)],
    "iso_back": [(60, 75, 60), (0, 0, 0), (0, 0, 1)],
    "top": [(0, 0, 150), (0, 0, 0), (0, 1, 0)],
    "iso_terminal": [(25, -80, 90), (0, 0, 0), (0, 0, 1)],
    "bottom_iso": [(-50, 70, -60), (0, 0, -5), (0, 0, 1)],
}
os.makedirs("renders", exist_ok=True)
for name, cam in views.items():
    pl = pv.Plotter(off_screen=True, window_size=(1000, 1000))
    pl.set_background("white")
    for k, m in meshes.items():
        pl.add_mesh(m, color=COLORS[k], smooth_shading=False, specular=0.3)
    pl.camera_position = cam
    pl.reset_camera()
    pl.camera.zoom(1.3)
    pl.screenshot(f"renders/{name}.png")
    pl.close()
print("done")
