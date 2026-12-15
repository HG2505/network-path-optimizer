"""Streamlit interface for the Network Path Optimizer."""

from __future__ import annotations

import json
from math import isfinite
from pathlib import Path
from typing import Any

import streamlit as st

from algorithms.dijkstra import dijkstra
from components.network_visualization import draw_network
from core.graph_manager import build_adjacency, disable_edge, validate_network


SAMPLE_NETWORK_PATH = Path(__file__).parent / "data" / "sample_network.json"


def _clear_route() -> None:
    st.session_state.route_result = None
    st.session_state.route_error = None
    st.session_state.failed_edge = None


def _reset_route_selectors() -> None:
    st.session_state.pop("route_source", None)
    st.session_state.pop("route_target", None)


def _reset_edge_selector() -> None:
    st.session_state.pop("edge_to_disable", None)


def _calculate_route(
    network_data: dict[str, Any], source: str, target: str
) -> None:
    """Run the shared Dijkstra implementation and store its result for display."""
    st.session_state.route_error = None
    try:
        adjacency = build_adjacency(network_data)
        st.session_state.route_result = dijkstra(
            adjacency, source, target=target
        )
    except ValueError as error:
        st.session_state.route_result = None
        st.session_state.route_error = str(error)


def _load_sample() -> dict[str, Any] | None:
    try:
        with SAMPLE_NETWORK_PATH.open("r", encoding="utf-8") as sample_file:
            network_data = json.load(sample_file)
    except FileNotFoundError:
        st.error(f"Không tìm thấy dữ liệu mạng mẫu: {SAMPLE_NETWORK_PATH}")
        return None
    except json.JSONDecodeError as error:
        st.error(f"File mạng mẫu không phải JSON hợp lệ: {error}")
        return None

    errors = validate_network(network_data)
    if errors:
        st.error("Dữ liệu mạng mẫu không hợp lệ: " + " ".join(errors))
        return None
    return network_data


def _edge_label(network_data: dict[str, Any], edge_index: int) -> str:
    edge = network_data["edges"][edge_index]
    direction = "→" if network_data["directed"] else "↔"
    return (
        f"{edge['source']} {direction} {edge['target']} "
        f"(trọng số {edge['weight']})"
    )


st.set_page_config(page_title="Network Path Optimizer", page_icon="🌐")
st.title("Network Path Optimizer")
st.caption("Mô phỏng mạng và tìm đường đi ngắn nhất bằng thuật toán Dijkstra.")

if "network_data" not in st.session_state:
    st.session_state.network_data = _load_sample()
    _clear_route()

if st.session_state.network_data is None:
    st.stop()

network_data = st.session_state.network_data
errors = validate_network(network_data)
if errors:
    st.error("Dữ liệu mạng hiện tại không hợp lệ: " + " ".join(errors))
    st.stop()

if st.button("Nạp lại mạng mẫu"):
    sample_data = _load_sample()
    if sample_data is not None:
        st.session_state.network_data = sample_data
        _clear_route()
        _reset_route_selectors()
        _reset_edge_selector()
        st.rerun()

enabled_edges = [
    edge for edge in network_data["edges"] if edge.get("enabled", True)
]
summary_columns = st.columns(2)
summary_columns[0].metric("Số router", len(network_data["nodes"]))
summary_columns[1].metric("Số kết nối đang bật", len(enabled_edges))

with st.expander("Danh sách kết nối", expanded=True):
    if enabled_edges:
        for edge in enabled_edges:
            direction = "→" if network_data["directed"] else "↔"
            st.write(
                f"{edge['source']} {direction} {edge['target']} "
                f"— trọng số {edge['weight']}"
            )
    else:
        st.info("Mạng chưa có kết nối đang bật.")

node_ids = [node["id"] for node in network_data["nodes"]]
with st.expander("Quản lý router", expanded=False):
    with st.form("add_node_form"):
        new_node_id = st.text_input("ID router mới")
        new_node_label = st.text_input("Nhãn router", value="Router mới")
        add_node = st.form_submit_button("Thêm router")

    if add_node:
        if not new_node_id.strip():
            st.error("ID router không được để trống.")
        elif new_node_id.strip() in node_ids:
            st.error(f"Router '{new_node_id.strip()}' đã tồn tại.")
        else:
            network_data["nodes"].append(
                {"id": new_node_id.strip(), "label": new_node_label}
            )
            _clear_route()
            st.rerun()

    if node_ids:
        node_to_remove = st.selectbox("Router cần xóa", node_ids)
        if st.button("Xóa router"):
            network_data["nodes"] = [
                node for node in network_data["nodes"]
                if node["id"] != node_to_remove
            ]
            network_data["edges"] = [
                edge for edge in network_data["edges"]
                if edge["source"] != node_to_remove
                and edge["target"] != node_to_remove
            ]
            _clear_route()
            _reset_route_selectors()
            _reset_edge_selector()
            st.rerun()
    else:
        st.info("Không còn router để xóa.")

with st.expander("Quản lý kết nối", expanded=False):
    if len(node_ids) >= 1:
        with st.form("add_edge_form"):
            source_options = node_ids
            target_options = node_ids
            col_source, col_target = st.columns(2)
            with col_source:
                new_edge_source = st.selectbox(
                    "Router nguồn", source_options, key="new_edge_source"
                )
            with col_target:
                new_edge_target = st.selectbox(
                    "Router đích", target_options, key="new_edge_target"
                )
            new_edge_weight = st.number_input(
                "Trọng số", min_value=0.0, value=1.0, step=1.0
            )
            add_edge = st.form_submit_button("Thêm kết nối")

        if add_edge:
            if not isfinite(new_edge_weight):
                st.error("Trọng số phải là số hữu hạn và không âm.")
            else:
                duplicate = None
                for edge in network_data["edges"]:
                    same_orientation = (
                        edge["source"] == new_edge_source
                        and edge["target"] == new_edge_target
                    )
                    reverse_orientation = (
                        not network_data["directed"]
                        and edge["source"] == new_edge_target
                        and edge["target"] == new_edge_source
                    )
                    if same_orientation or reverse_orientation:
                        duplicate = edge
                        break

                if duplicate is not None and duplicate.get("enabled", True):
                    st.warning("Kết nối này đã tồn tại; không thêm cạnh trùng.")
                elif duplicate is not None:
                    duplicate["weight"] = float(new_edge_weight)
                    duplicate["enabled"] = True
                    _clear_route()
                    _reset_edge_selector()
                    st.rerun()
                else:
                    network_data["edges"].append(
                        {
                            "source": new_edge_source,
                            "target": new_edge_target,
                            "weight": float(new_edge_weight),
                            "enabled": True,
                        }
                    )
                    _clear_route()
                    _reset_edge_selector()
                    st.rerun()
    else:
        st.info("Thêm ít nhất một router trước khi tạo kết nối.")

if not node_ids:
    st.info("Thêm router để tìm đường đi.")
else:
    st.subheader("Tìm đường đi")
    route_columns = st.columns(2)
    with route_columns[0]:
        source = st.selectbox("Nguồn", node_ids, key="route_source")
    with route_columns[1]:
        target = st.selectbox("Đích", node_ids, key="route_target")

    if st.button("Tìm đường đi", type="primary"):
        st.session_state.failed_edge = None
        _calculate_route(network_data, source, target)

    enabled_edge_indices = [
        index for index, edge in enumerate(network_data["edges"])
        if edge.get("enabled", True)
    ]
    if enabled_edge_indices:
        selected_edge_index = st.selectbox(
            "Cạnh cần ngắt",
            enabled_edge_indices,
            format_func=lambda index: _edge_label(network_data, index),
            key="edge_to_disable",
        )
        if st.button("Ngắt kết nối đã chọn"):
            selected_edge = network_data["edges"][selected_edge_index]
            updated_data = disable_edge(
                network_data, selected_edge["source"], selected_edge["target"]
            )
            st.session_state.network_data = updated_data
            st.session_state.failed_edge = (
                selected_edge["source"],
                selected_edge["target"],
            )
            _calculate_route(updated_data, source, target)
            st.rerun()
    else:
        st.info("Không còn kết nối đang bật để ngắt.")

    if st.session_state.route_error:
        st.error(f"Không thể tính đường đi: {st.session_state.route_error}")
    elif st.session_state.route_result is not None:
        route_result = st.session_state.route_result
        if route_result["path"] is None:
            st.warning("Không tìm thấy đường đi giữa hai router đã chọn.")
        else:
            st.success("Đường đi: " + " → ".join(route_result["path"]))
            st.metric("Tổng trọng số", route_result["distance"])

st.subheader("Sơ đồ mạng")
figure = draw_network(
    network_data,
    path=(
        st.session_state.route_result["path"]
        if st.session_state.route_result is not None
        else None
    ),
    failed_edge=st.session_state.failed_edge,
)
st.plotly_chart(figure, use_container_width=True)
