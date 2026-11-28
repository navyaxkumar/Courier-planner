"""Correctness tests: every algorithm is checked against an independent method."""
import contextlib
import io
import itertools
import math
import random
import tempfile
import unittest
from pathlib import Path

from courier import knapsack, routing, schedule, sorting
from courier.cli import main
from courier.graph import Graph, dijkstra, dijkstra_array, floyd_warshall, reconstruct_path
from courier.models import DataError, Parcel, load_graph, load_parcels
from courier.planner import build_plan

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"


def random_parcels(rng, n):
    return [Parcel(f"T{i}", "A", rng.randint(1, 20) * 500, rng.randint(1, 3),
                   rng.randint(600, 1100), rng.randint(0, 5000)) for i in range(n)]


def random_graph(rng, n, connected=True):
    graph = Graph()
    for i in range(n):
        graph.add_node(str(i), x=rng.random() * 10, y=rng.random() * 10)
    if connected:
        for i in range(1, n):
            graph.add_edge(str(i), str(rng.randrange(i)), rng.randint(1, 20))
    for _ in range(n):
        a, b = rng.sample(range(n), 2)
        graph.add_edge(str(a), str(b), rng.randint(1, 20))
    return graph


def metric(graph):
    return {node: dijkstra(graph, node)[0] for node in graph.adj}


class SortingTests(unittest.TestCase):
    def test_all_algorithms_match_builtin(self):
        rng = random.Random(1)
        for n in (0, 1, 2, 3, 17, 100, 513):
            data = [rng.randint(-20, 20) for _ in range(n)]
            for name, sort in sorting.ALGORITHMS.items():
                self.assertEqual(sort(data), sorted(data), f"{name}, n={n}")

    def test_merge_and_insertion_are_stable(self):
        rng = random.Random(2)
        data = [(rng.randint(0, 3), i) for i in range(200)]
        expected = sorted(data, key=lambda t: t[0])
        for sort in (sorting.merge_sort, sorting.insertion_sort):
            self.assertEqual(sort(data, key=lambda t: t[0]), expected)

    def test_parcel_order(self):
        ordered = sorting.merge_sort(load_parcels(DATA / "small" / "parcels.csv"),
                                     key=sorting.parcel_key)
        self.assertEqual([p.parcel_id for p in ordered[:4]], ["P01", "P07", "P10", "P12"])


class KnapsackTests(unittest.TestCase):
    def test_dp_matches_bruteforce_and_bounds_greedy(self):
        rng = random.Random(3)
        for _ in range(250):
            parcels = random_parcels(rng, rng.randint(0, 11))
            capacity = rng.randint(0, 40) * 500 + rng.choice([0, 250])
            best = knapsack.knapsack_bruteforce(parcels, capacity)
            dp = knapsack.knapsack_dp(parcels, capacity)
            greedy = knapsack.knapsack_greedy(parcels, capacity)
            self.assertEqual(dp.score, best)
            self.assertEqual(knapsack.knapsack_value_only(parcels, capacity), best)
            # The reconstructed item list must be consistent and fit.
            self.assertEqual(sum(map(knapsack.parcel_score, dp.chosen)), dp.score)
            self.assertLessEqual(dp.weight_g, capacity)
            self.assertLessEqual(greedy.weight_g, capacity)
            self.assertTrue(best / 2 <= greedy.score <= best)

    def test_oversized_table_is_refused(self):
        parcels = [Parcel("a", "A", 10_000_001, 1, 600, 0), Parcel("b", "A", 10_000_000, 1, 600, 0)]
        with self.assertRaises(ValueError):
            knapsack.knapsack_dp(parcels, 40_000_000)


class GraphTests(unittest.TestCase):
    def test_three_shortest_path_methods_agree(self):
        rng = random.Random(4)
        for trial in range(60):
            graph = random_graph(rng, rng.randint(2, 25), connected=trial % 2 == 0)
            all_pairs = floyd_warshall(graph)
            for source in graph.adj:
                heap_dist, parent = dijkstra(graph, source)
                self.assertEqual(heap_dist, all_pairs[source])
                self.assertEqual(dijkstra_array(graph, source)[0], all_pairs[source])
                for target in graph.adj:
                    path = reconstruct_path(parent, source, target)
                    if math.isinf(heap_dist[target]):
                        self.assertEqual(path, [])
                    else:
                        self.assertEqual((path[0], path[-1]), (source, target))
                        length = sum(graph.adj[a][b] for a, b in zip(path, path[1:]))
                        self.assertEqual(length, heap_dist[target])

    def test_negative_edge_rejected(self):
        graph = Graph()
        graph.add_node("a")
        graph.add_node("b")
        for bad in (-1, 0, math.inf, math.nan):
            with self.assertRaises(ValueError):
                graph.add_edge("a", "b", bad)


class RoutingTests(unittest.TestCase):
    def test_heuristics_against_exact_answer(self):
        rng = random.Random(5)
        for _ in range(60):
            graph = random_graph(rng, rng.randint(3, 8))
            dist = metric(graph)
            stops = [n for n in graph.adj if n != "0"]
            brute = min(routing.tour_length(list(p), "0", dist)
                        for p in itertools.permutations(stops))
            exact = routing.held_karp(stops, "0", dist)
            nn = routing.nearest_neighbour(stops, "0", dist)
            improved = routing.two_opt(nn, "0", dist)
            for order in (exact, nn, improved):
                self.assertCountEqual(order, stops)  # each stop exactly once
            self.assertAlmostEqual(routing.tour_length(exact, "0", dist), brute)
            self.assertLessEqual(brute, routing.tour_length(improved, "0", dist) + 1e-9)
            self.assertLessEqual(routing.tour_length(improved, "0", dist),
                                 routing.tour_length(nn, "0", dist) + 1e-9)
            self.assertLessEqual(routing.mst_lower_bound(stops, "0", dist), brute + 1e-9)

    def test_empty_and_single_stop(self):
        dist = {"D": {"D": 0, "A": 2}, "A": {"D": 2, "A": 0}}
        for solve in (routing.nearest_neighbour, routing.held_karp):
            self.assertEqual(solve([], "D", dist), [])
            self.assertEqual(solve(["A"], "D", dist), ["A"])
        self.assertEqual(routing.tour_length(["A"], "D", dist), 4)


class PipelineTests(unittest.TestCase):
    def test_every_sample_dataset(self):
        for name, capacity in (("small", 15), ("medium", 40), ("large", 100)):
            graph, depot = load_graph(DATA / name / "graph.json")
            parcels = load_parcels(DATA / name / "parcels.csv")
            plan = build_plan(graph, depot, parcels, capacity)
            self.assertLessEqual(plan.selection.weight_g, capacity * 1000)
            ids = [p.parcel_id for p in plan.selection.chosen + plan.deferred]
            ids += [p.parcel_id for p, _ in plan.rejected]
            self.assertCountEqual(ids, [p.parcel_id for p in parcels])
            self.assertEqual((plan.full_path[0], plan.full_path[-1]), (depot, depot))
            road = sum(graph.adj[a][b] for a, b in zip(plan.full_path, plan.full_path[1:]))
            self.assertAlmostEqual(road, plan.route.distance_km)
            # LIFO: loading order is the reverse of delivery order.
            visit = {s: i for i, s in enumerate(plan.route.order)}
            positions = [visit[p.destination] for p in plan.load_order]
            self.assertEqual(positions, sorted(positions, reverse=True))
            best = plan.routes["two_opt"]
            self.assertLessEqual(plan.route.late_parcels, best.late_parcels)

    def test_known_small_result(self):
        graph, depot = load_graph(DATA / "small" / "graph.json")
        plan = build_plan(graph, depot, load_parcels(DATA / "small" / "parcels.csv"), 15)
        self.assertEqual(plan.selection.score, 864)
        self.assertAlmostEqual(plan.route.distance_km, 22.2)
        self.assertEqual(plan.route.late_parcels, 0)

    def test_infeasible_parcels_are_reported(self):
        graph = Graph()
        for node in ("D", "A", "X"):
            graph.add_node(node)
        graph.add_edge("D", "A", 1)
        parcels = [Parcel("ok", "A", 1000, 1, 600, 0), Parcel("heavy", "A", 99000, 1, 600, 0),
                   Parcel("island", "X", 1000, 1, 600, 0), Parcel("ghost", "Z", 1000, 1, 600, 0)]
        plan = build_plan(graph, "D", parcels, 5)
        self.assertEqual([p.parcel_id for p in plan.selection.chosen], ["ok"])
        self.assertEqual({p.parcel_id for p, _ in plan.rejected}, {"heavy", "island", "ghost"})

    def test_nothing_to_deliver(self):
        graph = Graph()
        graph.add_node("D")
        plan = build_plan(graph, "D", [], 5)
        self.assertEqual((plan.route.distance_km, plan.legs, plan.load_order), (0.0, [], []))

    def test_deadline_changes_route(self):
        # B is farther than A but due first.
        dist = {"D": {"D": 0, "A": 1, "B": 5}, "A": {"D": 1, "A": 0, "B": 5},
                "B": {"D": 5, "A": 5, "B": 0}}
        parcels = [Parcel("a", "A", 1, 3, 900, 0), Parcel("b", "B", 1, 1, 555, 0)]
        order = schedule.deadline_aware_route(["A", "B"], "D", dist, parcels, 25, 3)
        self.assertEqual(order, ["B", "A"])

    def test_bad_input_files(self):
        header = "parcel_id,destination,weight_kg,priority,deadline,value\n"
        bad_rows = ["P1,A,-1,1,10:00,5", "P1,A,1,9,10:00,5", "P1,A,1,1,25:00,5",
                    "P1,A,nan,1,10:00,5", "P1,A,1,1", "P1,A,1,1,10:00,5\nP1,A,1,1,10:00,5"]
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "parcels.csv"
            for row in bad_rows:
                path.write_text(header + row + "\n")
                with self.assertRaises(DataError, msg=row):
                    load_parcels(path)

    def test_command_line(self):
        sink = io.StringIO()
        with tempfile.TemporaryDirectory() as folder, contextlib.redirect_stdout(sink), \
                contextlib.redirect_stderr(sink):
            self.assertEqual(main(["plan", "--out", folder, "--no-charts"]), 0)
            self.assertTrue((Path(folder) / "plan.json").exists())
            self.assertEqual(main(["path", "D", "J"]), 0)
            self.assertEqual(main(["path", "D", "nowhere"]), 2)
            self.assertEqual(main(["plan", "--capacity", "-3", "--out", folder]), 2)


if __name__ == "__main__":
    unittest.main()
