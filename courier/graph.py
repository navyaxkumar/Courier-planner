"""Weighted undirected road graph and shortest-path algorithms."""
from __future__ import annotations

import heapq
import math

INF = math.inf


class Graph:
    """Adjacency-list graph: adj[u][v] = road length in km."""

    def __init__(self) -> None:
        self.adj: dict[str, dict[str, float]] = {}
        self.names: dict[str, str] = {}
        self.pos: dict[str, tuple[float, float]] = {}

    def add_node(self, node: str, name: str = "", x: float = 0.0, y: float = 0.0) -> None:
        if node in self.adj:
            raise ValueError(f"duplicate node '{node}'")
        self.adj[node] = {}
        self.names[node] = name or node
        self.pos[node] = (x, y)

    def add_edge(self, u: str, v: str, distance: float) -> None:
        if u not in self.adj or v not in self.adj:
            raise ValueError(f"edge {u}-{v} uses an unknown node")
        if u == v:
            raise ValueError(f"self-loop on '{u}'")
        if not (distance > 0 and math.isfinite(distance)):
            raise ValueError(f"edge {u}-{v}: distance must be positive (Dijkstra requirement)")
        # Keep the shortest road when the same pair is listed twice.
        best = min(distance, self.adj[u].get(v, INF))
        self.adj[u][v] = best
        self.adj[v][u] = best

    @property
    def node_count(self) -> int:
        return len(self.adj)

    @property
    def edge_count(self) -> int:
        return sum(len(n) for n in self.adj.values()) // 2


def dijkstra(graph: Graph, source: str) -> tuple[dict[str, float], dict[str, str]]:
    """Binary-heap Dijkstra, O((V + E) log V). Returns (distance, parent)."""
    dist = {node: INF for node in graph.adj}
    parent: dict[str, str] = {}
    dist[source] = 0.0
    heap = [(0.0, source)]
    while heap:
        d, u = heapq.heappop(heap)
        if d > dist[u]:
            continue  # stale heap entry
        for v, w in graph.adj[u].items():
            candidate = d + w
            if candidate < dist[v]:
                dist[v] = candidate
                parent[v] = u
                heapq.heappush(heap, (candidate, v))
    return dist, parent


def dijkstra_array(graph: Graph, source: str) -> tuple[dict[str, float], dict[str, str]]:
    """Textbook O(V^2) Dijkstra without a heap. Used only for comparison."""
    dist = {node: INF for node in graph.adj}
    parent: dict[str, str] = {}
    dist[source] = 0.0
    unvisited = set(graph.adj)
    while unvisited:
        u = min(unvisited, key=dist.__getitem__)
        if dist[u] == INF:
            break
        unvisited.remove(u)
        for v, w in graph.adj[u].items():
            if dist[u] + w < dist[v]:
                dist[v] = dist[u] + w
                parent[v] = u
    return dist, parent


def reconstruct_path(parent: dict[str, str], source: str, target: str) -> list[str]:
    """Node list from source to target; empty if target is unreachable."""
    if source == target:
        return [source]
    if target not in parent:
        return []
    path = [target]
    while path[-1] != source:
        path.append(parent[path[-1]])
    return path[::-1]


def floyd_warshall(graph: Graph) -> dict[str, dict[str, float]]:
    """All-pairs DP, O(V^3). An independent check on Dijkstra."""
    nodes = list(graph.adj)
    d = {u: {v: INF for v in nodes} for u in nodes}
    for u in nodes:
        d[u][u] = 0.0
        for v, w in graph.adj[u].items():
            d[u][v] = w
    for k in nodes:
        dk = d[k]
        for i in nodes:
            di = d[i]
            via = di[k]
            if via == INF:
                continue
            for j in nodes:
                if via + dk[j] < di[j]:
                    di[j] = via + dk[j]
    return d
