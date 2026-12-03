# HydraMind — PostGIS Database Schema (`DATABASE_SCHEMA.md`)

Defined in `database/schema.sql` (PostgreSQL 15 + PostGIS 3.3).

## Tables Inventory (15 Tables)
1. `rainfall` (`GEOMETRY(Point, 4326)`, GIST index) — hourly rainfall & soil moisture.
2. `villages` (`GEOMETRY(MultiPolygon, 4326)`, generated `centroid` & `area_sqkm`).
3. `rivers` (`GEOMETRY(LineString, 4326)`, GIST index) — OSM/CWC waterways.
4. `roads` (`GEOMETRY(LineString, 4326)`, `passable` boolean) — OSM road network.
5. `hospitals` (`GEOMETRY(Point, 4326)`, `at_risk` boolean).
6. `flood_predictions` (`GEOMETRY(Polygon, 4326)`, `flood_probability` CHECK 0..1, `risk_level`).
7. `alerts` (`type`, `severity`, `village`, `dispatched` boolean).
8. `shelters` (`GEOMETRY(Point, 4326)`, `capacity`, `is_safe` boolean).
9. `users` (`email`, `role` CHECK `admin|operator|viewer`, `password_hash`).
10. `districts` (`GEOMETRY(MultiPolygon, 4326)`, generated `centroid`).
11. `river_level_observations` (`station_id`, `water_level_m`, `danger_level_m`, `discharge_cumecs`).
12. `flood_events` (`event_type`, `occurred_on`, `location`, `affected_area`, `is_verified`).
13. `satellite_observations` (`scene_id`, `sensor`, `acquired_at`, `footprint`).
14. `inundation_polygons` (`observation_id` FK, `is_illustrative`, `geometry`).
15. `evacuation_routes`, `model_versions`, `audit_logs`.

> **Runtime Note**: The schema is ready for PostGIS deployment via `docker-compose.yml`, while the current FastAPI runtime uses `BoundedTTLCache` + GeoJSON disk cache (`backend/cache/grids`) and in-memory alert drafts.
