# Run data format

The knowledge graph (`kg/`) reads one **run folder**. The simulator (`sim/`) writes this format, and real AMR fleet logs can be exported to it, so the graph and its analysis work the same on simulated and real data.

A run folder holds three files.

## `layout.json`: the floor

| Field | Meaning |
|---|---|
| `height`, `width` | Floor size in grid cells |
| `cell_size_m` | Metres per cell (1.0 in the simulator) |
| `grid` | `height` strings of `width` characters: `.` = floor robots can drive on, anything else = blocked (machine, wall, rack) |
| `sites` | Every place parts are picked up or dropped off (see below) |
| `parking` | `[row, col]` cells where robots park when idle |

Each site:

| Field | Meaning |
|---|---|
| `name` | Full name, e.g. `Machine 4 - Turning & Milling` |
| `code` | Short label, e.g. `M4` |
| `kind` | Process type, e.g. `Grinding`, `Quality Check`, `Store`, `Shipping` |
| `r0`, `c0`, `h`, `w` | Footprint: top-left cell and size in cells |
| `dock_in`, `dock_out` | `[row, col]` floor cells where robots drop parts off and pick them up |

Row 0 is the top of the floor; `x = (col + 0.5) × cell_size_m`, `y = (row + 0.5) × cell_size_m`.

## `positions.csv`: where every robot was

One row per robot per sample (1 s in the simulator; the US-AMR FMS logs every 0.5 s).

| Column | Meaning |
|---|---|
| `step` | Sample number (seconds since start in the simulator) |
| `robot_id` | e.g. `R-001` |
| `row`, `col` | Grid cell |
| `x_m`, `y_m` | Position in metres |
| `state` | `idle`, `to_pick`, `loading`, `to_drop`, `unloading`, `to_home` |
| `task_id` | The move the robot is working on, or empty |
| `waiting` | `True` if the robot wanted to move but was blocked |
| `x_obs`, `y_obs` | Optional: position as the robot measured it, with localization error |

## `tasks.csv`: every move

| Column | Meaning |
|---|---|
| `task_id` | Matches `positions.task_id` |
| `case` | Work order (or customer order in a warehouse) |
| `part` | Part type (or SKU) |
| `from`, `to` | Site names |
| `created_step` | When the parts were ready to move |
| `assigned_step`, `picked_step`, `completed_step` | When a robot took the move, loaded, and delivered |
| `robot_id` | Robot that carried it |

## Mapping real US-AMR data

| This format | US-AMR source |
|---|---|
| `positions.csv` | FMS `robot_positions` (`x_mm`, `y_mm` ÷ 1000; `order_id` → `task_id`); waiting from `robot_events` or speed ≈ 0 while driving |
| `tasks.csv` | WES `tasks` (`order_id`, `source`, `destination`, `robot_id`, timestamps) |
| `layout.json` | `fms/maps/layout.json` + `locations.json`; grid from `facility-map.png` (0.05 m/px) downsampled to the cell size |
