# Trash bots

Small, cheap, open source robots that pick up litter on sidewalks and in parks
and carry it to a drop-off station.

![Street Reel](docs/street-reel.png)

**Start here:** open `report/index.html` in a browser. It has the results, 3D
replays of the test runs, the CAD models, the costs and the open problems.

**Status:** simulated only. No robot has been built, and no part has been printed.

> **Safety:** this is an untested design with a spinning pickup, lithium cells and
> loads that may contain needles and glass. The firmware cannot detect people yet
> and keeps the motors off until that code is written. Do not run a bot around the
> public, children or animals. Read the [build guide](docs/build-guide.md) and
> [test plan](docs/test-plan.md) first.

| Design | Mixed litter, worn sidewalk | Mixed litter, bumpy park | Building one | Each at 1,000 |
|---|---|---|---|---|
| Street Reel (the pick) | 69% | 84% with front wheels moved back, 72% without | $115 | $58 |
| Rake | 71% | 58% | $119 | $59 |
| Paddle wheel | 65% | 56% | $114 | $57 |
| Plow (pushes only) | 56% | 15% | $94 | $47 |
| Grabber | not run: works one piece at a time | not run | $143 | $60 |

The $50 goal is met for parts at 1,000 units ($47), but not after import duty and shipping.

## What is here

- `cad/`: parametric models. Ready-made STEP, GLB, STL and DXF files are in `cad/out/`.
- `trashbots/params.py`: every dimension. The CAD and the simulator both read it.
- `trashbots/`, `sim/`: the physics tests and the one-hour patrol simulation.
- `results/`: the raw scores behind the report.
- `bom/`: parts lists with prices, each marked as seen online or estimated.
- `firmware/`: a first sketch for an ESP32-CAM. Never run on hardware.
- `docs/`: [design study](docs/design-study.md), [build guide](docs/build-guide.md), [test plan](docs/test-plan.md).

## Run it yourself

    pip install -r requirements.txt
    python cad/build.py reel          # redraw one bot
    python cad/check_fit.py reel      # look for parts that collide
    python sim/scenes.py 20           # mixed litter lanes, several minutes on 4 cores
    python sim/score.py 60            # one piece at a time, about 7 minutes
    python sim/neighborhood.py        # one-hour patrols
    python bom/build_bom.py           # prices
    python report/export_data.py models && python report/export_data.py replays
    cd report && npm install && python build_report.py

## License

- **CAD:** everything in `cad/`, including the generated files in `cad/out/`, is under
  [CERN-OHL-S v2](cad/LICENSE). You can build, change and sell it, but if you share
  a changed design or products made from it, you must share the design source under
  the same license. This also covers the copies of the 3D models in
  `report/src/models.json` and `report/index.html`. See the [notice](cad/README.md).
- **Everything else**, including `trashbots/params.py`, is under [MIT](LICENSE),
  apart from the third-party material below.

`report/index.html` embeds the Inter and Space Grotesk fonts (SIL Open Font
License 1.1) and three.js (MIT). See [THIRD_PARTY_NOTICES.txt](THIRD_PARTY_NOTICES.txt).
