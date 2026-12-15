from __future__ import annotations

from collections import deque
from typing import Any

import plotly.graph_objects as go

COMPONENT_GAP = 1.5

COLOR_EDGE = "#9aa5b1"
COLOR_EDGE_DISABLED = "#cbd2d9"
COLOR_PATH = "#1f6feb"
COLOR_FAILED = "#d1242f"
COLOR_NODE = "#ffffff"
COLOR_NODE_BORDER = "#52606d"
COLOR_SOURCE = "#1a7f37"
COLOR_TARGET = "#bf8700"


def _compute_layout(network_data: dict[str, Any]) -> dict[str, tuple[float, float]]:
    node_ids = [node["id"] for node in network_data.get("nodes", [])]
    neighbors: dict[str, list[str]] = {node_id: [] for node_id in node_ids}
    for edge in network_data.get("edges", []):
        source, target = edge.get("source"), edge.get("target")
        if source in neighbors and target in neighbors and source != target:
            neighbors[source].append(target)
            neighbors[target].append(source)
    order = {node_id: index for index, node_id in enumerate(node_ids)}

    positions: dict[str, tuple[float, float]] = {}
    seen: set[str] = set()
    top = 0.0
    for start in node_ids:
        if start in seen:
            continue
        layers: list[list[str]] = []
        seen.add(start)
        queue = deque([(start, 0)])
        while queue:
            node, depth = queue.popleft()
            if depth == len(layers):
                layers.append([])
            layers[depth].append(node)
            for nxt in sorted(neighbors[node], key=order.__getitem__):
                if nxt not in seen:
                    seen.add(nxt)
                    queue.append((nxt, depth + 1))

        height = max(len(layer) for layer in layers)
        for column, layer in enumerate(layers):
            layer.sort(key=order.__getitem__)
            for row, node in enumerate(layer):
                offset = (len(layer) - 1) / 2 - row
                positions[node] = (float(column), top - (height - 1) / 2 + offset)
        top -= height - 1 + COMPONENT_GAP
    return positions


def _edge_key(source: str, target: str, directed: bool) -> tuple[str, ...]:
    if directed:
        return (source, target)
    return tuple(sorted((source, target)))


def _path_edge_keys(path: list[str] | None, directed: bool) -> set[tuple[str, ...]]:
    if not path or len(path) < 2:
        return set()
    return {_edge_key(u, v, directed) for u, v in zip(path, path[1:])}


def _format_weight(weight: Any) -> str:
    if isinstance(weight, float) and weight.is_integer():
        return str(int(weight))
    return str(weight)


def _line_trace(
    segments: list[tuple[tuple[float, float], tuple[float, float]]],
    name: str,
    color: str,
    width: float,
    dash: str = "solid",
) -> go.Scatter:
    xs: list[float | None] = []
    ys: list[float | None] = []
    for (x0, y0), (x1, y1) in segments:
        xs += [x0, x1, None]
        ys += [y0, y1, None]
    return go.Scatter(
        x=xs,
        y=ys,
        mode="lines",
        name=name,
        line={"color": color, "width": width, "dash": dash},
        hoverinfo="skip",
    )


def draw_network(
    network_data: dict[str, Any],
    path: list[str] | None = None,
    failed_edge: tuple[str, str] | None = None,
) -> go.Figure:
    figure = go.Figure()
    nodes = network_data.get("nodes", [])
    edges = network_data.get("edges", [])
    directed = bool(network_data.get("directed", False))

    figure.update_layout(
        showlegend=True,
        legend={"orientation": "h", "y": -0.05},
        margin={"l": 10, "r": 10, "t": 10, "b": 10},
        plot_bgcolor="white",
        xaxis={"visible": False},
        yaxis={"visible": False},
        height=420,
    )

    if not nodes:
        figure.add_annotation(
            text="Chưa có router nào để hiển thị.",
            showarrow=False,
            x=0.5,
            y=0.5,
            xref="paper",
            yref="paper",
        )
        return figure

    positions = _compute_layout(network_data)
    xs = [x for x, _ in positions.values()]
    ys = [y for _, y in positions.values()]
    figure.update_xaxes(range=[min(xs) - 0.4, max(xs) + 0.4])
    figure.update_yaxes(range=[min(ys) - 0.6, max(ys) + 0.6])
    path_keys = _path_edge_keys(path, directed)
    failed_key = (
        _edge_key(failed_edge[0], failed_edge[1], directed) if failed_edge else None
    )

    normal, on_path, disabled, failed = [], [], [], []
    label_x, label_y, label_text = [], [], []
    for edge in edges:
        source, target = edge.get("source"), edge.get("target")
        if source not in positions or target not in positions:
            continue
        segment = (positions[source], positions[target])
        key = _edge_key(source, target, directed)
        enabled = edge.get("enabled", True)

        if not enabled and key == failed_key:
            failed.append(segment)
        elif not enabled:
            disabled.append(segment)
        elif key in path_keys:
            on_path.append(segment)
        else:
            normal.append(segment)

        (x0, y0), (x1, y1) = segment
        label_x.append((x0 + x1) / 2)
        label_y.append((y0 + y1) / 2)
        label_text.append(_format_weight(edge.get("weight")))

    if normal:
        figure.add_trace(_line_trace(normal, "Kết nối", COLOR_EDGE, 2))
    if disabled:
        figure.add_trace(
            _line_trace(disabled, "Kết nối đã ngắt", COLOR_EDGE_DISABLED, 2, "dot")
        )
    if failed:
        figure.add_trace(
            _line_trace(failed, "Kết nối vừa ngắt", COLOR_FAILED, 3, "dash")
        )
        figure.add_trace(
            go.Scatter(
                x=[a[0] + 0.3 * (b[0] - a[0]) for a, b in failed],
                y=[a[1] + 0.3 * (b[1] - a[1]) for a, b in failed],
                mode="markers",
                marker={"symbol": "x", "size": 16, "color": COLOR_FAILED},
                showlegend=False,
                hoverinfo="skip",
            )
        )
    if on_path:
        figure.add_trace(
            _line_trace(on_path, "Đường đi ngắn nhất", COLOR_PATH, 5)
        )

    if directed:
        for edge in edges:
            source, target = edge.get("source"), edge.get("target")
            if source not in positions or target not in positions:
                continue
            (x0, y0), (x1, y1) = positions[source], positions[target]
            figure.add_annotation(
                x=x0 + 0.8 * (x1 - x0),
                y=y0 + 0.8 * (y1 - y0),
                ax=x0 + 0.6 * (x1 - x0),
                ay=y0 + 0.6 * (y1 - y0),
                xref="x",
                yref="y",
                axref="x",
                ayref="y",
                showarrow=True,
                arrowhead=2,
                arrowsize=1.2,
                arrowcolor=COLOR_NODE_BORDER,
                text="",
            )

    figure.add_trace(
        go.Scatter(
            x=label_x,
            y=label_y,
            mode="markers+text",
            text=label_text,
            textfont={"size": 13, "color": "#323f4b"},
            marker={"symbol": "square", "size": 22, "color": "white"},
            name="Trọng số",
            showlegend=False,
            hoverinfo="skip",
        )
    )

    source_id = path[0] if path else None
    target_id = path[-1] if path else None
    path_nodes = set(path or [])
    node_x, node_y, node_text, node_hover, node_color, node_border = (
        [], [], [], [], [], []
    )
    for node in nodes:
        node_id = node["id"]
        x, y = positions[node_id]
        node_x.append(x)
        node_y.append(y)
        node_text.append(node_id)
        node_hover.append(f"{node_id}: {node.get('label', node_id)}")
        if node_id == source_id:
            node_color.append("#dafbe1")
            node_border.append(COLOR_SOURCE)
        elif node_id == target_id:
            node_color.append("#fff8c5")
            node_border.append(COLOR_TARGET)
        elif node_id in path_nodes:
            node_color.append("#ddf4ff")
            node_border.append(COLOR_PATH)
        else:
            node_color.append(COLOR_NODE)
            node_border.append(COLOR_NODE_BORDER)

    figure.add_trace(
        go.Scatter(
            x=node_x,
            y=node_y,
            mode="markers+text",
            text=node_text,
            textposition="middle center",
            textfont={"size": 14, "color": "#1f2933"},
            hovertext=node_hover,
            hoverinfo="text",
            marker={
                "size": 38,
                "color": node_color,
                "line": {"width": 3, "color": node_border},
            },
            name="Router",
            showlegend=False,
        )
    )
    return figure
