"""One bot, one patch of sidewalk or park, one hour.

Answers the navigation question: how much smarts does a $50 bot need? The pickup
odds per item come from the physics trials (results/pickup.json). Everything
else here is a stated assumption in `Assume`.
"""
import math
from dataclasses import dataclass

import numpy as np

from .litter import ITEMS


@dataclass
class Place:
    name: str
    length: float          # m
    width: float
    items: int             # pieces of litter at the start
    surface: str
    trees: int = 0


SIDEWALK = Place("sidewalk block", 100, 2.0, 70, "worn sidewalk", trees=8)
PARK = Place("park corner", 30, 20, 70, "bumpy park ground", trees=7)


@dataclass
class Assume:
    speed: float = 0.4              # m/s, from the reel design
    turn_rate: float = 1.0          # rad/s
    lane: float = 0.24              # lane spacing, m: 0.30 m mouth less overlap
    mouth: float = 0.30
    scale_err: float = 0.02         # wheel odometry distance error
    gyro_bias: float = 0.02         # rad/min, after calibrating at the station
    gyro_noise: float = 0.012       # rad per root metre
    tag_range: float = 2.5          # m, 15 cm printed tag seen by the ESP32 camera
    tag_every: float = 5.0          # m between tags along the edge
    tag_err: float = 0.05           # m
    see_range: float = 1.2          # m, litter
    see_big: float = 0.8            # chance the camera flags a big piece it passes
    see_small: float = 0.3
    fov: float = math.radians(62)
    battery_h: float = 1.6
    bin_litres: float = 10.0
    dump_s: float = 60.0            # climb the ramp, empty, back down


BIG = {"drink can", "crushed can", "plastic bottle", "paper cup", "takeout bag", "crumpled paper", "wrapper"}
MODES = {
    "bounce": "Drive until something is in the way, turn a random amount, repeat",
    "lanes": "Mow straight lanes using wheel counts and a gyro only",
    "lanes+tags": "Same lanes, but correct position from printed tags along the edge",
    "scout": "Wide lanes with tags; leave the lane to grab litter the camera sees",
}


def _litres(item):
    """Room one piece takes in the bin: its bounding box, since litter packs badly."""
    if item.shape == "box" or item.shape == "ellipsoid":
        a, b, c = item.size
    else:
        a = b = item.size[0]
        c = item.size[1] + (item.size[0] if item.shape == "capsule" else 0)
    return 8 * a * b * c / 1e6


def _wrap(a):
    return (a + math.pi) % (2 * math.pi) - math.pi


def patrol(place, mode, odds, seed=0, hours=1.0, a=None, log=None):
    """Returns collected share, distance, and how often the bot left its patch."""
    a = a or Assume()
    rng = np.random.default_rng(seed)
    L, Wd = place.length, place.width
    shares = np.array([i.share for i in ITEMS])
    names = [i.name for i in ITEMS]
    kind = rng.choice(len(ITEMS), place.items, p=shares / shares.sum())
    # Litter collects along edges: 60 percent within the outer fifth of the width.
    xy = np.column_stack([rng.uniform(0, L, place.items), rng.uniform(0, Wd, place.items)])
    edge = rng.random(place.items) < 0.6
    near = np.abs(rng.normal(0, Wd / 12, place.items)).clip(0, Wd / 2)
    xy[edge, 1] = np.where(rng.random(edge.sum()) < .5, near[edge], Wd - near[edge])
    trees = np.column_stack([rng.uniform(2, L - 2, place.trees), rng.uniform(.3 * Wd, .7 * Wd, place.trees) if Wd > 3
                             else rng.choice([.15, Wd - .15], place.trees)]) if place.trees else np.empty((0, 2))
    tags = np.array([(x, y) for x in np.arange(0, L + .1, a.tag_every) for y in (0, Wd)] +
                    [(x, y) for x in (0, L) for y in np.arange(a.tag_every, Wd, a.tag_every)])
    there, tried, seen_roll = np.ones(place.items, bool), np.zeros(place.items), rng.random(place.items)
    p_pick = np.array([odds[n] for n in names])[kind]
    p_see = np.array([a.see_big if n in BIG else a.see_small for n in names])[kind]

    room = np.array([_litres(i) for i in ITEMS])[kind]
    use_tags = mode in ("lanes+tags", "scout")
    gap = 0.8 if mode == "scout" else a.lane
    ys = np.arange(a.mouth / 2 + .03, Wd - a.mouth / 2, gap)
    if Wd - a.mouth / 2 - .03 - ys[-1] > .05:
        ys = np.append(ys, Wd - a.mouth / 2 - .03)
    route = []
    for k, y in enumerate(ys):
        route += [(0.3, y), (L - 0.3, y)] if k % 2 == 0 else [(L - 0.3, y), (0.3, y)]

    true = np.array([0.3, ys[0], 0.0]); est = true.copy()
    scale, bias = rng.normal(0, a.scale_err), rng.normal(0, a.gyro_bias) / 60
    dt, t, dist, off, i_way, target, picks = 0.1, 0.0, 0.0, 0.0, 1, None, []
    done_at, turning = None, 0.0
    home, load, wait, drops = False, 0.0, 0.0, []      # trips to the station at the start corner
    end = min(hours, a.battery_h) * 3600
    while t < end:
        if mode == "bounce":
            ahead = true[:2] + .35 * np.array([math.cos(true[2]), math.sin(true[2])])
            hit = not (0 <= ahead[0] <= L and 0 <= ahead[1] <= Wd) or (len(trees) and np.min(np.hypot(*(trees - ahead).T)) < .3)
            if turning > 0:
                w, v, turning = a.turn_rate, 0.0, turning - dt
            elif hit:
                turning = rng.uniform(1.0, 4.0); w = v = 0.0
            else:
                w, v = 0.0, a.speed
        else:
            if wait > 0:
                wait -= dt; t += dt
                continue
            if not home and use_tags and load > .9 * a.bin_litres:
                home, target = True, None
            goal = (0.4, ys[0]) if home else route[i_way]
            if mode == "scout" and not home:
                if target is not None and (not there[target] or tried[target] >= 2):
                    target = None
                if target is None:
                    d = xy - true[:2]
                    r = np.hypot(*d.T)
                    b = np.abs(_wrap(np.arctan2(d[:, 1], d[:, 0]) - true[2]))
                    c = np.where(there & (tried < 2) & (r < a.see_range) & (b < a.fov / 2) & (seen_roll < p_see))[0]
                    if len(c):
                        target = c[np.argmin(r[c])]
                if target is not None:
                    # the camera sees the piece directly, so aim is relative to the bot
                    rel = xy[target] - true[:2]
                    goal = tuple(est[:2] + np.array([[math.cos(est[2] - true[2]), -math.sin(est[2] - true[2])],
                                                     [math.sin(est[2] - true[2]), math.cos(est[2] - true[2])]]) @ (rel * 1.0))
            dx, dy = goal[0] - est[0], goal[1] - est[1]
            if home and math.hypot(dx, dy) < .15:
                drops.append((round(t, 1), round(load, 1)))
                home, load, wait = False, 0.0, a.dump_s
                continue
            if target is None and math.hypot(dx, dy) < .12:
                i_way += 1
                if i_way >= len(route):
                    if done_at is None:
                        done_at, home = t, use_tags
                    route = route[::-1]; i_way = 1
                continue
            # steer along the lane, not just at its far end
            if target is None and i_way % 2 == 1 and not home:
                y0 = route[i_way][1]; sgn = 1 if goal[0] > est[0] else -1
                want = math.atan2(max(-.5, min(.5, y0 - est[1])), sgn * .5)
            else:
                want = math.atan2(dy, dx)
            e = _wrap(want - est[2])
            w = max(-a.turn_rate, min(a.turn_rate, 3 * e))
            v = a.speed if abs(e) < .5 else 0.0
            for tr in trees:                     # trees: the range sensor nudges the bot around
                q = tr - true[:2]
                f = q[0] * math.cos(true[2]) + q[1] * math.sin(true[2])
                s = -q[0] * math.sin(true[2]) + q[1] * math.cos(true[2])
                if 0 < f < .6 and abs(s) < .3 and v > 0:
                    w = -a.turn_rate * .8 if s >= 0 else a.turn_rate * .8
        step = v * dt
        true[2] = _wrap(true[2] + w * dt)
        true[0] += step * math.cos(true[2]); true[1] += step * math.sin(true[2])
        est[2] = _wrap(est[2] + w * dt + bias * dt + rng.normal(0, a.gyro_noise) * math.sqrt(step))
        m = step * (1 + scale)
        est[0] += m * math.cos(est[2]); est[1] += m * math.sin(est[2])
        if use_tags:
            q = tags - true[:2]
            r = np.hypot(*q.T)
            b = np.abs(_wrap(np.arctan2(q[:, 1], q[:, 0]) - true[2]))
            if np.any((r < a.tag_range) & (r > .25) & (b < a.fov / 2)):
                est[:2] += .3 * (true[:2] + rng.normal(0, a.tag_err, 2) - est[:2])
                est[2] = _wrap(est[2] + .3 * _wrap(true[2] + rng.normal(0, .04) - est[2]))
        dist += step
        if not (-.3 <= true[0] <= L + .3 and -.3 <= true[1] <= Wd + .3):
            off += dt
            if mode == "lanes" and off > 0 and (abs(true[1] - Wd / 2) > Wd / 2 + 2 or true[0] < -2 or true[0] > L + 2):
                break                            # wandered off; a person has to fetch it
        if v > 0:
            q = xy - true[:2]
            f = q[:, 0] * math.cos(true[2]) + q[:, 1] * math.sin(true[2])
            s = -q[:, 0] * math.sin(true[2]) + q[:, 1] * math.cos(true[2])
            for j in np.where(there & (np.abs(f) < step / 2 + 1e-9) & (np.abs(s) < a.mouth / 2))[0]:
                # A miss usually gets shoved, so a second pass has a similar chance; allow three.
                if tried[j] < 3:
                    tried[j] += 1
                    if rng.random() < p_pick[j]:
                        there[j] = False; load += room[j]; picks.append((round(t, 1), int(j)))
        t += dt
        if log is not None and int(t / dt) % 5 == 0:
            log.append((round(t, 1), *[round(float(z), 2) for z in true]))
    return {"mode": mode, "place": place.name, "collected": float(1 - there.mean()), "minutes": t / 60, "metres": dist,
            "first_pass_min": done_at and done_at / 60, "seconds_off_patch": off, "lost": bool(t < end - 1),
            "picks": picks, "drops": drops, "xy": xy.round(2).tolist(), "kind": [names[k] for k in kind], "trees": trees.round(2).tolist(),
            "tags": tags.round(1).tolist()}
