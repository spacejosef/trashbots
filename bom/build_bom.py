"""Prices every design. Writes bom/<design>.csv, bom/station.csv and results/cost.json.

    python bom/build_bom.py

Each line says where its price came from. "seen" means a price on a page opened on
2026-12-24, listed in SOURCES. "estimate" means nobody has quoted it yet. Sheet and
filament amounts come from the CAD (cad/out/<design>/parts.csv).
"""
import csv
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCES = {
    "cam": "https://www.espboards.dev/blog/esp32-camera-modules-compared/",
    "motor": "https://www.aliexpress.com/w/wholesale-jga25-370-motor.html",
    "driver": "eBay listing 275350192904",
    "range": "eBay listing 294089704191",
    "servo": "eBay listing 315650217080",
    "marpy": "https://raw.githubusercontent.com/LevinTamir/MARPY/main/docs/bom.md",
    "cells": "ufinebattery 18650 price guide",
    "sheet": "Home Depot item 202489118 ($33.10 per 4x8 ft sheet in a 10 pack)",
    "duty": "https://china-electronics.com/shipping/us-customs-duties/",
}
DUTY = 0.25            # China import duty was roughly 17.5 to 35 percent in Feb 2026; middle value
SHEET_M2, SHEET_M2_BULK = 33.10 / 2.97, 5.0
WASTE = 1.25           # offcuts
FILAMENT_KG, FILAMENT_KG_BULK = 13.0, 6.0
PETG, FILL = 1.27, 0.55     # g/cm3; share of the solid volume actually printed

# part: (one-off price, price each at 1,000 bots, one-off source, bulk source, imported)
ITEMS = {
    "ESP32-CAM board, camera, USB base": (11.00, 5.00, "cam", "cam", True),
    "Drive gearmotor with encoder, 12 V": (4.67, 3.48, "motor", "motor", True),
    "Pickup gearmotor with encoder, 12 V": (4.67, 3.48, "motor", "motor", True),
    "MG996R servo": (18.86, 4.50, "servo", None, True),
    "TB6612 motor driver": (3.92, 1.50, "driver", None, True),
    "MPU6050 motion sensor": (2.00, 1.20, "marpy", None, True),
    "VL53L0X distance sensor": (3.80, 1.60, "range", None, True),
    "Pin expander board (the camera uses up the ESP32's pins)": (2.00, 0.70, None, None, True),
    "18650 cell, 2,500 mAh": (3.00, 2.60, "cells", "cells", True),
    "Battery holder and 3-cell protection board": (5.00, 2.00, "marpy", None, True),
    "Step-down converter": (2.00, 0.60, "marpy", None, True),
    "Stop button, switch, fuse": (3.00, 1.50, None, None, True),
    "Clear plastic for lid and hood": (2.00, 1.00, None, None, False),
    "Vinyl for flaps and lip": (2.00, 0.80, None, None, False),
    "Spring wire tines": (4.00, 1.50, None, None, False),
    "8 mm steel rod": (2.00, 1.00, None, None, False),
    "608 bearing": (0.50, 0.20, None, None, True),
    "Round belt": (1.50, 0.50, None, None, True),
    "Camera mast and flag": (3.00, 1.20, None, None, False),
    "Inner tube for tires": (0.50, 0.30, None, None, False),
    "Screws, wire, connectors": (4.00, 2.00, None, None, True),
}
CORE = {"ESP32-CAM board, camera, USB base": 1, "Drive gearmotor with encoder, 12 V": 2, "MPU6050 motion sensor": 1, "Pin expander board (the camera uses up the ESP32's pins)": 1,
        "VL53L0X distance sensor": 1, "18650 cell, 2,500 mAh": 3, "Battery holder and 3-cell protection board": 1, "Step-down converter": 1,
        "Stop button, switch, fuse": 1, "Camera mast and flag": 1, "Inner tube for tires": 1, "Screws, wire, connectors": 1}
SPIN = {**CORE, "TB6612 motor driver": 2, "Pickup gearmotor with encoder, 12 V": 1, "Clear plastic for lid and hood": 1, "Vinyl for flaps and lip": 1,
        "8 mm steel rod": 1, "608 bearing": 2, "Round belt": 1}
USES = {"reel": SPIN, "rake": {**SPIN, "Spring wire tines": 1}, "paddle": SPIN,
        "clam": {**CORE, "TB6612 motor driver": 1, "MG996R servo": 2, "8 mm steel rod": 1},
        "plow": {**CORE, "TB6612 motor driver": 1, "Vinyl for flaps and lip": 1}}
STATION = [("Exterior plywood, 12 mm, about 1 sheet", 1, 45.0), ("Tote with lid", 1, 12.0), ("Posts, screws, paint", 1, 18.0),
           ("Printed tag signs (30) for the route", 1, 15.0), ("Sharps container", 1, 8.0)]
CHARGER, SPARES, SHIP_ONE, SHIP_BULK, BOTS_PER_STATION, GRANT = 4.0, 0.10, 10.0, 2.0, 10, 50000


def amounts(design):
    """Square metres of sheet and kg of filament, from the CAD parts list."""
    m2 = kg = 0.0
    for r in csv.DictReader(open(ROOT / f"cad/out/{design}/parts.csv")):
        cm3 = float(r["volume cm3"]) * int(r["quantity"])
        made = r["how it is made"]
        if made in ("sheet", "bent sheet"):
            m2 += cm3 / 1e6 / .004
        elif made.startswith("print"):
            kg += cm3 * PETG * FILL / 1000
    return m2 * WASTE, kg


def price(design):
    rows = []
    for part, q in USES[design].items():
        one, bulk, s1, s2, imp = ITEMS[part]
        rows.append([part, q, one * q, bulk * q, f"seen: {SOURCES[s1]}" if s1 else "estimate", f"seen: {SOURCES[s2]}" if s2 else "estimate", imp])
    m2, kg = amounts(design)
    rows.append([f"Corrugated plastic sheet, {m2:.2f} m2 with offcuts", 1, m2 * SHEET_M2, m2 * SHEET_M2_BULK, f"seen: {SOURCES['sheet']}", "estimate", False])
    rows.append([f"PETG filament, {kg * 1000:.0f} g", 1, kg * FILAMENT_KG, kg * FILAMENT_KG_BULK, "estimate", "estimate", False])
    d1, d2 = (sum(r[k] for r in rows if r[6]) * DUTY for k in (2, 3))
    parts = [sum(r[k] for r in rows) for k in (2, 3)]
    rows.append(["Import duty on electronics, 25%", 1, d1, d2, f"seen: {SOURCES['duty']} (middle of range)", "same", False])
    rows.append(["Shipping, per bot", 1, SHIP_ONE, SHIP_BULK, "estimate", "estimate", False])
    total = [sum(r[k] for r in rows) for k in (2, 3)]
    with open(ROOT / f"bom/{design}.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["part", "quantity", "cost building one ($)", "cost each at 1,000 ($)", "one-off price from", "1,000 price from"])
        for r in rows:
            w.writerow([r[0], r[1], f"{r[2]:.2f}", f"{r[3]:.2f}", r[4], r[5]])
        w.writerow(["TOTAL", "", f"{total[0]:.2f}", f"{total[1]:.2f}", "", ""])
    seen = sum(r[3] for r in rows if r[5].startswith("seen")) / total[1]
    return {"rows": [[r[0], r[1], round(r[2], 2), round(r[3], 2), r[4], r[5]] for r in rows], "parts_one": parts[0], "parts_bulk": parts[1],
            "one": total[0], "bulk": total[1], "bulk_share_seen": seen, "sheet_m2": m2, "filament_kg": kg}


def main():
    out = {"designs": {d: price(d) for d in USES}, "station": sum(q * c for _, q, c in STATION), "station_rows": STATION}
    with open(ROOT / "bom/station.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["part", "quantity", "cost ($, all estimates)"])
        w.writerows(STATION)
        w.writerow(["TOTAL", "", out["station"]])
    b = out["designs"]["reel"]["bulk"]
    each = b * (1 + SPARES) + CHARGER + out["station"] / BOTS_PER_STATION
    out["grant"] = {"grant": GRANT, "bot": b, "spares": b * SPARES, "charger": CHARGER, "station_share": out["station"] / BOTS_PER_STATION,
                    "all_in": each, "bots": int(GRANT // each), "bots_per_station": BOTS_PER_STATION}
    (ROOT / "results/cost.json").write_text(json.dumps(out, indent=1))
    for d, r in out["designs"].items():
        print(f"{d:7s} one ${r['one']:.0f} (parts ${r['parts_one']:.0f})   at 1,000 ${r['bulk']:.0f} (parts ${r['parts_bulk']:.0f})  sheet {r['sheet_m2']:.2f} m2  filament {r['filament_kg']*1000:.0f} g  priced lines seen {r['bulk_share_seen']:.0%}")
    print("station", out["station"], out["grant"])


if __name__ == "__main__":
    main()
