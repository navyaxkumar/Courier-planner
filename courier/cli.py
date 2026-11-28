"""Command-line interface: `python -m courier plan|path|demo`."""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .graph import INF, dijkstra, reconstruct_path
from .models import load_graph, load_parcels
from .planner import MAX_DEADLINE_STOPS, build_plan
from .report import full_report, save_outputs

ROOT = Path(__file__).resolve().parent.parent
DEMO_CAPACITY = {"small": 15, "medium": 40, "large": 100}


def run_plan(data: Path, capacity: float, speed: float, service: float, mode: str,
             out: Path, show_all: bool = False, charts: bool = True) -> None:
    graph, depot = load_graph(data / "graph.json")
    parcels = load_parcels(data / "parcels.csv")
    plan = build_plan(graph, depot, parcels, capacity, speed, service, mode)
    print(full_report(graph, plan, limit=None if show_all else 15))
    if mode == "deadline" and plan.chosen_route != "deadline_aware":
        print(f"note: deadline search skipped (more than {MAX_DEADLINE_STOPS} stops); "
              "using the shortest route found")
    save_outputs(graph, plan, out)
    if charts:
        try:
            from .visualize import packing_diagram, route_map
        except ImportError:
            print("matplotlib not installed: skipped route_map.png and packing_plan.png")
        else:
            route_map(graph, plan, out / "route_map.png")
            packing_diagram(plan, out / "packing_plan.png")
    print(f"Saved results to {out}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="courier", description="Intelligent courier planning system")
    sub = parser.add_subparsers(dest="command", required=True)

    plan = sub.add_parser("plan", help="plan one delivery trip")
    plan.add_argument("--data", type=Path, default=ROOT / "data" / "small",
                      help="folder with parcels.csv and graph.json")
    plan.add_argument("--capacity", type=float, default=15, help="vehicle capacity in kg")
    plan.add_argument("--speed", type=float, default=25, help="average speed in km/h")
    plan.add_argument("--service", type=float, default=3, help="minutes spent per stop")
    plan.add_argument("--mode", choices=["deadline", "distance"], default="deadline")
    plan.add_argument("--out", type=Path, default=Path("outputs/run"))
    plan.add_argument("--all", action="store_true", help="print every table row")
    plan.add_argument("--no-charts", action="store_true")

    path = sub.add_parser("path", help="shortest path between two nodes (Dijkstra)")
    path.add_argument("source")
    path.add_argument("target")
    path.add_argument("--data", type=Path, default=ROOT / "data" / "small")

    demo = sub.add_parser("demo", help="run all three sample datasets")
    demo.add_argument("--out", type=Path, default=Path("outputs"))

    args = parser.parse_args(argv)
    try:
        if args.command == "plan":
            run_plan(args.data, args.capacity, args.speed, args.service, args.mode,
                     args.out, args.all, not args.no_charts)
        elif args.command == "path":
            graph, _ = load_graph(args.data / "graph.json")
            for node in (args.source, args.target):
                if node not in graph.adj:
                    raise ValueError(f"unknown node '{node}'")
            dist, parent = dijkstra(graph, args.source)
            if dist[args.target] == INF:
                print("No path exists.")
                return 1
            nodes = reconstruct_path(parent, args.source, args.target)
            print(" -> ".join(f"{n} ({graph.names[n]})" for n in nodes))
            print(f"Distance: {dist[args.target]:.2f} km")
        else:
            for name, capacity in DEMO_CAPACITY.items():
                print(f"\n{'=' * 20} DATASET: {name} {'=' * 20}\n")
                run_plan(ROOT / "data" / name, capacity, 25, 3, "deadline", args.out / name)
    except (ValueError, OSError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 2
    return 0
