"""Builds MuJoCo models of the bots from the shared dimensions in params.py."""
import math

import numpy as np

from .litter import Item
from .params import CHASSIS, Clam, Plow, Rotor

MM = 0.001

# Collision bits: ground offers 1, litter offers 2. A part's `sees` says what it hits.
GROUND, LITTER = 1, 2
PLASTIC = 'friction="0.3 .005 .0005"'


def _box(x0, x1, y0, y1, z0, z1, sees=LITTER, rgba="0.85 0.87 0.9 0.35", extra=PLASTIC, name=""):
    c = [(a + b) / 2 * MM for a, b in ((x0, x1), (y0, y1), (z0, z1))]
    h = [abs(b - a) / 2 * MM for a, b in ((x0, x1), (y0, y1), (z0, z1))]
    n = f'name="{name}"' if name else ""
    return (f'<geom {n} type="box" pos="{c[0]:.5f} {c[1]:.5f} {c[2]:.5f}" size="{h[0]:.5f} {h[1]:.5f} {h[2]:.5f}" '
            f'contype="0" conaffinity="{sees}" rgba="{rgba}" mass="0" {extra}/>')


def _slab(p, q, half_w, thick, sees=LITTER, rgba="0.2 0.6 0.55 1", extra=PLASTIC):
    """A plate whose top face runs from p to q in the x-z plane."""
    (x0, z0), (x1, z1) = p, q
    length = math.hypot(x1 - x0, z1 - z0)
    ang = math.atan2(-(z1 - z0), x1 - x0)
    nx, nz = math.sin(ang), math.cos(ang)
    if nz < 0:
        nx, nz = -nx, -nz
    cx, cz = (x0 + x1) / 2 - nx * thick / 2, (z0 + z1) / 2 - nz * thick / 2
    return (f'<geom type="box" pos="{cx*MM:.5f} 0 {cz*MM:.5f}" euler="0 {ang:.5f} 0" '
            f'size="{(length/2+0.5)*MM:.5f} {half_w*MM:.5f} {thick/2*MM:.5f}" contype="0" conaffinity="{sees}" '
            f'rgba="{rgba}" mass="0" {extra}/>')


def _hopper(front_x, floor_z, front_wall=None):
    c, w, t = CHASSIS, CHASSIS.inner_w / 2, CHASSIS.sheet
    g = [_box(c.hopper_back_x, front_x, -w, w, floor_z - t, floor_z),
         _box(c.hopper_back_x - t, c.hopper_back_x, -w, w, floor_z, c.top_z),
         _box(c.hopper_back_x, front_x, -w, w, c.top_z, c.top_z + t, rgba="0.85 0.87 0.9 0.15")]
    if front_wall:
        g.pop()                    # the clam drops litter in from above, so no lid
        g.append(_box(front_x, front_x + t, -w, w, c.belly_z, front_wall))
    return g


def _wheels(front_x=CHASSIS.caster_x):
    c = CHASSIS
    y = c.inner_w / 2 + c.sheet + c.wheel_w / 2 + 6
    out = []
    for side, s in (("left", 1), ("right", -1)):
        out.append(
            f'<body name="wheel_{side}" pos="{c.axle_x*MM} {s*y*MM} {c.wheel_r*MM}">'
            f'<joint name="wheel_{side}" type="hinge" axis="0 1 0" damping="0.002" armature="0.001"/>'
            f'<geom type="cylinder" euler="1.5708 0 0" size="{c.wheel_r*MM} {c.wheel_w/2*MM}" mass="0.12" '
            f'contype="0" conaffinity="{GROUND}" rgba=".15 .16 .18 1" friction="0.9 .01 .001"/></body>')
        cy = s * (c.inner_w / 2 + c.sheet + 18)
        out.append(f'<geom type="sphere" pos="{front_x*MM} {cy*MM} {c.caster_r*MM}" size="{c.caster_r*MM}" '
                   f'contype="0" conaffinity="{GROUND}" priority="2" friction="0.02 .001 .0001" mass="0.05" rgba=".15 .16 .18 1"/>')
    return out


def _rotor(r: Rotor):
    w = CHASSIS.inner_w / 2 - 3
    out = [f'<body name="rotor" pos="{r.axis_x*MM} 0 {r.axis_z*MM}">'
           '<joint name="rotor" type="hinge" axis="0 1 0" armature="0.0008" damping="0.002"/>'
           f'<geom type="cylinder" euler="1.5708 0 0" size="{r.hub_r*MM} {w*MM}" mass="0.12" contype="0" '
           f'conaffinity="{LITTER}" rgba=".9 .9 .9 1" {PLASTIC}/>']
    root = r.hub_r + r.flap_from * (r.r - r.hub_r)
    if r.kind == "reel":              # thin axle, litter passes between hub and flaps
        out[-1] = out[-1].replace(f'size="{r.hub_r*MM} ', f'size="{4*MM} ')
    for i in range(r.n):
        a = 2 * math.pi * i / r.n
        out.append(f'<body euler="0 {a:.5f} 0">')
        if r.kind == "paddle":
            out.append(f'<geom type="box" pos="0 0 {-(r.hub_r+root)/2*MM}" size=".003 {w*MM} {(root-r.hub_r)/2*MM}" '
                       f'mass="0.02" contype="0" conaffinity="{LITTER}" rgba=".95 .55 .15 1" {PLASTIC}/>')
        if r.kind == "reel":
            for y in (-w, w):
                out.append(f'<geom type="capsule" fromto="0 {y*MM} 0 0 {y*MM} {-root*MM}" size=".004" mass="0.015" '
                           f'contype="0" conaffinity="0" rgba=".95 .55 .15 1"/>')
        # Outer part bends on a spring, like a rubber flap or a spring tine.
        mid, half = -(r.r - root) / 2, (r.r - root) / 2
        fk = 1 if r.kind == "tine" else r.flap_split
        for q in range(fk):
            fy = (q - (fk - 1) / 2) * 2 * w / fk
            out.append(f'<body pos="0 {fy*MM} {-root*MM}"><joint name="flex{i}_{q}" type="hinge" axis="0 1 0" stiffness="{r.flap_k/fk}" '
                       f'damping="{0.004/fk}" armature="{0.00005/fk}" range="-1.4 1.4" limited="true"/>')
            if r.kind != "tine":
                out.append(f'<geom type="box" pos="0 0 {mid*MM}" size=".0015 {(w/fk-0.5)*MM} {half*MM}" mass="{0.03/fk}" contype="0" '
                           f'conaffinity="{LITTER|GROUND}" rgba=".95 .55 .15 1" friction="{r.flap_mu} .01 .001"/>')
            else:
                k_t = int(2 * (w - 4) // r.tine_pitch) + 1
                shift = (i % 2 - 0.5) * r.tine_pitch / 2      # alternate rows cover each other's gaps
                for j in range(k_t):
                    y = (j - (k_t - 1) / 2) * r.tine_pitch + shift
                    out.append(f'<geom type="capsule" fromto="0 {y*MM} 0 0 {y*MM} {-(r.r-root-r.tine_d/2)*MM}" size="{r.tine_d/2*MM}" '
                               f'mass="0.002" contype="0" conaffinity="{LITTER|GROUND}" rgba=".95 .55 .15 1" friction="0.4 .005 .0005"/>')
            out.append("</body>")
        out.append("</body>")
    out.append("</body>")
    return out


def _trough(r: Rotor):
    w, out = CHASSIS.inner_w / 2, []
    steps = max(3, int((r.trough_deg - r.lip_deg) / 8))
    angs = np.linspace(r.lip_deg, r.trough_deg, steps + 1)
    pts = [r.trough_point(a) for a in angs]
    for p, q in zip(pts[1:], pts[:-1]):
        out.append(_slab(p, q, w, 3))
    # Hood: stops litter flying off the top, leaves a 125 mm tall mouth.
    rr = r.trough_r + 6
    hood = [(r.axis_x - rr * math.sin(a), r.axis_z - rr * math.cos(a)) for a in np.radians(np.linspace(r.hood_deg, 250, 9))]
    for p, q in zip(hood[1:], hood[:-1]):
        (x0, z0), (x1, z1) = p, q
        ang = math.atan2(-(z1 - z0), x1 - x0)
        out.append(f'<geom type="box" pos="{(x0+x1)/2*MM:.5f} 0 {(z0+z1)/2*MM:.5f}" euler="0 {ang:.5f} 0" '
                   f'size="{math.hypot(x1-x0,z1-z0)/2*MM:.5f} {w*MM} .001" contype="0" conaffinity="{LITTER}" '
                   f'rgba=".85 .87 .9 .25" mass="0" {PLASTIC}/>')
    x, z = pts[0]
    k = r.lip_split
    half = w / k
    down = min(0.9, (z - 0.6 + r.lip_droop) / r.lip_len)      # hinge angle at full droop
    for j in range(k):
        y = (j - (k - 1) / 2) * 2 * half
        out.append(
            f'<body name="lip{j}" pos="{x*MM:.5f} {y*MM:.5f} {z*MM:.5f}"><joint name="lip{j}" type="hinge" axis="0 1 0" stiffness="{r.lip_k/k}" '
            f'springref="0.5" damping="{0.002/k}" armature="{0.00002/k}" range="-0.6 {down:.3f}" limited="true" solreflimit=".002 1" solimplimit=".99 .999 .001"/>'
            f'<geom type="box" pos="{r.lip_len/2*MM:.5f} 0 -.0006" size="{r.lip_len/2*MM:.5f} {(half-0.4)*MM} .0006" mass="{0.01/k}" contype="0" '
            f'conaffinity="{LITTER|GROUND}" priority="1" friction="0.25 .005 .0005" rgba=".1 .45 .4 1"/></body>')
    return out


def _sides(x_front):
    c, w, t = CHASSIS, CHASSIS.inner_w / 2, CHASSIS.sheet
    return [_box(c.tail_x, x_front, s * w if s > 0 else -w - t, s * w + t if s > 0 else -w, c.belly_z if x_front < 160 else 14, c.top_z)
            for s in (1, -1)]


def _clam(cl: Clam):
    """Arm and jaws. The arm hinge is at the hopper's front top edge."""
    dx, dz = cl.reach_x - cl.pivot_x, -(cl.pivot_z - cl.jaw_h - 0.3)
    # Counting the jaw frame at the end of the arm, in the arm-down pose.
    out = [f'<body name="arm" pos="{cl.pivot_x*MM} 0 {cl.pivot_z*MM}">'
           '<joint name="arm" type="hinge" axis="0 1 0" armature="0.004" damping="0.05"/>'
           f'<geom type="capsule" fromto="0 .06 0 {dx*MM} .06 {dz*MM}" size=".006" mass=".04" contype="0" conaffinity="0" rgba=".95 .55 .15 1"/>'
           f'<geom type="capsule" fromto="0 -.06 0 {dx*MM} -.06 {dz*MM}" size=".006" mass=".04" contype="0" conaffinity="0" rgba=".95 .55 .15 1"/>']
    hw, h, o = cl.jaw_w / 2 * MM, cl.jaw_h * MM, cl.jaw_open / 2 * MM
    for side, s in (("l", 1), ("r", -1)):
        out.append(
            f'<body name="jaw_{side}" pos="{dx*MM} {s*o} {dz*MM}"><joint name="jaw_{side}" type="slide" axis="0 {-s} 0" '
            f'range="0 {o+0.002}" limited="true" armature="0.01" damping="2"/>'
            f'<geom type="box" pos="0 0 {-h/2}" size="{hw} .0015 {h/2}" mass=".03" contype="0" conaffinity="{LITTER}" rgba=".2 .6 .55 1" {PLASTIC}/>'
            f'<geom type="box" pos="0 {-s*.018} {-h+.001}" euler="{s*0.05} 0 0" size="{hw} .018 .001" mass=".01" contype="0" conaffinity="{LITTER}" rgba=".2 .6 .55 1" {PLASTIC}/>'
            f'<geom type="box" pos="{hw} {-s*.02} {-h/2}" size=".001 .02 {h/2}" mass=".01" contype="0" conaffinity="{LITTER}" rgba=".2 .6 .55 .6" {PLASTIC}/>'
            f'<geom type="box" pos="{-hw} {-s*.02} {-h/2}" size=".001 .02 {h/2}" mass=".01" contype="0" conaffinity="{LITTER}" rgba=".2 .6 .55 .6" {PLASTIC}/>'
            '</body>')
    out.append("</body>")
    return out


def _plow(p: Plow):
    w = p.width / 2
    back = CHASSIS.hopper_back_x + 260
    return [_box(back, back + 4, -w, w, p.gap, p.height, rgba=".2 .6 .55 1"),
            _box(back, back + p.depth, w, w + 4, p.gap, p.height, rgba=".2 .6 .55 .7"),
            _box(back, back + p.depth, -w - 4, -w, p.gap, p.height, rgba=".2 .6 .55 .7")]


def _ground(surface, rng):
    tail = f'contype="{GROUND}" conaffinity="{LITTER}" friction="0.7 .01 .001"'
    if surface == "smooth":
        return "", f'<geom name="ground" type="plane" size="6 3 .1" material="ground" {tail}/>'
    if surface == "worn sidewalk":
        # Slabs 0.45 m long, each up to 6 mm out of level with the next.
        g, x = [], -1.2
        while x < 5:
            z = rng.uniform(0, 0.006) if abs(x) > 0.3 else 0.003
            g.append(f'<geom type="box" pos="{x+.225} 0 {z-.05}" size=".224 1.5 .05" material="ground" {tail}/>')
            x += 0.45
        return "", "".join(g)
    if surface == "bumpy park ground":
        # Random bumps up to 12 mm on a 25 mm grid: a stand-in for dirt and short turf.
        n, m = 260, 48
        h = rng.random((m, n))
        h = (h + np.roll(h, 1, 0) + np.roll(h, 1, 1) + np.roll(h, (1, 1), (0, 1))) / 4
        h = (h - h.min()) / (h.max() - h.min())
        data = " ".join(f"{v:.3f}" for v in h.ravel())
        asset = f'<hfield name="bumps" nrow="{m}" ncol="{n}" size="3.25 .6 .012 .05" elevation="{data}"/>'
        return asset, f'<geom type="hfield" hfield="bumps" pos="2.05 0 -.006" rgba=".45 .55 .35 1" {tail}/>'
    raise ValueError(surface)


COLORS = {"cigarette butt": ".9 .7 .4 1", "syringe": ".9 .1 .2 1", "glass shard": ".2 .7 .4 1", "drink can": ".8 .15 .15 1",
          "crushed can": ".7 .2 .2 1", "plastic bottle": ".5 .75 .95 1", "wrapper": ".95 .85 .2 1"}


def _litter(items):
    out = []
    for i, it in enumerate(items):
        size = " ".join(f"{s*MM:.5f}" for s in it.size)
        out.append(f'<body name="item{i}" pos="0 0 -5"><freejoint name="item{i}"/>'
                   f'<geom type="{it.shape}" size="{size}" mass="{it.grams/1000}" contype="{LITTER}" conaffinity="{LITTER|GROUND}" '
                   f'friction="{it.mu} .003 {it.roll}" rgba="{COLORS.get(it.name, ".95 .95 .92 1")}" condim="6"/></body>')
    return out


def build_xml(design, items, surface="smooth", rng=None):
    """design: a Rotor, Clam or Plow from params.py."""
    rng = rng or np.random.default_rng(0)
    c = CHASSIS
    asset, ground = _ground(surface, rng)
    act = []
    if isinstance(design, Rotor):
        front = design.trough_point(design.trough_deg)[0]
        parts = _hopper(front, design.floor_z) + _sides(design.axis_x + 40) + _trough(design) + _rotor(design) + _wheels(design.front_wheel_x)
        act.append(f'<velocity name="rotor" joint="rotor" kv="{0.2*design.torque}" forcerange="{-design.torque} {design.torque}"/>')
        free = True
    elif isinstance(design, Clam):
        parts = _hopper(design.pivot_x - 12, 40, front_wall=205) + _sides(design.pivot_x) + _clam(design) + _wheels()
        act.append('<position name="arm" joint="arm" kp="6" kv="0.6" forcerange="-1.0 1.0"/>')
        act += [f'<position name="jaw_{s}" joint="jaw_{s}" kp="400" kv="8" forcerange="-12 12"/>' for s in "lr"]
        free = False
    else:
        parts = _plow(design) + _wheels()
        free = True
    if free:
        act += [f'<velocity name="wheel_{s}" joint="wheel_{s}" kv="0.3" forcerange="-.5 .5"/>' for s in ("left", "right")]
    joint = '<freejoint name="base"/>' if free else ""
    return f"""<mujoco model="trashbot">
<compiler angle="radian" inertiafromgeom="auto" boundmass="0.0002" boundinertia="1e-8"/>
<option timestep="0.001" integrator="implicitfast" cone="elliptic" impratio="3"/>
<size memory="64M"/>
<visual><global offwidth="1280" offheight="720"/><quality shadowsize="4096"/><headlight ambient=".45 .45 .45" diffuse=".4 .4 .4"/></visual>
<default><geom solref="0.006 1" solimp=".9 .98 .001"/></default>
<asset>{asset}<texture name="g" type="2d" builtin="checker" rgb1=".72 .72 .7" rgb2=".66 .66 .64" width="256" height="256"/>
<material name="ground" texture="g" texrepeat="2 2" texuniform="true"/>
<texture type="skybox" builtin="gradient" rgb1=".85 .92 .98" rgb2="1 1 1" width="64" height="64"/></asset>
<worldbody><light pos="1 -2 3" dir="-.3 .6 -1" diffuse=".6 .6 .6"/>{ground}
<body name="bot" pos="0 0 0.002">{joint}
<inertial pos="{-90*MM} 0 {80*MM}" mass="2.6" diaginertia=".03 .04 .05"/>
{''.join(parts)}</body>
{''.join(_litter(items))}</worldbody>
<actuator>{''.join(act)}</actuator></mujoco>"""
