"""
/api/v1/evacuation-route  —  Safe evacuation route endpoint
============================================================
Returns the ordered list of safe shelters for one or more affected
villages, using the DecisionEngine's routing logic.

This is intentionally kept separate from /predict so the Flutter
citizen app can call it independently (lighter payload).
"""
from datetime import datetime, timezone

from fastapi import APIRouter, Query

from app.services.decision_engine import DecisionEngine
from app.services.routing_service import RoadRoutingService

router = APIRouter(prefix="/api/v1", tags=["evacuation"])
decision = DecisionEngine()
road_router = RoadRoutingService()


@router.get("/evacuation-route")
async def get_evacuation_route(
    village: str = Query(..., description="Village name to route from"),
    lat: float = Query(None, description="Village centroid latitude (optional)"),
    lon: float = Query(None, description="Village centroid longitude (optional)"),
):
    """
    Returns evacuation routing for the given village.

    In the MVP the shelters list is demo data. Once PostGIS is populated
    with real shelter coordinates, this endpoint queries the shelters
    table and runs nearest-shelter logic automatically.
    """
    demo_shelters = [
        {
            "name": "Community Hall A",
            "geometry": {"coordinates": [lon + 0.02, lat + 0.02] if lat and lon else [80.29, 13.10]},
        },
        {
            "name": "Higher Ground School",
            "geometry": {"coordinates": [lon - 0.03, lat + 0.04] if lat and lon else [80.26, 13.12]},
        },
    ]
    village_centroids = {village: (lat, lon)} if lat and lon else None

    routes = decision.evacuation_routes(
        affected_villages=[village],
        safe_shelters=demo_shelters,
        village_centroids=village_centroids,
    )

    road_result = {
        "road_network_checked": False,
        "flood_road_avoidance": False,
        "route_safety_status": "UNVERIFIED_STRAIGHT_LINE_DEMO",
    }
    if lat is not None and lon is not None:
        s_lon, s_lat = demo_shelters[0]["geometry"]["coordinates"]
        road_result = road_router.compute_route(lat, lon, s_lat, s_lon)

    return {
        "village": village,
        "routes": routes,
        "is_demo": True,
        "road_network_checked": road_result.get("road_network_checked", False),
        "flood_road_avoidance": road_result.get("flood_road_avoidance", False),
        "route_safety_status": road_result.get("route_safety_status", "UNVERIFIED_STRAIGHT_LINE_DEMO"),
        "road_path": road_result.get("route_coordinates"),
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "note": (
            "Road-graph route computed via OSMnx/NetworkX."
            if road_result.get("road_network_checked")
            else (
                "Demo shelter Euclidean distance only. "
                "Road-network passability and flood-road avoidance are not verified."
            )
        ),
    }
