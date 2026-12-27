"""Litter used in the pickup tests. Sizes in mm, mass in grams.

`share` is this project's working mix for scoring, not a survey result. It is
set so that about a fifth of pieces are cigarette butts and most pieces are
under 4 inches, as in Keep America Beautiful's 2020 study. Needles and glass
are scored separately because they matter more than their count.
"""
from dataclasses import dataclass


@dataclass(frozen=True)
class Item:
    name: str
    shape: str        # cylinder, capsule, box, ellipsoid
    size: tuple       # MuJoCo half-sizes, mm
    grams: float
    mu: float         # sliding friction
    share: float
    hazard: bool = False
    roll: float = 0.0003   # rolling resistance, m; soft things do not roll freely


ITEMS = [
    Item("cigarette butt", "cylinder", (4, 13), 0.6, 0.7, 0.20),
    Item("wrapper", "box", (45, 25, 2), 3, 0.5, 0.20),
    Item("paper scrap", "box", (30, 25, 1.5), 1.5, 0.6, 0.13),
    Item("crumpled paper", "ellipsoid", (32, 28, 22), 5, 0.6, 0.12, roll=0.004),
    Item("bottle cap", "cylinder", (14, 6), 2.5, 0.4, 0.09),
    Item("drink can", "cylinder", (33, 61), 14, 0.35, 0.06),
    Item("crushed can", "box", (35, 30, 11), 14, 0.35, 0.04),
    Item("plastic bottle", "capsule", (32, 70), 18, 0.35, 0.06),
    Item("paper cup", "cylinder", (40, 55), 11, 0.5, 0.06),
    Item("takeout bag", "ellipsoid", (75, 60, 35), 25, 0.5, 0.04, roll=0.01),
    Item("syringe", "capsule", (4, 45), 4, 0.35, 0.0, True),
    Item("glass shard", "box", (12, 8, 2), 3, 0.4, 0.0, True),
]
BY_NAME = {i.name: i for i in ITEMS}
