"""Human-readable text, JSON and CSV output for a Plan."""
from __future__ import annotations

import csv
import json
from pathlib import Path

from .graph import Graph
from .knapsack import parcel_score
from .models import PRIORITY_NAMES, format_clock
from .planner import Plan


def table(headers: list[str], rows: list[list]) -> str:
    cells = [[str(c) for c in row] for row in [headers, *rows]]
    widths = [max(len(r[i]) for r in cells) for i in range(len(headers))]
    lines = ["  ".join(c.ljust(w) for c, w in zip(r, widths)).rstrip() for r in cells]
    lines.insert(1, "  ".join("-" * w for w in widths))
    return "\n".join(lines)


def _limited(rows: list, limit: int | None) -> tuple[list, str]:
    if limit is None or len(rows) <= limit:
        return rows, ""
    return rows[:limit], f"\n... {len(rows) - limit} more rows (see plan.txt)"


def priority_section(graph: Graph, plan: Plan, limit=None) -> str:
    rows = [[i, p.parcel_id, PRIORITY_NAMES[p.priority], format_clock(p.deadline),
             graph.names.get(p.destination, p.destination), f"{p.weight_kg:g}",
             p.value, parcel_score(p)]
            for i, p in enumerate(plan.prioritised, 1)]
    rows, more = _limited(rows, limit)
    return ("[1] PARCEL PRIORITY ORDER (merge sort: priority, deadline, value)\n" +
            table(["#", "ID", "Class", "Deadline", "Destination", "kg", "Value", "Score"], rows) + more)


def dp_excerpt(plan: Plan, max_rows: int = 13, max_cols: int = 16) -> str:
    sel = plan.selection
    cap = sel.capacity_units
    n = len(sel.table) - 1
    rejected = {p.parcel_id for p, _ in plan.rejected}
    items = [p for p in plan.prioritised if p.parcel_id not in rejected]
    cols = list(range(cap + 1))
    if len(cols) > max_cols:
        cols = sorted({round(i * cap / (max_cols - 1)) for i in range(max_cols)})
    row_ids = list(range(n + 1))
    if len(row_ids) > max_rows:
        row_ids = row_ids[:max_rows - 1] + [n]
    rows = []
    for i in row_ids:
        label = "none" if i == 0 else f"{items[i-1].parcel_id} ({items[i-1].weight_kg:g}kg,{parcel_score(items[i-1])})"
        rows.append([i, label, *(sel.table[i][c] for c in cols)])
    heads = ["i", "item (weight,score)", *(f"{c * sel.unit_g / 1000:g}" for c in cols)]
    note = f"Full table: {n + 1} rows x {cap + 1} columns, 1 column = {sel.unit_g} g."
    if len(row_ids) < n + 1 or len(cols) < cap + 1:
        note += " Excerpt shown."
    return table(heads, rows) + "\n" + note


def selection_section(plan: Plan, limit=None) -> str:
    sel, greedy = plan.selection, plan.greedy
    ratio = greedy.score / sel.score if sel.score else 1.0
    rows = [[p.parcel_id, p.destination, f"{p.weight_kg:g}", parcel_score(p)] for p in sel.chosen]
    rows, more = _limited(rows, limit)
    out = ["[2] PARCEL SELECTION (0/1 knapsack)",
           f"Capacity {plan.capacity_g / 1000:g} kg | selected {len(sel.chosen)} parcels | "
           f"load {sel.weight_g / 1000:g} kg | total score {sel.score}",
           table(["ID", "Node", "kg", "Score"], rows) + more,
           f"Greedy approximation: score {greedy.score}, load {greedy.weight_g / 1000:g} kg "
           f"({ratio:.1%} of the DP optimum)"]
    if plan.deferred:
        ids = [p.parcel_id for p in plan.deferred]
        shown, more = _limited(ids, 20 if limit else None)
        out.append(f"Deferred to a later trip ({len(ids)}): {', '.join(shown)}{' ...' if more else ''}")
    for p, reason in plan.rejected:
        out.append(f"Rejected {p.parcel_id}: {reason}")
    return "\n".join(out)


def dijkstra_section(graph: Graph, plan: Plan, limit=None) -> str:
    rows = []
    for stop in plan.stops:
        path, here = [stop], stop
        while here != plan.depot:
            here = plan.paths[plan.depot][here]
            path.append(here)
        rows.append([stop, graph.names[stop], f"{plan.dist[plan.depot][stop]:.2f}",
                     " > ".join(reversed(path))])
    rows, more = _limited(rows, limit)
    return (f"[3] SHORTEST PATHS FROM DEPOT {plan.depot} (Dijkstra) | graph: "
            f"{graph.node_count} nodes, {graph.edge_count} edges\n" +
            table(["Stop", "Name", "km", "Path"], rows) + more)


def route_section(graph: Graph, plan: Plan, limit=None) -> str:
    comparison = [[("* " if name == plan.chosen_route else "  ") + name,
                   f"{r.distance_km:.2f}", r.late_parcels, f"{r.weighted_late_min:.0f}"]
                  for name, r in plan.routes.items()]
    route = plan.route
    rows, cumulative = [], 0.0
    for i, (leg, km) in enumerate(plan.legs, 1):
        stop = leg[-1]
        cumulative += km
        returning = i == len(plan.legs)
        drops = [p for p in plan.selection.chosen if p.destination == stop and not returning]
        arrive = plan.arrivals.get(stop)
        if returning:
            # back at depot: previous departure plus drive time
            previous = plan.legs[i - 2][0][-1]
            arrive = plan.arrivals[previous] + plan.service_min + km / plan.speed_kmph * 60
        notes = ", ".join(p.parcel_id + (" LATE" if arrive > p.deadline + 1e-9 else "") for p in drops)
        rows.append([i, " > ".join(leg), f"{km:.2f}", f"{cumulative:.2f}",
                     format_clock(arrive), "return to depot" if returning else notes])
    rows, more = _limited(rows, limit)
    gap = route.distance_km / plan.mst_bound_km if plan.mst_bound_km else 1.0
    sequence = [plan.depot, *route.order] + ([plan.depot] if route.order else [])
    shown = sequence if limit is None or len(sequence) <= 25 else sequence[:12] + ["..."] + sequence[-6:]
    return "\n".join([
        "[4] DELIVERY ROUTE", table(["  Method", "km", "Late", "Weighted late min"], comparison),
        f"\nFinal route ({plan.chosen_route}): {' -> '.join(shown)}",
        f"Route length: {route.distance_km:.2f} km | MST lower bound {plan.mst_bound_km:.2f} km "
        f"(route is at most {gap:.2f}x the optimum)",
        table(["Leg", "Road path", "km", "Total", "Arrive", "Deliver"], rows) + more])


def packing_section(plan: Plan, limit=None) -> str:
    n = len(plan.load_order)
    rows = [[i, p.parcel_id, p.destination, f"{p.weight_kg:g}",
             "bottom / deepest" if i == 1 else "top / by the door" if i == n else ""]
            for i, p in enumerate(plan.load_order, 1)]
    rows, more = _limited(rows, limit)
    return ("[5] PACKING PLAN (load in this order; last delivery goes in first)\n" +
            table(["Load #", "ID", "Node", "kg", "Position"], rows) + more)


def timing_section(plan: Plan) -> str:
    rows = [[k, f"{v:.3f}"] for k, v in plan.timings_ms.items()]
    return "[6] STAGE RUNTIMES (single run)\n" + table(["Stage", "ms"], rows)


def full_report(graph: Graph, plan: Plan, limit=None) -> str:
    return "\n\n".join([
        priority_section(graph, plan, limit),
        selection_section(plan, limit) + "\n\nDP table:\n" + dp_excerpt(plan),
        dijkstra_section(graph, plan, limit),
        route_section(graph, plan, limit),
        packing_section(plan, limit),
        timing_section(plan)]) + "\n"


def save_outputs(graph: Graph, plan: Plan, out: Path) -> None:
    out.mkdir(parents=True, exist_ok=True)
    (out / "plan.txt").write_text(full_report(graph, plan), encoding="utf-8")
    summary = {
        "capacity_kg": plan.capacity_g / 1000,
        "selected": [p.parcel_id for p in plan.selection.chosen],
        "load_kg": plan.selection.weight_g / 1000,
        "score": plan.selection.score,
        "greedy_score": plan.greedy.score,
        "deferred": [p.parcel_id for p in plan.deferred],
        "rejected": [{"id": p.parcel_id, "reason": r} for p, r in plan.rejected],
        "route_method": plan.chosen_route,
        "route": [plan.depot, *plan.route.order] + ([plan.depot] if plan.route.order else []),
        "road_path": plan.full_path,
        "distance_km": round(plan.route.distance_km, 3),
        "late_parcels": plan.route.late_parcels,
        "load_order": [p.parcel_id for p in plan.load_order],
        "comparison": {n: {"km": round(r.distance_km, 3), "late": r.late_parcels}
                       for n, r in plan.routes.items()},
        "timings_ms": {k: round(v, 4) for k, v in plan.timings_ms.items()},
    }
    (out / "plan.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    sel = plan.selection
    rejected = {p.parcel_id for p, _ in plan.rejected}
    labels = ["none", *(p.parcel_id for p in plan.prioritised if p.parcel_id not in rejected)]
    with open(out / "dp_table.csv", "w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(["item \\ capacity_kg",
                         *(c * sel.unit_g / 1000 for c in range(sel.capacity_units + 1))])
        for label, row in zip(labels, sel.table):
            writer.writerow([label, *row])
