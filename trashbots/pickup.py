"""Pickup trials: drive a bot at litter and see what ends up inside."""
import math

import mujoco
import numpy as np

from .litter import BY_NAME
from .model import MM, build_xml
from .params import CHASSIS, Clam, Plow, Rotor


def _place(m, d, i, x, y, rng, z=0.06):
    q = m.joint(f"item{i}").qposadr[0]
    a, tilt = rng.uniform(0, 2 * math.pi), rng.choice([0, math.pi / 2])
    # Random heading; round things land on their side or on end.
    qz = np.array([math.cos(a / 2), 0, 0, math.sin(a / 2)])
    qx = np.array([math.cos(tilt / 2), math.sin(tilt / 2), 0, 0])
    out = np.zeros(4)
    mujoco.mju_mulQuat(out, qz, qx)
    d.qpos[q:q + 7] = [x, y, z, *out]


def _tilt_ok(item):
    return item.shape in ("cylinder", "capsule")


def settle(m, d, items, spots, rng):
    for i, (it, (x, y)) in enumerate(zip(items, spots)):
        _place(m, d, i, x, y, rng, z=max(it.size) * MM + 0.012)
        if not _tilt_ok(it):
            q = m.joint(f"item{i}").qposadr[0]
            a = rng.uniform(0, 2 * math.pi)
            d.qpos[q + 3:q + 7] = [math.cos(a / 2), 0, 0, math.sin(a / 2)]


def in_bot(m, d, i):
    """Item position in the bot's own frame, in mm."""
    b = m.body("bot").id
    return (d.xmat[b].reshape(3, 3).T @ (d.xpos[m.body(f"item{i}").id] - d.xpos[b])) / MM


def captured(m, d, design, i):
    x, y, z = in_bot(m, d, i)
    c = CHASSIS
    if isinstance(design, Plow):
        back = c.hopper_back_x + 260
        return back < x < back + design.depth and abs(y) < design.width / 2
    if isinstance(design, Rotor):
        front, floor = design.trough_point(design.trough_deg)[0] + 3, design.floor_z
    else:
        front, floor = design.pivot_x - 12, 40
    return c.hopper_back_x - 5 < x < front and abs(y) < c.inner_w / 2 + 2 and floor - 6 < z < c.top_z


def _drive(m, d, v, turn=0.0):
    """Hold a straight line (or a turn rate, rad/s) with the two drive wheels."""
    half = (CHASSIS.inner_w / 2 + 22) * MM
    r = CHASSIS.wheel_r * MM
    b = m.body("bot").id
    R = d.xmat[b].reshape(3, 3)
    yaw = math.atan2(R[1, 0], R[0, 0])
    if turn == 0.0:
        lat = d.xpos[b][1]
        turn = -4 * yaw - 3 * lat
    d.actuator("wheel_left").ctrl = (v - turn * half) / r
    d.actuator("wheel_right").ctrl = (v + turn * half) / r


def run(design, names, spots=None, surface="smooth", seed=0, frames=None, renderer=None, camera=None, fps=30, rec=None):
    """One trial. Returns {captured: [...], time_s, rotor_j}. Pass `frames` (a list) to film it, or `rec` to keep the motion."""
    rng = np.random.default_rng(seed)
    items = [BY_NAME[n] for n in names]
    m = mujoco.MjModel.from_xml_string(build_xml(design, items, surface, rng))
    d = mujoco.MjData(m)
    half = CHASSIS.inner_w / 2 * MM
    if spots is None:
        if isinstance(design, Clam):
            # Camera aiming error when the bot parks over the item.
            spots = [(design.reach_x * MM + rng.normal(0, .012), rng.normal(0, .012)) for _ in items]
        else:
            spots = [(0.45 + rng.uniform(0, .05), rng.uniform(-.85, .85) * half) for _ in items]
    settle(m, d, items, spots, rng)
    if isinstance(design, Clam):
        d.joint("arm").qpos = -0.9
    energy, next_frame, jams = 0.0, 0.0, 0

    def step(n):
        nonlocal energy, next_frame
        for _ in range(n):
            mujoco.mj_step(m, d)
            if isinstance(design, Rotor):
                energy += abs(d.actuator("rotor").force[0] * d.joint("rotor").qvel[0]) * m.opt.timestep
            if frames is not None and d.time >= next_frame:
                renderer.update_scene(d, camera(d) if callable(camera) else camera)
                frames.append(renderer.render().copy())
                next_frame += 1 / fps
            if rec is not None and d.time >= next_frame:
                rec.append((m, d.xpos.copy(), d.xquat.copy()))
                next_frame += 1 / fps

    if isinstance(design, Clam):
        def move(actuator, a, b, secs):
            for k in range(int(secs / .01)):
                t = (k + 1) / (secs / .01)
                s = t * t * (3 - 2 * t)
                for act in actuator:
                    d.actuator(act).ctrl = a + (b - a) * s
                step(10)
        d.actuator("arm").ctrl = -0.9
        step(400)
        move(["arm"], -0.9, 0.0, 0.8); step(150)
        jaws = ["jaw_l", "jaw_r"]
        move(jaws, 0, design.jaw_open / 2 * MM, design.close_s); step(150)
        move(["arm"], 0, -3.75, design.lift_s); step(300)
        move(jaws, design.jaw_open / 2 * MM, 0, 0.5); step(500)
        move(["arm"], -3.75, -0.9, 1.0); step(200)
    else:
        v = (design.speed if isinstance(design, Rotor) else 250) * MM
        if isinstance(design, Rotor):
            d.actuator("rotor").ctrl = design.rpm * 2 * math.pi / 60
        far = max(x for x, _ in spots)
        # settle, then drive until everything has been passed over
        travel = far + (0.3 if isinstance(design, Rotor) else 0.45)
        for _ in range(300):
            _drive(m, d, 0.0)
            step(1)
        spin = design.rpm * 2 * math.pi / 60 if isinstance(design, Rotor) else 0
        slow, stuck, back, base = 0.0, 0.0, 0.0, m.body("bot").id
        for _ in range(int(2.5 * travel / v / .005)):      # gives up after 2.5x the unhindered time
            if d.xpos[base][0] > travel:
                break
            # Recovery, as the firmware does it: if the rotor stalls for a quarter
            # second, or the bot stops moving for half a second, run the rotor
            # backward while backing up a little, then try again.
            if back <= 0:
                slow = slow + .005 if spin and d.joint("rotor").qvel[0] < .2 * spin else 0.0
                stuck = stuck + .005 if d.joint("base").qvel[0] < .1 * v else 0.0
                if slow > .25 or stuck > .5:
                    slow, stuck, back, jams = 0.0, 0.0, .35, jams + 1
            back -= .005
            if spin:
                d.actuator("rotor").ctrl = -spin / 2 if back > 0 else spin
            _drive(m, d, v if back <= 0 else -v / 2); step(5)
        if spin:
            d.actuator("rotor").ctrl = spin
        if isinstance(design, Plow):               # herding has to survive a corner
            for _ in range(int((math.pi / 2) / 0.6 / .005)):
                _drive(m, d, v * .6, turn=0.6); step(5)
            for s in ("left", "right"):
                d.actuator(f"wheel_{s}").ctrl = v / (CHASSIS.wheel_r * MM)
            step(1500)
        else:
            _drive(m, d, 0.0); step(800)
    ok = [bool(captured(m, d, design, i)) for i in range(len(items))]
    return {"captured": ok, "time_s": d.time, "travel": float(d.xpos[m.body("bot").id][0]), "rotor_j": float(energy), "jams": jams, "where": [in_bot(m, d, i).round().tolist() for i in range(len(items))]}
