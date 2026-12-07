# Machine Shop AMR Knowledge Graph

## Topic selection

> I, Nathan Riddering, choose Project Topic, 2. Spatial Knowledge Graph Builder Path.

## Project idea

Use spatial data from a factory floor layout and movement data from the autonomous mobile robots (AMRs) that carry parts between machines. The goal is to help plant managers understand how robots move through their facility and find optimizations they can make.

The original idea was warehouses. On 2026-12-02 it moved to **manufacturing**: robots moving parts between machines in a job shop, rather than order picking in a warehouse. This is closer to how US-AMR's pallet-transfer robot is used, and it can be driven by a real public production log.

## Data sources

| Source | What it gives the graph |
|---|---|
| Production log (Levy, 2014; 225 work orders, 31 machines and work stations) | Entities: machines, machine types, part types, work orders. Process relations: `feeds` (weighted by part moves), `processes` (machine → part type), routings |
| Generated shop floor (`sim/factory.py`) | Spatial entities: machine slots, docks, aisles, store, shipping, parking. Spatial relations: `located_at`, `adjacent_to`, `reachable_via` |
| Simulated AMR movement (`sim/`) | Robot positions every second, part-move trips, traffic and waiting per aisle cell and per route |

## First results (simulation only, before the graph is built)

8 robots, log replayed 200× faster than real time (about 11 h of simulated plant time):

| Layout | Part travel over the log | Median move time | p90 move time | Robots parked | Driving time spent waiting |
|---|---|---|---|---|---|
| Grouped by machine type | 57.1 km | 140 s | 288 s | 24% | 18% |
| Placed by part flow | 37.5 km | 98 s | 194 s | 30% | 24% |

The flow layout cuts travel by 34% and move time by about 30%, but robots spend *more* of their driving time waiting, because traffic concentrates around the Quality Check 1 / Packing hub. That is a distance-vs-congestion trade-off, which ties back to the paper's multi-objective point.

## Knowledge graph results (2026-12-07, one run per layout, seed 0)

Graph: 3,304 nodes in 9 types (167 floor zones, 33 sites, 66 docks, 225 work orders, 43 part types, 8 robots, 2,740 moves...) and 15 relation types.

- **Waiting is concentrated:** the 10 worst 3 × 3 m zones hold 80% (by type) / 86% (by flow) of all robot waiting. The worst zone is the aisle in front of QC1 in both layouts.
- **Floor structure only partly predicts traffic:** Spearman correlation between zone betweenness (floor alone) and robot driving time is 0.44 / 0.53, and with waiting 0.24 / 0.40. The movement layer adds what the floor plan alone cannot show.
- **Graph search explains a bottleneck:** in the flow layout, the worst zone's robot time comes mostly from QC1 → M7 (12%), QC1 → PK (9%) and QC1 → SHIP (7%), carrying cable heads and ballnuts.
- **Recommendations agree with the optimizer:** on the by-type layout, the graph's "move closer" list is M4, M5 and M6 to QC1, which is what the flow optimizer did on its own.
- **Robust to localization noise:**

  | Positions | Same top-10 bottleneck zones | Rank agreement (waiting) | Distance driven |
  |---|---|---|---|
  | True | – | – | 90.8 km |
  | 0.3 m noise | 9 / 10 | 0.95 | 94.9 km (+5%) |
  | 1.0 m noise | 8 / 10 | 0.87 | 115.5 km (+27%) |

  Bottleneck detection holds up; distance estimates inflate with noise (would need smoothing on real data).

## Foundational paper (milestone done)

Loganathan, A., & Ahmad, N. S. (2023). A systematic review on recent advances in autonomous mobile robot navigation. *Engineering Science and Technology, an International Journal, 40*, Article 101343. https://doi.org/10.1016/j.jestch.2023.101343

Presentation slides: [docs/paper-presentation.pptx](docs/paper-presentation.pptx)

Takeaways from the presentation that carry into the project:
- **Abstractions are necessary** → the knowledge graph is the abstraction: raw x/y traces become nodes, edges, and traffic weights.
- **Find inspiration in nature** → bio-inspired methods (e.g., ant-colony "pheromone" trails) map onto edge traffic weights built from robot movement.
- **Multi-objective optimization** → recommendations should weigh travel distance, congestion, and robot utilization together.
- **Gap noted in the critique:** the paper is about each robot's *onboard* navigation, while this project is *fleet/plant-level* analysis. The report's Related Work needs a second source on graphs built from movement or process data to cover that side.

## Open items

- [x] Decide on data: Levy (2014) production log + generated shop floor + simulated AMR movement (see README).
- [x] Simulator for both layouts, with tests and a replay page.
- [x] Build the knowledge graph (`networkx`) from the floor, the log, and the movement data.
- [x] Graph analysis: bottleneck zones, hub sites, routes, robot utilization, layout recommendations, zone queries.
- [x] Robustness: rerun the analysis with localization noise (single run).
- [ ] Statistics: 10–20 seeds per layout, confidence intervals, significance test; fleet-size sweep.
- [ ] Add a related-work source on movement/process graphs.
- [x] Pick the foundational paper and present it.
- [x] Set up a standalone git repo for the project.
- [ ] Push it to GitHub and give the instructor access.
- [ ] Report (KDD format, 4–8 pages) and final presentation video.
