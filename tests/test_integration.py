from __future__ import annotations

import copy
import json
import math
import sys
import unittest
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

import networkx as nx
import plotly.graph_objects as go

import components.network_visualization as viz
from algorithms.dijkstra import dijkstra
from core.graph_manager import (
    build_adjacency,
    disable_edge,
    validate_network,
)

SAMPLE_PATH = REPO_ROOT / "data" / "sample_network.json"

STANDARD_EDGES = {
    ("A", "B"): 4,
    ("A", "C"): 2,
    ("C", "B"): 1,
    ("B", "D"): 5,
    ("C", "D"): 8,
    ("D", "E"): 2,
    ("E", "F"): 3,
}


def load_sample() -> dict[str, Any]:
    with SAMPLE_PATH.open("r", encoding="utf-8") as sample_file:
        return json.load(sample_file)


def run_route(network_data: dict[str, Any], source: str, target: str) -> dict:
    return dijkstra(build_adjacency(network_data), source, target=target)


def oracle_distance(
    network_data: dict[str, Any], source: str, target: str
) -> float | None:
    graph = nx.DiGraph() if network_data["directed"] else nx.Graph()
    graph.add_nodes_from(node["id"] for node in network_data["nodes"])
    for edge in network_data["edges"]:
        if edge.get("enabled", True):
            graph.add_edge(edge["source"], edge["target"], weight=edge["weight"])
    try:
        return nx.dijkstra_path_length(graph, source, target, weight="weight")
    except nx.NetworkXNoPath:
        return None


def path_cost(network_data: dict[str, Any], path: list[str]) -> float:
    adjacency = build_adjacency(network_data)
    total = 0.0
    for u, v in zip(path, path[1:]):
        weights = [w for neighbor, w in adjacency[u] if neighbor == v]
        if not weights:
            raise AssertionError(f"Path uses a missing or disabled edge {u}-{v}")
        total += min(weights)
    return total


class SampleDataTests(unittest.TestCase):
    def test_sample_is_valid_and_standard(self) -> None:
        data = load_sample()
        self.assertEqual(validate_network(data), [])
        self.assertIs(data["directed"], False)
        self.assertEqual(
            [node["id"] for node in data["nodes"]], ["A", "B", "C", "D", "E", "F"]
        )
        edges = {(e["source"], e["target"]): e["weight"] for e in data["edges"]}
        self.assertEqual(edges, STANDARD_EDGES)
        self.assertTrue(all(e["enabled"] for e in data["edges"]))


class StandardCaseTests(unittest.TestCase):
    def setUp(self) -> None:
        self.data = load_sample()

    def assert_matches_oracle(self, data: dict, source: str, target: str) -> dict:
        result = run_route(data, source, target)
        expected = oracle_distance(data, source, target)
        if expected is None:
            self.assertIsNone(result["distance"])
            self.assertIsNone(result["path"])
        else:
            self.assertAlmostEqual(result["distance"], expected)
            self.assertAlmostEqual(path_cost(data, result["path"]), expected)
            self.assertEqual(result["path"][0], source)
            self.assertEqual(result["path"][-1], target)
        return result

    def test_tc01_a_to_f(self) -> None:
        result = self.assert_matches_oracle(self.data, "A", "F")
        self.assertEqual(result["path"], ["A", "C", "B", "D", "E", "F"])
        self.assertEqual(result["distance"], 13)

    def test_tc02_a_to_b(self) -> None:
        result = self.assert_matches_oracle(self.data, "A", "B")
        self.assertEqual(result["path"], ["A", "C", "B"])
        self.assertEqual(result["distance"], 3)
        self.assertEqual(result["distances"]["F"], 13)

    def test_tc03_disable_c_b_then_a_to_f(self) -> None:
        original = copy.deepcopy(self.data)
        updated = disable_edge(self.data, "C", "B")
        self.assertEqual(self.data, original, "disable_edge must not mutate input")
        result = self.assert_matches_oracle(updated, "A", "F")
        self.assertEqual(result["path"], ["A", "B", "D", "E", "F"])
        self.assertEqual(result["distance"], 14)

    def test_tc03_reverse_orientation_disables_same_edge(self) -> None:
        updated = disable_edge(self.data, "B", "C")
        self.assertEqual(run_route(updated, "A", "F")["distance"], 14)

    def test_tc03_option2_reference_ab_weight_6_gives_15(self) -> None:
        for edge in self.data["edges"]:
            if (edge["source"], edge["target"]) == ("A", "B"):
                edge["weight"] = 6
        self.assertEqual(run_route(self.data, "A", "F")["distance"], 13)
        updated = disable_edge(self.data, "C", "B")
        result = self.assert_matches_oracle(updated, "A", "F")
        self.assertEqual(result["path"], ["A", "C", "D", "E", "F"])
        self.assertEqual(result["distance"], 15)

    def test_tc04_disconnected_nodes(self) -> None:
        self.data["nodes"] += [
            {"id": "G", "label": "Router G"},
            {"id": "H", "label": "Router H"},
        ]
        self.data["edges"].append(
            {"source": "G", "target": "H", "weight": 1, "enabled": True}
        )
        result = self.assert_matches_oracle(self.data, "A", "G")
        self.assertIsNone(result["path"])
        self.assertIsNone(result["distance"])
        self.assertTrue(math.isinf(result["distances"]["G"]))

    def test_tc04_disconnected_after_disable(self) -> None:
        updated = disable_edge(self.data, "E", "F")
        result = self.assert_matches_oracle(updated, "A", "F")
        self.assertIsNone(result["path"])

    def test_tc05_source_equals_target(self) -> None:
        result = run_route(self.data, "A", "A")
        self.assertEqual(result["path"], ["A"])
        self.assertEqual(result["distance"], 0)

    def test_tc06_bad_weights_rejected(self) -> None:
        for bad in (-1, -0.1, float("nan"), float("inf"), float("-inf"), True):
            with self.subTest(weight=bad):
                data = load_sample()
                data["edges"][0]["weight"] = bad
                self.assertNotEqual(validate_network(data), [])
                with self.assertRaises(ValueError):
                    run_route(data, "A", "F")

    def test_tc06_dijkstra_rejects_negative_adjacency_directly(self) -> None:
        with self.assertRaises(ValueError):
            dijkstra({"A": [("B", -1)], "B": []}, "A", "B")

    def test_tc06_unknown_source_rejected(self) -> None:
        with self.assertRaises(ValueError):
            run_route(self.data, "Z", "A")

    def test_tc07_tied_routes_return_one_optimal(self) -> None:
        data = {
            "directed": False,
            "nodes": [{"id": n, "label": f"Router {n}"} for n in "ABCD"],
            "edges": [
                {"source": "A", "target": "B", "weight": 2, "enabled": True},
                {"source": "B", "target": "D", "weight": 3, "enabled": True},
                {"source": "A", "target": "C", "weight": 3, "enabled": True},
                {"source": "C", "target": "D", "weight": 2, "enabled": True},
            ],
        }
        result = self.assert_matches_oracle(data, "A", "D")
        self.assertEqual(result["distance"], 5)
        self.assertIn(result["path"], (["A", "B", "D"], ["A", "C", "D"]))


class OracleSweepTests(unittest.TestCase):
    def test_all_pairs_every_single_edge_failure(self) -> None:
        base = load_sample()
        scenarios = [("none", base)] + [
            (f"{e['source']}-{e['target']}", disable_edge(base, e["source"], e["target"]))
            for e in base["edges"]
        ]
        node_ids = [node["id"] for node in base["nodes"]]
        for name, data in scenarios:
            for source in node_ids:
                for target in node_ids:
                    with self.subTest(disabled=name, source=source, target=target):
                        result = run_route(data, source, target)
                        expected = oracle_distance(data, source, target)
                        if expected is None:
                            self.assertIsNone(result["distance"])
                        else:
                            self.assertAlmostEqual(result["distance"], expected)


class ValidationTests(unittest.TestCase):
    def test_duplicate_node_rejected(self) -> None:
        data = load_sample()
        data["nodes"].append({"id": "A", "label": "Router A bis"})
        self.assertTrue(any("trùng" in e for e in validate_network(data)))
        with self.assertRaises(ValueError):
            build_adjacency(data)

    def test_missing_endpoint_rejected(self) -> None:
        data = load_sample()
        data["edges"].append(
            {"source": "A", "target": "Z", "weight": 1, "enabled": True}
        )
        self.assertNotEqual(validate_network(data), [])
        with self.assertRaises(ValueError):
            build_adjacency(data)

    def test_disabled_edge_in_json_not_in_adjacency(self) -> None:
        data = load_sample()
        for edge in data["edges"]:
            if (edge["source"], edge["target"]) == ("C", "B"):
                edge["enabled"] = False
        adjacency = build_adjacency(data)
        self.assertNotIn("B", [v for v, _ in adjacency["C"]])
        self.assertNotIn("C", [v for v, _ in adjacency["B"]])
        self.assertEqual(run_route(data, "A", "F")["distance"], 14)

    def test_enabled_defaults_to_true(self) -> None:
        data = load_sample()
        for edge in data["edges"]:
            del edge["enabled"]
        self.assertEqual(validate_network(data), [])
        self.assertEqual(run_route(data, "A", "F")["distance"], 13)

    def test_directed_graph_one_way(self) -> None:
        data = {
            "directed": True,
            "nodes": [{"id": n, "label": n} for n in "ABC"],
            "edges": [
                {"source": "A", "target": "B", "weight": 1},
                {"source": "B", "target": "C", "weight": 2},
            ],
        }
        self.assertEqual(run_route(data, "A", "C")["distance"], 3)
        self.assertIsNone(run_route(data, "C", "A")["path"])
        self.assertIsNone(oracle_distance(data, "C", "A"))


class VisualizationTests(unittest.TestCase):
    @staticmethod
    def trace(figure: go.Figure, name: str):
        return next((t for t in figure.data if t.name == name), None)

    def test_returns_plotly_figure_with_all_nodes_and_weights(self) -> None:
        figure = viz.draw_network(load_sample())
        self.assertIsInstance(figure, go.Figure)
        self.assertEqual(list(self.trace(figure, "Router").text), list("ABCDEF"))
        self.assertEqual(
            sorted(self.trace(figure, "Trọng số").text),
            sorted(str(w) for w in STANDARD_EDGES.values()),
        )

    def test_path_edges_highlighted(self) -> None:
        figure = viz.draw_network(load_sample(), path=["A", "C", "B", "D", "E", "F"])
        on_path = self.trace(figure, "Đường đi ngắn nhất")
        self.assertIsNotNone(on_path)
        self.assertEqual(len(on_path.x), 5 * 3)
        self.assertEqual(len(self.trace(figure, "Kết nối").x), 2 * 3)

    def test_failed_edge_drawn_differently(self) -> None:
        updated = disable_edge(load_sample(), "C", "B")
        figure = viz.draw_network(
            updated, path=["A", "B", "D", "E", "F"], failed_edge=("C", "B")
        )
        failed = self.trace(figure, "Kết nối vừa ngắt")
        self.assertIsNotNone(failed)
        self.assertEqual(failed.line.dash, "dash")
        self.assertEqual(len(failed.x), 3)

    def test_previously_disabled_edge_drawn_dotted(self) -> None:
        updated = disable_edge(load_sample(), "C", "B")
        figure = viz.draw_network(updated)
        self.assertEqual(self.trace(figure, "Kết nối đã ngắt").line.dash, "dot")

    def test_layout_is_deterministic_and_stable_after_disable(self) -> None:
        data = load_sample()
        first = self.trace(viz.draw_network(data), "Router")
        second = self.trace(viz.draw_network(data), "Router")
        third = self.trace(viz.draw_network(disable_edge(data, "C", "B")), "Router")
        self.assertEqual(list(first.x), list(second.x))
        self.assertEqual(list(first.x), list(third.x))
        self.assertEqual(list(first.y), list(third.y))

    def test_empty_network_does_not_crash(self) -> None:
        figure = viz.draw_network({"directed": False, "nodes": [], "edges": []})
        self.assertIsInstance(figure, go.Figure)

    def test_visualization_does_not_run_dijkstra(self) -> None:
        self.assertFalse(hasattr(viz, "dijkstra"))


if __name__ == "__main__":
    unittest.main(verbosity=2)
