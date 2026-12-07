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

## Experiment results with statistics (2026-12-07, `python -m experiments`)

Each replicate is a random 80% of the work orders plus a fresh robot seed, replayed at the full log's move rate. Mean ± 95% CI.

**Layouts** (20 paired replicates, 8 robots; all differences p < 0.001, paired t and Wilcoxon):

| Metric | Grouped by type | Placed by flow | Change | Flow better in |
|---|---|---|---|---|
| Median move time | 128.8 ± 3.7 s | 95.8 ± 1.9 s | −26% | 20/20 |
| p90 move time | 287.9 ± 19.4 s | 199.7 ± 11.8 s | −31% | 20/20 |
| Distance driven | 107.0 ± 1.2 km | 88.2 ± 0.7 km | −18% | 20/20 |
| Driving time waiting | 17.7 ± 0.2% | 23.4 ± 0.3% | +32% | 0/20 |
| Waiting in 10 worst zones | 77.5 ± 0.5% | 85.9 ± 0.3% | +11% | – |

The worst zone is the same in 20/20 replicates for each layout.

**Fleet size:** placed by flow, 7 robots (116 s median) beat grouped by type with 8 (130 s), so the better layout is worth about one robot. Grouped by type with 5 robots can't keep up (only 93% of moves delivered, median 19 min).

**Localization noise** (every replicate): at 0.3 m, 9.5–9.8 of the top-10 bottleneck zones match the true ones and the worst zone matches 100% of the time; at 1.0 m, 8/10 and still 100%. Distance driven reads 0–4% high at 0.3 m and 15–27% high at 1.0 m.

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
- [x] Statistics: 20 paired replicates per layout, confidence intervals, significance tests; fleet-size sweep; noise across replicates.
- [ ] Add a related-work source on movement/process graphs.
- [x] Pick the foundational paper and present it.
- [x] Set up a standalone git repo for the project.
- [ ] Push it to GitHub and give the instructor access.
- [ ] Report (KDD format, 4–8 pages) and final presentation video.
