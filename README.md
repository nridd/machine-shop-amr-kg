# Machine Shop AMR Knowledge Graph

Data mining course project (Topic 2: Spatial Knowledge Graph Builder Path).

This project turns a machine-shop floor layout and autonomous mobile robot (AMR) movement data into a knowledge graph with `networkx`. The graph shows how robots carry parts between machines and points to optimizations a plant manager could make, such as where to put machines and where robots get stuck.

- [PROJECT.md](PROJECT.md): topic choice, project idea, foundational paper, open items
- [ASSIGNMENT.md](ASSIGNMENT.md): full assignment brief and deadlines

## Where the data comes from

Real factory robot logs are not public, so robot movement is **simulated** by [`sim/`](sim/). It is driven by a **real production log**:

- **Production log** (Levy, 2014): 225 work orders and 4,543 work sessions across 31 machines and work stations (turning and milling centres, grinders, lapping, laser marking, wire cutting, an oven, quality checks, packing) from January to March 2012.
- Each time a work order finishes on one resource and starts on another, its parts have to be carried. That gives **2,740 part moves**, including moves out of the raw material store and into shipping, each with the real time the parts were ready.
- **Shop floor:** the plant's floor plan is not public, so [`sim/factory.py`](sim/factory.py) generates one: rows of 4 × 3 m machine slots facing 3 m aisles, the raw material store on the left wall, shipping on the right wall, and robot parking along the bottom. Machines are placed in one of two ways:
  - `functional`: grouped by process type (the classic job-shop layout).
  - `flow`: placed to cut total part travel, using the move counts from the log.

The simulator replays the moves faster than real time (`--speedup`, default 200×) to stand in for a busier plant. Each step is 1 s. A robot drives to the source machine's out dock, loads, carries the parts to the next machine's in dock, unloads, and parks. Robots only move into empty cells, so traffic shows up as waiting. Optional Gaussian position noise (`--noise-std`) stands in for a real robot's localization (SLAM) error.

Each run writes:

| File | Contents |
|---|---|
| `positions.csv` | One row per robot per second: `row`, `col`, `x_m`, `y_m`, `state`, `task_id`, `waiting` (+ `x_obs`, `y_obs` with noise) |
| `tasks.csv` | One row per part move: work order, part, from/to resource, when the parts were ready (log time and sim step), assigned/picked/delivered steps, robot |
| `flows.csv` | Number of part moves between each pair of resources |
| `layout.json` | The floor grid, every machine's position, kind and docks, and robot parking |
| `run_config.json` | The exact command-line settings |

## Reproducing the results

1. Download `data.zip` from the dataset page (https://doi.org/10.4121/uuid:68726926-5ac5-4fab-b873-ee76ea412399) and put `Production_Data.csv` in `data/raw/`.
2. Install and test:

   ```bash
   pip install -r requirements.txt
   python -m pytest tests
   ```

3. Simulate both layouts and build the side-by-side replay page:

   ```bash
   python -m sim --layout functional --out data/sim/functional
   python -m sim --layout flow --out data/sim/flow
   python -m sim.replay data/sim/functional data/sim/flow --labels "Grouped by machine type" "Placed by part flow" --out data/sim/replay.html
   ```

`python -m sim --help` lists every option (fleet size, replay speed, noise, seed).

4. Build and analyze the knowledge graph for each run:

   ```bash
   python -m kg data/sim/functional --out data/kg/functional
   python -m kg data/sim/flow --out data/kg/flow
   ```

   For the localization-noise test, simulate with `--noise-std 0.3` and add `--observed` to the `kg` command.

5. Run the repeated experiments with statistics (about a minute on 8 cores):

   ```bash
   python -m experiments --out data/experiments
   ```

   This runs 20 paired replicates per layout (each a random 80% of the work orders with a fresh robot seed, at the same move rate), a fleet-size sweep (5–12 robots), and the localization-noise test on every replicate. It writes `results.md` (tables with 95% confidence intervals, paired t-tests and Wilcoxon signed-rank tests), the per-run CSVs, and two charts.

## The knowledge graph

[`kg/`](kg/) turns a run folder ([format](docs/data-format.md)) into one `networkx` graph with three layers:

- **Spatial:** 3 × 3 m floor zones (`adjacent_to`), sites (machines, store, shipping) and their types, docks and parking (`located_in`), and sites within 12 m of aisle distance (`near`).
- **Process:** work orders, part types, routings (`visits`), part flow between sites (`feeds`), and what each site works on (`processes`).
- **Movement:** robots, one node per part move (`picks_up_at`, `delivers_to`, `carried_by`, `part_of`), the zones each move drove through (`passes_through`), plus robot crossings and waiting time on every zone.

Each run writes `graph.graphml` (opens in Gephi, Neo4j or networkx), `nodes.csv` and `edges.csv`, analysis tables (bottleneck zones, hub sites, routes, machine pairs worth moving closer, robots, and what uses the worst zone), three figures, and `findings.md`.

The input format is documented so real AMR fleet logs, for example from a fleet management system's position history, can replace the simulated runs.

## Data sources

- **Production log:** Dafna Levy (2014): Production Analysis with Process Mining Technology. Version 1. 4TU.ResearchData. dataset. https://doi.org/10.4121/uuid:68726926-5ac5-4fab-b873-ee76ea412399. Used under the 4TU.ResearchData General Terms of Use (non-commercial use, with attribution to the creator). Worker IDs in the log are not used.
