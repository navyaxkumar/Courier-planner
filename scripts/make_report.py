"""Build docs/Final_Report.pdf from the current code, data and benchmark results.

    python benchmarks/benchmark.py && python -m courier demo
    python scripts/capture_outputs.py
    python scripts/make_report.py --name "Your Name" --roll "Your Roll No"
"""
import argparse
import csv
import sys
from pathlib import Path
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.lib.utils import ImageReader
from reportlab.platypus import (Image, KeepTogether, PageBreak, Paragraph, SimpleDocTemplate,
                                Spacer, Table, TableStyle)

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from courier.knapsack import parcel_score  # noqa: E402
from courier.models import (PRIORITY_NAMES, format_clock, load_graph,  # noqa: E402
                            load_parcels)
from courier.planner import build_plan  # noqa: E402

WIDTH = A4[0] - 36 * mm
BLUE = colors.HexColor("#257de0")
GRID = colors.HexColor("#c9c9c9")
SHADE = colors.HexColor("#eef4fc")

base = getSampleStyleSheet()
BODY = ParagraphStyle("body", parent=base["BodyText"], fontSize=9.5, leading=13.5, spaceAfter=5)
H1 = ParagraphStyle("h1", parent=base["Heading1"], fontSize=15, textColor=BLUE, spaceAfter=7)
H2 = ParagraphStyle("h2", parent=base["Heading2"], fontSize=11.5, spaceBefore=7, spaceAfter=4)
CELL = ParagraphStyle("cell", parent=BODY, fontSize=8, leading=10, spaceAfter=0)
HEAD = ParagraphStyle("head", parent=CELL, fontName="Helvetica-Bold")
CAPTION = ParagraphStyle("caption", parent=BODY, fontSize=8, textColor=colors.HexColor("#555555"))
CODE = ParagraphStyle("code", parent=BODY, fontName="Courier", fontSize=8.5, leading=12,
                      leftIndent=8)


def P(text, style=BODY):
    return Paragraph(text, style)


def table(rows, widths=None, size=8, header=True):
    """First row is the header. Long text cells wrap."""
    cell = ParagraphStyle("c", parent=CELL, fontSize=size, leading=size + 2)
    head = ParagraphStyle("h", parent=cell, fontName="Helvetica-Bold")
    data = [[Paragraph(escape(str(v)), head if header and r == 0 else cell) for v in row]
            for r, row in enumerate(rows)]
    if widths:
        widths = [w * WIDTH / sum(widths) for w in widths]
    result = Table(data, colWidths=widths or [WIDTH / len(rows[0])] * len(rows[0]), repeatRows=1)
    result.setStyle(TableStyle([
        ("GRID", (0, 0), (-1, -1), 0.4, GRID), ("BACKGROUND", (0, 0), (-1, 0), SHADE),
        ("VALIGN", (0, 0), (-1, -1), "TOP"), ("LEFTPADDING", (0, 0), (-1, -1), 3),
        ("RIGHTPADDING", (0, 0), (-1, -1), 3)]))
    return result


def picture(path, caption, width=1.0, max_height=200 * mm):
    if not path.exists():
        raise SystemExit(f"missing {path}: run the earlier steps listed in this script's docstring")
    w, h = ImageReader(str(path)).getSize()
    scale = min(WIDTH * width / w, max_height / h)
    return KeepTogether([Image(str(path), w * scale, h * scale), P(caption, CAPTION)])


def bench(name):
    path = ROOT / "outputs" / "benchmarks" / f"{name}.csv"
    if not path.exists():
        raise SystemExit("run benchmarks/benchmark.py first")
    with open(path, newline="") as handle:
        return list(csv.DictReader(handle))


def num(text, digits=3):
    return "-" if text in ("", None) else f"{float(text):,.{digits}g}" \
        if float(text) < 1000 else f"{float(text):,.0f}"


def plan_for(name, capacity):
    graph, depot = load_graph(ROOT / "data" / name / "graph.json")
    parcels = load_parcels(ROOT / "data" / name / "parcels.csv")
    return graph, depot, parcels, build_plan(graph, depot, parcels, capacity)


def footer(canvas, doc):
    canvas.setFont("Helvetica", 8)
    canvas.setFillColor(colors.HexColor("#666666"))
    canvas.drawString(18 * mm, 10 * mm, "Intelligent Courier Planning System")
    canvas.drawRightString(A4[0] - 18 * mm, 10 * mm, f"Page {doc.page}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--name", default="____________________")
    parser.add_argument("--roll", default="____________________")
    args = parser.parse_args()
    shots = ROOT / "docs" / "screenshots"
    charts = ROOT / "outputs" / "benchmarks"

    graph, depot, parcels, plan = plan_for("small", 15)
    datasets = {"small": (graph, depot, parcels, plan), "medium": plan_for("medium", 40),
                "large": plan_for("large", 100)}
    sel, route = plan.selection, plan.route
    story = []
    add = story.append

    # ---- title ----
    add(Spacer(1, 12 * mm))
    add(P("Intelligent Courier Planning System", base["Title"]))
    add(P("Parcel prioritisation, box filling, route making and performance analysis",
          ParagraphStyle("sub", parent=BODY, alignment=1, fontSize=11)))
    add(Spacer(1, 6 * mm))
    add(table([["Student name", escape(args.name)], ["Roll number", escape(args.roll)],
               ["Language", "Python 3 (planner uses the standard library only)"]],
              [1, 2.5], 9, header=False))
    add(Spacer(1, 6 * mm))
    add(P("Summary", H2))
    add(P(f"On the small dataset ({len(parcels)} parcels, {graph.node_count} locations) the system "
          f"selects {len(sel.chosen)} parcels weighing {sel.weight_g / 1000:g} kg with the optimal "
          f"score of {sel.score}, and delivers them on a {route.distance_km:.2f} km round trip with "
          f"{route.late_parcels} late parcels. The same pipeline runs on a "
          f"{datasets['large'][0].node_count}-location, {len(datasets['large'][2])}-parcel dataset."))
    add(table([["Phase", "Title", "Section"],
               [1, "Courier problem design and planning", 1],
               [2, "Package prioritisation and box filling", 2],
               [3, "Route maker and graph processing", 3],
               [4, "Performance testing and optimisation", 4],
               [5, "Final report and demonstration", 5]], [1, 5, 1]))
    add(PageBreak())

    # ---- phase 1 ----
    add(P("1. Problem design and planning", H1))
    add(P("A courier leaves one depot at 09:00 in a vehicle with limited weight capacity. For one "
          "trip the system decides which parcels matter most, which to carry, the order and roads "
          "for visiting them, and how to load the box. The road graph is undirected with positive "
          "distances; speed (25 km/h) and time per stop (3 min) are constants; data is synthetic."))
    add(P("Data design", H2))
    add(table([["Input", "Fields and rules"],
               ["parcels.csv", "parcel_id (unique), destination (node id), weight_kg (> 0, stored "
                "as integer grams), priority (1 urgent, 2 express, 3 standard), deadline (HH:MM), "
                "value (rupees, >= 0)"],
               ["graph.json", "depot id; nodes with id, name, x, y; edges [u, v, km]. Held in "
                "memory as an adjacency list. Coordinates are used only for drawing."]], [1, 4]))
    add(P("Pipeline", H2))
    add(table([["Step", "Technique", "Output passed on"],
               [1, "Merge sort on (priority, deadline, -value)", "priority queue"],
               [2, "Feasibility filter (reachable, within capacity)", "eligible parcels"],
               [3, "0/1 knapsack by dynamic programming", "parcels for this trip"],
               [4, "Dijkstra from the depot and each chosen stop", "distance matrix and paths"],
               [5, "Nearest-neighbour TSP approximation", "first tour"],
               [6, "2-opt improvement (Held-Karp exact check up to 12 stops)", "shorter tour"],
               [7, "Deadline-aware local search", "final tour and arrival times"],
               [8, "Last-in, first-out ordering", "loading plan"]], [0.6, 4, 2.4]))
    add(P("Algorithm selection and suitability", H2))
    add(table([["Algorithm", "Time", "Why it suits this problem"],
               ["Merge sort", "O(n log n)", "Guaranteed bound and stable for equal keys"],
               ["Knapsack DP", "O(nW)", "Parcels cannot be split; gives the exact optimum"],
               ["Greedy knapsack", "O(n log n)", "Fast 1/2-approximation used for comparison"],
               ["Dijkstra (heap)", "O((V+E) log V)", "Positive weights on a sparse road graph"],
               ["Nearest neighbour", "O(k^2)", "Quick tour when exact TSP is too expensive"],
               ["2-opt", "O(k^2) per pass", "Removes wasteful segments from the tour"],
               ["Held-Karp", "O(k^2 2^k)", "Exact benchmark for small k"]], [1.6, 1.3, 4]))
    add(P("n = parcels, W = capacity in weight units, V and E = nodes and roads, k = stops.",
          CAPTION))
    add(PageBreak())

    # ---- phase 2 ----
    add(P("2. Package prioritisation and box filling", H1))
    add(P("Parcels are sorted by priority class, then earliest deadline, then higher value. The "
          "class dominates: an express parcel due at 10:00 still follows an urgent one due at 10:30."))
    rows = [["#", "ID", "Class", "Deadline", "Node", "kg", "Value", "Score"]]
    rows += [[i, p.parcel_id, PRIORITY_NAMES[p.priority], format_clock(p.deadline), p.destination,
              f"{p.weight_kg:g}", p.value, parcel_score(p)]
             for i, p in enumerate(plan.prioritised, 1)]
    add(table(rows, [0.5, 0.8, 1.4, 1, 0.7, 0.6, 0.8, 0.8], 7.5))
    add(P("Dynamic programming", H2))
    add(P("score = priority points (100, 60, 30) + urgency (1 point per 10 minutes the deadline is "
          "inside 8 hours of 09:00) + 1 point per Rs 100 of value."))
    add(P("T[i][w] = T[i-1][w] if item i does not fit, otherwise "
          "max(T[i-1][w], T[i-1][w - weight<sub>i</sub>] + score<sub>i</sub>), with T[0][w] = 0. "
          "Selected items are recovered by walking up from the last cell: a change in value from "
          "the row above means that item was taken. Weights are divided by their greatest common "
          "divisor, which shrinks the table without changing the answer."))
    eligible = [p for p in plan.prioritised if p not in {q for q, _ in plan.rejected}]
    dp = [["item", *range(sel.capacity_units + 1)]]
    dp += [["none" if i == 0 else eligible[i - 1].parcel_id, *row]
           for i, row in enumerate(sel.table)]
    dp_table = table(dp, [2.1] + [1.25] * (sel.capacity_units + 1), 6.2)
    chosen_ids = {p.parcel_id for p in sel.chosen}
    dp_table.setStyle(TableStyle([("BACKGROUND", (-1, -1), (-1, -1), colors.HexColor("#ffe2cf"))]))
    add(KeepTogether([P(f"Full DP table, small dataset (columns are capacity in units of "
                        f"{sel.unit_g / 1000:g} kg; the shaded cell is the optimum)", CAPTION),
                      dp_table]))
    add(P("Selected parcels and packing result", H2))
    add(table([["Selected", "Deferred", "Load", "DP score", "Greedy score"],
               [", ".join(p.parcel_id for p in sel.chosen),
                ", ".join(p.parcel_id for p in plan.deferred),
                f"{sel.weight_g / 1000:g} / {plan.capacity_g / 1000:g} kg", sel.score,
                f"{plan.greedy.score} ({plan.greedy.weight_g / 1000:g} kg)"]],
              [2.6, 2.2, 1, 0.8, 1.2]))
    trace, w = [["Row checked", "Capacity left", "Taken?"]], sel.capacity_units
    for i in range(len(eligible), 0, -1):
        taken = eligible[i - 1].parcel_id in chosen_ids
        trace.append([eligible[i - 1].parcel_id, w, "yes" if taken else "no"])
        if taken:
            w -= eligible[i - 1].weight_g // sel.unit_g
    add(KeepTogether([P("Back-tracking trace", H2), table(trace, [1, 1, 1], 7.5)]))
    add(P("The box is loaded in reverse delivery order, so the first delivery is on top. Within a "
          "stop the heavier parcel goes in first."))
    add(picture(ROOT / "outputs" / "small" / "packing_plan.png",
                "Figure 1. Packing plan for the small dataset.", 0.65, 120 * mm))
    add(PageBreak())

    # ---- phase 3 ----
    add(P("3. Route maker and graph processing", H1))
    add(P(f"The graph is an adjacency list with {graph.node_count} nodes and {graph.edge_count} "
          "roads. Dijkstra pops the closest unfinished node from a binary heap and relaxes its "
          "roads; parent links rebuild each path. Running it from the depot and every stop gives "
          "the stop-to-stop distance matrix used by the route heuristics."))
    add(table([["Node", "Neighbours (km)"]] +
              [[f"{n} {graph.names[n]}", ", ".join(f"{m}:{d:g}" for m, d in sorted(adj.items()))]
               for n, adj in graph.adj.items()], [1.3, 4], 7.5))
    add(P("Shortest paths from the depot", H2))
    rows = [["To", "Distance (km)", "Path"]]
    for stop in plan.stops:
        nodes = [stop]
        while nodes[-1] != depot:
            nodes.append(plan.paths[depot][nodes[-1]])
        rows.append([f"{stop} {graph.names[stop]}", f"{plan.dist[depot][stop]:.2f}",
                     " -> ".join(reversed(nodes))])
    add(table(rows, [1.5, 1, 3]))
    nn = plan.routes["nearest_neighbour"]
    rows, here, left = [["From", "Unvisited stops and distance (km)", "Chosen"]], depot, \
        list(plan.stops)
    for nxt in nn.order:
        rows.append([here, ", ".join(f"{s}: {plan.dist[here][s]:.2f}" for s in left), nxt])
        left.remove(nxt)
        here = nxt
    add(KeepTogether([P("Nearest-neighbour trace", H2), table(rows, [0.7, 4.5, 0.7])]))
    add(P("Route comparison", H2))
    add(table([["Method", "Stop order", "km", "Late parcels", "Weighted late min"]] +
              [[n, " ".join([depot, *r.order, depot]), f"{r.distance_km:.2f}", r.late_parcels,
                f"{r.weighted_late_min:.0f}"] for n, r in plan.routes.items()],
              [1.7, 2.3, 0.7, 0.9, 1.1]))
    legs = " + ".join(f"{km:.1f}" for _, km in plan.legs)
    add(P(f"<b>Final route:</b> {' -&gt; '.join([depot, *route.order, depot])}. "
          f"<b>Length:</b> {legs} = {route.distance_km:.2f} km. The minimum spanning tree over "
          f"depot and stops weighs {plan.mst_bound_km:.2f} km, a lower bound on any round trip."))
    exact = plan.routes.get("exact_shortest")
    if exact and abs(exact.distance_km - route.distance_km) < 1e-6:
        text = (f"The final route is as short as the Held-Karp optimum ({exact.distance_km:.2f} km), "
                f"and nearest neighbour alone was {nn.distance_km:.2f} km.")
        if exact.order == route.order[::-1]:
            text += (f" The exact solver returned the same loop driven in the opposite direction, "
                     f"which has {exact.late_parcels} late parcel(s): equal length does not mean "
                     "equal punctuality.")
        add(P(text))
    rows = [["Leg", "Road path", "km", "Arrive", "Parcels delivered"]]
    for i, (leg, km) in enumerate(plan.legs, 1):
        last = i == len(plan.legs)
        arrive = (plan.arrivals[leg[0]] + plan.service_min + km / plan.speed_kmph * 60
                  if last else plan.arrivals[leg[-1]])
        rows.append([i, " -> ".join(leg), f"{km:.2f}", format_clock(arrive),
                     "return to depot" if last else ", ".join(
                         f"{p.parcel_id} (due {format_clock(p.deadline)})"
                         for p in sel.chosen if p.destination == leg[-1])])
    add(table(rows, [0.5, 1.7, 0.7, 0.8, 3]))
    add(picture(ROOT / "outputs" / "small" / "route_map.png",
                "Figure 2. Final route on the road graph (blue), with road lengths in km.",
                0.92, 140 * mm))
    add(PageBreak())

    # ---- phase 4 ----
    add(P("4. Performance testing and optimisation", H1))
    add(P("Correctness tests", H2))
    add(table([["Test case", "Check", "Independent reference"],
               ["Sorting, sizes 0 to 513", "same output; stability", "Python sorted()"],
               ["Knapsack, 250 random cases", "optimal score, valid item list, greedy >= half",
                "brute force"],
               ["Shortest paths, 60 random graphs, some disconnected", "distances and paths",
                "Floyd-Warshall, array Dijkstra"],
               ["Routing, 60 random graphs", "exact optimum; each stop once; MST <= optimum",
                "all permutations"],
               ["Edge cases", "no parcels, one stop, unknown or unreachable node, too heavy",
                "expected result"],
               ["Bad input", "negative or NaN weight, bad time, duplicate id, negative road",
                "error raised"],
               ["End to end, 3 datasets", "capacity respected, route length equals road sum, "
                "loading order reversed", "recomputation"]], [2.4, 2.8, 1.6]))
    add(picture(shots / "08_unit_tests.png", "Figure 3. Unit test run (rendered console output).",
                0.9, 95 * mm))
    add(P("Dataset results", H2))
    rows = [["Dataset", "Parcels / nodes", "Carried", "Stops", "DP score", "Greedy",
             "NN km", "2-opt km", "Final km", "Late"]]
    for name, (g, _, ps, pl) in datasets.items():
        rows.append([name, f"{len(ps)} / {g.node_count}", len(pl.selection.chosen), len(pl.stops),
                     pl.selection.score, pl.greedy.score,
                     f"{pl.routes['nearest_neighbour'].distance_km:.1f}",
                     f"{pl.routes['two_opt'].distance_km:.1f}",
                     f"{pl.route.distance_km:.1f}", pl.route.late_parcels])
    add(table(rows, [1.1, 1.3, 0.9, 0.7, 1, 0.9, 0.8, 0.9, 0.9, 0.6], 7.5))
    pipeline = bench("pipeline")
    add(P("Runtime of major steps (median, ms)", H2))
    add(table([["Stage", "Small", "Medium", "Large"]] +
              [[r["stage"], num(r["small_ms"]), num(r["medium_ms"]), num(r["large_ms"])]
               for r in pipeline], [3, 1, 1, 1]))
    add(picture(charts / "pipeline_stages.png", "Figure 4. Pipeline stage runtimes.", 0.9,
                115 * mm))
    slowest = max((r for r in pipeline if r["large_ms"]), key=lambda r: float(r["large_ms"]))
    total = sum(float(r["large_ms"]) for r in pipeline if r["large_ms"])
    add(P(f"On the large dataset the slowest step is <b>{slowest['stage'][3:]}</b>: "
          f"{float(slowest['large_ms']):.0f} ms, "
          f"{float(slowest['large_ms']) / total:.0%} of the summed stage time."))

    sorting_rows = bench("sorting")
    add(P("Sorting", H2))
    add(table([["n", "Merge", "Quick", "Heap", "Insertion", "Built-in"]] +
              [[f"{int(r['n']):,}", num(r["merge_ms"]), num(r["quick_ms"]), num(r["heap_ms"]),
                num(r["insertion_ms"]), num(r["builtin_ms"])] for r in sorting_rows], None, 8))
    add(picture(charts / "sorting.png", "Figure 5. Sorting runtimes (ms).", 0.82, 90 * mm))
    wins = sum(float(r["merge_ms"]) <= min(float(r["quick_ms"]), float(r["heap_ms"]))
               for r in sorting_rows)
    limit = [r for r in sorting_rows if r["insertion_ms"]][-1]
    add(P(f"Merge sort was the fastest of the three O(n log n) implementations at {wins} of "
          f"{len(sorting_rows)} sizes in this run. At n = {int(limit['n']):,}, insertion sort "
          f"took {float(limit['insertion_ms']) / float(limit['merge_ms']):.0f} times as long as "
          "merge sort. Python's built-in sort is faster still because it runs in compiled code."))

    knap = bench("knapsack")
    add(P("Knapsack: exact DP, memory-saving DP and greedy", H2))
    add(table([["n", "DP table ms", "1-D DP ms", "Greedy ms", "Table KiB", "1-D KiB",
                "Greedy % of optimum"]] +
              [[r["n"], num(r["dp_table_ms"]), num(r["dp_1d_ms"]), num(r["greedy_ms"]),
                num(r["dp_table_peak_kb"]), num(r["dp_1d_peak_kb"]),
                f"{float(r['greedy_pct_of_optimum']):.2f}"] for r in knap], None, 8))
    add(picture(charts / "knapsack.png", "Figure 6. Selection runtimes.", 0.82, 90 * mm))
    add(picture(charts / "knapsack_memory.png", "Figure 7. Peak memory of the DP versions.",
                0.82, 90 * mm))
    last = knap[-1]
    add(P(f"At n = {last['n']} the 1-D version used "
          f"{float(last['dp_table_peak_kb']) / float(last['dp_1d_peak_kb']):.0f} times less memory "
          "but returns only the score, not the parcel list. Greedy was "
          f"{float(last['dp_table_ms']) / float(last['greedy_ms']):.0f} times faster than the table "
          f"DP; its lowest quality in these runs was "
          f"{min(float(r['greedy_pct_of_optimum']) for r in knap):.2f}% of optimal."))

    paths = bench("shortest_path")
    add(P("Shortest paths", H2))
    add(table([["Nodes", "Roads", "Heap Dijkstra ms", "Array Dijkstra ms", "Floyd-Warshall ms"]] +
              [[r["nodes"], r["edges"], num(r["dijkstra_heap_ms"]), num(r["dijkstra_array_ms"]),
                num(r["floyd_warshall_ms"])] for r in paths], None, 8))
    add(picture(charts / "shortest_path.png", "Figure 8. Shortest-path runtimes.", 0.82, 90 * mm))
    last = paths[-1]
    add(P(f"At {last['nodes']} nodes the heap version was "
          f"{float(last['dijkstra_array_ms']) / float(last['dijkstra_heap_ms']):.0f} times faster "
          "than the array version. Floyd-Warshall solves all pairs and grows cubically, so it is "
          "used only as a checker."))

    tsp = bench("tsp")
    add(P("Route approximation quality", H2))
    add(table([["Stops", "NN ms", "2-opt ms", "Exact ms", "Instances", "NN / optimum (mean, worst)",
                "NN + 2-opt / optimum (mean, worst)"]] +
              [[r["stops"], num(r["nn_ms"]), num(r["two_opt_ms"]), num(r["held_karp_ms"]),
                r["instances_scored"],
                f"{float(r['nn_mean_ratio']):.3f}, {float(r['nn_worst_ratio']):.3f}",
                f"{float(r['two_opt_mean_ratio']):.3f}, {float(r['two_opt_worst_ratio']):.3f}"]
               for r in tsp], [0.7, 0.8, 0.8, 0.8, 0.9, 1.5, 1.5], 8))
    add(picture(charts / "tsp_runtime.png", "Figure 9. Heuristics against the exact solver.", 0.82,
                90 * mm))
    add(P("The ratio columns are measured on random stop sets from one 80-node graph. Rows with "
          "only 3 instances are weaker evidence."))
    environment = (charts / "environment.txt").read_text().strip().replace("\n", "; ")
    add(P(f"Benchmark environment: {escape(environment)}. Times vary between runs and machines.",
          CAPTION))
    add(P("Optimisation suggestions", H2))
    add(table([["Bottleneck or gap", "Suggested improvement"],
               ["Deadline search recomputes the full schedule for every move",
                "Update arrival times only from the first changed stop; use time-window "
                "insertion or simulated annealing"],
               ["Dijkstra repeated for every stop", "Stop once all target stops are settled; "
                "cache distances between trips; A* for single queries"],
               ["DP table memory is O(nW)", "Hirschberg-style divide and conquer to recover items "
                "in O(W) memory; bitsets"],
               ["Very large capacity or fine weights", "FPTAS by scaling scores"],
               ["2-opt only reverses segments", "Add Or-opt or 3-opt with neighbour lists"],
               ["One trip only", "Repeat selection on deferred parcels, or solve a "
                "multi-vehicle routing problem"]], [2.3, 3.7]))
    add(PageBreak())

    # ---- phase 5 ----
    add(P("5. Results, demonstration and conclusion", H1))
    _, _, large_parcels, large = datasets["large"]
    short, final = large.routes["two_opt"], large.route
    urgent = sum(p.priority == 1 for p in large.deferred)
    add(P("Result explanation", H2))
    add(P(f"<b>Small and medium.</b> Late parcels in the final plan: "
          f"{plan.route.late_parcels} (small) and {datasets['medium'][3].route.late_parcels} "
          "(medium). On the small set the DP beats greedy by "
          f"{sel.score - plan.greedy.score} points and fills the box to "
          f"{sel.weight_g / 1000:g} kg against {plan.greedy.weight_g / 1000:g} kg."))
    add(P(f"<b>Large: a real trade-off.</b> The 2-opt route is {short.distance_km:.1f} km with "
          f"{short.late_parcels} late parcels. The deadline-aware route is "
          f"{final.distance_km:.1f} km with {final.late_parcels} late parcels, and its weighted "
          f"lateness is {final.weighted_late_min:,.0f} minutes against "
          f"{short.weighted_late_min:,.0f} for 2-opt. The search minimises the number of late parcels first, "
          "so it can accept a longer route and more total delay to save a few deadlines. The "
          f"heuristic found no route that meets every deadline. In addition, {urgent} urgent parcels were "
          "deferred because the capacity is far below the waiting load. A real dispatcher would "
          "add vehicles or make urgent parcels mandatory."))
    add(P("Limitations", H2))
    add(P("One trip and one vehicle; weight is the only capacity limit; the packing plan is a "
          "loading order rather than a 3-D layout; constant speed with no traffic; heuristic "
          "routes beyond 12 stops; deadline search disabled above 60 stops; synthetic data."))
    add(P("Execution steps", H2))
    for line in ["pip install -r requirements.txt", "python -m courier demo",
                 "python -m courier path D J", "python -m unittest -v",
                 "python benchmarks/benchmark.py", "python scripts/capture_outputs.py",
                 "python scripts/make_report.py --name \"...\" --roll \"...\""]:
        add(P(escape(line), CODE))
    add(P("Output evidence", H2))
    add(P("The images below are rendered from the captured console output of real runs."))
    for number, (name, caption) in enumerate([
            ("01_priority_order", "Priority order"), ("02_selection", "Parcel selection"),
            ("03_dp_table", "DP table"), ("04_shortest_paths", "Shortest paths"),
            ("05_route", "Delivery route"), ("06_packing_plan", "Packing plan"),
            ("07_path_query", "Single path query")], 10):
        add(picture(shots / f"{name}.png", f"Figure {number}. {caption}.",
                    0.55 if name in ("06_packing_plan", "07_path_query") else 0.95, 100 * mm))
    add(P("Conclusion", H2))
    add(P("Sorting, dynamic programming, graph search and approximation each handle one decision "
          "in the courier's day, and each hands a well-defined result to the next. The exact "
          "methods verify the fast ones on small inputs, and the measurements show where exact "
          "methods stop being practical."))

    out = ROOT / "docs" / "Final_Report.pdf"
    SimpleDocTemplate(str(out), pagesize=A4, leftMargin=18 * mm, rightMargin=18 * mm,
                      topMargin=16 * mm, bottomMargin=16 * mm,
                      title="Intelligent Courier Planning System",
                      author=args.name).build(story, onFirstPage=footer, onLaterPages=footer)
    print(f"report written to {out}")


if __name__ == "__main__":
    main()
