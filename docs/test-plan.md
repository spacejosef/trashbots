# Test plan

Each step decides whether the next one is worth doing.

| Step | What to do | Go on if |
|---|---|---|
| 1. Pickup by hand | Push only the reel and scoop over 24 clean pieces on a real sidewalk, 10 times | It gets at least half |
| 2. Raised slabs | Drive over shims of 3, 6, 9 and 13 mm | It clears 6 mm every time |
| 3. Jams | Cans, bottles, string and bags, 20 tries each | It frees itself 9 times in 10 |
| 4. Hazards | Needle-free practice syringes and dulled acrylic chips, never real ones | Same rate as the simulation or better |
| 5. Stopping | Cardboard cutouts at 2, 1 and 0.6 m, day and dusk | It stops every time |
| 6. Battery and rain | One hour loop, then a hose test with the electronics out | One hour, dry box stays dry |
| 7. Private lot | Two whole bots for a week with someone holding the stop button | No unplanned contact, no one had to fetch it |
| 8. City pilot | One block, one station, with written permission | Litter count drops against a similar block |

Have someone qualified review the battery, pinch points and behavior around
children and dogs before step 7.

Record every run: surface, weather, pieces put down, pieces picked up, jams, and
what was missed. Compare with `results/scenes.json` and fix the simulator where
it is wrong.
