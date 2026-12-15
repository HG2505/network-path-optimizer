"""Custom Dijkstra shortest-path implementation for Network Path Optimizer.

Owned by: TV02 (Dijkstra Algorithm)
Complexity: O((|V| + |E|) log |V|) using an adjacency list and binary min-heap (heapq).
"""

from __future__ import annotations

import heapq
import math
from typing import Any


def _validate_and_collect_nodes(
    adjacency: dict[str, list[tuple[str, float]]],
    source: str,
    target: str | None,
) -> list[str]:
    """Validate adjacency structure, node identifiers, and non-negative finite weights.

    Returns an ordered list of all unique nodes present in the graph.
    Raises ValueError if any contract requirement is violated.
    """
    if not isinstance(adjacency, dict):
        raise ValueError("adjacency must be a dictionary mapping node IDs to neighbor lists.")

    if not isinstance(source, str) or not source.strip():
        raise ValueError(f"source must be a non-empty string, got {source!r}.")

    if source not in adjacency:
        raise ValueError(f"source node {source!r} does not exist in adjacency.")

    if target is not None and (not isinstance(target, str) or not target.strip()):
        raise ValueError(f"target must be None or a non-empty string, got {target!r}.")

    seen: set[str] = set()
    all_nodes: list[str] = []

    for node in adjacency:
        if not isinstance(node, str) or not node.strip():
            raise ValueError(f"Node ID must be a non-empty string, got {node!r}.")
        if node not in seen:
            seen.add(node)
            all_nodes.append(node)

    for node, neighbors in adjacency.items():
        if not isinstance(neighbors, (list, tuple)):
            raise ValueError(f"Neighbors of node {node!r} must be a list of (neighbor, weight) tuples.")

        for entry in neighbors:
            if not isinstance(entry, (tuple, list)) or len(entry) != 2:
                raise ValueError(
                    f"Invalid edge entry {entry!r} for node {node!r}; expected (neighbor, weight)."
                )

            neighbor, weight = entry
            if not isinstance(neighbor, str) or not neighbor.strip():
                raise ValueError(
                    f"Neighbor ID in edge from {node!r} must be a non-empty string, got {neighbor!r}."
                )

            if isinstance(weight, bool) or not isinstance(weight, (int, float)):
                raise ValueError(
                    f"Edge ({node!r} -> {neighbor!r}) weight must be a real number, got {weight!r}."
                )

            if not math.isfinite(weight) or weight < 0:
                raise ValueError(
                    f"Edge ({node!r} -> {neighbor!r}) has invalid weight {weight!r}; "
                    "Dijkstra requires finite, non-negative weights."
                )

            if neighbor not in seen:
                seen.add(neighbor)
                all_nodes.append(neighbor)

    return all_nodes


def _reconstruct_path(
    previous: dict[str, str | None],
    source: str,
    target: str,
) -> list[str] | None:
    """Reconstruct shortest path from source to target via the previous-node map."""
    reversed_path: list[str] = []
    current: str | None = target

    while current is not None:
        reversed_path.append(current)
        if current == source:
            break
        current = previous.get(current)

    if not reversed_path or reversed_path[-1] != source:
        return None

    reversed_path.reverse()
    return reversed_path


def dijkstra(
    adjacency: dict[str, list[tuple[str, float]]],
    source: str,
    target: str | None = None,
) -> dict[str, Any]:
    """Compute shortest paths from ``source`` using Dijkstra's algorithm with a min-heap.

    Args:
        adjacency: Graph adjacency list ``{node_id: [(neighbor_id, weight), ...]}``.
        source: Starting node ID (must exist in ``adjacency``).
        target: Optional destination node ID. Even when provided, all reachable
            vertices from ``source`` are explored so ``distances`` is complete.

    Returns:
        A dictionary containing:
            - ``path`` (list[str] | None): Shortest node sequence from ``source`` to ``target``,
              or ``None`` if ``target`` is ``None`` or unreachable.
            - ``distance`` (float | int | None): Total shortest weight to ``target``,
              ``0`` when ``source == target``, or ``None`` if ``target`` is ``None`` or unreachable.
            - ``distances`` (dict[str, float]): Shortest distances from ``source`` to every node
              (unreachable nodes have value ``math.inf``).
            - ``previous`` (dict[str, str | None]): Predecessor map for shortest-path tree.
            - ``visited_order`` (list[str]): Order in which reachable nodes were finalized.

    Raises:
        ValueError: If ``source`` is missing/invalid or any edge weight is negative, NaN, or infinite.
    """
    all_nodes = _validate_and_collect_nodes(adjacency, source, target)

    distances: dict[str, float] = {node: math.inf for node in all_nodes}
    previous: dict[str, str | None] = {node: None for node in all_nodes}
    distances[source] = 0

    visited_order: list[str] = []
    visited: set[str] = set()
    heap: list[tuple[float, str]] = [(0, source)]

    while heap:
        current_distance, current_node = heapq.heappop(heap)

        if current_distance > distances[current_node] or current_node in visited:
            continue

        visited.add(current_node)
        visited_order.append(current_node)

        for neighbor, weight in adjacency.get(current_node, []):
            candidate = current_distance + weight
            if candidate < distances[neighbor]:
                distances[neighbor] = candidate
                previous[neighbor] = current_node
                heapq.heappush(heap, (candidate, neighbor))

    path: list[str] | None = None
    distance: float | int | None = None

    if target is not None:
        if target == source:
            path = [source]
            distance = 0
        elif target in distances and math.isfinite(distances[target]):
            path = _reconstruct_path(previous, source, target)
            if path is not None:
                distance = distances[target]

    return {
        "path": path,
        "distance": distance,
        "distances": distances,
        "previous": previous,
        "visited_order": visited_order,
    }
