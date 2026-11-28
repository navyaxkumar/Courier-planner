"""Measure runtime and solution quality of every major step.

    python benchmarks/benchmark.py            full run (about a minute)
    python benchmarks/benchmark.py --quick    smaller sizes, fewer repeats

Writes CSV files and PNG charts to outputs/benchmarks/.
"""
from __future__ import annotations

import argparse
import csv
import platform
import random
import statistics
import sys
import time
import tracemalloc
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]

from courier import knapsack, routing, sorting  # noqa: E402
from courier.graph import Graph, dijkstra, dijkstra_array, floyd_warshall  # noqa: E402
from courier.models import Parcel, load_graph, load_parcels  # noqa: E402
from courier.planner import build_plan  # noqa: E402
from generate_data import random_city  # noqa: E402

OUT = ROOT / "outputs" / "benchmarks"
COLORS = ["#257de0", "#f47230", "#00b894", "#f2a600"]
MARKERS = ["o", "s", "^", "D"]


def measure(fn, repeats: int) -> float:
    """Median wall-clock milliseconds."""
    samples = []
    for _ in range(repeats):
        start = time.perf_counter()
        fn()
        samples.append((time.perf_counter() - start) * 1000)
    return statistics.median(samples)


def make_parcels(n: int, rng: random.Random) -> list[Parcel]:
    return [Parcel(f"B{i:06d}", "A", rng.randint(1, 16) * 500, rng.randint(1, 3),
                   rng.randrange(600, 1140, 15), rng.randrange(100, 5001, 50)) for i in range(n)]


def make_graph(n: int, seed: int = 5) -> Graph:
    nodes, edges, _ = random_city(n, 0, seed)
    graph = Graph()
    for node, name, x, y in nodes:
        graph.add_node(node, name, x, y)
    for u, v, w in edges:
        graph.add_edge(u, v, w)
    return graph


def save_csv(name: str, header: list[str], rows: list[list]) -> None:
    with open(OUT / name, "w", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(header)
        writer.writerows([[round(v, 5) if isinstance(v, float) else v for v in r] for r in rows])


def line_chart(plt, name, title, xlabel, x, series, ylabel="median runtime (ms), log scale", logx=False):
    fig, ax = plt.subplots(figsize=(8, 4.8), dpi=160)
    for i, (label, values) in enumerate(series.items()):
        points = [(a, b) for a, b in zip(x, values) if b is not None]
        ax.plot(*zip(*points), label=label, color=COLORS[i], marker=MARKERS[i], lw=2, ms=6)
    ax.set_yscale("log")
    if logx:
        ax.set_xscale("log")
        ax.set_xticks(x, [f"{v:,}" for v in x])
        ax.minorticks_off()
    ax.set_title(title, loc="left", fontsize=12, color="#191919")
    ax.set_xlabel(xlabel, color="#666666")
    ax.set_ylabel(ylabel, color="#666666")
    ax.grid(axis="y", color="#e8e8e8", lw=0.8)
    ax.tick_params(colors="#666666", labelsize=9, which="both")
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    if len(series) > 1:
        ax.legend(frameon=False, fontsize=9)
    fig.tight_layout()
    fig.savefig(OUT / name, facecolor="white")
    plt.close(fig)


def bench_sorting(quick, repeats):
    sizes = [100, 500, 1000, 2000, 5000] if quick else [100, 500, 1000, 2000, 5000, 20000, 50000]
    rng = random.Random(1)
    rows = []
    for n in sizes:
        data = make_parcels(n, rng)
        row = [n]
        for name, sort in sorting.ALGORITHMS.items():
            if name == "insertion" and n > 5000:
                row.append(None)
                continue
            row.append(measure(lambda: sort(data, key=sorting.parcel_key), repeats))
        row.append(measure(lambda: sorted(data, key=sorting.parcel_key), repeats))
        rows.append(row)
    return ["n", *(f"{a}_ms" for a in sorting.ALGORITHMS), "builtin_ms"], rows


def bench_knapsack(quick, repeats):
    sizes = [25, 50, 100, 200] if quick else [25, 50, 100, 200, 400, 800]
    rng = random.Random(2)
    rows = []
    for n in sizes:
        parcels = make_parcels(n, rng)
        capacity = 100_000
        dp = knapsack.knapsack_dp(parcels, capacity)
        greedy = knapsack.knapsack_greedy(parcels, capacity)

        def peak_kb(fn):
            tracemalloc.start()
            fn()
            peak = tracemalloc.get_traced_memory()[1] / 1024
            tracemalloc.stop()
            return peak

        rows.append([
            n, dp.capacity_units,
            measure(lambda: knapsack.knapsack_dp(parcels, capacity), repeats),
            measure(lambda: knapsack.knapsack_value_only(parcels, capacity), repeats),
            measure(lambda: knapsack.knapsack_greedy(parcels, capacity), repeats),
            peak_kb(lambda: knapsack.knapsack_dp(parcels, capacity)),
            peak_kb(lambda: knapsack.knapsack_value_only(parcels, capacity)),
            dp.score, greedy.score, 100 * greedy.score / dp.score])
    return ["n", "capacity_units", "dp_table_ms", "dp_1d_ms", "greedy_ms", "dp_table_peak_kb",
            "dp_1d_peak_kb", "dp_score", "greedy_score", "greedy_pct_of_optimum"], rows


def bench_shortest_path(quick, repeats):
    sizes = [50, 100, 200, 400] if quick else [50, 100, 200, 400, 800, 1600]
    rows = []
    for n in sizes:
        graph = make_graph(n)
        row = [n, graph.edge_count,
               measure(lambda: dijkstra(graph, "D"), repeats),
               measure(lambda: dijkstra_array(graph, "D"), repeats)]
        row.append(measure(lambda: floyd_warshall(graph), 1) if n <= 200 else None)
        rows.append(row)
    return ["nodes", "edges", "dijkstra_heap_ms", "dijkstra_array_ms", "floyd_warshall_ms"], rows


def bench_tsp(quick, repeats):
    sizes = [5, 8, 10, 12] if quick else [5, 8, 10, 12, 14, 15]
    graph = make_graph(80, seed=9)
    dist = {node: dijkstra(graph, node)[0] for node in graph.adj}
    others = [n for n in graph.adj if n != "D"]
    rng = random.Random(3)
    rows = []
    for k in sizes:
        trials = 5 if quick else 20
        instances = [rng.sample(others, k) for _ in range(trials)]
        times = {"nn": [], "opt2": [], "exact": []}
        nn_ratio, opt_ratio = [], []
        for i, stops in enumerate(instances):
            nn = routing.nearest_neighbour(stops, "D", dist)
            better = routing.two_opt(nn, "D", dist)
            times["nn"].append(measure(lambda: routing.nearest_neighbour(stops, "D", dist), repeats))
            times["opt2"].append(measure(lambda: routing.two_opt(nn, "D", dist), repeats))
            # Exact DP is slow for large k, so time and score only a few instances.
            if k <= 12 or i < 3:
                start = time.perf_counter()
                exact = routing.held_karp(stops, "D", dist)
                times["exact"].append((time.perf_counter() - start) * 1000)
                best = routing.tour_length(exact, "D", dist)
                nn_ratio.append(routing.tour_length(nn, "D", dist) / best)
                opt_ratio.append(routing.tour_length(better, "D", dist) / best)
        rows.append([k, statistics.median(times["nn"]), statistics.median(times["opt2"]),
                     statistics.median(times["exact"]), len(nn_ratio),
                     statistics.mean(nn_ratio), max(nn_ratio),
                     statistics.mean(opt_ratio), max(opt_ratio)])
    return ["stops", "nn_ms", "two_opt_ms", "held_karp_ms", "instances_scored", "nn_mean_ratio",
            "nn_worst_ratio", "two_opt_mean_ratio", "two_opt_worst_ratio"], rows


def bench_pipeline(repeats):
    results = {}
    for name, capacity in (("small", 15), ("medium", 40), ("large", 100)):
        graph, depot = load_graph(ROOT / "data" / name / "graph.json")
        parcels = load_parcels(ROOT / "data" / name / "parcels.csv")
        runs = [build_plan(graph, depot, parcels, capacity).timings_ms for _ in range(repeats)]
        results[name] = {k: statistics.median(r[k] for r in runs) for k in runs[0]}
    stages = list(results["small"])  # the small run includes every stage
    rows = [[s, *(results[d].get(s) for d in results)] for s in stages]
    return ["stage", "small_ms", "medium_ms", "large_ms"], rows


def pipeline_chart(plt, rows):
    fig, ax = plt.subplots(figsize=(8, 5.6), dpi=160)
    height = 0.26
    for j, name in enumerate(("small", "medium", "large")):
        for i, row in enumerate(rows):
            value = row[j + 1]
            y = i + (j - 1) * height
            if value is None:
                continue
            ax.barh(y, value, height=height - 0.03, color=COLORS[j],
                    label=name if i == 0 else None)
            ax.text(value * 1.12, y, f"{value:.3g}", va="center", fontsize=7, color="#666666")
    ax.set_xscale("log")
    ax.set_xlim(right=max(v for r in rows for v in r[1:] if v is not None) * 5)
    ax.set_yticks(range(len(rows)), [r[0] for r in rows])
    ax.invert_yaxis()
    ax.set_title("Runtime of each pipeline stage by dataset", loc="left", fontsize=12)
    ax.set_xlabel("median runtime (ms), log scale. Held-Karp runs only up to 12 stops.",
                  color="#666666")
    ax.tick_params(colors="#666666", labelsize=8)
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    ax.legend(frameon=False, fontsize=9, title="dataset", loc="upper right")
    fig.tight_layout()
    fig.savefig(OUT / "pipeline_stages.png", facecolor="white")
    plt.close(fig)


def main():
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument("--quick", action="store_true")
    quick = args.parse_args().quick
    repeats = 3 if quick else 7
    OUT.mkdir(parents=True, exist_ok=True)

    suites = {}
    for name, fn in (("sorting", bench_sorting), ("knapsack", bench_knapsack),
                     ("shortest_path", bench_shortest_path), ("tsp", bench_tsp)):
        print(f"benchmarking {name} ...", flush=True)
        suites[name] = fn(quick, repeats)
    print("benchmarking pipeline ...", flush=True)
    suites["pipeline"] = bench_pipeline(repeats)
    for name, (header, rows) in suites.items():
        save_csv(f"{name}.csv", header, rows)
    (OUT / "environment.txt").write_text(
        f"Python {platform.python_version()}\n{platform.platform()}\n"
        f"repeats per measurement: {repeats}\nquick mode: {quick}\n")

    try:
        import matplotlib
    except ImportError:
        print("matplotlib not installed: CSV files written, charts skipped")
        return
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    def column(name, key):
        header, rows = suites[name]
        return [r[header.index(key)] for r in rows]

    line_chart(plt, "sorting.png", "Sorting parcels by priority", "number of parcels (log scale)",
               column("sorting", "n"),
               {f"{a} sort": column("sorting", f"{a}_ms") for a in sorting.ALGORITHMS},
               logx=True)
    line_chart(plt, "knapsack.png", "Parcel selection, 100 kg capacity (200 units)",
               "number of parcels", column("knapsack", "n"),
               {"DP with table": column("knapsack", "dp_table_ms"),
                "DP, 1-D array": column("knapsack", "dp_1d_ms"),
                "greedy": column("knapsack", "greedy_ms")})
    line_chart(plt, "knapsack_memory.png", "Peak memory of the two DP versions",
               "number of parcels", column("knapsack", "n"),
               {"DP with table": column("knapsack", "dp_table_peak_kb"),
                "DP, 1-D array": column("knapsack", "dp_1d_peak_kb")},
               ylabel="peak traced memory (KiB), log scale")
    line_chart(plt, "shortest_path.png", "Shortest paths on random road graphs",
               "number of nodes (log scale)", column("shortest_path", "nodes"),
               {"Dijkstra, heap (1 source)": column("shortest_path", "dijkstra_heap_ms"),
                "Dijkstra, array (1 source)": column("shortest_path", "dijkstra_array_ms"),
                "Floyd-Warshall (all pairs)": column("shortest_path", "floyd_warshall_ms")},
               logx=True)
    line_chart(plt, "tsp_runtime.png", "Route construction: heuristics vs exact DP",
               "number of delivery stops", column("tsp", "stops"),
               {"nearest neighbour": column("tsp", "nn_ms"),
                "2-opt": column("tsp", "two_opt_ms"),
                "Held-Karp (exact)": column("tsp", "held_karp_ms")})
    pipeline_chart(plt, suites["pipeline"][1])
    print(f"results written to {OUT}")


if __name__ == "__main__":
    main()
