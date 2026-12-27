"""Looks for parts that run into each other. Prints any pair sharing more than 0.3 cm3.

    python cad/check_fit.py reel
"""
import sys
from itertools import combinations
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import cadquery as cq  # noqa: E402

from build import C, DESIGNS, Rotor, make  # noqa: E402

bad = 0
for name in sys.argv[1:] or ["reel", "rake", "clam", "plow"]:
    solids = []
    for child in make(name).asm.children:
        for i, s in enumerate(child.obj.solids().vals()):
            s = s.moved(child.loc)
            solids.append((child.name, s, s.BoundingBox()))
    d = DESIGNS[name]
    if isinstance(d, Rotor):          # everything the spinning part sweeps through must be empty
        sweep = cq.Workplane("XZ").center(d.axis_x, d.axis_z).circle(d.r).extrude(C.inner_w / 2 - 3, both=True).val()
        spins = ("reel", "flap", "tine", "rotor", "lip")     # the lip is soft and meant to be brushed
        for n, s, _ in solids:
            v = 0 if n.startswith(spins) else sweep.intersect(s).Volume() / 1000
            if v > .1:
                bad += 1
                print(f"{name}: the spinning pickup would hit {n} ({v:.1f} cm3)")
    for (a, sa, ba), (b, sb, bb) in combinations(solids, 2):
        if a == b or min(ba.xmax, bb.xmax) - max(ba.xmin, bb.xmin) < .2 or min(ba.ymax, bb.ymax) - max(ba.ymin, bb.ymin) < .2 \
                or min(ba.zmax, bb.zmax) - max(ba.zmin, bb.zmin) < .2:
            continue
        v = sa.intersect(sb).Volume() / 1000
        if v > .3:
            bad += 1
            print(f"{name}: {a} overlaps {b} by {v:.1f} cm3")
print("done,", bad, "overlaps")
