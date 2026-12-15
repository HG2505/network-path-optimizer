"""Validation and adjacency helpers for Network Path Optimizer."""

from __future__ import annotations

from copy import deepcopy
from math import isfinite
from numbers import Real
from typing import Any


def validate_network(network_data: dict[str, Any]) -> list[str]:
    """Return validation errors for data using the shared network schema."""
    errors: list[str] = []
    if not isinstance(network_data, dict):
        return ["Dữ liệu mạng phải là một object JSON."]

    if not isinstance(network_data.get("directed"), bool):
        errors.append("Trường 'directed' phải là true hoặc false.")

    nodes = network_data.get("nodes")
    if not isinstance(nodes, list):
        errors.append("Trường 'nodes' phải là một danh sách.")
        nodes = []

    node_ids: set[str] = set()
    for index, node in enumerate(nodes):
        if not isinstance(node, dict):
            errors.append(f"Node thứ {index + 1} phải là một object.")
            continue

        node_id = node.get("id")
        if not isinstance(node_id, str) or not node_id.strip():
            errors.append(f"Node thứ {index + 1} phải có id là chuỗi không rỗng.")
        elif node_id in node_ids:
            errors.append(f"Id node '{node_id}' bị trùng.")
        else:
            node_ids.add(node_id)

        if not isinstance(node.get("label"), str):
            errors.append(f"Node thứ {index + 1} phải có label dạng chuỗi.")

    edges = network_data.get("edges")
    if not isinstance(edges, list):
        errors.append("Trường 'edges' phải là một danh sách.")
        edges = []

    for index, edge in enumerate(edges):
        if not isinstance(edge, dict):
            errors.append(f"Edge thứ {index + 1} phải là một object.")
            continue

        source = edge.get("source")
        target = edge.get("target")
        if not isinstance(source, str) or source not in node_ids:
            errors.append(f"Edge thứ {index + 1} có source không tồn tại.")
        if not isinstance(target, str) or target not in node_ids:
            errors.append(f"Edge thứ {index + 1} có target không tồn tại.")

        weight = edge.get("weight")
        valid_weight = False
        if not isinstance(weight, bool) and isinstance(weight, Real):
            try:
                valid_weight = isfinite(float(weight)) and weight >= 0
            except (OverflowError, TypeError, ValueError):
                valid_weight = False
        if not valid_weight:
            errors.append(
                f"Edge thứ {index + 1} phải có weight hữu hạn và không âm."
            )

        if "enabled" in edge and not isinstance(edge["enabled"], bool):
            errors.append(f"Edge thứ {index + 1} có enabled không phải boolean.")

    return errors


def build_adjacency(
    network_data: dict[str, Any],
) -> dict[str, list[tuple[str, float]]]:
    """Build adjacency lists from enabled edges in a valid network."""
    errors = validate_network(network_data)
    if errors:
        raise ValueError("Dữ liệu mạng không hợp lệ: " + " ".join(errors))

    adjacency: dict[str, list[tuple[str, float]]] = {
        node["id"]: [] for node in network_data["nodes"]
    }
    directed = network_data["directed"]

    for edge in network_data["edges"]:
        if not edge.get("enabled", True):
            continue

        source = edge["source"]
        target = edge["target"]
        weight = float(edge["weight"])
        adjacency[source].append((target, weight))
        if not directed:
            adjacency[target].append((source, weight))

    return adjacency


def disable_edge(
    network_data: dict[str, Any], source: str, target: str
) -> dict[str, Any]:
    """Return a deep-copied network with the selected edge disabled."""
    errors = validate_network(network_data)
    if errors:
        raise ValueError("Dữ liệu mạng không hợp lệ: " + " ".join(errors))

    updated_data = deepcopy(network_data)
    directed = updated_data["directed"]
    for edge in updated_data["edges"]:
        matches = edge["source"] == source and edge["target"] == target
        if not directed:
            matches = matches or (
                edge["source"] == target and edge["target"] == source
            )
        if matches and edge.get("enabled", True):
            edge["enabled"] = False
            return updated_data

    raise ValueError(f"Không tìm thấy cạnh đang bật giữa '{source}' và '{target}'.")
