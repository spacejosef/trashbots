"""Draws every bot and writes the files people build from.

    python cad/build.py            all designs
    python cad/build.py reel       one design

For each design: a STEP assembly (opens in Fusion, FreeCAD, Onshape, SolidWorks),
a GLB for viewing, one STL per printed part, and one DXF per flat sheet part.
All sizes come from trashbots/params.py, the same numbers the simulator uses.
"""
import math
import sys
from pathlib import Path

import cadquery as cq

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from trashbots.params import CHASSIS as C, DESIGNS, Clam, Plow, Rotor  # noqa: E402

OUT = Path(__file__).parent / "out"
W = C.inner_w / 2
T = C.sheet
WHEEL_Y = W + T + 6 + C.wheel_w / 2
AXLE_D = 8.0            # reel axle: 8 mm rod in 608 skate bearings
BEARING_D, BEARING_W = 22.0, 7.0

COLORS = {"sheet": (.86, .88, .84), "side": (.13, .47, .33), "clear": (.75, .87, .93, .35), "print": (.17, .20, .22), "accent": (.95, .36, .06),
          "metal": (.62, .64, .67), "rubber": (.13, .14, .16), "board": (.10, .35, .20), "cell": (.20, .40, .75), "red": (.85, .15, .12)}


class Bot:
    """Collects placed parts and remembers how each one is made."""

    def __init__(self, name):
        self.name, self.asm, self.parts = name, cq.Assembly(name=name), {}

    def add(self, name, solid, made, color, at=(0, 0, 0), rot=None, qty_name=None):
        loc = cq.Location(cq.Vector(*at))
        if rot:
            loc = loc * cq.Location(cq.Vector(0, 0, 0), cq.Vector(*rot[0]), rot[1])
        self.asm.add(solid, name=name, loc=loc, color=cq.Color(*COLORS[color]))
        key = qty_name or name
        if key in self.parts:
            self.parts[key]["qty"] += 1
        else:
            self.parts[key] = {"solid": solid, "made": made, "qty": 1}


# ---------- shared parts ----------

def motor():
    """25 mm metal gearmotor, shaft along +Y from the origin."""
    body = cq.Workplane("XZ").circle(C.motor_d / 2).extrude(C.motor_l - 12)
    shaft = cq.Workplane("XZ").circle(2).extrude(-12)
    return body.union(shaft)


def wheel():
    r, w = C.wheel_r - 2, C.wheel_w
    rim = cq.Workplane("XZ").circle(r).circle(r - 5).extrude(w / 2, both=True)
    hub = cq.Workplane("XZ").circle(9).extrude(w / 2, both=True)
    web = cq.Workplane("XZ").circle(r - 4).extrude(2, both=True)
    holes = cq.Workplane("XZ").polarArray(r * .56, 0, 360, 6).circle(10).extrude(5, both=True)
    bore = cq.Workplane("XZ").circle(2.1).extrude(w, both=True).cut(cq.Workplane("XY").box(5, w * 2, 5).translate((0, 0, 4.0)))
    return rim.union(web.cut(holes)).union(hub).cut(bore)


def tire():
    return cq.Workplane("XZ").circle(C.wheel_r).circle(C.wheel_r - 2).extrude(C.wheel_w / 2, both=True)


def motor_mount():
    """Clamps a 25 mm motor flat against a side panel; four M3 screws."""
    d = C.motor_d
    b = cq.Workplane("XY").box(d + 22, 26, d + 12)
    b = b.cut(cq.Workplane("XZ").circle(d / 2 + .25).extrude(40, both=True))
    b = b.cut(cq.Workplane("XY").box(2, 60, 30).translate((0, 0, d / 2 + 8)))
    for x in (-(d / 2 + 6.5), d / 2 + 6.5):
        for z in (-12, 12):
            b = b.cut(cq.Workplane("XZ").center(x, z).circle(1.7).extrude(40, both=True))
    return b


def corner():
    """Printed L bracket that joins two sheets at right angles."""
    s = cq.Workplane("XY").box(24, 24, 3, centered=(False, False, False))
    s = s.union(cq.Workplane("XY").box(24, 3, 24, centered=(False, False, False)))
    rib = cq.Workplane("YZ").polyline([(3, 3), (18, 3), (3, 18)]).close().extrude(3).translate((10.5, 0, 0))
    s = s.union(rib)
    for x in (5, 19):
        s = s.cut(cq.Workplane("XY").center(x, 15).circle(1.7).extrude(5))
        s = s.cut(cq.Workplane("XZ").center(x, 15).circle(1.7).extrude(-5))
    return s


def caster_fork():
    r = C.caster_r
    f = cq.Workplane("XY").box(24, 26, 4).translate((0, 0, r + 6))
    for y in (-11.5, 11.5):
        f = f.union(cq.Workplane("XZ").moveTo(-9, r + 5).lineTo(9, r + 5).lineTo(6, -6).lineTo(-6, -6).close().extrude(1.5, both=True).translate((0, y, 0)))
    f = f.cut(cq.Workplane("XZ").circle(2.1).extrude(30, both=True))
    plate = cq.Workplane("XY").box(34, 4, 46).translate((0, 15, r + 27)).cut(
        cq.Workplane("XZ").pushPoints([(-10, r + 14), (10, r + 14), (-10, r + 42), (10, r + 42)]).circle(1.7).extrude(-40))
    return f.union(plate).union(cq.Workplane("XY").box(24, 6, 4).translate((0, 12, r + 6)))


def camera_head():
    """Weather hood for an ESP32-CAM board, tilted down 25 degrees."""
    box = cq.Workplane("XY").box(24, 36, 48).edges("|X").fillet(4)
    box = box.cut(cq.Workplane("XY").box(20, 31, 43).translate((-3, 0, 0)))
    box = box.cut(cq.Workplane("YZ").center(0, 6).circle(5).extrude(30))
    box = box.cut(cq.Workplane("XY").circle(8.6).extrude(30, both=True).rotate((0, 0, 0), (0, 1, 0), -25).translate((-4, 0, -26)))
    visor = cq.Workplane("XY").box(16, 36, 2.4).translate((19, 0, 21))
    return box.union(visor)


def dry_box_parts(bot, front_x=C.caster_x):
    """Motors, battery and wiring sit behind the hopper, away from wet litter."""
    y = W - 14
    for s, side in ((1, "left"), (-1, "right")):
        m = motor() if s > 0 else motor().mirror("XZ")
        bot.add(f"drive_motor_{side}", m, "bought", "metal", (C.axle_x, s * (W - 1), C.wheel_r), qty_name="drive_motor")
        bot.add(f"motor_mount_{side}", motor_mount(), "print", "print", (C.axle_x, s * y, C.wheel_r), qty_name="motor_mount")
        bot.add(f"wheel_{side}", wheel(), "print", "print", (C.axle_x, s * WHEEL_Y, C.wheel_r), qty_name="wheel")
        bot.add(f"tire_{side}", tire(), "cut from inner tube", "rubber", (C.axle_x, s * WHEEL_Y, C.wheel_r), qty_name="tire")
        cy = s * (W + T + 18)
        fork = caster_fork() if s < 0 else caster_fork().mirror("XZ")
        bot.add(f"caster_fork_{side}", fork, "print", "print", (front_x, cy, C.caster_r), qty_name="skid_wheel_fork")
        bot.add(f"front_wheel_{side}", cq.Workplane("XZ").circle(C.caster_r).circle(2).extrude(8, both=True).edges("%CIRCLE").fillet(2),
                "print", "rubber", (front_x, cy, C.caster_r), qty_name="front_wheel")
    pack = cq.Workplane("XY")
    cells = None
    for i in range(3):
        c = cq.Workplane("XZ").center((i - 1) * 19, 0).circle(9.2).extrude(32.5, both=True)
        cells = c if cells is None else cells.union(c)
    bot.add("battery_3x18650", cells, "bought", "cell", (C.axle_x, 0, 108))
    tray = cq.Workplane("XY").box(66, 74, 24).cut(cq.Workplane("XY").box(60, 68, 24).translate((0, 0, 3)))
    bot.add("battery_tray", tray, "print", "print", (C.axle_x, 0, 104))
    bot.add("driver_board", cq.Workplane("XY").box(46, 34, 1.6).union(cq.Workplane("XY").box(10, 10, 4).translate((0, 0, 2))),
            "bought", "board", (C.axle_x, 85, 98))
    bot.add("stop_button", cq.Workplane("XY").circle(14).extrude(10).faces(">Z").workplane().circle(11).extrude(8), "bought", "red",
            (C.axle_x, -90, C.top_z + T))


def sheet(points_xz=None, box=None):
    if box:
        return cq.Workplane("XY").box(*box)
    return cq.Workplane("XZ").polyline(points_xz).close().extrude(T / 2, both=True)


def shell(bot, front_x, floor_z, side_wire, trapdoor=True, lid=True):
    """Side panels, hopper, dry box. `side_wire` is a solid of the side panel at y=0."""
    for s, side in ((1, "left"), (-1, "right")):
        bot.add(f"side_{side}", side_wire, "sheet", "side", (0, s * (W + T / 2), 0), qty_name="side_panel")
    L = front_x - C.hopper_back_x
    if trapdoor:
        bot.add("trapdoor_floor", sheet(box=(L - 4, 2 * W - 4, T)), "sheet", "sheet", ((front_x + C.hopper_back_x) / 2, 0, floor_z - T / 2))
        latch = cq.Workplane("XY").box(10, 40, 5).union(cq.Workplane("XY").box(5, 14, 26).translate((-6, 0, -9))).edges("|Y").fillet(1)
        bot.add("trapdoor_latch", latch, "print", "accent", (C.hopper_back_x - T - 4, 115, floor_z - 4))
    else:
        bot.add("floor", sheet(box=(L, 2 * W, T)), "sheet", "sheet", ((front_x + C.hopper_back_x) / 2, 0, floor_z - T / 2))
    h = C.top_z - C.belly_z
    bot.add("bulkhead", sheet(box=(T, 2 * W, h)), "sheet", "sheet", (C.hopper_back_x - T / 2, 0, C.belly_z + h / 2))
    bot.add("tail", sheet(box=(T, 2 * W, h)), "sheet", "sheet", (C.tail_x + T / 2, 0, C.belly_z + h / 2))
    D = C.hopper_back_x - C.tail_x - 2 * T
    bot.add("dry_box_floor", sheet(box=(D, 2 * W, T)), "sheet", "sheet", ((C.hopper_back_x + C.tail_x) / 2, 0, 88))
    bot.add("dry_box_lid", sheet(box=(D + 2 * T, 2 * W + 2 * T, T)), "sheet", "sheet", ((C.hopper_back_x + C.tail_x) / 2, 0, C.top_z + T / 2))
    if lid:
        L2 = lid - C.hopper_back_x
        bot.add("hopper_lid", sheet(box=(L2, 2 * W, 2)), "clear sheet", "clear", (C.hopper_back_x + L2 / 2, 0, C.top_z - 1))
    n = 0
    for x in (C.hopper_back_x, C.tail_x + T):
        for s in (1, -1):
            for z in (floor_z + 8 if x == C.hopper_back_x else C.belly_z + 8, C.top_z - 32):
                b = corner() if s < 0 else corner().mirror("XZ")
                n += 1
                bot.add(f"corner_{n}", b.rotate((0, 0, 0), (0, 0, 1), 0), "print", "print", (x, s * W, z), qty_name="corner_bracket")


def mast(bot, x, top):
    base = C.top_z + T
    bot.add("mast", cq.Workplane("XY").circle(8).circle(6).extrude(top - base), "bought", "metal", (x, 0, base))
    foot = cq.Workplane("XY").box(44, 44, 4).union(cq.Workplane("XY").circle(13).extrude(28)).cut(cq.Workplane("XY").circle(8.15).extrude(40))
    foot = foot.cut(cq.Workplane("XY").rect(32, 32, forConstruction=True).vertices().circle(1.7).extrude(10, both=True))
    bot.add("mast_foot", foot, "print", "print", (x, 0, base + 2))
    bot.add("camera_head", camera_head(), "print", "accent", (x + 4, 0, top + 14), rot=((0, 1, 0), 25))
    bot.add("esp32_camera_board", cq.Workplane("XY").box(3, 27, 40).union(cq.Workplane("YZ").center(0, 6).circle(4).extrude(6)), "bought", "board",
            (x + 6, 0, top + 13), rot=((0, 1, 0), 25))
    bot.add("flag_pole", cq.Workplane("XY").circle(2).extrude(700), "bought", "metal", (C.axle_x, 110, base))
    bot.add("flag", cq.Workplane("XZ").polyline([(0, 0), (0, 130), (-190, 65)]).close().extrude(.4, both=True), "bought", "accent", (C.axle_x, 110, base + 560))


# ---------- pickups ----------

def rotor_parts(bot, r: Rotor):
    cx, cz = r.axis_x, r.axis_z
    flap_root = r.hub_r + r.flap_from * (r.r - r.hub_r)
    inner = W - 3
    reel = r.kind == "reel"
    bore = AXLE_D / 2 + .1 if reel else r.hub_r + .15
    if reel:
        bot.add("reel_axle", cq.Workplane("XZ").circle(AXLE_D / 2).extrude(W + 22, both=True), "bought", "metal", (cx, 0, cz))
    else:
        bot.add("rotor_pipe", cq.Workplane("XZ").circle(r.hub_r).circle(r.hub_r - 2.8).extrude(inner, both=True), "bought", "sheet", (cx, 0, cz))
        bot.add("rotor_axle", cq.Workplane("XZ").circle(AXLE_D / 2).extrude(W + 22, both=True), "bought", "metal", (cx, 0, cz))

    def collar():
        """Rake and paddle: a ring on the pipe with a slot for each row."""
        c = cq.Workplane("XZ").circle(r.hub_r + 5).extrude(5, both=True)
        reach = flap_root + 6
        for i in range(r.n):
            arm = cq.Workplane("XZ").moveTo(-7, 0).lineTo(7, 0).lineTo(5, -reach).lineTo(-5, -reach).close().extrude(3, both=True)
            arm = arm.cut(cq.Workplane("XY").box(3.2, 12, 10).translate((0, 0, -(reach - 4))))
            c = c.union(arm.rotate((0, 0, 0), (0, 1, 0), 360 * i / r.n))
        return c.cut(cq.Workplane("XZ").circle(bore).extrude(30, both=True))

    def hub():
        h = cq.Workplane("XZ").circle(22).extrude(4, both=True).union(cq.Workplane("XZ").circle(11).extrude(9, both=True))
        for i in range(r.n):
            a = math.radians(360 * i / r.n)
            for d in (-6, 6):
                h = h.cut(cq.Workplane("XZ").center(-16 * math.sin(a) + d * math.cos(a), -16 * math.cos(a) - d * math.sin(a)).circle(1.7).extrude(20, both=True))
        return h.cut(cq.Workplane("XZ").circle(bore).extrude(30, both=True))

    def arm():
        """One reel arm. Printed flat, one per flap end, so it fits a 180 mm bed."""
        reach = flap_root + 14
        a = cq.Workplane("XZ").moveTo(-11, -12).lineTo(11, -12).lineTo(6, -reach).lineTo(-6, -reach).close().extrude(2.5, both=True)
        a = a.union(cq.Workplane("XY").box(14, 14, 24).translate((1, 6, -(reach - 12)))).cut(cq.Workplane("XY").box(6.2, 14, 26).translate((1.3, 8, -(reach - 10))))
        for d in (-6, 6):
            a = a.cut(cq.Workplane("XZ").center(d, -16).circle(1.7).extrude(20, both=True))
        return a

    for side, s in (("left", 1), ("right", -1)):
        y = s * (inner - 12)
        flip = (lambda q: q) if s < 0 else (lambda q: q.mirror("XZ"))
        if reel:
            bot.add(f"reel_hub_{side}", flip(hub()), "print", "accent", (cx, y, cz), qty_name="reel_hub")
            for i in range(r.n):
                bot.add(f"reel_arm_{side}_{i+1}", flip(arm()).translate((0, -s * 6.5, 0)), "print", "accent", (cx, y, cz),
                        rot=((0, 1, 0), 360 * i / r.n), qty_name="reel_arm")
        else:
            bot.add(f"flap_collar_{side}", flip(collar()), "print", "accent", (cx, y, cz), qty_name="flap_collar")
    if not reel:
        bot.add("flap_collar_middle", collar(), "print", "accent", (cx, 0, cz), qty_name="flap_collar")

    for i in range(r.n):
        a = 360 * i / r.n
        if r.kind == "tine":
            k = int(2 * (inner - 4) // r.tine_pitch) + 1
            strip = cq.Workplane("XY").box(8, 2 * inner - 14, 10).translate((0, 0, -(flap_root + 4)))
            shift = (i % 2 - .5) * r.tine_pitch / 2
            for j in range(k):
                y = (j - (k - 1) / 2) * r.tine_pitch + shift
                strip = strip.union(cq.Workplane("XY").center(0, y).circle(r.tine_d / 2).extrude(-(r.r - flap_root)).translate((0, 0, -flap_root)))
            bot.add(f"tine_row_{i+1}", strip, "print + spring wire", "accent", (cx, 0, cz), rot=((0, 1, 0), a), qty_name="tine_row")
        else:
            if reel:
                bar = cq.Workplane("XY").box(3, 2 * inner - 14, 16).translate((0, 0, -(flap_root - 2)))
                bot.add(f"flap_bar_{i+1}", bar, "sheet", "sheet", (cx, 0, cz), rot=((0, 1, 0), a), qty_name="flap_bar")
            flap = cq.Workplane("XY").box(3 if not reel else 2, 2 * inner - 14, r.r - flap_root + 6).translate((2.5 if reel else 0, 0, -(r.r + flap_root - 6) / 2))
            for q in range(1, r.flap_split):
                y = (q / r.flap_split - .5) * 2 * inner
                flap = flap.cut(cq.Workplane("XY").box(10, 1.5, r.r - flap_root - 8).translate((0, y, -(r.r + flap_root + 8) / 2)))
            bot.add(f"flap_{i+1}", flap, "vinyl or rubber sheet", "accent" if reel else "rubber", (cx, 0, cz), rot=((0, 1, 0), a), qty_name="flap")

    # Trough, lip and hood
    def arc(rad, a0, a1, th, steps=24):
        outer = [(cx - (rad + th) * math.sin(math.radians(a)), cz - (rad + th) * math.cos(math.radians(a))) for a in [a0 + (a1 - a0) * k / steps for k in range(steps + 1)]]
        inn = [(cx - rad * math.sin(math.radians(a)), cz - rad * math.cos(math.radians(a))) for a in [a0 + (a1 - a0) * k / steps for k in range(steps + 1)]]
        return cq.Workplane("XZ").polyline(outer + inn[::-1]).close().extrude(W, both=True)
    bot.add("trough", arc(r.trough_r, r.lip_deg, r.trough_deg, 3), "bent sheet", "sheet")
    lx, lz = r.trough_point(r.lip_deg)
    lip = cq.Workplane("XZ").polyline([(lx - 14, lz - 2.2), (lx, lz - 3.4), (lx + r.lip_len, .2), (lx + r.lip_len, 1.4), (lx, lz - 2.2), (lx - 14, lz - 1.0)]).close().extrude(W, both=True)
    for q in range(1, r.lip_split):
        lip = lip.cut(cq.Workplane("XY").box(r.lip_len, 1.2, 30).translate((lx + r.lip_len / 2, (q / r.lip_split - .5) * 2 * W, 0)))
    bot.add("lip", lip, "vinyl or rubber sheet", "rubber")
    bot.add("hood", arc(r.trough_r + 6, r.hood_deg, 250, 1), "clear sheet", "clear")

    # Bearings, belt drive (a round belt slips before it can crush anything)
    for side, s in (("left", 1), ("right", -1)):
        blk = cq.Workplane("XZ").rect(44, 44).extrude(BEARING_W + 2).edges("|Y").fillet(6).cut(cq.Workplane("XZ").circle(BEARING_D / 2 + .1).extrude(BEARING_W)).cut(
            cq.Workplane("XZ").circle(8).extrude(20)).cut(cq.Workplane("XZ").rect(32, 32, forConstruction=True).vertices().circle(1.7).extrude(20))
        blk = blk if s < 0 else blk.mirror("XZ")
        bot.add(f"bearing_block_{side}", blk, "print", "print", (cx, s * (W + T), cz), qty_name="bearing_block")
        brg = cq.Workplane("XZ").circle(BEARING_D / 2).circle(AXLE_D / 2).extrude(BEARING_W)
        bot.add(f"bearing_{side}", brg if s < 0 else brg.mirror("XZ"), "bought", "metal", (cx, s * (W + T), cz), qty_name="608_bearing")
    mz = C.top_z - 22
    mx = cx - math.sqrt((r.r + 34) ** 2 - (mz - cz) ** 2)      # keep the motor clear of the sweep

    def pulley(rad, b):
        p = cq.Workplane("XZ").circle(rad).extrude(8)
        groove = cq.Workplane("XZ").circle(rad + 1).circle(rad - 2.5).extrude(4).translate((0, -2, 0))
        return p.cut(groove).cut(cq.Workplane("XZ").circle(b).extrude(10))
    big, small = 36.0, 18.0
    py = -(W + T + BEARING_W + 5)
    bot.add("reel_pulley", pulley(big, AXLE_D / 2 + .1), "print", "accent", (cx, py, cz))
    bot.add("motor_pulley", pulley(small, 2.1), "print", "accent", (mx, py, mz))
    bot.add("pickup_motor", motor().mirror("XZ"), "bought", "metal", (mx, -(W - 1), mz), qty_name="pickup_motor")
    bot.add("pickup_motor_mount", motor_mount(), "print", "print", (mx, -(W - 14), mz), qty_name="motor_mount")
    d = math.hypot(cx - mx, cz - mz)
    ang = math.degrees(math.atan2(cz - mz, cx - mx))
    belt = cq.Workplane("XZ").center(0, 0).polyline([(0, small - 1), (d, big - 1), (d, big + 2), (0, small + 2)]).close().extrude(1.5, both=True)
    belt = belt.union(belt.mirror("XY"))
    bot.add("round_belt", belt, "bought", "rubber", (mx, py - 4, mz), rot=((0, 1, 0), -ang))
    return cx


def rotor_bot(name, r):
    bot = Bot(name)
    front, floor = r.trough_point(r.trough_deg)[0], r.floor_z
    cx, cz, R = r.axis_x, r.axis_z, r.trough_r + 12
    body = cq.Workplane("XZ").polyline([(C.tail_x, C.belly_z), (cx - 20, C.belly_z), (cx - 20, 14), (cx + 40, 14), (cx + 40, cz), (cx, C.top_z), (C.tail_x, C.top_z)]).close().extrude(T / 2, both=True)
    disc = cq.Workplane("XZ").center(cx, cz).circle(R).extrude(T / 2, both=True)
    keep = cq.Workplane("XY").box(2000, 50, 2000).translate((0, 0, 1000 + 14))
    side = body.union(disc.intersect(keep))
    # open the front below the hood so wide items are not blocked by the panel
    side = side.cut(cq.Workplane("XZ").center(cx, cz).circle(9).extrude(20, both=True))
    side = side.cut(cq.Workplane("XZ").center(C.axle_x, C.wheel_r).circle(5).extrude(20, both=True))
    shell(bot, front - 4, floor, side, lid=cx - math.sqrt(max(0, (r.trough_r + 6) ** 2 - (C.top_z - cz) ** 2)))
    dry_box_parts(bot, r.front_wheel_x)     # beside the lip, so the lip rises with the wheels
    rotor_parts(bot, r)
    mast(bot, C.hopper_back_x + 24, max(C.mast_top_z, cz + R + 60))
    return bot


def clam_bot(name, c: Clam):
    bot = Bot(name)
    front, floor = c.pivot_x - 12, 40
    side = cq.Workplane("XZ").polyline([(C.tail_x, C.belly_z), (front + T, C.belly_z), (front + T, 205), (front - 40, C.top_z), (C.tail_x, C.top_z)]).close().extrude(T / 2, both=True)
    side = side.union(cq.Workplane("XZ").center(C.caster_x - 6, 60).rect(40, 70).extrude(T / 2, both=True))
    side = side.cut(cq.Workplane("XZ").center(C.axle_x, C.wheel_r).circle(5).extrude(20, both=True))
    shell(bot, front, floor, side, lid=False)
    dry_box_parts(bot)
    bot.add("front_wall", sheet(box=(T, 2 * W, 205 - C.belly_z)), "sheet", "sheet", (front + T / 2, 0, (205 + C.belly_z) / 2))
    px, pz = c.pivot_x, c.pivot_z
    dx, dz = c.reach_x - px, -(pz - c.jaw_h - .3)
    bot.add("arm_shaft", cq.Workplane("XZ").circle(4).extrude(80, both=True), "bought", "metal", (px, 0, pz))
    servo = cq.Workplane("XY").box(40, 38, 20).union(cq.Workplane("XY").box(54, 2.5, 20).translate((0, 9, 0))).union(cq.Workplane("XZ").center(10, 0).circle(6).extrude(-24))
    bot.add("arm_servo", servo, "bought", "rubber", (px - 10, -110, pz), qty_name="mg996r_servo")
    for s, side_n in ((1, "left"), (-1, "right")):
        L = math.hypot(dx, dz)
        arm = cq.Workplane("XZ").rect(14, L).extrude(3, both=True).translate((0, 0, -L / 2)).union(cq.Workplane("XZ").circle(11).extrude(4, both=True)).cut(cq.Workplane("XZ").circle(4.1).extrude(9, both=True))
        bot.add(f"arm_{side_n}", arm, "print", "accent", (px, s * 60, pz), rot=((0, 1, 0), -math.degrees(math.atan2(dx, -dz))), qty_name="arm")
    head = cq.Workplane("XY").box(30, c.jaw_open + 20, 10)
    for y in (-60, 60):                  # pockets the arms plug into
        head = head.cut(cq.Workplane("XY").box(18, 6.4, 20).translate((0, y, 0)))
    bot.add("jaw_rail", head, "print", "print", (c.reach_x, 0, pz + dz + 5))
    bot.add("jaw_servo", servo, "bought", "rubber", (c.reach_x, 0, pz + dz + 22), rot=((0, 0, 1), 90), qty_name="mg996r_servo")
    hw, h = c.jaw_w / 2, c.jaw_h
    jaw = cq.Workplane("XY").box(2 * hw, 3, h).translate((0, 0, -h / 2))
    jaw = jaw.union(cq.Workplane("XY").box(2 * hw, 36, 2).translate((0, -18, -h + 1)))
    for x in (hw - 1, -hw + 1):
        jaw = jaw.union(cq.Workplane("XY").box(2, 40, h).translate((x, -20, -h / 2)))
    for s, side_n in ((1, "left"), (-1, "right")):
        bot.add(f"jaw_{side_n}", jaw if s > 0 else jaw.mirror("XZ"), "print", "accent", (c.reach_x, s * c.jaw_open / 2, pz + dz), qty_name="jaw")
    mast(bot, C.hopper_back_x - 40, 420)
    return bot


def plow_bot(name, p: Plow):
    bot = Bot(name)
    back = C.hopper_back_x + 260
    side = cq.Workplane("XZ").polyline([(C.tail_x, C.belly_z), (back, C.belly_z), (back, 110), (C.hopper_back_x + 20, 150), (C.hopper_back_x, C.top_z), (C.tail_x, C.top_z)]).close().extrude(T / 2, both=True)
    side = side.cut(cq.Workplane("XZ").center(C.axle_x, C.wheel_r).circle(5).extrude(20, both=True))
    shell(bot, back, 60, side, trapdoor=False, lid=False)
    dry_box_parts(bot)
    w = p.width / 2
    bot.add("blade", cq.Workplane("XY").box(T, 2 * w, p.height - 12), "sheet", "accent", (back + T / 2, 0, 12 + (p.height - 12) / 2))
    bot.add("blade_wiper", cq.Workplane("XY").box(3, 2 * w, 30), "vinyl or rubber sheet", "rubber", (back + T + 1.5, 0, p.gap + 15))
    for s, side_n in ((1, "left"), (-1, "right")):
        wing = cq.Workplane("XZ").polyline([(0, p.gap), (p.depth, p.gap), (p.depth, 45), (p.depth * .55, p.height), (0, p.height)]).close().extrude(T / 2, both=True)
        bot.add(f"wing_{side_n}", wing, "sheet", "accent", (back, s * (w + T / 2), 0), qty_name="wing")
    mast(bot, C.hopper_back_x - 40, 420)
    return bot


def make(name):
    d = DESIGNS[name]
    return (rotor_bot if isinstance(d, Rotor) else clam_bot if isinstance(d, Clam) else plow_bot)(name, d)


def export(bot):
    folder = OUT / bot.name
    (folder / "print").mkdir(parents=True, exist_ok=True)
    (folder / "sheet").mkdir(exist_ok=True)
    bot.asm.export(str(folder / f"{bot.name}_bot.step"))
    bot.asm.export(str(folder / f"{bot.name}_bot.glb"), tolerance=.4, angularTolerance=.4)
    rows = ["part,quantity,how it is made,x mm,y mm,z mm,volume cm3"]
    for name, p in bot.parts.items():
        s = p["solid"].val() if p["solid"].solids().size() == 1 else p["solid"].combine().val()
        bb, vol = s.BoundingBox(), sum(x.Volume() for x in p["solid"].solids().vals()) / 1000
        rows.append(f"{name},{p['qty']},{p['made']},{bb.xlen:.0f},{bb.ylen:.0f},{bb.zlen:.0f},{vol:.1f}")
        if p["made"].startswith("print"):
            cq.exporters.export(p["solid"], str(folder / "print" / f"{name}.stl"), tolerance=.05, angularTolerance=.2)
        if "sheet" in p["made"] and p["made"] != "bent sheet":
            dims = sorted([("x", bb.xlen), ("y", bb.ylen), ("z", bb.zlen)], key=lambda q: q[1])
            wp = p["solid"].faces({"x": "<X", "y": "<Y", "z": "<Z"}[dims[0][0]])
            cq.exporters.exportDXF(wp.workplane().add(wp.wires().vals()), str(folder / "sheet" / f"{name}.dxf"))
    (folder / "parts.csv").write_text("\n".join(rows) + "\n")
    return folder


if __name__ == "__main__":
    for n in sys.argv[1:] or list(DESIGNS):
        b = make(n)
        print(export(b), len(b.parts), "part types")
