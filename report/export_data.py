"""Packs CAD models and simulated motion for the web report.

    python report/export_data.py models      report/src/models.json
    python report/export_data.py replays     report/src/replays.json
"""
import base64
import json
import sys
from multiprocessing import Pool
from pathlib import Path

import mujoco
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "sim"), str(ROOT / "cad")]
SRC = ROOT / "report/src"
FPS_KEEP = 2                 # replays are recorded at 30 frames a second and kept at 15


def b64(a):
    return base64.b64encode(np.ascontiguousarray(a).tobytes()).decode()


# ---------- CAD ----------

def model(name):
    """Every part as one mesh, in metres, z up, plus which moving piece it belongs to."""
    if name == "station":
        import station
        asm = station.build()
    else:
        from build import make
        asm = make(name).asm
    parts = []
    for c in asm.children:
        v, f = [], []
        for s in c.obj.solids().vals():
            vs, fs = s.moved(c.loc).tessellate(0.5, 0.5)
            f += [[i + len(v) for i in t] for t in fs]
            v += [p.toTuple() for p in vs]
        r, g, b, a = c.color.toTuple()
        parts.append({"name": c.name, "color": [round(r, 3), round(g, 3), round(b, 3), round(a, 2)],
                      "v": b64(np.round(np.array(v) * 10).astype("<i2")), "f": b64(np.array(f).astype("<u2" if len(v) < 65536 else "<u4")),
                      "wide": len(v) >= 65536})
    return name, parts


# ---------- replays ----------

class Frame:
    """Just enough of MjData for pickup.captured to look at one recorded frame."""
    def __init__(self, m, xpos, xquat):
        self.xpos = xpos
        b, r = m.body("bot").id, np.zeros(9)
        mujoco.mju_quat2Mat(r, xquat[b])
        self.xmat = {b: r}


def caught_at(m, keep, i, inside):
    """Frame from which piece i stays in the bin (or, at the station, out of it)."""
    k = len(keep)
    while k > 0 and inside(m, Frame(m, *keep[k - 1][1:]), i):
        k -= 1
    return k

def pack(names, rec, note, inside, got):
    m = rec[0][0]
    d = mujoco.MjData(m)
    mujoco.mj_kinematics(m, d)
    base = d.xpos[m.body("bot").id].copy()
    live = sorted({int(b) for b in m.geom_bodyid if b > 0})
    geoms = []
    for g in range(m.ngeom):
        if m.geom_rgba[g][3] == 0 or m.geom_type[g] == mujoco.mjtGeom.mjGEOM_HFIELD:
            continue
        b = int(m.geom_bodyid[g])
        top = b
        while m.body_parentid[top] != 0 and b:
            top = int(m.body_parentid[top])
        geoms.append({"type": mujoco.mjtGeom(m.geom_type[g]).name[7:].lower(), "size": m.geom_size[g].round(5).tolist(), "pos": m.geom_pos[g].round(5).tolist(),
                      "quat": m.geom_quat[g].round(5).tolist(), "rgba": m.geom_rgba[g].round(3).tolist(), "body": live.index(b) if b else -1,
                      "part": m.body(b).name, "top": m.body(top).name if b else "ground"})
    keep = rec[::FPS_KEEP]
    pos = np.array([f[1][live] for f in keep]).clip(-6, 6)
    quat = np.array([f[2][live] for f in keep])
    out = {"note": note, "names": [str(n) for n in names], "bodies": [m.body(b).name for b in live], "rest": [(d.xpos[b] - base).round(5).tolist() for b in live],
           "caught": [caught_at(m, keep, i, inside) if ok else -1 for i, ok in enumerate(got)], "frames": len(keep), "fps": 30 / FPS_KEEP, "geoms": geoms,
           "pos": b64(np.round(pos * 5000).astype("<i2")), "quat": b64(np.round(quat * 32000).astype("<i2"))}
    if m.nhfield:
        r, c = int(m.hfield_nrow[0]), int(m.hfield_ncol[0])
        g = int(np.where(m.geom_type == mujoco.mjtGeom.mjGEOM_HFIELD)[0][0])
        out["field"] = {"rows": r, "cols": c, "size": m.hfield_size[0].tolist(), "pos": m.geom_pos[g].tolist(),
                        "z": b64((m.hfield_data[:r * c] * 255).astype("u1"))}
    return out


def replay(job):
    key, kind, args, note = job
    from scenes import ALL, dump, in_tray, lane
    from trashbots.pickup import captured, run
    rec = []
    if kind == "lane":
        names, r = lane(*args[:2], surface=args[2], rec=rec, **(args[3] if len(args) > 3 else {}))
        got = r["captured"]
    elif kind == "one":
        design, names, seed, surface = args
        got = run(ALL[design], names, seed=seed, surface=surface, rec=rec)["captured"]
    else:
        names, got = dump(args[0], rec=rec)
    if kind == "dump":
        inside = lambda m, d, i: in_tray(m, d, i)        # noqa: E731
    else:
        inside = lambda m, d, i: captured(m, d, ALL[args[0]], i)        # noqa: E731
    out = pack(names, rec, note, inside, got)
    out.update(design="reel" if kind == "dump" or args[0] == "wheels back" else args[0], back=kind == "lane" and args[0] == "wheels back", got=[bool(x) for x in got], kind=kind)
    return key, out


REPLAYS = [
    ("reel_walk", "lane", ("reel", 30001, "worn sidewalk"), "Street Reel on a worn sidewalk"),
    ("reel_park", "lane", ("wheels back", 30002, "bumpy park ground"), "Street Reel on bumpy park ground"),
    ("rake_walk", "lane", ("rake", 30001, "worn sidewalk"), "Rake on the same sidewalk and litter"),
    ("plow_walk", "lane", ("plow", 30001, "worn sidewalk"), "Plow on the same sidewalk and litter"),
    ("stuck", "lane", ("wheels back", 30001, "worn sidewalk"), "The bug: stopped by a raised slab"),
    ("clam", "one", ("clam", ["crushed can"], 10003, "smooth"), "Grabber picking up one can"),
    ("jam", "one", ("first paddle", ["drink can"], 10000, "smooth"), "The first paddle wheel meeting a can"),
    ("dump", "dump", (30000,), "Emptying the bin at the station"),
]


if __name__ == "__main__":
    what = sys.argv[1]
    SRC.mkdir(parents=True, exist_ok=True)
    with Pool(4) as pool:
        got = dict(pool.map(model, ["reel", "rake", "paddle", "clam", "plow", "station"], chunksize=1) if what == "models" else pool.map(replay, REPLAYS, chunksize=1))
    (SRC / f"{what}.json").write_text(json.dumps(got, separators=(",", ":")))
    for k, v in got.items():
        print(k, len(json.dumps(v)) // 1024, "kB", "" if what == "models" else f"{sum(v['got'])}/{len(v['got'])} {v['frames']} frames")
