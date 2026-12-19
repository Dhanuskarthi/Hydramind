# Real Disaster Event Labels (`ml_models/labels/`)

This folder stores **verified, citable real-world flood and landslide event labels** for HydraMind.
**Rule:** Never invent dates, coordinates, or URLs. Every row must cite a verifiable public source.

---

## 1. Recommended Public Sources

1. **GSI Bhukosh Landslide Inventory (`https://bhukosh.gsi.gov.in/`):** National landslide point inventory (filter by Tamil Nadu / Kerala / The Nilgiris / Wayanad; export CSV/Shapefile with landslide date & coordinates).
2. **NDMA / Tamil Nadu SDMA / Kerala SDMA District Situation Reports:** Official daily monsoon sitreps with village/taluk names and dates.
3. **Copernicus Emergency Management Service (`https://emergency.copernicus.eu/`):** Rapid mapping flood extent polygons (GeoJSON/Shapefile) and activation dates.
4. **Sentinel-1 SAR Flood Extents (Sen1Floods11 / UNOSAT):** Satellite-derived flood masks with timestamps.
5. **Reputable News Archives (The Hindu, Indian Express, PTI, Mongabay India):** Cross-checked for exact date and taluk/village name.

---

## 2. Schema (`labels_template.csv`)

| Column | Allowed Values / Format | Notes |
|---|---|---|
| `event_id` | Unique string (e.g. `GSI-NIL-2019-01`) | Must be unique across all label files |
| `date` | `YYYY-MM-DD` | Cannot be a future date |
| `lat` | Float in `[8.0, 14.0]` | Study region latitude (Tamil Nadu / Kerala) |
| `lon` | Float in `[74.5, 81.5]` | Study region longitude |
| `district` | e.g. `Nilgiris`, `Wayanad`, `Chennai` | District name |
| `location_precision` | `point`, `village`, `taluk`, `district` | Spatial precision of `(lat, lon)` |
| `hazard` | `flood`, `landslide` | Hazard type |
| `source_name` | String | Publisher / agency name |
| `source_url` | `http://...` or `https://...` | Required; rows without a URL are rejected |
| `access_date` | `YYYY-MM-DD` | Date the source was checked |
| `verified` | `yes`, `partial`, `no` | Only `verified == "yes"` rows are used as positive labels |
| `evidence_note` | Short quote or note | Max ~20 words summarizing the source match |
| `is_example` | `true` or `false` | `is_example=true` rows (such as `labels_example.csv`) are **always excluded** from training and evaluation |

---

## 3. Validation & Negative-Sampling Rule

Run the validator after adding or editing any CSV in `ml_models/labels/`:

```bash
.\backend\venv\Scripts\python.exe ml_models\validate_labels.py
```

- **Negative sampling in `ml_models/evaluate_and_train.py`:** For each verified event `(lat, lon, date)`, matched non-event samples are drawn deterministically (`SEED=42`) from (a) the same `(lat, lon)` on monsoon dates at least `14` days away from any verified event date, and (b) nearby grid cells in the same district on non-event dates. Rolling 3-day and 7-day rainfall sums use strictly past days (`t-7..t-1`, no target leakage).
