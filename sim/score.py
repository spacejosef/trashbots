"""Scores every design: 12 kinds of litter, 3 surfaces, fresh random seeds.

    python sim/score.py [trials per item, default 60]

Writes results/pickup.json. The seeds here (10000 and up) were never used while
tuning the designs, so the scores are not flattered by the tuning.
"""
import json
import sys
import time
from multiprocessing import Pool
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from trashbots.litter import ITEMS                      # noqa: E402
from trashbots.params import DESIGNS, HISTORY           # noqa: E402
from trashbots.pickup import run                        # noqa: E402

SURFACES = ["smooth", "worn sidewalk", "bumpy park ground"]
ALL = {**DESIGNS, **HISTORY}


def trial(job):
    name, item, seed = job
    try:
        r = run(ALL[name], [item], seed=seed, surface=SURFACES[seed % 3])
        return bool(r["captured"][0]), r["jams"], r["rotor_j"], r["time_s"], False
    except Exception:                     # the physics blew up: counts as a miss, and is reported
        return False, 0, 0.0, 0.0, True


def wilson(k, n, z=1.96):
    p = k / n
    c, h = p + z * z / (2 * n), z * ((p * (1 - p) + z * z / (4 * n)) / n) ** .5
    return [(c - h) / (1 + z * z / n), (c + h) / (1 + z * z / n)]


def main(n):
    names = [i.name for i in ITEMS]
    jobs = [(d, i, s) for d in ALL for i in names for s in range(10000, 10000 + n)]
    t = time.time()
    with Pool() as pool:
        got = pool.map(trial, jobs, chunksize=10)
    out = {"trials_per_item": n, "surfaces": SURFACES, "share": {i.name: i.share for i in ITEMS}, "designs": {}}
    for d in ALL:
        rows = [(j, g) for j, g in zip(jobs, got) if j[0] == d]
        rate = lambda f: (lambda x: sum(x) / len(x))([g[0] for j, g in rows if f(j)])        # noqa: E731
        per = {i: rate(lambda j: j[1] == i) for i in names}
        out["designs"][d] = {
            "items": per,
            "range": {i: wilson(round(per[i] * n), n) for i in names},
            "by_surface": {s: {i: rate(lambda j: j[1] == i and j[2] % 3 == k) for i in names} for k, s in enumerate(SURFACES)},
            "mix": sum(i.share * per[i.name] for i in ITEMS),
            "mix_by_surface": {s: sum(i.share * rate(lambda j: j[1] == i.name and j[2] % 3 == k) for i in ITEMS) for k, s in enumerate(SURFACES)},
            "hazard": (per["syringe"] + per["glass shard"]) / 2,
            "jams_per_100": 100 * sum(g[1] for _, g in rows) / len(rows),
            "joules_per_trial": sum(g[2] for _, g in rows) / len(rows),
            "sim_failures": sum(g[4] for _, g in rows),
        }
        r = out["designs"][d]
        print(f"{d:13s} mix {r['mix']:.0%}  " + "  ".join(f"{s} {v:.0%}" for s, v in r["mix_by_surface"].items()) +
              f"  needles+glass {r['hazard']:.0%}  jams/100 {r['jams_per_100']:.0f}  failures {r['sim_failures']}")
    (ROOT / "results").mkdir(exist_ok=True)
    (ROOT / "results/pickup.json").write_text(json.dumps(out, indent=1))
    print(f"{len(jobs)} trials in {time.time() - t:.0f} s")


if __name__ == "__main__":
    main(int(sys.argv[1]) if len(sys.argv) > 1 else 60)
