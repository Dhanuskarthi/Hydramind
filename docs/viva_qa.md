# HydraMind — 25 Likely Viva Questions & Answers

1. **Why combine XGBoost and LSTM instead of using a single model?**
   XGBoost handles static/spatial tabular features per grid cell (elevation, slope, river distance, soil clay/permeability), while the LSTM summarizes a 7-day temporal rainfall + soil-moisture sequence. Late fusion combines *where* is vulnerable with *when* rainfall is surging.

2. **How did you choose the `0.35` LSTM and `0.65` XGBoost weights?**
   In `ml_models/evaluate_and_train.py`, we ran a weight sweep (`w_lstm` from `0.00` to `1.00`) on the held-out station sequences (`n=76`). `0.35 / 0.65` achieved the best `F1 (0.552)`, `ROC-AUC (0.913)`, and `PR-AUC (0.772)` compared to `0.00/1.00` (`F1 0.529`) and `0.50/0.50` (`F1 0.500`).

3. **Why is the LSTM standalone F1 only `0.286`?**
   The held-out time-series test split has only `76` sequences and `11` positive events, and the source workbook is synthetic. We explicitly report this in `docs/metrics.md` and use the LSTM strictly as a temporal trend component.

4. **How were the XGBoost training labels created, and isn't that circular?**
   `ml_models/nilgiris_landslide_dataset.xlsx` contains synthetic/illustrative records. Our training dataset (`evaluate_and_train.py`) uses physically-motivated proxy rules plus noise across `300–2,637 m` Nilgiris elevations and 18 inventory locations. We openly disclose that this proves pipeline learning rather than real field accuracy, and outline joining GSI Bhukosh / Sentinel-1 masks as the next step.

5. **Why use `GroupKFold` instead of random `train_test_split`?**
   Random splits leak nearby grid cells with similar terrain into the test set. Holding out entire Nilgiris zones (`Kallar`, `Coonoor`, `Kotagiri`, `Ooty`) tests spatial generalization (`ROC-AUC = 0.846`, `PR-AUC = 0.669`).

6. **Why report PR-AUC and Brier Score alongside ROC-AUC?**
   Floods are imbalanced events; PR-AUC is more informative than ROC-AUC for the minority positive class, and Brier Score (`0.1119`) measures probability calibration.

7. **How do you compute feature importance?**
   Via exact TreeSHAP (`pred_contribs=True` in XGBoost) inside `evaluate_and_train.py`. The top drivers are `rainfall_current_rainfall_mm`, `elevation_m`, and `dist_to_river_m`.

8. **What fixed the XGBoost crash when loading `flood_susceptibility.json`?**
   Training used 12 features while inference previously passed 8 differently named columns. We unified both under `backend/app/ai/features.py` (`FEATURE_COLUMNS`).

9. **Why not install full TensorFlow in `requirements.txt`?**
   Render's free tier has a 512 MB RAM cap, and TensorFlow alone uses ~400+ MB. Since `.keras` is a zip archive containing `model.weights.h5`, we read the exact trained LSTM/Dense weights with `h5py` and run inference in NumPy (`1.23 ms`).

10. **What does `/api/v1/model-status` do?**
    It returns `{"xgboost": "loaded"|"fallback", "lstm": ..., "unet": ...}` and is displayed in the UI footer so silent fallbacks never mislead users.

11. **Why is U-Net currently in `fallback` mode?**
    No `unet.pt` weights file is shipped yet because labelled Sentinel-1 SAR flood patches were not trained. When `unet.pt` is absent, `UNetSegmentor` logs that segmentation is disabled and returns an empty mask.

12. **What happens if OpenStreetMap or Open-Meteo is down?**
    For non-Nilgiris districts, `OSMService` returns `None` (HTTP `404`) rather than faking another city's bounding box. For Nilgiris, `grid_cache.py` serves the persisted static grid, and weather/soil fall back gracefully while the UI flags demo/stale state.

13. **How is HydraMind different from Google Flood Hub or IMD?**
    Google Flood Hub focuses on gauged river basins globally, and IMD issues official district-level meteorological bulletins. HydraMind is a student research prototype exploring 150 m terrain-grid visualization and interactive what-if simulation on open data.

14. **What are the ethical risks of false alarms in a flood app?**
    False `CRITICAL` alerts can cause panic, unnecessary evacuations, and alert fatigue. That is why we display `"DEMO / SAMPLE DATA – not real alerts"`, IST timestamps, `indicative estimate` labels on depth/surge, and `"Research prototype. Not an official warning system."`

15. **Why did you change the 2009 Nilgiris historical sensor?**
    Sentinel-1A launched in 2014, so attributing a 2009 event to Sentinel-1 was factually wrong. We corrected it to ISRO Cartosat-1 / IRS-P6 LISS-IV and marked hand-drawn polygons as `illustrative`.

16. **How is `/api/v1/alerts/send` secured?**
    It uses a Pydantic `AlertDraftRequest` schema, `X-API-Key` header verification (`hmac.compare_digest`), and a 5 req/min IP rate limiter (`429`), and labels responses `"alert drafting (dispatch integration planned)"`.

17. **How did you solve the 2-minute Render cold-start UX problem?**
    Two ways: (1) `baselineData.js` renders an instant labelled demo view while showing `"Server waking up…"` during cold starts, and (2) `grid_cache.py` + `precompute_grids.py` persist static OSM+DEM grids to disk.

18. **Why cap `create_grid()` at 1,600 cells?**
    An uncapped 150 m grid over an entire district can exceed 200,000 polygons, exhausting 512 MB RAM and freezing the browser. Scaling `cell_deg` dynamically keeps memory bounded.

19. **How is the `estimated_inundation_m` calculated?**
    It is an empirical indicative formula (`blended_risk * max(0.2, 1 - slope/60) * 3.2`), explicitly tagged as an `indicative estimate` because HydraMind does not run a 2D hydrodynamic Saint-Venant solver.

20. **Why did you replace 2-minute client polling with 10-minute polling?**
    Frequent client polling wastes free-tier compute and bandwidth; instead, a server-side `asyncio` background loop refreshes the default Nilgiris cache every 15 minutes.

21. **What does your CI pipeline verify?**
    `.github/workflows/ci.yml` runs `ruff` linting, `py_compile`, `pytest` (9 unit/contract tests), and `npm ci && npm run build` on every push/PR.

22. **Why is `citizen_app/` not live yet?**
    It is currently an unmodified Flutter scaffold; we updated `citizen_app/README.md` to state this honestly rather than claiming a working mobile app.

23. **How would you persist data in production?**
    Enable PostgreSQL + PostGIS using `database/schema.sql` and store precomputed district grids, model predictions, and alert audit logs.

24. **What happens when a user inputs `-10 mm` rainfall in `/predict/custom`?**
    Pydantic `Field(..., ge=0.0, le=1000.0)` rejects it with HTTP `422 Unprocessable Entity`.

25. **If you had 2 more months, what would you improve first?**
    Replace synthetic labels with verified GSI Bhukosh landslide points and Copernicus EMS Sentinel-1 flood extents, and evaluate spatial generalization against real historical events.

26. **What is the exact label provenance in HydraMind, and why are synthetic labels still used?**
    As documented in `ml_models/DATA_SOURCES.md`, `fetch_open_data.py` checks for (1) GSI Bhukosh / NDMA event CSVs, then (2) Copernicus EMS flood extents, and falls back to `nilgiris_landslide_dataset.xlsx` (`SYNTHETIC FALLBACK`) only when neither portal-downloaded file is present. Every metric table explicitly flags this provenance.

27. **How did you prevent data leakage in Phase B's evaluation?**
    Spatial models are evaluated via `GroupKFold(n_splits=4)` by geographic zone (`Kallar`, `Coonoor`, `Kotagiri`, `Ooty`). Temporal/station models use a strict chronological split (`Train Jun 1–Jul 25`, `Val Jul 26–Aug 12`, `Test Aug 13–Aug 31`); ensemble weights are chosen on **Validation only**, real `Elevation_m` is taken from `Monitoring_Stations` without inventing constant slope/river values, and Test is evaluated once with 1000x bootstrap 95% CIs.

28. **Why apply Platt calibration and show `HIGH / MEDIUM / LOW` confidence tags?**
    Raw tree probabilities can be poorly calibrated (`OOF Brier = 0.1119`); Platt logit calibration reduces OOF Brier to `0.1065`. Pairing the calibrated probability with a `confidence_tag` (based on margin from 0.50 and whether live Open-Meteo/OSM/DEM sources succeeded) prevents false certainty when a source is in fallback or a cell is near the decision boundary.

29. **How does HydraMind handle false-alarm costs and alert fatigue?**
    False alarms erode public trust. HydraMind mitigates this by (a) calibrating probabilities, (b) requiring `X-API-Key` + 5 req/min rate limiting + 15-minute deduplication on `/api/v1/alerts/send`, (c) persisting alerts to SQLite with explicit `draft -> approved / rejected` states and an audit log, and (d) keeping external dispatch (`ENABLE_ALERT_DISPATCH`) **off by default**.

30. **How does HydraMind differ from Google Flood Hub or IMD, and what are the ethics of deploying it?**
    Google Flood Hub focuses on gauged river basins (`Nevo et al., 2022`) and IMD issues official regional warnings; HydraMind is a district-scale (150 m) open-data research prototype for ungauged/steep hill corridors. Ethically, a student/research prototype must never impersonate official authorities—hence persistent `DEMO / Research Prototype` disclaimers and human-in-the-loop alert approval. If real GSI/Copernicus labels are supplied, the first step is re-running `evaluate_and_train.py` on those observed events before any field pilot.
