"""Exploded-view animation of the main assembly for the OCP viewer.

Shows the assembled model and attaches a staged explode animation (three.js
keyframe tracks): press Play in the viewer's animation control to take it apart,
use the slider to scrub. The encoder mount stays fixed; parts slide out along the
axle (X) and pendulum (Z) axes in disassembly order, both sides at once.

Run:  python exploded_view.py                  (viewer on port 3939)
      python exploded_view.py --factor 0.5     less spread (1 = default)
      python exploded_view.py --stage 0.8      seconds per stage
      python exploded_view.py --speed 2        playback speed
"""
import argparse

from ocp_viewer import Animation, set_port, show

from main_assembly import build_assembly

SCREWS = [f"M3x8_{i}" for i in range(1, 5)]

# disassembly stages: (-X side moves, +X side moves); each move is label -> mm delta
STAGES = [
    ({"pendulum": (0, 0, -30)},                     {s: (110, 0, 0) for s in SCREWS}),
    ({"l_joint": (-80, 0, 0), "pendulum": (-80, 0, 0)}, {"AS5600": (85, 0, 0)}),
    ({"axle": (-50, 0, 0)},                          {"magnet_D6x2.5": (60, 0, 0)}),
    ({"bearing_1": (-22, 0, 0)},                     {"magnet_holder": (45, 0, 0)}),
    ({},                                             {"bearing_2": (25, 0, 0)}),
]


def explode_tracks(factor=1.0, stage=1.0):
    """-> {label: (times, cumulative offsets)} for every part that moves."""
    labels = {l for left, right in STAGES for l in (*left, *right)}
    tracks = {l: ([0.0], [[0.0, 0.0, 0.0]]) for l in labels}
    for i, (left, right) in enumerate(STAGES, 1):
        moves = {**left, **right}
        for l, (times, values) in tracks.items():
            d = moves.get(l, (0, 0, 0))
            times.append(i * stage)
            values.append([v + dv * factor for v, dv in zip(values[-1], d)])
    return tracks


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--factor", type=float, default=1.0, help="explode distance multiplier")
    ap.add_argument("--stage", type=float, default=1.0, help="seconds per stage")
    ap.add_argument("--speed", type=float, default=1.0, help="playback speed")
    ap.add_argument("--port", type=int, default=3939)
    a = ap.parse_args()

    assy = build_assembly()
    set_port(a.port)
    show(assy)

    root = f"/{assy.label}"
    anim = Animation()
    for label, (times, values) in explode_tracks(a.factor, a.stage).items():
        anim.add_track(f"{root}/{label}", "t", times, values)
    anim.animate(a.speed)
    print(f"explode animation sent ({len(STAGES) * a.stage:g} s): press Play in the viewer")
