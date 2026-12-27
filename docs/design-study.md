# Design study

## The question

What is the cheapest robot that picks up everyday sidewalk and park litter,
including needles and glass, and empties itself?

## What was compared

| Design | Idea | Result |
|---|---|---|
| Street Reel | Two wide flaps on open arms push litter up a curved scoop | Best overall |
| Rake | Spring wires on a pipe | Ties on sidewalk, weaker in parks |
| Paddle wheel | Broad paddles on a pipe | Jams on bottles and cups |
| Grabber | Two jaws on an arm | Accurate and slow, needs good aim |
| Plow | Pushes litter into a pile | Cheapest, loses pieces on rough ground |

A vacuum was ruled out early. A published comparison of six pickup heads
(arXiv 2601.11876) got 40% with suction and 82.5% with its best rake.

## How the tests work

- **Mixed lanes** (`sim/scenes.py`): 24 pieces over 3 m, 20 lanes per design and
  surface. This is the score to trust. Jams, spills and pile-ups all count.
- **Single pieces** (`sim/score.py`): 12 kinds of litter, 60 tries each.
- **Station** (`sim/scenes.py`): 20 full bins dropped into the tray.
- **Patrol** (`sim/neighborhood.py`): one bot for one hour, using the mixed-lane
  pickup rates.

Tuning used different random seeds from the final scores.

## What changed along the way

1. Four stubby paddles jammed on cans. Opening the middle fixed most of it.
2. A stiff scoop left gaps on lumpy ground. Ten separate fingers follow it.
3. The scoop caught on 3 mm slab edges. Front wheels beside it lift it over:
   24% to 69% on worn sidewalk. It costs about 12 points in parks, so park bots
   keep the old wheel position.
4. The first station tray was too short and litter rolled past it. It is now
   longer, with side boards, and the latch pin moved to one side.

## Known weak spots

- Flat wrappers and crushed cans on perfectly smooth ground are often pushed along.
- About 9 jams or stops per 3 m of heavy litter on sidewalk.
- Needles: 55% to 60% in mixed litter. Glass: 55% to 70%.
- Slabs were tested to 6 mm. San Jose allows up to 13 mm before a repair is required.
- The litter mix is an assumption guided by the Keep America Beautiful counts.
- Not simulated: rain, mud, grass, string, soft bags, people, dogs, theft.

Sources are in [sources.txt](sources.txt).
