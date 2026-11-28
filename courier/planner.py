"""The pipeline: sort -> filter -> knapsack -> Dijkstra -> TSP -> schedule -> pack."""
from __future__ import annotations

import time
from contextlib import contextmanager
from dataclasses import dataclass, field

from . import knapsack, routing, schedule, sorting
from .graph import INF, Graph, dijkstra, reconstruct_path
from .models import Parcel

MAX_DEADLINE_STOPS = 60  # local search is O(k^3) per round


@dataclass
class RouteOption:
    name: str
    order: list[str]
    distance_km: float
    late_parcels: int
    weighted_late_min: float


@dataclass
class Plan:
    depot: str
    capacity_g: int
    speed_kmph: float
    service_min: float
    prioritised: list[Parcel]
    rejected: list[tuple[Parcel, str]]
    selection: knapsack.Selection
    greedy: knapsack.Selection
    deferred: list[Parcel]
    stops: list[str]
    dist: dict[str, dict[str, float]]
    paths: dict[str, dict[str, str]]
    routes: dict[str, RouteOption]
    chosen_route: str
    legs: list[tuple[list[str], float]]
    full_path: list[str]
    arrivals: dict[str, float]
    load_order: list[Parcel]
    mst_bound_km: float
    timings_ms: dict[str, float] = field(default_factory=dict)

    @property
    def route(self) -> RouteOption:
        return self.routes[self.chosen_route]


@contextmanager
def timed(store: dict, name: str):
    start = time.perf_counter()
    yield
    store[name] = (time.perf_counter() - start) * 1000


def build_plan(graph: Graph, depot: str, parcels: list[Parcel], capacity_kg: float = 15,
               speed_kmph: float = 25, service_min: float = 3,
               mode: str = "deadline") -> Plan:
    if not (0 < capacity_kg < INF):
        raise ValueError("capacity must be a positive number")
    if not (0 < speed_kmph < INF) or not (0 <= service_min < INF):
        raise ValueError("speed must be positive and service time non-negative")
    if mode not in ("deadline", "distance"):
        raise ValueError("mode must be 'deadline' or 'distance'")
    capacity_g = round(capacity_kg * 1000)
    timings: dict[str, float] = {}

    with timed(timings, "1. sorting"):
        prioritised = sorting.merge_sort(parcels, key=sorting.parcel_key)

    with timed(timings, "2. feasibility check"):
        from_depot, _ = dijkstra(graph, depot)
        eligible, rejected = [], []
        for p in prioritised:
            if p.destination not in graph.adj:
                rejected.append((p, "unknown destination"))
            elif from_depot[p.destination] == INF:
                rejected.append((p, "no road from depot"))
            elif p.weight_g > capacity_g:
                rejected.append((p, "heavier than vehicle capacity"))
            else:
                eligible.append(p)

    with timed(timings, "3. knapsack DP"):
        selection = knapsack.knapsack_dp(eligible, capacity_g)
    with timed(timings, "3b. knapsack greedy"):
        greedy = knapsack.knapsack_greedy(eligible, capacity_g)

    chosen_ids = {p.parcel_id for p in selection.chosen}
    deferred = [p for p in eligible if p.parcel_id not in chosen_ids]
    stops = sorted({p.destination for p in selection.chosen} - {depot})

    with timed(timings, "4. Dijkstra (all stops)"):
        dist, paths = {}, {}
        for node in [depot, *stops]:
            dist[node], paths[node] = dijkstra(graph, node)

    orders: dict[str, list[str]] = {}
    with timed(timings, "5. nearest neighbour"):
        orders["nearest_neighbour"] = routing.nearest_neighbour(stops, depot, dist)
    with timed(timings, "6. 2-opt"):
        orders["two_opt"] = routing.two_opt(orders["nearest_neighbour"], depot, dist)
    if len(stops) <= 12:
        with timed(timings, "7. Held-Karp (exact)"):
            orders["exact_shortest"] = routing.held_karp(stops, depot, dist)
    if len(stops) <= MAX_DEADLINE_STOPS:
        with timed(timings, "8. deadline-aware search"):
            orders["deadline_aware"] = schedule.deadline_aware_route(
                orders["two_opt"], depot, dist, selection.chosen, speed_kmph, service_min)

    routes = {}
    for name, order in orders.items():
        count, penalty = schedule.lateness(order, depot, dist, selection.chosen,
                                           speed_kmph, service_min)
        routes[name] = RouteOption(name, order, routing.tour_length(order, depot, dist),
                                   count, penalty)

    if mode == "deadline" and "deadline_aware" in routes:
        chosen_route = "deadline_aware"
    else:
        chosen_route = min((n for n in routes if n != "deadline_aware"),
                           key=lambda n: routes[n].distance_km)
    order = routes[chosen_route].order

    legs, full_path = [], [depot]
    sequence = [depot, *order, depot] if order else [depot]
    for a, b in zip(sequence, sequence[1:]):
        leg = reconstruct_path(paths[a], a, b)
        legs.append((leg, dist[a][b]))
        full_path.extend(leg[1:])

    arrivals = schedule.arrival_times(order, depot, dist, speed_kmph, service_min)
    position = {stop: i for i, stop in enumerate([depot, *order])}
    # Last-in, first-out: the final delivery goes into the box first (bottom).
    # Within one stop, heavier parcels go in first.
    load_order = sorted(selection.chosen,
                        key=lambda p: (-position[p.destination], -p.weight_g, p.parcel_id))

    return Plan(depot, capacity_g, speed_kmph, service_min, prioritised, rejected,
                selection, greedy, deferred, stops, dist, paths, routes, chosen_route,
                legs, full_path, arrivals, load_order,
                routing.mst_lower_bound(stops, depot, dist), timings)
