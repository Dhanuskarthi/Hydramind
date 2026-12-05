"""
Flood-Aware Road-Network Evacuation Routing Service
===================================================
Uses OSMnx + NetworkX to compute shortest-path drivable routes from a village
to the nearest shelter while penalizing/removing edges intersecting CRITICAL or
HIGH flood cells. Falls back honestly to straight-line demo distance if the
OSM road graph is unreachable.
"""

from __future__ import annotations

import logging
from typing import Any, Optional

logger = logging.getLogger(__name__)


class RoadRoutingService:
    def compute_route(
        self,
        origin_lat: float,
        origin_lon: float,
        shelter_lat: float,
        shelter_lon: float,
        flooded_geometries: Optional[list] = None,
    ) -> dict[str, Any]:
        try:
            import networkx as nx
            import osmnx as ox
            from shapely.geometry import Point

            mid_lat = (origin_lat + shelter_lat) / 2.0
            mid_lon = (origin_lon + shelter_lon) / 2.0
            graph = ox.graph_from_point((mid_lat, mid_lon), dist=6000, network_type="drive")

            # Penalize/remove road edges intersecting flooded polygons
            removed_edges = 0
            if flooded_geometries:
                from shapely.ops import unary_union

                flood_union = unary_union(flooded_geometries)
                to_remove = []
                for u, v, k, data in graph.edges(keys=True, data=True):
                    geom = data.get("geometry")
                    if geom is None:
                        u_node = graph.nodes[u]
                        geom = Point(u_node["x"], u_node["y"])
                    if geom.intersects(flood_union):
                        to_remove.append((u, v, k))
                for edge in to_remove:
                    graph.remove_edge(*edge)
                    removed_edges += 1

            orig_node = ox.nearest_nodes(graph, origin_lon, origin_lat)
            dest_node = ox.nearest_nodes(graph, shelter_lon, shelter_lat)
            node_path = nx.shortest_path(graph, orig_node, dest_node, weight="length")
            route_length_m = nx.shortest_path_length(graph, orig_node, dest_node, weight="length")
            coords = [[graph.nodes[n]["y"], graph.nodes[n]["x"]] for n in node_path]

            return {
                "road_network_checked": True,
                "flood_road_avoidance": bool(flooded_geometries),
                "avoided_flooded_edges": removed_edges,
                "distance_km": round(float(route_length_m) / 1000.0, 2),
                "route_coordinates": coords,
                "route_safety_status": "ROAD_GRAPH_FLOOD_AWARE" if flooded_geometries else "ROAD_GRAPH_SHORTEST_PATH",
            }
        except Exception as exc:  # noqa: BLE001
            logger.info("Road-graph routing unavailable (%s); returning straight-line fallback.", exc)
            return {
                "road_network_checked": False,
                "flood_road_avoidance": False,
                "route_safety_status": "UNVERIFIED_STRAIGHT_LINE_DEMO",
                "fallback_reason": str(exc),
            }
