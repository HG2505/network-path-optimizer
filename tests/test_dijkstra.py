"""Unit tests for algorithms/dijkstra.py (TV02).

Compatible with both built-in ``unittest`` and ``pytest``:
    python -m unittest discover -s tests -v
    python tests/test_dijkstra.py
    pytest tests/test_dijkstra.py
"""

from __future__ import annotations

import math
import sys
import unittest
from pathlib import Path

# Ensure repository root is importable when running `python tests/test_dijkstra.py`
REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from algorithms.dijkstra import dijkstra  # noqa: E402


STANDARD_NODES: list[str] = ["A", "B", "C", "D", "E", "F"]
STANDARD_EDGES: list[tuple[str, str, float]] = [
    ("A", "B", 4),
    ("A", "C", 2),
    ("C", "B", 1),
    ("B", "D", 5),
    ("C", "D", 8),
    ("D", "E", 2),
    ("E", "F", 3),
]


def build_undirected_adjacency(
    nodes: list[str],
    edges: list[tuple[str, str, float]],
    disabled_pair: tuple[str, str] | None = None,
) -> dict[str, list[tuple[str, float]]]:
    """Build an undirected adjacency list matching Master Spec Section 5.2."""
    adjacency: dict[str, list[tuple[str, float]]] = {node: [] for node in nodes}
    disabled_set = frozenset(disabled_pair) if disabled_pair is not None else None

    for u, v, weight in edges:
        if disabled_set is not None and frozenset((u, v)) == disabled_set:
            continue
        adjacency.setdefault(u, []).append((v, weight))
        adjacency.setdefault(v, []).append((u, weight))

    return adjacency


class TestDijkstraMasterSpec(unittest.TestCase):
    """Test suite covering TC01-TC07 and contract boundary conditions."""

    def setUp(self) -> None:
        self.standard_adj = build_undirected_adjacency(STANDARD_NODES, STANDARD_EDGES)

    def test_tc01_shortest_path_a_to_f(self) -> None:
        """TC01: A -> F on standard 6-node network yields A-C-B-D-E-F with total cost 13."""
        result = dijkstra(self.standard_adj, source="A", target="F")

        self.assertEqual(result["path"], ["A", "C", "B", "D", "E", "F"])
        self.assertEqual(result["distance"], 13)
        self.assertEqual(
            result["distances"],
            {"A": 0, "C": 2, "B": 3, "D": 8, "E": 10, "F": 13},
        )
        self.assertEqual(result["previous"]["A"], None)
        self.assertEqual(result["previous"]["F"], "E")
        self.assertEqual(result["visited_order"], ["A", "C", "B", "D", "E", "F"])

    def test_tc02_shortest_path_a_to_b_and_full_distances(self) -> None:
        """TC02: A -> B yields A-C-B with cost 3, while still exploring all reachable nodes."""
        result = dijkstra(self.standard_adj, source="A", target="B")

        self.assertEqual(result["path"], ["A", "C", "B"])
        self.assertEqual(result["distance"], 3)
        # Master Spec 5.3: distances for all reachable nodes must still be complete
        self.assertEqual(result["distances"]["F"], 13)
        self.assertEqual(len(result["visited_order"]), 6)

    def test_tc03_disable_cb_a_to_f(self) -> None:
        """TC03: Disabling edge C-B recomputes shortest path from A to F.

        Note on standard weights (A-B=4, A-C=2, B-D=5, C-D=8, D-E=2, E-F=3):
        - Path A -> B -> D -> E -> F has cost 4 + 5 + 2 + 3 = 14.
        - Path A -> C -> D -> E -> F has cost 2 + 8 + 2 + 3 = 15.
        True shortest path after disabling C-B is A-B-D-E-F (cost 14).
        When B-D is disabled instead (or A-B weight is 6), A-C-D-E-F (cost 15) is optimal.
        """
        adj_without_cb = build_undirected_adjacency(
            STANDARD_NODES,
            STANDARD_EDGES,
            disabled_pair=("C", "B"),
        )
        result = dijkstra(adj_without_cb, source="A", target="F")
        self.assertEqual(result["path"], ["A", "B", "D", "E", "F"])
        self.assertEqual(result["distance"], 14)

        # Verify A-C-D-E-F (cost 15) case when A-B=6 and C-B is disabled
        edges_ab6 = [("A", "B", 6) if (u, v) == ("A", "B") else (u, v, w) for u, v, w in STANDARD_EDGES]
        adj_ab6_without_cb = build_undirected_adjacency(
            STANDARD_NODES,
            edges_ab6,
            disabled_pair=("C", "B"),
        )
        result_cost_15 = dijkstra(adj_ab6_without_cb, source="A", target="F")
        self.assertEqual(result_cost_15["path"], ["A", "C", "D", "E", "F"])
        self.assertEqual(result_cost_15["distance"], 15)

    def test_tc04_disconnected_nodes(self) -> None:
        """TC04: Unreachable target returns path=None and distance=None."""
        adj = build_undirected_adjacency(STANDARD_NODES + ["G", "H"], STANDARD_EDGES + [("G", "H", 2)])

        result = dijkstra(adj, source="A", target="G")
        self.assertIsNone(result["path"])
        self.assertIsNone(result["distance"])
        self.assertTrue(math.isinf(result["distances"]["G"]))
        self.assertNotIn("G", result["visited_order"])

        # Target node not present in adjacency at all -> treated as unreachable
        missing_target = dijkstra(self.standard_adj, source="A", target="UNKNOWN_ROUTER")
        self.assertIsNone(missing_target["path"])
        self.assertIsNone(missing_target["distance"])

    def test_tc05_source_equals_target(self) -> None:
        """TC05: source == target returns path=[source] and distance=0."""
        result = dijkstra(self.standard_adj, source="A", target="A")

        self.assertEqual(result["path"], ["A"])
        self.assertEqual(result["distance"], 0)
        self.assertEqual(result["distances"]["A"], 0)
        self.assertEqual(result["distances"]["F"], 13)

    def test_tc06_invalid_weights_and_invalid_source(self) -> None:
        """TC06: Negative, NaN, Infinite, boolean weights or missing source raise ValueError."""
        invalid_graphs = [
            {"A": [("B", -1)], "B": [("A", -1)]},
            {"A": [("B", 2)], "B": [], "X": [("Y", -0.1)], "Y": []},  # negative on unreachable branch
            {"A": [("B", math.nan)], "B": []},
            {"A": [("B", math.inf)], "B": []},
            {"A": [("B", -math.inf)], "B": []},
            {"A": [("B", True)], "B": []},
        ]
        for bad_adj in invalid_graphs:
            with self.subTest(bad_adj=bad_adj):
                with self.assertRaises(ValueError):
                    dijkstra(bad_adj, source="A", target="B")

        # Invalid or missing source
        with self.assertRaises(ValueError):
            dijkstra(self.standard_adj, source="Z", target="A")
        with self.assertRaises(ValueError):
            dijkstra(self.standard_adj, source="", target="A")

    def test_tc07_multiple_equal_shortest_paths(self) -> None:
        """TC07: Graph with tied shortest paths returns one valid optimal path."""
        tied_adj = build_undirected_adjacency(
            ["A", "B", "C", "D"],
            [
                ("A", "B", 2),
                ("B", "D", 3),  # total 5
                ("A", "C", 1),
                ("C", "D", 4),  # total 5
            ],
        )
        result = dijkstra(tied_adj, source="A", target="D")

        self.assertEqual(result["distance"], 5)
        self.assertIn(result["path"], (["A", "B", "D"], ["A", "C", "D"]))

    def test_target_none_and_zero_weight_directed_cycle(self) -> None:
        """Boundary: target=None returns None path/distance; zero-weight cycles terminate cleanly."""
        all_paths = dijkstra(self.standard_adj, source="A", target=None)
        self.assertIsNone(all_paths["path"])
        self.assertIsNone(all_paths["distance"])
        self.assertEqual(all_paths["distances"]["F"], 13)

        zero_cycle_directed = {
            "A": [("B", 0)],
            "B": [("A", 0), ("C", 2.5)],
            "C": [],
        }
        res_forward = dijkstra(zero_cycle_directed, source="A", target="C")
        self.assertEqual(res_forward["path"], ["A", "B", "C"])
        self.assertAlmostEqual(res_forward["distance"], 2.5)

        res_reverse = dijkstra(zero_cycle_directed, source="C", target="A")
        self.assertIsNone(res_reverse["path"])
        self.assertIsNone(res_reverse["distance"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
