"""Draws the drop-off station: two ramp tracks, a tote between them, and a tag board.

    python cad/station.py

The bot drives up, a fixed pin pushes its trapdoor latch, and the bin empties into
the tote. Nobody touches the litter. A person lifts out the tote later.
"""
from pathlib import Path

import cadquery as cq

from build import COLORS

TRAY = (-560, 130, 145, 70)      # same tray as sim/scenes.py

LIFT, FLAT, RAMP = 230.0, 620.0, 1080.0     # mm: ramp height, level part, sloped part (12 degrees)
TRACK, PLY = 48.0, 12.0
TRACK_Y = 176.0          # the tracks leave 304 mm between them, so the 296 mm trapdoor can swing down
OUT = Path(__file__).parent / "out/station"


def slope_deg():
    import math
    return math.degrees(math.atan2(LIFT, RAMP))


def build():
    a = cq.Assembly(name="station")
    put = lambda n, s, col: a.add(s, name=n, color=cq.Color(*COLORS[col]))       # noqa: E731
    x0 = -FLAT / 2
    for side, s in (("left", 1), ("right", -1)):
        y = s * TRACK_Y
        deck = cq.Workplane("XZ").polyline([(x0 - RAMP, 0), (x0, LIFT), (x0 + FLAT, LIFT), (x0 + FLAT, LIFT - PLY), (x0 + 4, LIFT - PLY), (x0 - RAMP + 60, 0)]).close()
        put(f"track_{side}", deck.extrude(TRACK / 2, both=True).translate((0, y, 0)), "sheet")
        curb = cq.Workplane("XZ").polyline([(x0 - RAMP, 0), (x0 - RAMP, 14), (x0, LIFT + 22), (x0 + FLAT, LIFT + 22), (x0 + FLAT, 0), (x0 + FLAT - 60, 0),
                                            (x0 + FLAT - 60, LIFT - 60), (x0 + 60, LIFT - 60), (x0 + 60, 0)]).close()
        put(f"curb_{side}", curb.extrude(PLY / 2, both=True).translate((0, s * (TRACK_Y + TRACK / 2 + PLY / 2), 0)), "side")
    put("cross_brace", cq.Workplane("XY").box(PLY, 2 * TRACK_Y + TRACK, 90).translate((x0 + FLAT - 20, 0, 45)), "side")
    tote = cq.Workplane("XY").box(TRAY[1] - TRAY[0], 2 * TRAY[2], TRAY[3], centered=(True, True, False)).edges("|Z").fillet(20).faces(">Z").shell(-3)
    put("tote", tote.translate(((TRAY[0] + TRAY[1]) / 2, 0, 1)), "print")
    put("latch_bracket", cq.Workplane("XY").box(24, 57, 12).translate((-196, 123.5, LIFT - 20)), "side")
    for s in (1, -1):        # keeps litter from rolling out sideways
        put(f"side_board_{s}", cq.Workplane("XY").box(TRAY[1] - TRAY[0], 3, LIFT - 42, centered=(True, True, False)).translate(((TRAY[0] + TRAY[1]) / 2, s * 150.4, 40)), "side")
    put("latch_pin", cq.Workplane("XY").box(12, 14, 46, centered=(True, True, False)).translate((-190, 115, LIFT - 14)), "accent")
    board = cq.Workplane("XY").box(PLY, 260, 260).translate((x0 + FLAT + 90, 0, LIFT + 200))
    put("tag_board", board, "sheet")
    for s in (1, -1):
        put(f"post_{s}", cq.Workplane("XY").box(30, 30, LIFT + 330, centered=(True, True, False)).translate((x0 + FLAT + 112, s * 100, 0)), "side")
    n, cell = 8, 25                       # a printed square tag the camera lines up on
    pattern = ["11111111", "10110101", "11011011", "10100111", "11101001", "10011101", "11010111", "11111111"]
    ink = None
    for r in range(n):
        for c in range(n):
            if pattern[r][c] == "1":
                q = cq.Workplane("XY").box(1, cell, cell).translate((x0 + FLAT + 83.4, (c - 3.5) * cell, LIFT + 200 + (3.5 - r) * cell))
                ink = q if ink is None else ink.union(q)
    put("tag", ink, "print")
    return a


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    a = build()
    a.export(str(OUT / "station.step"))
    a.export(str(OUT / "station.glb"), tolerance=.4, angularTolerance=.4)
    print(OUT, f"ramp slope {slope_deg():.0f} degrees")
