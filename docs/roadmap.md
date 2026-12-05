# HydraMind — Engineering & Research Roadmap

Trackable milestones (ready to convert into GitHub Issues):

1. **[Data] Join Verified Labelled Inventories**
   - Replace synthetic `xgb_training_data.csv` labels with verified GSI Bhukosh landslide points, TN SDMA records, and Copernicus EMS Sentinel-1 flood extents.
2. **[Data/GIS] Multi-District Precomputed Grid Pipeline**
   - Extend `backend/precompute_grids.py` to pre-build static OSM+DEM grids for neighbouring Western Ghats districts (Wayanad, Idukki, Coimbatore) in GeoParquet.
3. **[Database] PostGIS Persistence (`database/schema.sql`)**
   - Migrate in-memory caches (`_PREDICT_CACHE`, `_ALERTS`) to PostgreSQL + PostGIS for historical queryability and spatial joins.
4. **[Safety/Comms] Authorized Alert Dispatch Integration**
   - Wire `/api/v1/alerts/send` (currently authenticated draft-only) to Twilio SMS / WhatsApp / Firebase Cloud Messaging behind role-based access control.
5. **[Mobile] Connect Flutter `citizen_app`**
   - Implement Dart client consuming `/api/v1/alerts` and `/api/v1/evacuation-route` with offline shelter caching.
6. **[MLOps] Model Monitoring & Data Drift Detection**
   - Log live Open-Meteo feature distributions and prediction confidence to detect seasonal/monsoon distribution shift.
7. **[Infra] Cold-Start Mitigation**
   - Configure scheduled uptime health pings (`/health`) or upgrade hosting tier to eliminate Render free-tier sleep latency.

---

## Creating GitHub Issues (`gh` CLI)

Run after pushing `v1.1` on a machine with GitHub CLI authenticated (`gh auth login`):

```bash
gh issue create --title "[Data] Join Verified GSI Bhukosh & Copernicus EMS Labels" --body "Populate ml_models/data/gsi_bhukosh_nilgiris_events.csv or copernicus_ems_flood_extent.geojson per ml_models/DATA_SOURCES.md and re-run evaluate_and_train.py."
gh issue create --title "[Database] Migrate SQLite Monitoring & Alerts to PostgreSQL/PostGIS" --body "Connect database/schema.sql in production for multi-year prediction_history and alert_audit_log persistence."
gh issue create --title "[Safety/Comms] Wire Live SMS/WhatsApp Provider into dispatch_provider_stub" --body "Implement provider adapter behind ENABLE_ALERT_DISPATCH=true after operational sign-off."
gh issue create --title "[Infra] Configure Scheduled Uptime Health Ping" --body "Ping /health every 14 minutes or upgrade Render tier to eliminate free-tier cold starts."
```
