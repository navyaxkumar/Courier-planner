# Phase 5: Demonstration script (about 5 minutes)

| Step | Command | What to point out |
|---|---|---|
| 1 | open `data/small/parcels.csv` and `graph.json` | the input design |
| 2 | `python -m courier plan --data data/small --capacity 15 --out outputs/small` | priority order, DP table, selected parcels |
| 3 | open `outputs/small/route_map.png` and `packing_plan.png` | route and last-in, first-out loading |
| 4 | `python -m courier path D J` | one Dijkstra query |
| 5 | `python -m courier plan --capacity 25 --out outputs/run` | selection and route change with capacity |
| 6 | `python -m courier plan --data data/large --capacity 100 --mode distance --out outputs/run`, then the same with `--mode deadline` | shorter route versus fewer late parcels |
| 7 | `python -m unittest -v` | correctness evidence |
| 8 | `python benchmarks/benchmark.py --quick` | runtime comparison |

Note: `--quick` overwrites `outputs/benchmarks/` with the smaller run. Run it
without `--quick` to restore the full results.

## Questions you should be able to answer
**Why 0/1 knapsack and not fractional?** A parcel cannot be split.

**How do you get the chosen parcels from the DP table?** Start at the last row and
full capacity. If the value differs from the row above, that parcel was taken, so
subtract its weight. Move up a row.

**Why is the DP pseudo-polynomial?** Its cost is O(nW), and W grows with the
numeric size of the capacity, not with the number of input digits.

**Why can Dijkstra not use negative edges?** It finalises a node when it is
popped; a later negative edge could still shorten that distance.

**Is nearest neighbour optimal?** No. On the small dataset it gives 22.7 km while
the exact answer is 22.2 km.

**Why can two routes of equal length differ in lateness?** Driving the same loop
in the opposite direction changes every arrival time.

**What is the slowest step on large input?** The deadline-aware search, because it
recomputes the whole schedule for every candidate move.
