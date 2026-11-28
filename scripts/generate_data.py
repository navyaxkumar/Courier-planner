"""Regenerate the sample datasets (deterministic)."""
import csv
import json
import math
import random
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent / "data"

SMALL_NODES = [
    ("D", "Depot", 0.0, 0.0), ("A", "Market", 1.8, 1.2), ("B", "Library", 3.6, 0.4),
    ("C", "Hospital", 5.4, 1.6), ("E", "College", 1.0, 3.2), ("F", "Mall", 3.2, 2.8),
    ("G", "Station", 5.0, 3.8), ("H", "Park", 2.2, 5.0), ("I", "Tech Hub", 4.2, 5.4),
    ("J", "Stadium", 6.4, 5.0),
]
SMALL_EDGES = [
    ("D", "A", 2.4), ("D", "B", 4.0), ("D", "E", 3.6), ("A", "B", 2.2), ("A", "E", 2.3),
    ("A", "F", 2.3), ("B", "C", 2.4), ("B", "F", 2.6), ("C", "F", 2.7), ("C", "G", 2.5),
    ("E", "F", 2.4), ("E", "H", 2.4), ("F", "G", 2.2), ("F", "H", 2.6), ("F", "I", 3.0),
    ("G", "I", 2.0), ("G", "J", 2.0), ("H", "I", 2.2), ("I", "J", 2.5),
]
# id, destination, kg, priority, deadline, value
SMALL_PARCELS = [
    ("P01", "C", 3, 1, "09:45", 2500), ("P02", "H", 2, 2, "11:00", 900),
    ("P03", "F", 5, 3, "15:00", 1200), ("P04", "J", 4, 2, "10:45", 3000),
    ("P05", "A", 1, 3, "13:00", 300), ("P06", "G", 6, 3, "17:00", 800),
    ("P07", "E", 2, 1, "10:15", 1500), ("P08", "I", 3, 2, "12:00", 2000),
    ("P09", "B", 4, 3, "14:00", 600), ("P10", "C", 1, 1, "10:30", 700),
    ("P11", "H", 7, 2, "13:30", 1800), ("P12", "A", 2, 2, "10:00", 400),
]


def write(folder: Path, nodes, edges, parcels) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    graph = {"depot": "D",
             "nodes": [{"id": i, "name": n, "x": x, "y": y} for i, n, x, y in nodes],
             "edges": [list(e) for e in edges]}
    (folder / "graph.json").write_text(json.dumps(graph, indent=1) + "\n")
    with open(folder / "parcels.csv", "w", newline="") as handle:
        writer = csv.writer(handle, lineterminator="\n")
        writer.writerow(["parcel_id", "destination", "weight_kg", "priority", "deadline", "value"])
        writer.writerows(parcels)


def random_city(node_count: int, parcel_count: int, seed: int):
    """Connected road network: each node links to its 3 nearest, plus a spanning chain."""
    rng = random.Random(seed)
    side = math.sqrt(node_count) * 1.2
    points = [(side / 2, side / 2)] + [
        (round(rng.uniform(0, side), 2), round(rng.uniform(0, side), 2))
        for _ in range(node_count - 1)]
    ids = ["D"] + [f"N{i:03d}" for i in range(1, node_count)]
    nodes = [(ids[i], "Depot" if i == 0 else f"Point {i}", round(x, 2), round(y, 2))
             for i, (x, y) in enumerate(points)]
    pairs = set()
    for i in range(node_count):
        near = sorted(range(node_count), key=lambda j: math.dist(points[i], points[j]))[1:4]
        pairs.update(tuple(sorted((i, j))) for j in near)
        if i:  # link to the closest earlier node, which guarantees connectivity
            j = min(range(i), key=lambda j: math.dist(points[i], points[j]))
            pairs.add((j, i))
    edges = [(ids[i], ids[j],
              round(max(0.1, math.dist(points[i], points[j]) * rng.uniform(1.05, 1.35)), 2))
             for i, j in sorted(pairs)]
    parcels = []
    for k in range(1, parcel_count + 1):
        priority = rng.choices([1, 2, 3], weights=[2, 3, 5])[0]
        low, high = {1: (600, 780), 2: (660, 960), 3: (780, 1140)}[priority]
        deadline = rng.randrange(low, high + 1, 15)
        parcels.append((f"P{k:03d}", rng.choice(ids[1:]), rng.randint(1, 16) / 2, priority,
                        f"{deadline // 60:02d}:{deadline % 60:02d}", rng.randrange(100, 5001, 50)))
    return nodes, edges, parcels


if __name__ == "__main__":
    write(ROOT / "small", SMALL_NODES, SMALL_EDGES, SMALL_PARCELS)
    write(ROOT / "medium", *random_city(40, 50, seed=11))
    write(ROOT / "large", *random_city(200, 250, seed=23))
    print("datasets written to", ROOT)
