"""Tour construction over the shortest-path distance matrix (metric closure).

All tours are lists of stop ids WITHOUT the depot; the vehicle starts and ends
at the depot.
"""
from __future__ import annotations

from typing import Mapping, Sequence

Matrix = Mapping[str, Mapping[str, float]]
EPS = 1e-9
HELD_KARP_LIMIT = 15


def tour_length(order: Sequence[str], depot: str, dist: Matrix) -> float:
    if not order:
        return 0.0
    path = [depot, *order, depot]
    return sum(dist[a][b] for a, b in zip(path, path[1:]))


def nearest_neighbour(stops: Sequence[str], depot: str, dist: Matrix) -> list[str]:
    """TSP approximation, O(k^2): always drive to the closest unvisited stop."""
    remaining = set(stops) - {depot}
    order: list[str] = []
    here = depot
    while remaining:
        here = min(remaining, key=lambda s: (dist[here][s], s))
        remaining.remove(here)
        order.append(here)
    return order


def two_opt(order: Sequence[str], depot: str, dist: Matrix) -> list[str]:
    """Reverse segments while that shortens the tour (symmetric distances)."""
    path = [depot, *order, depot]
    improved = True
    while improved:
        improved = False
        for i in range(1, len(path) - 2):
            for j in range(i + 1, len(path) - 1):
                a, b, c, d = path[i - 1], path[i], path[j], path[j + 1]
                if dist[a][c] + dist[b][d] < dist[a][b] + dist[c][d] - EPS:
                    path[i:j + 1] = path[i:j + 1][::-1]
                    improved = True
    return path[1:-1]


def held_karp(stops: Sequence[str], depot: str, dist: Matrix) -> list[str]:
    """Exact TSP by bitmask DP, O(k^2 * 2^k). Only for small k."""
    nodes = sorted(set(stops) - {depot})
    k = len(nodes)
    if k > HELD_KARP_LIMIT:
        raise ValueError(f"Held-Karp is limited to {HELD_KARP_LIMIT} stops")
    if k == 0:
        return []
    inf = float("inf")
    cost = [[inf] * k for _ in range(1 << k)]
    back = [[-1] * k for _ in range(1 << k)]
    for j in range(k):
        cost[1 << j][j] = dist[depot][nodes[j]]
    for mask in range(1, 1 << k):
        for last in range(k):
            base = cost[mask][last]
            if base == inf:
                continue
            row = dist[nodes[last]]
            for nxt in range(k):
                if mask & (1 << nxt):
                    continue
                new_mask = mask | (1 << nxt)
                candidate = base + row[nodes[nxt]]
                if candidate < cost[new_mask][nxt]:
                    cost[new_mask][nxt] = candidate
                    back[new_mask][nxt] = last
    mask = (1 << k) - 1
    last = min(range(k), key=lambda j: cost[mask][j] + dist[nodes[j]][depot])
    order = []
    while last != -1:
        order.append(nodes[last])
        mask, last = mask ^ (1 << last), back[mask][last]
    return order[::-1]


def mst_lower_bound(stops: Sequence[str], depot: str, dist: Matrix) -> float:
    """Prim's MST weight over depot + stops. No closed tour can be shorter."""
    remaining = set(stops) - {depot}
    best = {s: dist[depot][s] for s in remaining}
    total = 0.0
    while remaining:
        node = min(remaining, key=best.__getitem__)
        remaining.remove(node)
        total += best[node]
        for other in remaining:
            if dist[node][other] < best[other]:
                best[other] = dist[node][other]
    return total
