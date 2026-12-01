"""
app.py
Simple, interactive Flask Web Dashboard for the Mini-Courier Planner Capstone Project.
Student: Parikshit Chauhan | Roll No: 2501730398
Course: Design & Analysis of Algorithms (ETCCDA302)
Faculty: Dr. Shweta Agarwal | K.R. Mangalam University
"""

import os
import json
import time
from typing import Dict, Any, List, Tuple
from flask import Flask, render_template, request, jsonify, send_file

from src.models import Parcel, DeliveryGraph
from src.sorting import prioritize_parcels
from src.knapsack import solve_01_knapsack, greedy_knapsack_heuristic
from src.shortest_path import dijkstra_shortest_path, reconstruct_path, compute_all_pairs_shortest_paths
from src.tsp_route import nearest_neighbor_tsp, two_opt_optimize
from benchmark import (
    benchmark_sorting,
    benchmark_knapsack,
    benchmark_dijkstra,
    benchmark_tsp,
)

app = Flask(__name__)

DATASET_PATHS = {
    "small": os.path.join("data", "sample_small.json"),
    "medium": os.path.join("data", "sample_medium.json"),
    "large": os.path.join("data", "sample_large.json"),
}


def load_raw_dataset(dataset_key: str) -> Dict[str, Any]:
    path = DATASET_PATHS.get(dataset_key, DATASET_PATHS["small"])
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def execute_planner_pipeline(payload: Dict[str, Any]) -> Dict[str, Any]:
    """
    Executes Phases 1-4 of the Mini-Courier Planner and returns structured JSON
    for dashboard visualization.
    """
    depot = str(payload.get("depot", "D0"))
    capacity = int(payload.get("vehicle_capacity_kg", 15))
    if capacity < 0:
        raise ValueError(f"Vehicle capacity cannot be negative (got {capacity}).")

    sort_algo = payload.get("sort_algorithm", "merge_sort")
    sort_criterion = payload.get("sort_criterion", "deadline_and_priority")
    use_two_opt = bool(payload.get("use_two_opt", True))

    graph_data = payload["graph"]
    graph = DeliveryGraph.from_dict(graph_data)
    graph_nodes = set(graph.get_nodes())
    if depot not in graph_nodes:
        raise ValueError(f"Central Depot '{depot}' is missing from the road network graph.")

    parcels = [Parcel.from_dict(p) for p in payload["parcels"]]
    for p in parcels:
        if p.destination not in graph_nodes:
            raise ValueError(f"Parcel '{p.id}' destination '{p.destination}' does not exist in the road graph.")

    # --- STAGE 1: Sorting (Phase 2) ---
    t0 = time.perf_counter()
    prioritized = prioritize_parcels(parcels, algorithm=sort_algo, criterion=sort_criterion)
    sort_time_ms = (time.perf_counter() - t0) * 1000.0

    # --- STAGE 2: 0/1 Knapsack DP & Greedy Comparison (Phase 2) ---
    t1 = time.perf_counter()
    knap_res = solve_01_knapsack(prioritized, capacity)
    knapsack_time_ms = (time.perf_counter() - t1) * 1000.0

    gr_val, gr_wt, gr_selected = greedy_knapsack_heuristic(prioritized, capacity)
    selected_idx_set = set(knap_res.selected_indices)

    sorted_parcels_out = []
    for idx, p in enumerate(prioritized):
        d = p.to_dict()
        d["rank"] = idx + 1
        d["selected"] = idx in selected_idx_set
        sorted_parcels_out.append(d)

    # Include DP table if reasonable size for browser rendering
    dp_table_data = None
    if len(prioritized) <= 30 and capacity <= 60:
        row_labels = ["Base (0)"] + [f"{p.id} (w={p.weight}, v={p.priority})" for p in prioritized]
        dp_table_data = {
            "rows": knap_res.dp_table,
            "row_labels": row_labels,
            "col_headers": list(range(capacity + 1)),
            "selected_row_indices": [i + 1 for i in knap_res.selected_indices],
        }

    # --- STAGE 3: Dijkstra Shortest Paths (Phase 3) ---
    t2 = time.perf_counter()
    depot_dists, depot_preds = dijkstra_shortest_path(graph, depot)
    dijkstra_rows = []
    for node in sorted(graph.get_nodes()):
        dist = depot_dists.get(node, float("inf"))
        path = reconstruct_path(depot_preds, node) if dist < float("inf") else []
        dijkstra_rows.append({
            "node": node,
            "label": graph.node_metadata.get(node, {}).get("label", node),
            "distance_km": None if dist == float("inf") else round(dist, 2),
            "path": path,
        })

    destinations = [p.destination for p in knap_res.selected_parcels]
    unique_stops = list(dict.fromkeys(destinations))
    active_nodes = [depot] + [s for s in unique_stops if s != depot]

    dist_mat, path_mat = compute_all_pairs_shortest_paths(graph, active_nodes)
    dijkstra_time_ms = (time.perf_counter() - t2) * 1000.0

    # --- STAGE 4: Nearest Neighbor TSP & Optional 2-Opt (Phase 3) ---
    t3 = time.perf_counter()
    nn_plan = nearest_neighbor_tsp(depot, unique_stops, dist_mat, path_mat)
    final_plan = two_opt_optimize(nn_plan, dist_mat, path_mat) if use_two_opt else nn_plan
    tsp_time_ms = (time.perf_counter() - t3) * 1000.0

    total_time_ms = sort_time_ms + knapsack_time_ms + dijkstra_time_ms + tsp_time_ms

    return {
        "meta": {
            "student_name": "Parikshit Chauhan",
            "roll_number": "2501730398",
            "course": "Design & Analysis of Algorithms (ETCCDA302)",
            "faculty": "Dr. Shweta Agarwal",
            "depot": depot,
            "capacity_kg": capacity,
            "sort_algorithm": sort_algo,
            "sort_criterion": sort_criterion,
            "use_two_opt": use_two_opt,
        },
        "summary": {
            "total_parcels": len(parcels),
            "loaded_parcels": len(knap_res.selected_parcels),
            "total_weight": knap_res.total_weight,
            "capacity_kg": capacity,
            "utilization_pct": round((knap_res.total_weight / capacity) * 100, 1) if capacity > 0 else 0.0,
            "dp_priority_score": knap_res.max_value,
            "greedy_priority_score": gr_val,
            "greedy_weight": gr_wt,
            "dp_gain_pct": round(((knap_res.max_value - gr_val) / gr_val) * 100, 1) if gr_val > 0 else 0.0,
            "nn_distance_km": nn_plan.total_distance,
            "final_distance_km": final_plan.total_distance,
            "two_opt_saved_km": round(nn_plan.total_distance - final_plan.total_distance, 2),
            "active_stops_count": len(unique_stops),
            "graph_nodes_count": len(graph.get_nodes()),
            "graph_edges_count": len(graph.to_dict()["edges"]),
        },
        "timings_ms": {
            "sorting": round(sort_time_ms, 4),
            "knapsack": round(knapsack_time_ms, 4),
            "dijkstra": round(dijkstra_time_ms, 4),
            "tsp": round(tsp_time_ms, 4),
            "total": round(total_time_ms, 4),
        },
        "graph": graph.to_dict(),
        "parcels_sorted": sorted_parcels_out,
        "selected_parcels": [p.to_dict() for p in knap_res.selected_parcels],
        "dp_table": dp_table_data,
        "dijkstra_from_depot": dijkstra_rows,
        "route": {
            "stop_sequence": final_plan.stop_sequence,
            "full_road_path": final_plan.full_road_path,
            "total_distance": final_plan.total_distance,
            "leg_details": final_plan.leg_details,
            "nn_stop_sequence": nn_plan.stop_sequence,
            "nn_total_distance": nn_plan.total_distance,
        },
    }


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/api/dataset/<dataset_key>", methods=["GET"])
def get_dataset(dataset_key: str):
    if dataset_key not in DATASET_PATHS:
        return jsonify({"error": f"Unknown dataset '{dataset_key}'"}), 404
    raw = load_raw_dataset(dataset_key)
    return jsonify(raw)


@app.route("/api/plan", methods=["POST"])
def api_plan():
    try:
        payload = request.get_json(force=True)
        if not payload or "graph" not in payload or "parcels" not in payload:
            return jsonify({"error": "Invalid payload: 'graph' and 'parcels' are required."}), 400
        result = execute_planner_pipeline(payload)
        return jsonify(result)
    except Exception as exc:
        return jsonify({"error": str(exc)}), 400


@app.route("/api/benchmarks", methods=["GET"])
def api_benchmarks():
    """Runs Phase 4 scaling benchmarks live and returns JSON metrics."""
    sort_sizes = [10, 50, 100, 250, 500, 1000]
    knap_sizes = [10, 25, 50, 100, 150, 250]
    graph_sizes = [10, 25, 50, 100, 200, 400]
    tsp_sizes = [5, 15, 30, 60, 120, 250]

    sort_res = benchmark_sorting(sort_sizes)
    knap_res = benchmark_knapsack(knap_sizes)
    dijk_res = benchmark_dijkstra(graph_sizes)
    tsp_res = benchmark_tsp(tsp_sizes)

    return jsonify({
        "sorting": {
            "sizes": sort_sizes,
            "merge_sort": [round(x, 4) for x in sort_res["merge_sort"]],
            "quick_sort": [round(x, 4) for x in sort_res["quick_sort"]],
            "builtin_timsort": [round(x, 4) for x in sort_res["builtin_timsort"]],
        },
        "knapsack": {
            "sizes": knap_sizes,
            "capacities": [n * 2 for n in knap_sizes],
            "dp_01_knapsack": [round(x, 4) for x in knap_res["dp_01_knapsack"]],
            "greedy_heuristic": [round(x, 4) for x in knap_res["greedy_heuristic"]],
        },
        "dijkstra": {
            "sizes": graph_sizes,
            "times_ms": [round(x, 4) for x in dijk_res],
        },
        "tsp": {
            "sizes": tsp_sizes,
            "times_ms": [round(x, 4) for x in tsp_res],
        },
    })


@app.route("/report-pdf", methods=["GET"])
def download_pdf_report():
    pdf_path = os.path.abspath("Mini_Courier_Planner_Capstone_Report.pdf")
    if os.path.exists(pdf_path):
        return send_file(pdf_path, as_attachment=False)
    return jsonify({"error": "PDF report not found."}), 404


if __name__ == "__main__":
    print("=================================================================")
    print("  MINI-COURIER PLANNER WEB DASHBOARD")
    print("  Student: Parikshit Chauhan | Roll No: 2501730398")
    print("  Course: Design & Analysis of Algorithms (ETCCDA302)")
    print("  Running at: http://127.0.0.1:5000")
    print("=================================================================")
    app.run(host="127.0.0.1", port=5000, debug=False)
