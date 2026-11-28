# Phase 1: Courier Problem Design and Planning

## Problem statement
A courier starts at one depot with a vehicle of limited weight capacity. Many
parcels are waiting, each with a destination, weight, priority class, deadline
and declared value. For **one trip**, the system must decide:

1. which parcels are most important,
2. which subset to carry without exceeding capacity,
3. in what order to visit their destinations and by which roads,
4. in what order to load the box.

## Assumptions
- The road network is undirected, with positive distances in km.
- The trip starts at 09:00 at the depot and ends back at the depot.
- Average speed (25 km/h) and time per stop (3 min) are constant and configurable.
- Only weight limits the vehicle. Parcels cannot be split.
- All datasets are synthetic.

## Parcel attributes (`parcels.csv`)
| Field | Type | Meaning |
|---|---|---|
| parcel_id | text, unique | identifier |
| destination | node id | delivery point in the graph |
| weight_kg | number > 0 | stored internally as integer grams |
| priority | 1, 2, 3 | urgent, express, standard |
| deadline | HH:MM | latest arrival time, same day |
| value | integer >= 0 | declared value in rupees |

## Graph format (`graph.json`)
```json
{
  "depot": "D",
  "nodes": [{"id": "D", "name": "Depot", "x": 0, "y": 0},
            {"id": "A", "name": "Market", "x": 1.8, "y": 1.2}],
  "edges": [["D", "A", 2.4]]
}
```
Stored as an adjacency list `adj[u][v] = km`. Coordinates are used only for
drawing; every distance comes from the edge list.

## How the parts work together
```mermaid
flowchart TD
  P[parcels.csv] --> S[1. Merge sort by priority, deadline, value]
  G[graph.json] --> F[2. Feasibility filter: reachable and within capacity]
  S --> F
  F --> K[3. 0/1 knapsack DP: choose parcels for this trip]
  K --> J[4. Dijkstra from depot and every chosen stop]
  J --> N[5. Nearest-neighbour tour]
  N --> O[6. 2-opt improvement]
  O --> L[7. Deadline-aware local search]
  L --> B[8. LIFO loading order]
  B --> R[Report, JSON, DP table, maps]
```

## Scoring rule used by the knapsack
`score = priority points + urgency + value // 100`

- priority points: urgent 100, express 60, standard 30
- urgency: `max(0, 480 - minutes from 09:00 to deadline) // 10`
- value: one point per Rs 100

The weights are a design choice, not a law. A high-value standard parcel can
outrank a low-value express one. Change `parcel_score` to alter the policy.

## Algorithm selection
| Task | Chosen | Complexity | Why | Compared with |
|---|---|---|---|---|
| Prioritise | Merge sort | O(n log n) | worst-case guarantee, stable | quick, heap, insertion |
| Select parcels | 0/1 knapsack DP | O(nW) | exact optimum, item list by back-tracking | greedy, 1-D DP, brute force |
| Shortest path | Dijkstra with binary heap | O((V+E) log V) | positive weights, sparse graph | array Dijkstra, Floyd-Warshall |
| Tour | Nearest neighbour | O(k^2) | fast approximation, as required | Held-Karp (exact) |
| Improve tour | 2-opt | O(k^2) per pass | removes wasteful segments | none |
| Deadlines | Relocate/reverse local search | O(k^3) or more per round | nearest neighbour ignores time | distance-only routes |

n = parcels, W = capacity in weight units, V/E = nodes/roads, k = delivery stops.

**About approximation guarantees.** The greedy knapsack (with the best-single-item
fallback) always reaches at least half the optimal score. Nearest neighbour has no
constant-factor guarantee, so the program reports a minimum-spanning-tree lower
bound: `route / MST` is an upper limit on how far the route is from optimal.

**What sorting contributes.** The optimal knapsack score does not depend on input
order. Sorting gives the dispatcher a priority queue, orders the deferred list,
fixes the DP row order and makes tie-breaking predictable.
