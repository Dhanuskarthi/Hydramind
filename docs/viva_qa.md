# HydraMind — 41 Viva Questions & Answers

1. **Why combine XGBoost and LSTM instead of using a single model?**
   XGBoost handles static/spatial tabular features per grid cell (elevation, slope, river distance, soil clay/permeability), while the LSTM summarizes a 7-day temporal rainfall + soil-moisture sequence. Late fusion combines *where* is vulnerable with *when* rainfall is surging.

2. **How did you choose the ensemble weights (`w_lstm = 0.00, w_xgb = 1.00`)?**
   In `ml_models/evaluate_and_train.py`, we run a weight sweep (`w_lstm` from `0.00` to `1.00`) strictly on the **Validation** split (`Jul 26 – Aug 12`), never on Test. On this synthetic dataset, `w_lstm = 0.00, w_xgb = 1.00` achieved the best validation F1 (`0.880`), so the LSTM contributed nothing to the score and `evaluate_and_train.py` writes `0.00 / 1.00` to `models/ensemble_weights.json` (`weights_source: "validation_selected_synthetic"`). The LSTM output is still surfaced as an informational `temporal_trend` signal rather than blended into the risk score.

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

23. **How would you persist data in production, and why do SQLite history/alerts reset on Render?**
    On Render's free tier, the filesystem is ephemeral (`storage_mode: "ephemeral"` in `/health`), so prediction history and drafted alerts reset on every redeploy or restart—an intentional free-tier trade-off rather than a bug. For production persistence, we provide an optional PostgreSQL + PostGIS schema (`database/schema.sql`, `DATABASE_URL`) or a mounted Render Persistent Disk (`docs/DEPLOY_RENDER.md`).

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

31. **Why does plain logistic regression beat XGBoost on the temporal test set?**
    Because the synthetic station label is a simple rule over 24h rainfall and soil moisture (`Rainfall >= 64.5 mm` or `3d >= 100 mm & Soil >= 45%`), a linear boundary fits it directly (`LogReg F1 = 0.900, ROC-AUC = 0.985` vs `XGBoost F1 = 0.842, ROC-AUC = 0.945`). This is a limitation of the synthetic rule-derived labels, not evidence that logistic regression is better for real floods; joining real GSI/Copernicus event labels is the planned fix.

32. **Why keep the LSTM if it adds nothing (`w_lstm = 0.00`) here?**
    The held-out test set is small (`n = 76` sequences, `11` positives), giving the LSTM a very wide confidence interval (`F1 = 0.286 [0.000, 0.516]`). We keep the lightweight `h5py`+NumPy LSTM as an informational `temporal_trend` indicator in the API and UI so multi-day rainfall accumulation remains visible, and will re-evaluate its ensemble weight once real multi-year event data are joined.

33. **What real data did you use and how many real flood events?**
    We pulled `6,848` raw daily Open-Meteo Historical Archive station-days (`2018–2025`, `Jun–Dec`) across all 4 Nilgiris stations (`RS01`–`RS04`), which yields `6,624` 7-day sequences (`6,848 - 4×8×7`). After verifying every `source_url` in `ml_models/data/events_real.csv` and excluding `out_of_district` (Wayanad 2024), unreachable (`no`), and `partial` (`2019-08-08 Ooty`) rows, we have `2` strictly verified (`verified == "yes"`) in-district Nilgiris event station-days (`2019-08-09 Ooty` and `2023-11-23 Coonoor`).

34. **What does your real-data evaluation show when separated into in-sample vs out-of-sample?**
    Because each split has fewer than `5` verified positives (`Train: 1`, `Val: 1`, `Test: 0`), we refuse to print headline F1/ROC-AUC (`insufficient positives`) and split the per-event breakdown cleanly: in-sample `2019-08-09 Ooty` (`train`, `9.80 mm` rain) scored `0.9933` (`100.0%`, memorisation only), while out-of-sample `2023-11-23 Coonoor` (`val`, `17.80 mm` rain) scored `0.0006` (`93.4%` / 93rd percentile). Single-point Open-Meteo grid cells may under-report localised cloudburst rain.

35. **What would change with 10x more labelled events?**
    With ~90+ verified GSI Bhukosh / Copernicus EMS events, thresholded F1 and PR-AUC would have tight confidence intervals, Platt calibration would calibrate directly to real event priors instead of synthetic proxies, and validation-only weight selection could meaningfully test whether multi-day LSTM sequences add predictive value over single-day rainfall.

36. **Why did the real-data evaluation refuse to report headline F1/ROC-AUC and report an exploratory result instead?**
    After verifying every `source_url` in `ml_models/data/events_real.csv` and keeping only `verified == "yes"` in-district rows, only `2` positives remained across all `6,624` monsoon sequences (`Train: 1`, `Val: 1`, `Test: 0`). Any split with fewer than `5` positives cannot produce statistically reliable F1 or ROC-AUC estimates, so `evaluate_and_train.py` enforces a `< 5` guard (`insufficient positives`) and separates in-sample (`train`) from out-of-sample (`2023-2025`).

37. **How was the 2024 Wayanad landslide row handled in `ml_models/data/events_real.csv`?**
    The `2024-07-30` Mundakkai/Chooralmala landslide occurred in Wayanad (Kerala), not inside The Nilgiris station network (`RS01`–`RS04`). Rather than mislabelling it at Ooty's station coordinates, we marked it `location_precision = out_of_district` and excluded it from Nilgiris evaluation labels while retaining it in the CSV for provenance transparency.

38. **How did you verify the UI across desktop and mobile, and enforce honest model/alert provenance?**
    We captured Playwright screenshots (`1440×900`, `1024×768`, and `390×844` mobile) before and after UI fixes (`docs/screenshots/README.md`). We fixed mobile horizontal clipping (`scrollWidth === innerWidth = 390`) and overlapping bottom panels, added a 3-state banner (`waking` / `offline` with Retry / `live` with `0.00 LSTM / 1.00 XGBoost (synthetic-val)`), labelled `U-Net: disabled (no weights)` with a tooltip, marked population/shelter counts as indicative estimates, and wired `AlertPanel` into `RiskSummaryModal` with explicit `Dispatch is not enabled (prototype)` status.

39. **Why are your 2019 results 100th percentile and does that prove the model works?**
    No: `2019-08-09 Ooty` (`0.9933` XGBoost probability, `100.0%` percentile rank) falls inside the `2018–2022` training split (`split = train`). That high score is purely **in-sample memorisation**, not out-of-sample validation.

40. **What does the one out-of-sample event show?**
    Nothing statistically: `2023-11-23 Coonoor` (`split = val`, `17.80 mm` observed Open-Meteo rain, `93.4%` percentile rank / `0.0006` probability) is a single held-out event (`n = 1 < 5`), which is too small to draw any statistical conclusion about real-world generalisation.

41. **What UI and accessibility improvements did you make in the final interface pass?**
    We replaced floating overlapping overlays with a calm single-header + collapsible left `Layers & Legend` + on-demand right `DetailsDrawer` (mobile bottom sheet) layout in `clean.css`, defaulting to Light mode with a `localStorage`-guarded Dark mode toggle. We used a 5-step colour-blind-safe palette with icons and labels, lazy-loaded heavy modals (reducing the main JS chunk), and resolved all `4` baseline `axe-core` issues (`0` violations remaining; `scrollWidth === innerWidth = 390` on phone).

42. **What v1.3 upgrades did you add and why are new ML features disabled by default?**
    On `v1.3` we added a validated real-label pipeline and human review workbench (`ml_models/labels/events_real.csv`, `verification_queue.csv`, `verify_labels_assist.py`, `apply_reviewed_labels.py`), cost-based risk threshold tuning (`ml_models/tune_thresholds.py`), offline U-Net training (`ml_models/unet/`), split-conformal uncertainty intervals (`conformal.json`), a pluggable rainfall provider + optional Postgres adapter, 2-person alert approval with CSV audit export, an API-key-protected Feedback modal, and an `EN / தமிழ்` static UI toggle (`docs/I18N_NOTES.md`). All experimental flags (`STACKING_ENABLED`, `UNET_ENABLED`, `UNCERTAINTY_ENABLED`, `REQUIRE_TWO_PERSON_APPROVAL`) default to `false` so the live prototype stays safe until `>= 20` verified real events are collected (`v1.2-submission` remains the clean baseline).

43. **Does your model work on real events?**
    Not yet statistically proven. On synthetic Nilgiris proxies, `XGBoost` achieves `GroupKFold ROC-AUC = 0.846` and `Temporal F1 = 0.842`. On real events (`6` `verified=yes` across `Nilgiris=2`, `Wayanad=2`, `Chennai=2`, plus `50` `partial` GSI rows under review), the `2024–2025` real test split has `0` positives (`< 5` guard -> `"insufficient positives"`) and the `1` held-out validation event (`2023-11-23 Coonoor`) ranked at the `93.4%` percentile (`0.0006` probability). Until `>= 20` verified real events are reviewed and joined, the system must be presented strictly as a research prototype.
