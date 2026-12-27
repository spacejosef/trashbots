"""One bot, one hour, one block or park corner, four ways of finding its way.

    python sim/neighborhood.py [runs per cell, default 12]

Uses the pickup rates measured in sim/scenes.py, so run that first. Writes
results/patrol.json, including one full track per case for the report's map.
"""
import json
import sys
from multiprocessing import Pool
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from trashbots.litter import ITEMS                             # noqa: E402
from trashbots.patrol import MODES, PARK, SIDEWALK, patrol     # noqa: E402

PLACES = {"sidewalk": SIDEWALK, "park": PARK}


SETUP = {"worn sidewalk": "reel", "bumpy park ground": "wheels back"}      # same bot, front wheels bolted further back for parks


def odds(surface):
    """Chance of getting each kind of litter in one pass, from the mixed-lane trials."""
    cell = json.loads((ROOT / "results/scenes.json").read_text())["lane"][SETUP[surface]][surface]
    return {i.name: cell["by_item"].get(i.name, cell["collected"]) for i in ITEMS}


def job(a):
    place, mode, seed = a
    log = [] if seed == 0 else None
    r = patrol(PLACES[place], mode, odds(PLACES[place].surface), seed=seed, log=log)
    if log:
        r["track"] = [p for p in log[::4]]          # one point every 2 s
    return r


def main(n):
    jobs = [(p, m, s) for p in PLACES for m in MODES for s in range(n)]
    with Pool() as pool:
        got = pool.map(job, jobs, chunksize=1)
    out = {"runs": n, "modes": MODES, "places": {k: vars(v) for k, v in PLACES.items()}, "odds": {k: odds(v.surface) for k, v in PLACES.items()}, "cells": {}, "maps": {}}
    for p in PLACES:
        for m in MODES:
            rows = [g for j, g in zip(jobs, got) if j[:2] == (p, m)]
            first = [r["first_pass_min"] for r in rows if r["first_pass_min"]]
            c = {"collected": float(np.mean([r["collected"] for r in rows])), "low": float(min(r["collected"] for r in rows)), "high": float(max(r["collected"] for r in rows)),
                 "lost": sum(r["lost"] for r in rows), "first_pass_min": float(np.mean(first)) if first else None, "metres": float(np.mean([r["metres"] for r in rows])),
                 "drops": float(np.mean([len(r["drops"]) for r in rows]))}
            out["cells"].setdefault(p, {})[m] = c
            out["maps"].setdefault(p, {})[m] = rows[0]
            print(f"{p:9s} {m:11s} {c['collected']:.0%} ({c['low']:.0%} to {c['high']:.0%})  lost {c['lost']}/{n}  first pass {c['first_pass_min'] or 0:.0f} min  station trips {c['drops']:.1f}")
    (ROOT / "results/patrol.json").write_text(json.dumps(out, separators=(",", ":")))


if __name__ == "__main__":
    main(int(sys.argv[1]) if len(sys.argv) > 1 else 12)
