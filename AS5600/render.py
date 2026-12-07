"""Offscreen renders of the AS5600 model for visual comparison with the photos."""
import os, sys, tempfile
import pyvista as pv
from build123d import export_stl
from as5600 import build

parts = build(with_headers="--headers" in sys.argv)
tmp = tempfile.mkdtemp()
meshes = []
for i, s in enumerate(parts.values()):
    p = os.path.join(tmp, f"{i}.stl")
    export_stl(s, p, tolerance=0.005, angular_tolerance=0.1)
    meshes.append((pv.read(p), tuple(s.color)[:3]))

views = {
    "top": [(0, 0, 80), (0, 0, 0), (0, 1, 0)],
    "iso": [(-30, -45, 45), (0, 0, 0), (0, 0, 1)],
}
os.makedirs("renders", exist_ok=True)
for name, cam in views.items():
    pl = pv.Plotter(off_screen=True, window_size=(1000, 1000))
    pl.set_background("white")
    for m, c in meshes:
        pl.add_mesh(m, color=c, specular=0.3)
    pl.camera_position = cam
    pl.reset_camera()
    pl.camera.zoom(1.25)
    pl.screenshot(f"renders/{name}.png")
    pl.close()
print("done")
