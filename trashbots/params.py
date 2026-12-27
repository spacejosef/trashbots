"""One set of dimensions, in millimetres, shared by the CAD and the simulator.

Axes: x forward, y left, z up. The origin is on the ground, at mid-width,
165 mm ahead of the hopper's back wall. Change a number here and both the drawings and the
pickup tests change with it.
"""
import math
from dataclasses import dataclass


@dataclass(frozen=True)
class Chassis:
    sheet: float = 4.0            # corrugated plastic thickness
    inner_w: float = 300.0        # clear width of mouth and hopper
    belly_z: float = 28.0         # ground clearance
    top_z: float = 250.0
    hopper_back_x: float = -165.0 # behind this is the dry box: motors, battery, brain
    tail_x: float = -265.0
    wheel_r: float = 50.0
    wheel_w: float = 24.0
    axle_x: float = -215.0
    caster_x: float = 45.0        # clam and plow; the spinning designs put them at the lip
    caster_r: float = 25.0
    motor_d: float = 25.0
    motor_l: float = 70.0
    mast_top_z: float = 330.0     # camera height


@dataclass(frozen=True)
class Rotor:
    """A spinning pickup: the bottom moves backward and throws litter up a curved
    trough into the hopper, like a push lawn sweeper."""
    kind: str = "paddle"          # "paddle" (rubber flaps), "tine" (spring wires) or
                                  # "reel" (flaps held out on end arms, open in the middle)
    r: float = 90.0               # to the paddle tip
    hub_r: float = 10.7           # half-inch PVC pipe
    axis_x: float = 150.0
    tip_gap: float = 1.0          # paddle tip above the ground
    n: int = 4                    # paddles, or rows of tines, around the hub
    flap_from: float = 0.15       # fraction of the paddle that is stiff, from the hub out
    flap_k: float = 0.15          # bending stiffness of the flap, N m per rad, full width
    flap_mu: float = 1.0          # grip: about 1.0 for rubber, 0.5 for smooth vinyl
    trough_gap: float = 3.0       # paddle tip to trough
    trough_deg: float = 60.0      # how far up behind the rotor the trough wraps
    lip_len: float = 22.0         # flexible lip that rides on the ground
    lip_split: int = 1            # cut the lip into this many fingers so it follows bumps
    flap_split: int = 1           # same for the flaps
    lip_k: float = 0.02           # lip stiffness, N m per rad, full width
    lip_droop: float = 20.0       # how far the lip tip may sag below its rest line; 20 is a free hinge
    torque: float = 0.4           # what the pickup motor and belt can deliver, N m
    # Front wheels beside the lip, so the lip rises with them at a raised slab. Without
    # them the bot stops dead at the first 3 mm step.
    gauge_wheels: bool = False    # front wheels beside the lip, so it rises with them
    tine_pitch: float = 24.0
    tine_d: float = 3.0
    rpm: float = 180.0
    speed: float = 250.0          # mm/s forward while collecting

    @property
    def axis_z(self):
        return self.r + self.tip_gap

    @property
    def trough_r(self):
        return self.r + self.trough_gap

    def trough_point(self, deg):
        a = math.radians(deg)
        return (self.axis_x - self.trough_r * math.sin(a),
                self.axis_z - self.trough_r * math.cos(a))

    @property
    def lip_deg(self):
        """Angle at which the trough is 4 mm clear of the ground."""
        return math.degrees(math.acos(min(1.0, (self.axis_z - 4.0) / self.trough_r)))

    @property
    def front_wheel_x(self):
        return self.trough_point(self.lip_deg)[0] + self.lip_len if self.gauge_wheels else CHASSIS.caster_x

    @property
    def hood_deg(self):
        """Hood runs from the hopper lid, over the top, to the front of the mouth."""
        rise = (CHASSIS.top_z - self.axis_z) / (self.trough_r + 6)
        return (180 - math.degrees(math.acos(max(-1.0, min(1.0, rise))))) if rise < 1 else 180.0

    @property
    def floor_z(self):
        """Hopper floor: just under the top of the trough, above the belly."""
        return max(34.0, self.trough_point(self.trough_deg)[1] - 6.0)


@dataclass(frozen=True)
class Clam:
    """Two scoop jaws on an arm that lifts over the front wall into the hopper."""
    pivot_x: float = 62.0
    pivot_z: float = 215.0
    jaw_w: float = 120.0          # along x when down
    jaw_open: float = 200.0       # gap between the jaw edges when open
    jaw_h: float = 110.0
    reach_x: float = 165.0        # jaw centre when down
    close_s: float = 0.8
    lift_s: float = 1.6


@dataclass(frozen=True)
class Plow:
    """No pickup at all: a three-sided pusher that herds litter to the station."""
    width: float = 380.0
    depth: float = 170.0
    height: float = 110.0
    gap: float = 2.0


CHASSIS = Chassis()

DESIGNS = {
    "reel": Rotor(kind="reel", axis_x=180, r=170, n=2, rpm=60, trough_deg=40, flap_k=0.2, flap_from=0.65,
                  speed=400, flap_mu=0.5, tip_gap=-3, lip_split=10, flap_split=5,
                  gauge_wheels=True, lip_droop=0),
    "rake": Rotor(kind="tine", axis_x=170, r=125, n=3, rpm=90, trough_deg=50, flap_k=0.3, flap_from=0.05,
                  speed=400, tip_gap=-2, lip_split=10,
                  gauge_wheels=True, lip_droop=0),
    "paddle": Rotor(kind="paddle", axis_x=180, r=120, n=2, rpm=140, trough_deg=60, flap_k=0.5, flap_from=0.05,
                    speed=400, flap_mu=0.5, tip_gap=0, lip_split=10,
                  gauge_wheels=True, lip_droop=0),
    "clam": Clam(),
    "plow": Plow(),
}

# Earlier versions, kept so the report can show what each change bought.
HISTORY = {
    "first paddle": Rotor(kind="paddle"),
    "open reel": Rotor(kind="reel", axis_x=180, r=170, n=3, rpm=60, trough_deg=40, flap_k=0.1, flap_from=0.75,
                       speed=400, flap_mu=0.5, tip_gap=1),
    # Doubles as the park setup of the reel: front wheels bolted further back and the
    # lip hanging free. Better on lumpy ground, hopeless on raised sidewalk slabs.
    "wheels back": Rotor(kind="reel", axis_x=180, r=170, n=2, rpm=60, trough_deg=40, flap_k=0.2, flap_from=0.65,
                            speed=400, flap_mu=0.5, tip_gap=-3, lip_split=10, flap_split=5),
}
