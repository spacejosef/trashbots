"""Longer scenes: a mixed patch of litter, and emptying the bin at the station.

    python sim/scenes.py [lanes per design and surface, default 20] [designs, or dump]

Writes results/scenes.json. This is the harder and more honest test: litter comes
at the bot one piece after another, so jams and spills count. Seeds from 30000 up
were never used while tuning.
"""
import json
import math
import sys
from multiprocessing import Pool
from pathlib import Path

import mujoco
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from trashbots import model                                   # noqa: E402
from trashbots.litter import BY_NAME, ITEMS                   # noqa: E402
from trashbots.model import GROUND, LITTER, MM                # noqa: E402
from trashbots.params import CHASSIS as C, DESIGNS, HISTORY  # noqa: E402
from trashbots.pickup import run                              # noqa: E402

ALL = {**DESIGNS, **HISTORY}
TRAY = (-560, 130, 145, 70)      # station tray: back x, front x, half width, wall height, mm. cad/station.py uses it too
LANE = ["reel", "rake", "paddle", "plow", "wheels back"]       # the clam works one piece at a time
ROUGH = ["worn sidewalk", "bumpy park ground"]


def mixed(n, rng):
    """n pieces drawn from the working mix, always with a needle and some glass."""
    p = np.array([i.share for i in ITEMS])
    names = list(rng.choice([i.name for i in ITEMS], n - 3, p=p / p.sum()))
    names += ["syringe", "glass shard", "glass shard"]
    rng.shuffle(names)
    return names


def lane(name, seed, n=24, length=3.0, surface="worn sidewalk", rec=None):
    rng = np.random.default_rng(seed)
    names = mixed(n, rng)
    xs = np.linspace(.5, .5 + length, n) + rng.uniform(-.04, .04, n)
    spots = [(x, rng.uniform(-.72, .72) * C.inner_w / 2 * MM) for x in xs]
    return names, run(ALL[name], names, spots=spots, surface=surface, seed=seed, rec=rec)


def in_tray(m, d, i):
    x, y, z = d.xpos[m.body(f"item{i}").id] / MM
    return TRAY[0] < x < TRAY[1] and abs(y) < TRAY[2] and z < 180         # heaped up is fine, it is out of the bot


def dump(seed, n=24, open_deg=55, rec=None):
    """The bot has rolled up the station ramps. A pin pulls the latch, the hopper
    floor swings down on its front hinge, and litter should slide into the tote."""
    d0 = DESIGNS["reel"]
    rng = np.random.default_rng(seed)
    names = mixed(n, rng)
    items = [BY_NAME[k] for k in names]
    front = d0.trough_point(d0.trough_deg)[0]
    floor, w, L = d0.floor_z, C.inner_w / 2, front - C.hopper_back_x
    top = 1100                                                 # litter is poured in down a tall chute, so none piles up mid-air
    lift = 230.0                                               # ramp height, mm
    walls = [model._box(C.hopper_back_x - 4, C.hopper_back_x, -w, w, floor, top),
             model._box(front, front + 3, -w, w, floor, top),
             *[model._box(C.tail_x, d0.axis_x + 40, s * w if s > 0 else -w - 4, s * w + 4 if s > 0 else -w, C.belly_z, top) for s in (1, -1)]]
    door = (f'<body name="door" pos="{front*MM} 0 {(floor-2)*MM}"><joint name="door" type="hinge" axis="0 -1 0" range="0 {math.radians(open_deg)}" '
            f'limited="true" damping="0.02" armature="0.001"/><geom type="box" pos="{-L/2*MM} 0 0" size="{L/2*MM} {(w-2)*MM} .002" mass="0.05" '
            f'contype="0" conaffinity="{LITTER}" friction="0.3 .005 .0005" rgba=".95 .36 .06 1"/></body>')
    x0, x1, hw, h = TRAY
    tray = "".join([model._box(x0, x1, -hw, hw, 1, 4), model._box(x0 - 3, x0, -hw, hw, 1, h), model._box(x1, x1 + 3, -hw, hw, 1, h),
                    model._box(x0, x1, -hw - 3, -hw, 1, h), model._box(x0, x1, hw, hw + 3, 1, h),
                    # side boards between tray and tracks, and the bracket that holds the latch pin near one side
                    *[model._box(x0, x1, y, y + 3, 40, lift - 2) for y in (-153, 150)], model._box(-208, -184, 95, 150, lift - 26, lift - 14)])
    xml = f"""<mujoco><compiler angle="radian" boundmass="0.0002" boundinertia="1e-8"/><option timestep="0.001" integrator="implicitfast" cone="elliptic"/>
<size memory="64M"/><default><geom solref="0.006 1"/></default>
<worldbody><geom name="ground" type="plane" size="3 3 .1" contype="{GROUND}" conaffinity="{LITTER}" friction="0.7 .01 .001"/>
<body name="bot" pos="0 0 {lift*MM}">{''.join(walls)}{door}{''.join(model._wheels())}</body>
<body name="tray">{tray}</body>{''.join(model._litter(items))}</worldbody>
<actuator><position name="door" joint="door" kp="8" kv="0.4"/></actuator></mujoco>"""
    m = mujoco.MjModel.from_xml_string(xml)
    d = mujoco.MjData(m)
    for i, it in enumerate(items):
        q = m.joint(f"item{i}").qposadr[0]
        a = rng.uniform(0, 2 * math.pi)
        d.qpos[q:q + 7] = [rng.uniform(C.hopper_back_x + 75, front - 75) * MM, rng.uniform(-.6, .6) * w * MM,
                           (lift + floor + 60 + 34 * i) * MM, math.cos(a / 2), 0, 0, math.sin(a / 2)]
    frame = 1.9
    for k in range(6400):
        d.actuator("door").ctrl = 0.0 if d.time < 2.6 else math.radians(open_deg)
        mujoco.mj_step(m, d)
        if rec is not None and d.time >= frame:
            rec.append((m, d.xpos.copy(), d.xquat.copy())); frame += 1 / 30
    return names, [in_tray(m, d, i) for i in range(n)]


def _lane(job):
    name, surface, seed = job
    names, r = lane(name, seed, surface=surface)
    return names, r["captured"], r["jams"], r["time_s"]


def _dump(seed):
    return dump(seed)


def main(n, designs=LANE):
    path = ROOT / "results/scenes.json"
    jobs = [(d, s, k) for d in designs for s in ROUGH for k in range(30000, 30000 + n)]
    with Pool() as pool:
        got = pool.map(_lane, jobs, chunksize=1)
        emptied = pool.map(_dump, range(30000, 30000 + n), chunksize=1)
    out = {"lanes_per_cell": n, "pieces_per_lane": 24, "lane": {}}
    if designs != LANE:                       # rerunning some: keep the rest
        out["lane"] = json.loads(path.read_text())["lane"]
    for d in designs:
        for s in ROUGH:
            rows = [g for j, g in zip(jobs, got) if j[:2] == (d, s)]
            rate = [float(np.mean(g[1])) for g in rows]
            by = {}
            for g in rows:
                for item, ok in zip(g[0], g[1]):
                    by.setdefault(str(item), []).append(ok)
            out["lane"].setdefault(d, {})[s] = {
                "collected": float(np.mean(rate)), "std_err": float(np.std(rate, ddof=1) / n ** .5), "each": rate,
                "by_item": {k: float(np.mean(v)) for k, v in by.items()},
                "jams_per_lane": float(np.mean([g[2] for g in rows])), "seconds": float(np.mean([g[3] for g in rows]))}
            r = out["lane"][d][s]
            print(f"{d:16s} {s:18s} {r['collected']:.0%} +-{r['std_err']:.0%}  jams/lane {r['jams_per_lane']:.1f}  {r['seconds']:.0f} s")
    share = [float(np.mean(ok)) for _, ok in emptied]
    out["dump"] = {"runs": n, "emptied": float(np.mean(share)), "worst": float(min(share))}
    print("bin emptying", out["dump"])
    path.write_text(json.dumps(out, indent=1))


if __name__ == "__main__":
    main(int(sys.argv[1]) if len(sys.argv) > 1 else 20, [d for d in sys.argv[2:] if d != "dump"] if len(sys.argv) > 2 else LANE)
