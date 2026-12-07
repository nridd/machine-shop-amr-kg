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
- [ ] Build the knowledge graph (`networkx`) from the floor, the log, and the movement data.
- [ ] Graph analysis: bottleneck aisles and machines, busiest routes, robot utilization, layout recommendations.
- [ ] Robustness: rerun the analysis with localization noise (`--noise-std`).
- [ ] Add a related-work source on movement/process graphs.
- [x] Pick the foundational paper and present it.
- [x] Set up a standalone git repo for the project.
- [ ] Push it to GitHub and give the instructor access.
- [ ] Report (KDD format, 4–8 pages) and final presentation video.
