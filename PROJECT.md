# Warehouse Robot Movement Knowledge Graph

## Topic selection

> I, Nathan Riddering, choose Project Topic, 2. Spatial Knowledge Graph Builder Path.

## Project idea

I will use spatial data from warehouse maps and movement data from the autonomous mobile robots (AMRs) that move around those warehouses. The goal is to help warehouse managers understand how robots move through their warehouses and find optimizations they can make.

## Data sources

| Source | What it gives the graph |
|---|---|
| Warehouse maps | Entities: zones, aisles, racks, pick/drop stations, chargers, intersections; spatial relations (`within`, `adjacent_to`, `connected_to`) |
| AMR movement data | Robot positions over time; trips between locations; traversal counts, travel times, stops and waits on each edge |

## Open items

- [ ] Confirm the exact format of the warehouse map data (floor plan image, CAD/GeoJSON, node/edge list, grid).
- [ ] Confirm the format of the robot movement logs (fields, sample rate, coordinate frame) and whether both share one coordinate system.
- [ ] Pick the foundational paper (SIGKDD, 100+ citations, or IF > 5 journal).
- [x] Set up a standalone git repo for the project.
- [ ] Push it to GitHub and give the instructor access.
