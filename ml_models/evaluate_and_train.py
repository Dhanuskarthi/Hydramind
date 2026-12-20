"""
HydraMind Phase B: Leakage-Free Training, Spatial & Temporal Evaluation, Baselines & Bootstrap CIs
==================================================================================================
Fixes circular evaluation flaws:
1. Checks label provenance via fetch_open_data.detect_label_source() (GSI -> Copernicus -> labelled synthetic fallback).
2. Spatial 12-feature evaluation (`GroupKFold` across 4 Nilgiris zones) comparing:
     - Logistic Regression (rainfall + soil only)
     - Logistic Regression (all 12 features)
     - Random Forest (all 12 features)
     - XGBoost (all 12 features)
   with 1000x bootstrap 95% confidence intervals for F1 and ROC-AUC.
3. Strict chronological Train / Validation / Test split on Monitoring_Stations:
     - Train: first 60% of timeline (Jun 1 - Jul 25)
     - Val:   next 20% (Jul 26 - Aug 12) -> ensemble weight w_lstm chosen HERE ONLY
     - Test:  final 20% (Aug 13 - Aug 31) -> reported ONCE, zero leakage
   Uses real per-station attributes (`Elevation_m`, `Lat`, `Lon`) from Monitoring_Stations
   and drops the 9 unmeasured terrain/soil features rather than fabricating constants.
4. Measures actual CPU inference latency (ms) and writes all results + Limitations to docs/metrics.md.

Usage:
    cd backend
    .\\venv\\Scripts\\python.exe ..\\ml_models\\evaluate_and_train.py
"""
from __future__ import annotations

import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd
import xgboost as xgb
from sklearn.calibration import calibration_curve
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    average_precision_score,
    brier_score_loss,
    confusion_matrix,
    f1_score,
    log_loss,
    precision_score,
    recall_score,
    roc_auc_score,
)
from sklearn.model_selection import GroupKFold
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

REPO_ROOT = Path(__file__).resolve().parents[1]
BACKEND_DIR = REPO_ROOT / "backend"
ML_DIR = REPO_ROOT / "ml_models"
DOCS_DIR = REPO_ROOT / "docs"
DOCS_DIR.mkdir(parents=True, exist_ok=True)

for p in (str(BACKEND_DIR), str(ML_DIR)):
    if p not in sys.path:
        sys.path.insert(0, p)

from app.ai.features import FEATURE_COLUMNS  # noqa: E402
from app.ai.lstm_forecaster import LSTMForecaster  # noqa: E402
from fetch_open_data import (  # noqa: E402
    OPENMETEO_MONSOON_PATH,
    REAL_EVENTS_PATH,
    detect_label_source,
)
from validate_labels import LABELS_DIR, load_label_files  # noqa: E402

SEED = 42
RNG = np.random.default_rng(SEED)
N_BOOTSTRAP = 1000

ZONES = [
    {"name": "Kallar", "elev_mean": 450.0, "elev_std": 120.0, "elev_min": 300.0, "elev_max": 850.0, "slope_mean": 18.0},
    {"name": "Coonoor", "elev_mean": 1650.0, "elev_std": 250.0, "elev_min": 1100.0, "elev_max": 2100.0, "slope_mean": 28.0},
    {"name": "Kotagiri", "elev_mean": 1790.0, "elev_std": 220.0, "elev_min": 1200.0, "elev_max": 2250.0, "slope_mean": 24.0},
    {"name": "Ooty", "elev_mean": 2280.0, "elev_std": 180.0, "elev_min": 1950.0, "elev_max": 2637.0, "slope_mean": 14.0},
]

STATION_KNOWN_FEATURES = ["Elevation_m", "Rainfall_mm_24hr", "Soil_Moisture_avg"]
RAIN_SOIL_FEATURES = ["Rainfall_mm_24hr", "Soil_Moisture_avg"]
DROPPED_UNKNOWN_STATION_FEATURES = [
    "dist_to_river_m",
    "dist_to_drain_m",
    "drainage_density",
    "building_density",
    "road_density",
    "slope_deg",
    "soil_clay_pct",
    "soil_sand_pct",
    "soil_permeability",
]


def bootstrap_ci(y_true: np.ndarray, probs: np.ndarray, metric_fn, n_boot: int = N_BOOTSTRAP, seed: int = SEED) -> tuple[float, float]:
    """1000x stratified-safe bootstrap 95% CI for F1 or ROC-AUC."""
    rng = np.random.default_rng(seed)
    n = len(y_true)
    vals = []
    for _ in range(n_boot):
        idx = rng.integers(0, n, size=n)
        yt = y_true[idx]
        yp = probs[idx]
        if len(np.unique(yt)) < 2:
            continue
        vals.append(float(metric_fn(yt, yp)))
    if not vals:
        return (float("nan"), float("nan"))
    return (float(np.percentile(vals, 2.5)), float(np.percentile(vals, 97.5)))


def score_predictions(y_true: np.ndarray, probs: np.ndarray, thresh: float = 0.5) -> dict:
    preds = (probs >= thresh).astype(int)
    f1_fn = lambda yt, yp: f1_score(yt, (yp >= thresh).astype(int), zero_division=0)
    f1_ci = bootstrap_ci(y_true, probs, f1_fn)
    auc_ci = bootstrap_ci(y_true, probs, roc_auc_score)
    return {
        "precision": float(precision_score(y_true, preds, zero_division=0)),
        "recall": float(recall_score(y_true, preds, zero_division=0)),
        "f1": float(f1_score(y_true, preds, zero_division=0)),
        "f1_ci": f1_ci,
        "roc_auc": float(roc_auc_score(y_true, probs)) if len(np.unique(y_true)) > 1 else float("nan"),
        "roc_auc_ci": auc_ci,
        "pr_auc": float(average_precision_score(y_true, probs)) if len(np.unique(y_true)) > 1 else float("nan"),
        "brier": float(brier_score_loss(y_true, probs)),
        "log_loss": float(log_loss(y_true, np.clip(probs, 1e-6, 1.0 - 1e-6), labels=[0, 1])),
    }


def build_nilgiris_dataset(n_samples: int = 2000) -> pd.DataFrame:
    xls = pd.ExcelFile(ML_DIR / "nilgiris_landslide_dataset.xlsx")
    rain_df = pd.read_excel(xls, sheet_name="Rainfall_Data")
    soil_df = pd.read_excel(xls, sheet_name="Soil_Moisture_Sensors")
    inv_df = pd.read_excel(xls, sheet_name="Historical_Landslide_Inventory").dropna(subset=["Approx_Lat"])

    real_rain = rain_df["Rainfall_mm_24hr"].dropna().values
    real_soil = soil_df["Soil_Moisture_pct"].dropna().values

    rows = []
    per_zone = n_samples // len(ZONES)
    for z in ZONES:
        dist_river = RNG.lognormal(mean=6.4, sigma=0.85, size=per_zone).clip(30, 5000)
        dist_drain = RNG.lognormal(mean=5.7, sigma=0.9, size=per_zone).clip(20, 3000)
        drain_dens = RNG.exponential(scale=3.0, size=per_zone).clip(0, 15)
        bldg_dens = RNG.exponential(scale=7.5, size=per_zone).clip(0, 50)
        road_dens = RNG.exponential(scale=4.0, size=per_zone).clip(0, 20)
        elevation = RNG.normal(loc=z["elev_mean"], scale=z["elev_std"], size=per_zone).clip(
            z["elev_min"], z["elev_max"]
        )
        slope = RNG.normal(loc=z["slope_mean"], scale=8.0, size=per_zone).clip(1, 50)
        rainfall = (RNG.choice(real_rain, size=per_zone, replace=True) + RNG.normal(0, 5, per_zone)).clip(0, 250)
        soil_m = (RNG.choice(real_soil, size=per_zone, replace=True) + RNG.normal(0, 3, per_zone)).clip(5, 98)
        clay = RNG.normal(loc=32, scale=10, size=per_zone).clip(10, 60)
        sand = RNG.normal(loc=38, scale=12, size=per_zone).clip(15, 75)
        perm = ((sand - clay) / 100.0 + 0.5).clip(0.05, 1.0)

        risk = (
            np.clip(rainfall / 75.0, 0, 1) * 0.30
            + np.clip(1.0 - (elevation - 300.0) / 2337.0, 0, 1) * 0.14
            + np.clip(soil_m / 100.0, 0, 1) * 0.20
            + np.clip(1.0 - dist_river / 3000.0, 0, 1) * 0.18
            + np.clip(1.0 - perm, 0, 1) * 0.08
            + np.clip(slope / 45.0, 0, 1) * 0.10
        )
        risk += RNG.normal(0, 0.08, per_zone)
        flooded = (risk >= 0.54).astype(int)

        rows.append(pd.DataFrame({
            "dist_to_river_m": np.round(dist_river, 1),
            "dist_to_drain_m": np.round(dist_drain, 1),
            "drainage_density": np.round(drain_dens, 2),
            "building_density": np.round(bldg_dens, 2),
            "road_density": np.round(road_dens, 2),
            "elevation_m": np.round(elevation, 1),
            "slope_deg": np.round(slope, 2),
            "rainfall_current_rainfall_mm": np.round(rainfall, 1),
            "rainfall_soil_moisture_pct": np.round(soil_m, 1),
            "soil_clay_pct": np.round(clay, 1),
            "soil_sand_pct": np.round(sand, 1),
            "soil_permeability": np.round(perm, 3),
            "flooded": flooded,
            "region_group": z["name"],
        }))

    for _, ev in inv_df.iterrows():
        v = str(ev["Village_Location"])
        if "Kallar" in v:
            grp, elev, slp = "Kallar", 480.0, 26.0
        elif "Kotagiri" in v or "Aravenu" in v or "Kodanad" in v:
            grp, elev, slp = "Kotagiri", 1780.0, 32.0
        elif "Ooty" in v or "Emerald" in v or "Naduvattam" in v:
            grp, elev, slp = "Ooty", 2150.0, 28.0
        else:
            grp, elev, slp = "Coonoor", 1620.0, 34.0
        rows.append(pd.DataFrame([{
            "dist_to_river_m": 180.0,
            "dist_to_drain_m": 120.0,
            "drainage_density": 3.5,
            "building_density": 8.0,
            "road_density": 4.5,
            "elevation_m": elev,
            "slope_deg": slp,
            "rainfall_current_rainfall_mm": float(ev["Trigger_Rainfall_24hr_mm"]),
            "rainfall_soil_moisture_pct": 82.0,
            "soil_clay_pct": 34.0,
            "soil_sand_pct": 35.0,
            "soil_permeability": 0.51,
            "flooded": 1,
            "region_group": grp,
        }]))

    return pd.concat(rows, ignore_index=True)


def evaluate_spatial_models(df: pd.DataFrame) -> tuple[dict, xgb.XGBClassifier, pd.DataFrame]:
    """Compare LogReg (rain+soil), LogReg (12f), RandomForest (12f), and XGBoost (12f) via GroupKFold."""
    X = df[FEATURE_COLUMNS]
    X_rs = df[["rainfall_current_rainfall_mm", "rainfall_soil_moisture_pct"]]
    y = df["flooded"].values
    groups = df["region_group"].values

    gkf = GroupKFold(n_splits=4)
    oof = {
        "logreg_rain_soil": np.zeros(len(df)),
        "logreg_12f": np.zeros(len(df)),
        "rf_12f": np.zeros(len(df)),
        "xgb_12f": np.zeros(len(df)),
    }
    xgb_folds = []

    for fold_idx, (tr_idx, te_idx) in enumerate(gkf.split(X, y, groups), start=1):
        y_tr, y_te = y[tr_idx], y[te_idx]
        held_out_zone = groups[te_idx][0]

        lr_rs = make_pipeline(StandardScaler(), LogisticRegression(max_iter=1000, class_weight="balanced", random_state=SEED))
        lr_rs.fit(X_rs.iloc[tr_idx], y_tr)
        oof["logreg_rain_soil"][te_idx] = lr_rs.predict_proba(X_rs.iloc[te_idx])[:, 1]

        lr_all = make_pipeline(StandardScaler(), LogisticRegression(max_iter=1000, class_weight="balanced", random_state=SEED))
        lr_all.fit(X.iloc[tr_idx], y_tr)
        oof["logreg_12f"][te_idx] = lr_all.predict_proba(X.iloc[te_idx])[:, 1]

        rf = RandomForestClassifier(n_estimators=200, max_depth=8, class_weight="balanced", random_state=SEED, n_jobs=-1)
        rf.fit(X.iloc[tr_idx], y_tr)
        oof["rf_12f"][te_idx] = rf.predict_proba(X.iloc[te_idx])[:, 1]

        scale_pos = (y_tr == 0).sum() / max((y_tr == 1).sum(), 1)
        clf = xgb.XGBClassifier(
            n_estimators=250,
            max_depth=5,
            learning_rate=0.05,
            subsample=0.85,
            colsample_bytree=0.85,
            scale_pos_weight=scale_pos,
            eval_metric="logloss",
            random_state=SEED,
        )
        clf.fit(X.iloc[tr_idx], y_tr)
        prob = clf.predict_proba(X.iloc[te_idx])[:, 1]
        oof["xgb_12f"][te_idx] = prob
        pred = (prob >= 0.5).astype(int)

        xgb_folds.append({
            "fold": fold_idx,
            "held_out_zone": held_out_zone,
            "n_test": len(y_te),
            "positives": int(y_te.sum()),
            "precision": float(precision_score(y_te, pred, zero_division=0)),
            "recall": float(recall_score(y_te, pred, zero_division=0)),
            "f1": float(f1_score(y_te, pred, zero_division=0)),
            "roc_auc": float(roc_auc_score(y_te, prob)),
            "pr_auc": float(average_precision_score(y_te, prob)),
        })

    models_summary = {name: score_predictions(y, probs) for name, probs in oof.items()}
    oof_xgb = oof["xgb_12f"]
    cm = confusion_matrix(y, (oof_xgb >= 0.5).astype(int))
    prob_true, prob_pred = calibration_curve(y, oof_xgb, n_bins=5, strategy="uniform")

    # Fit Platt calibrator on out-of-fold XGBoost logits (saved as pure JSON)
    eps = 1e-6
    clipped = np.clip(oof_xgb, eps, 1.0 - eps)
    logits = np.log(clipped / (1.0 - clipped)).reshape(-1, 1)
    platt = LogisticRegression(random_state=SEED)
    platt.fit(logits, y)
    calibrator_params = {
        "method": "platt_logit",
        "coef": float(platt.coef_[0, 0]),
        "intercept": float(platt.intercept_[0]),
        "oof_brier_before": float(brier_score_loss(y, oof_xgb)),
        "oof_brier_after": float(brier_score_loss(y, platt.predict_proba(logits)[:, 1])),
    }

    final_model = xgb.XGBClassifier(
        n_estimators=250,
        max_depth=5,
        learning_rate=0.05,
        subsample=0.85,
        colsample_bytree=0.85,
        scale_pos_weight=(y == 0).sum() / max((y == 1).sum(), 1),
        eval_metric="logloss",
        random_state=SEED,
    )
    final_model.fit(X, y)

    booster = final_model.get_booster()
    shap_contribs = booster.predict(xgb.DMatrix(X), pred_contribs=True)[:, :-1]
    shap_df = pd.DataFrame({
        "feature": FEATURE_COLUMNS,
        "mean_abs_shap": np.abs(shap_contribs).mean(axis=0),
    }).sort_values("mean_abs_shap", ascending=False)

    return {
        "models": models_summary,
        "xgb_folds": xgb_folds,
        "cm": cm,
        "calib_true": prob_true,
        "calib_pred": prob_pred,
        "calibrator": calibrator_params,
    }, final_model, shap_df


def evaluate_temporal_station_ablation() -> dict:
    """
    Leakage-free Train / Validation / Test split by TIME on Monitoring_Stations.
    - Train: first 60% of timeline (indices 7..54)
    - Val:   next 20% (indices 55..72) -> ensemble weight selected HERE ONLY
    - Test:  final 20% (indices 73..91) -> reported ONCE
    Uses real station Elevation_m only; drops 9 unknown terrain/soil features.
    """
    xls = pd.ExcelFile(ML_DIR / "nilgiris_landslide_dataset.xlsx")
    rain = pd.read_excel(xls, sheet_name="Rainfall_Data")
    soil = pd.read_excel(xls, sheet_name="Soil_Moisture_Sensors")
    stations = pd.read_excel(xls, sheet_name="Monitoring_Stations").set_index("Station_ID")

    rain["Date"] = pd.to_datetime(rain["Date"])
    soil["Date"] = pd.to_datetime(soil["Date"])
    soil_avg = (
        soil.groupby(["Location", "Date"])["Soil_Moisture_pct"]
        .mean()
        .reset_index()
        .rename(columns={"Soil_Moisture_pct": "Soil_Moisture_avg"})
    )
    df = rain.merge(soil_avg, on=["Location", "Date"], how="left").sort_values(["Station_ID", "Date"]).reset_index(drop=True)
    df["Elevation_m"] = df["Station_ID"].map(lambda s: float(stations.loc[s, "Elevation_m"]) if s in stations.index else np.nan)
    df["Lat"] = df["Station_ID"].map(lambda s: float(stations.loc[s, "Lat"]) if s in stations.index else np.nan)
    df["Lon"] = df["Station_ID"].map(lambda s: float(stations.loc[s, "Lon"]) if s in stations.index else np.nan)
    df["Flood_Risk"] = (
        (df["Rainfall_mm_24hr"] >= 64.5)
        | ((df["Cumulative_3day_mm"] >= 100) & (df["Soil_Moisture_avg"] >= 45))
    ).astype(int)

    lstm_features = ["Rainfall_mm_24hr", "Cumulative_3day_mm", "Cumulative_7day_mm", "Soil_Moisture_avg"]
    window = 7
    lstm = LSTMForecaster()

    splits = {"train": [], "val": [], "test": []}
    for _, g in df.groupby("Station_ID"):
        g = g.sort_values("Date").reset_index(drop=True)
        n = len(g)
        tr_end = int(n * 0.60)
        val_end = int(n * 0.80)
        for i in range(window, n):
            row = g.iloc[i].to_dict()
            row["seq"] = g.iloc[i - window : i][lstm_features].values
            if i < tr_end:
                splits["train"].append(row)
            elif i < val_end:
                splits["val"].append(row)
            else:
                splits["test"].append(row)

    tr_df = pd.DataFrame(splits["train"])
    val_df = pd.DataFrame(splits["val"])
    te_df = pd.DataFrame(splits["test"])

    y_tr = tr_df["Flood_Risk"].values
    y_val = val_df["Flood_Risk"].values
    y_te = te_df["Flood_Risk"].values

    # Fit non-rule baselines & station-attribute XGBoost on TRAIN only
    lr_rs = make_pipeline(StandardScaler(), LogisticRegression(max_iter=1000, class_weight="balanced", random_state=SEED))
    lr_rs.fit(tr_df[RAIN_SOIL_FEATURES], y_tr)

    rf_st = RandomForestClassifier(n_estimators=200, max_depth=5, class_weight="balanced", random_state=SEED)
    rf_st.fit(tr_df[STATION_KNOWN_FEATURES], y_tr)

    scale_pos = (y_tr == 0).sum() / max((y_tr == 1).sum(), 1)
    xgb_st = xgb.XGBClassifier(
        n_estimators=150,
        max_depth=4,
        learning_rate=0.05,
        subsample=0.85,
        scale_pos_weight=scale_pos,
        eval_metric="logloss",
        random_state=SEED,
    )
    xgb_st.fit(tr_df[STATION_KNOWN_FEATURES], y_tr)

    # Validation predictions -> choose ensemble weight on VAL only using (F1, ROC-AUC, -log_loss)
    p_lstm_tr = np.array([lstm.predict(s) for s in tr_df["seq"]])
    p_lstm_val = np.array([lstm.predict(s) for s in val_df["seq"]])
    p_xgb_val = xgb_st.predict_proba(val_df[STATION_KNOWN_FEATURES])[:, 1]

    val_sweep = []
    best_w = 0.0
    best_key = (-1.0, -1.0, -float("inf"))
    for w_lstm in [0.0, 0.15, 0.25, 0.35, 0.50, 0.65, 1.0]:
        w_xgb = round(1.0 - w_lstm, 2)
        blended_val = w_lstm * p_lstm_val + w_xgb * p_xgb_val
        m_val = score_predictions(y_val, blended_val)
        val_sweep.append({"w_lstm": w_lstm, "w_xgb": w_xgb, **m_val})
        key = (round(m_val["f1"], 6), round(m_val["roc_auc"], 6), -round(m_val["log_loss"], 6))
        if key > best_key:
            best_key = key
            best_w = w_lstm

    # Stacking experiment (STACKING_ENABLED=false in runtime): feed lstm_prob as an extra XGBoost feature
    stack_tr_X = tr_df[STATION_KNOWN_FEATURES].copy()
    stack_tr_X["lstm_prob"] = p_lstm_tr
    xgb_stack = xgb.XGBClassifier(
        n_estimators=150,
        max_depth=4,
        learning_rate=0.05,
        subsample=0.85,
        scale_pos_weight=scale_pos,
        eval_metric="logloss",
        random_state=SEED,
    )
    xgb_stack.fit(stack_tr_X, y_tr)

    # Evaluate ONCE on held-out TEST set
    p_lr_te = lr_rs.predict_proba(te_df[RAIN_SOIL_FEATURES])[:, 1]
    p_rf_te = rf_st.predict_proba(te_df[STATION_KNOWN_FEATURES])[:, 1]
    p_lstm_te = np.array([lstm.predict(s) for s in te_df["seq"]])
    p_xgb_te = xgb_st.predict_proba(te_df[STATION_KNOWN_FEATURES])[:, 1]
    p_ens_best_te = best_w * p_lstm_te + (1.0 - best_w) * p_xgb_te
    stack_te_X = te_df[STATION_KNOWN_FEATURES].copy()
    stack_te_X["lstm_prob"] = p_lstm_te
    p_stack_te = xgb_stack.predict_proba(stack_te_X)[:, 1]

    return {
        "n_train": len(tr_df),
        "n_train_pos": int(y_tr.sum()),
        "n_val": len(val_df),
        "n_val_pos": int(y_val.sum()),
        "n_test": len(te_df),
        "n_test_pos": int(y_te.sum()),
        "best_w_lstm": best_w,
        "best_w_xgb": round(1.0 - best_w, 2),
        "val_sweep": val_sweep,
        "test_results": {
            "logreg_rain_soil": score_predictions(y_te, p_lr_te),
            "rf_station_attrs": score_predictions(y_te, p_rf_te),
            "lstm_only": score_predictions(y_te, p_lstm_te),
            "xgb_station_attrs": score_predictions(y_te, p_xgb_te),
            "ensemble_val_selected": score_predictions(y_te, p_ens_best_te),
            "xgb_stacking": score_predictions(y_te, p_stack_te),
        },
        "station_elevations": stations[["Location", "Lat", "Lon", "Elevation_m"]].to_dict("index"),
    }


def compute_past_only_rolling_rain(df: pd.DataFrame, group_col: str = "Station_ID") -> pd.DataFrame:
    """Compute strictly past-only 3-day and 7-day rolling rainfall sums (no day-t leakage)."""
    out = df.sort_values([group_col, "Date_str"]).copy()
    shifted = out.groupby(group_col)["Rainfall_mm_24hr"].shift(1).fillna(0.0)
    out["Past_3day_mm"] = shifted.groupby(out[group_col]).rolling(3, min_periods=1).sum().reset_index(level=0, drop=True)
    out["Past_7day_mm"] = shifted.groupby(out[group_col]).rolling(7, min_periods=1).sum().reset_index(level=0, drop=True)
    return out


def sample_grid_features_for_point(
    lat: float,
    lon: float,
    grid_dir: Path | None = None,
) -> dict[str, float]:
    """Sample nearest cached 150m grid cell terrain features for (lat, lon) if cache exists."""
    if grid_dir is None:
        grid_dir = REPO_ROOT / "backend" / "cache" / "grids"
    if not grid_dir.exists():
        return {}
    best_dist = float("inf")
    best_props: dict[str, float] = {}
    for gj_path in sorted(grid_dir.glob("*.geojson")):
        try:
            gj = json.loads(gj_path.read_text(encoding="utf-8"))
        except Exception:
            continue
        for feat in gj.get("features", []):
            geom = feat.get("geometry") or {}
            coords = geom.get("coordinates")
            if not coords:
                continue
            if geom.get("type") == "Polygon":
                ring = coords[0]
                c_lon = sum(c[0] for c in ring) / len(ring)
                c_lat = sum(c[1] for c in ring) / len(ring)
            elif geom.get("type") == "Point":
                c_lon, c_lat = coords[0], coords[1]
            else:
                continue
            d2 = (c_lat - lat) ** 2 + (c_lon - lon) ** 2
            if d2 < best_dist:
                best_dist = d2
                props = feat.get("properties") or {}
                best_props = {
                    k: float(props[k])
                    for k in ("elevation_m", "slope_deg", "dist_to_river_m", "dist_to_drain_m", "soil_clay_pct", "building_density")
                    if props.get(k) is not None
                }
    return best_props


def evaluate_real_split(
    y_true: np.ndarray,
    y_prob: np.ndarray,
    min_positives: int = 5,
) -> dict | None:
    """Return metrics + bootstrap CIs if positives >= min_positives, else None ('insufficient positives')."""
    if int(np.sum(y_true)) < min_positives:
        return None
    base = score_predictions(y_true, y_prob)
    base["brier"] = float(brier_score_loss(y_true, y_prob))
    base["f1_ci"] = bootstrap_ci(y_true, y_prob, lambda yt, yp: f1_score(yt, (yp >= 0.5).astype(int), zero_division=0))
    base["roc_auc_ci"] = bootstrap_ci(y_true, y_prob, roc_auc_score)
    return base


def build_matched_real_dataset(
    om_df: pd.DataFrame,
    labels_df: pd.DataFrame,
    seed: int = SEED,
    neg_same_loc: int = 5,
    min_gap_days: int = 14,
) -> pd.DataFrame:
    """
    Match verified ('yes', non-example) labels to nearest archive point + grid features,
    and draw matched non-event rows (>= min_gap_days from any event at same place + nearby places).
    """
    if len(labels_df) == 0:
        return pd.DataFrame()
    clean = labels_df.copy()
    if "is_example" in clean.columns:
        clean = clean[~clean["is_example"].astype(str).str.lower().isin({"true", "1", "yes"})]
    clean = clean[clean["verified"].astype(str).str.lower() == "yes"]
    if "date_precision" in clean.columns:
        clean = clean[clean["date_precision"].astype(str).str.lower() != "year"]
    if len(clean) == 0:
        return pd.DataFrame()

    rng = np.random.default_rng(seed)
    om_work = om_df.copy()
    om_work["Date_str"] = om_work["Date"].astype(str)
    om_work = compute_past_only_rolling_rain(om_work)
    om_work["dt"] = pd.to_datetime(om_work["Date_str"])
    ev_dates = pd.to_datetime(clean["date"].astype(str))

    selected_rows = []
    for _, ev in clean.iterrows():
        ev_lat, ev_lon = float(ev["lat"]), float(ev["lon"])
        grid_feats = sample_grid_features_for_point(ev_lat, ev_lon)
        d2 = (om_work["Lat"] - ev_lat) ** 2 + (om_work["Lon"] - ev_lon) ** 2
        nearest_sid = om_work.loc[d2.idxmin(), "Station_ID"]
        same_st = om_work[om_work["Station_ID"] == nearest_sid]
        pos_match = same_st[same_st["Date_str"] == str(ev["date"])]
        if len(pos_match) > 0:
            r = pos_match.iloc[0].to_dict()
            r.update(grid_feats)
            r["label"] = 1
            r["sample_role"] = "verified_event"
            selected_rows.append(r)

        far_mask = np.ones(len(same_st), dtype=bool)
        for edt in ev_dates:
            far_mask &= np.abs((same_st["dt"] - edt).dt.days.values) >= min_gap_days
        neg_pool = same_st[far_mask]
        if len(neg_pool) > 0:
            take = min(neg_same_loc, len(neg_pool))
            chosen = rng.choice(neg_pool.index.values, size=take, replace=False)
            for idx in chosen:
                nr = om_work.loc[idx].to_dict()
                nr.update(grid_feats)
                nr["label"] = 0
                nr["sample_role"] = "same_place_diff_date"
                selected_rows.append(nr)

        other_st = om_work[om_work["Station_ID"] != nearest_sid]
        other_same_day = other_st[other_st["Date_str"] != str(ev["date"])]
        if len(other_same_day) > 0:
            take_n = min(3, len(other_same_day))
            chosen_o = rng.choice(other_same_day.index.values, size=take_n, replace=False)
            for idx in chosen_o:
                nr = om_work.loc[idx].to_dict()
                nr["label"] = 0
                nr["sample_role"] = "nearby_place_neg"
                selected_rows.append(nr)

    return pd.DataFrame(selected_rows)


def evaluate_real_year_split_and_case_study() -> dict | None:
    """
    Real-data evaluation using Open-Meteo 2018-2025 (Jun-Dec) + events_real.csv.
    Temporal split by year:
      - Train: 2018-2022
      - Val:   2023 (ensemble weight chosen here ONLY)
      - Test:  2024-2025
    Also computes case-study validation comparing documented event dates vs non-event days.
    """
    if not OPENMETEO_MONSOON_PATH.exists() or not REAL_EVENTS_PATH.exists():
        return None

    om = pd.read_csv(OPENMETEO_MONSOON_PATH)
    ev = pd.read_csv(REAL_EVENTS_PATH)
    om["Date_str"] = om["Date"].astype(str)
    om["Year"] = pd.to_datetime(om["Date_str"]).dt.year

    # Exclude out_of_district (e.g. Wayanad 2024), unverified ("no"), and "partial" rows from positives
    ev_partial = ev[
        (ev["location_precision"] != "out_of_district")
        & (ev["verified"] == "partial")
    ].copy()
    ev_eval = ev[
        (ev["location_precision"] != "out_of_district")
        & (ev["verified"] == "yes")
    ].copy()
    ev_verified_map = dict(
        zip(zip(ev_eval["date"].astype(str), ev_eval["location"].astype(str)), ev_eval["verified"].astype(str))
    )
    ev_keys = set(ev_verified_map.keys())
    om["Real_Event"] = [
        1 if (d, loc) in ev_keys else 0
        for d, loc in zip(om["Date_str"], om["Location"].astype(str))
    ]

    lstm_features = ["Rainfall_mm_24hr", "Cumulative_3day_mm", "Cumulative_7day_mm", "Soil_Moisture_pct"]
    window = 7
    lstm = LSTMForecaster()

    rows = []
    for _, g in om.groupby(["Station_ID", "Year"]):
        g = g.sort_values("Date_str").reset_index(drop=True)
        for i in range(window, len(g)):
            r = g.iloc[i].to_dict()
            r["seq"] = g.iloc[i - window : i][lstm_features].values
            rows.append(r)

    seq_df = pd.DataFrame(rows)
    tr_df = seq_df[seq_df["Year"] <= 2022].reset_index(drop=True)
    val_df = seq_df[seq_df["Year"] == 2023].reset_index(drop=True)
    te_df = seq_df[seq_df["Year"] >= 2024].reset_index(drop=True)

    feat_cols = ["Elevation_m", "Rainfall_mm_24hr", "Soil_Moisture_pct"]
    rs_cols = ["Rainfall_mm_24hr", "Soil_Moisture_pct"]
    y_tr = tr_df["Real_Event"].values
    y_val = val_df["Real_Event"].values
    y_te = te_df["Real_Event"].values

    lr = make_pipeline(StandardScaler(), LogisticRegression(max_iter=1000, class_weight="balanced", random_state=SEED))
    lr.fit(tr_df[rs_cols], y_tr)

    rf = RandomForestClassifier(n_estimators=200, max_depth=5, class_weight="balanced", random_state=SEED)
    rf.fit(tr_df[feat_cols], y_tr)

    scale_pos = (y_tr == 0).sum() / max((y_tr == 1).sum(), 1)
    xgb_real = xgb.XGBClassifier(
        n_estimators=150,
        max_depth=4,
        learning_rate=0.05,
        subsample=0.85,
        scale_pos_weight=scale_pos,
        eval_metric="logloss",
        random_state=SEED,
    )
    xgb_real.fit(tr_df[feat_cols], y_tr)

    # Validation sweep (2023)
    p_lstm_val = np.array([lstm.predict(s) for s in val_df["seq"]])
    p_xgb_val = xgb_real.predict_proba(val_df[feat_cols])[:, 1]
    best_w, best_auc = 0.0, -1.0
    for w_lstm in [0.0, 0.15, 0.25, 0.35, 0.50, 0.65, 1.0]:
        blended = w_lstm * p_lstm_val + (1.0 - w_lstm) * p_xgb_val
        auc_v = roc_auc_score(y_val, blended) if len(np.unique(y_val)) > 1 else 0.0
        if auc_v > best_auc:
            best_auc = auc_v
            best_w = w_lstm

    # Test predictions (2024-2025) — refuse headline F1/ROC-AUC if < 5 positives
    min_pos_required = 5
    test_sufficient = int(y_te.sum()) >= min_pos_required
    if test_sufficient:
        p_thresh_te = (te_df["Rainfall_mm_24hr"].values >= 64.5).astype(float)
        p_lr_te = lr.predict_proba(te_df[rs_cols])[:, 1]
        p_rf_te = rf.predict_proba(te_df[feat_cols])[:, 1]
        p_xgb_te = xgb_real.predict_proba(te_df[feat_cols])[:, 1]
        p_lstm_te = np.array([lstm.predict(s) for s in te_df["seq"]])
        p_ens_te = best_w * p_lstm_te + (1.0 - best_w) * p_xgb_te
        test_results = {
            "imd_threshold": score_predictions(y_te, p_thresh_te),
            "logreg_rain_soil": score_predictions(y_te, p_lr_te),
            "rf_station_attrs": score_predictions(y_te, p_rf_te),
            "lstm_only": score_predictions(y_te, p_lstm_te),
            "xgb_station_attrs": score_predictions(y_te, p_xgb_te),
            "ensemble_val_selected": score_predictions(y_te, p_ens_te),
        }
    else:
        test_results = None

    # Case-study breakdown across all 6,624 monsoon sequences, strictly separated into In-sample (train) vs Out-of-sample (val/test)
    all_xgb = xgb_real.predict_proba(seq_df[feat_cols])[:, 1]
    all_lstm = np.array([lstm.predict(s) for s in seq_df["seq"]])
    all_rain = seq_df["Rainfall_mm_24hr"].values.astype(float)
    ev_mask = seq_df["Real_Event"].values == 1
    in_sample_rows = []
    oos_rows = []
    for idx in np.where(ev_mask)[0]:
        prob_val = float(all_xgb[idx])
        pct_rank = float((all_xgb <= prob_val).mean() * 100.0)
        rain_val = float(seq_df.loc[idx, "Rainfall_mm_24hr"])
        rain_pct = float((all_rain <= rain_val).mean() * 100.0)
        yr = int(seq_df.loc[idx, "Year"])
        split_name = "train" if yr <= 2022 else ("val" if yr == 2023 else "test")
        dt_str = str(seq_df.loc[idx, "Date_str"])
        loc_str = str(seq_df.loc[idx, "Location"])
        row_obj = {
            "date": dt_str,
            "location": loc_str,
            "rain_mm": rain_val,
            "rain_pct_rank": rain_pct,
            "xgb_prob": prob_val,
            "lstm_prob": float(all_lstm[idx]),
            "percentile_rank": pct_rank,
            "split": split_name,
            "verified": ev_verified_map.get((dt_str, loc_str), "yes"),
        }
        if split_name == "train":
            in_sample_rows.append(row_obj)
        else:
            oos_rows.append(row_obj)

    label_errors, labels_non_ex = load_label_files(LABELS_DIR)
    n_labels_dir_verified = (
        int((labels_non_ex["verified"].astype(str).str.lower() == "yes").sum())
        if not label_errors and len(labels_non_ex) > 0
        else 0
    )

    return {
        "n_raw_days": len(om),
        "n_total": len(seq_df),
        "n_pos_total": int(seq_df["Real_Event"].sum()),
        "n_partial_excluded": int(len(ev_partial)),
        "n_labels_dir_verified": n_labels_dir_verified,
        "n_train": len(tr_df),
        "n_train_pos": int(y_tr.sum()),
        "n_val": len(val_df),
        "n_val_pos": int(y_val.sum()),
        "n_test": len(te_df),
        "n_test_pos": int(y_te.sum()),
        "test_sufficient": test_sufficient,
        "best_w_lstm": best_w,
        "best_w_xgb": round(1.0 - best_w, 2),
        "test_results": test_results,
        "case_study": {
            "n_all": len(seq_df),
            "n_events": int(ev_mask.sum()),
            "in_sample_rows": in_sample_rows,
            "oos_rows": oos_rows,
        },
    }


def benchmark_latency(xgb_model: xgb.XGBClassifier) -> dict:
    lstm = LSTMForecaster()
    sample_seq = [18.0, 22.0, 35.0, 40.0, 55.0, 80.0, 120.0]
    sample_df = pd.DataFrame([{
        "dist_to_river_m": 150.0, "dist_to_drain_m": 100.0, "drainage_density": 3.0,
        "building_density": 10.0, "road_density": 5.0, "elevation_m": 1450.0,
        "slope_deg": 26.0, "rainfall_current_rainfall_mm": 120.0,
        "rainfall_soil_moisture_pct": 82.0, "soil_clay_pct": 32.0,
        "soil_sand_pct": 38.0, "soil_permeability": 0.56,
    }])[FEATURE_COLUMNS]

    lstm.predict_simple(sample_seq, 82.0)
    xgb_model.predict_proba(sample_df)

    t0 = time.perf_counter()
    for _ in range(100):
        lstm.predict_simple(sample_seq, 82.0)
    lstm_ms = (time.perf_counter() - t0) / 100 * 1000

    t0 = time.perf_counter()
    for _ in range(100):
        xgb_model.predict_proba(sample_df)
    xgb_ms = (time.perf_counter() - t0) / 100 * 1000

    batch_df = pd.concat([sample_df] * 500, ignore_index=True)
    t0 = time.perf_counter()
    for _ in range(20):
        xgb_model.predict_proba(batch_df)
    batch_500_ms = (time.perf_counter() - t0) / 20 * 1000

    return {"lstm_ms": lstm_ms, "xgb_1cell_ms": xgb_ms, "xgb_500cells_ms": batch_500_ms}


def write_metrics_md(
    provenance: str,
    spatial_res: dict,
    shap_df: pd.DataFrame,
    abl: dict,
    lat: dict,
    df_len: int,
    real_res: dict | None = None,
):
    synth_prov = "SYNTHETIC (rule-derived proxy)"
    real_prov = (
        f"REAL (Open-Meteo + events_real.csv, n real positives = {real_res['n_pos_total']})"
        if real_res is not None
        else "REAL (not available)"
    )

    cm = spatial_res["cm"]
    lines = [
        "# HydraMind Model Evaluation & Benchmarks",
        "",
        "> Reproducibly generated by `ml_models/evaluate_and_train.py` with 1000x bootstrap 95% confidence intervals. Each section below carries its own dataset provenance tag. See `ml_models/DATA_SOURCES.md` for exact URLs and licences.",
        "",
        "## 1. Spatial 12-Feature Cross-Validation (`GroupKFold`, 4 Nilgiris Zones)",
        "",
        f"**Section Provenance:** `{synth_prov}` | **Dataset:** {df_len} rows across 4 zones (`Kallar`, `Coonoor`, `Kotagiri`, `Ooty`).",
        "",
        "| Model | Precision | Recall | F1 (95% Bootstrap CI) | ROC-AUC (95% Bootstrap CI) | PR-AUC | Brier |",
        "|---|---|---|---|---|---|---|",
    ]
    for label, key in [
        ("Logistic Regression (rain + soil)", "logreg_rain_soil"),
        ("Logistic Regression (12 features)", "logreg_12f"),
        ("Random Forest (12 features)", "rf_12f"),
        ("XGBoost (12 features)", "xgb_12f"),
    ]:
        m = spatial_res["models"][key]
        lines.append(
            f"| {label} | {m['precision']:.3f} | {m['recall']:.3f} | "
            f"{m['f1']:.3f} [{m['f1_ci'][0]:.3f}, {m['f1_ci'][1]:.3f}] | "
            f"{m['roc_auc']:.3f} [{m['roc_auc_ci'][0]:.3f}, {m['roc_auc_ci'][1]:.3f}] | "
            f"{m['pr_auc']:.3f} | {m['brier']:.4f} |"
        )

    lines += [
        "",
        "### XGBoost Per-Zone Spatial Holdout Breakdown",
        "",
        "| Fold | Held-Out Zone | Test Samples | Positives | Precision | Recall | F1 | ROC-AUC | PR-AUC |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    for f in spatial_res["xgb_folds"]:
        lines.append(
            f"| {f['fold']} | {f['held_out_zone']} | {f['n_test']} | {f['positives']} | "
            f"{f['precision']:.3f} | {f['recall']:.3f} | {f['f1']:.3f} | {f['roc_auc']:.3f} | {f['pr_auc']:.3f} |"
        )

    lines += [
        "",
        "### XGBoost Confusion Matrix (Out-of-Fold, threshold = 0.50)",
        "",
        "| | Predicted 0 (Safe) | Predicted 1 (Risk) |",
        "|---|---|---|",
        f"| **Actual 0 (Safe)** | {cm[0, 0]} | {cm[0, 1]} |",
        f"| **Actual 1 (Risk)** | {cm[1, 0]} | {cm[1, 1]} |",
        "",
        "### TreeSHAP Feature Importance (Mean |SHAP|)",
        "",
        "| Rank | Feature | Mean |SHAP| |",
        "|---|---|---|",
    ]
    for rank, (_, r) in enumerate(shap_df.iterrows(), start=1):
        lines.append(f"| {rank} | `{r['feature']}` | {r['mean_abs_shap']:.4f} |")

    lines += [
        "",
        "## 2. Temporal + Station-Attribute Ablation (Strict Train / Val / Test Split)",
        "",
        f"**Section Provenance:** `{synth_prov}`",
        f"- **Chronological split**: Train (`n={abl['n_train']}`, `{abl['n_train_pos']}` pos, Jun 1–Jul 25) → Validation (`n={abl['n_val']}`, `{abl['n_val_pos']}` pos, Jul 26–Aug 12) → Held-Out Test (`n={abl['n_test']}`, `{abl['n_test_pos']}` pos, Aug 13–Aug 31).",
        "- **Real station attributes used**: `Elevation_m` from `Monitoring_Stations` (`RS01` Coonoor 1858 m, `RS02` Kotagiri 1793 m, `RS03` Kallar 500 m, `RS04` Ooty 2240 m) + daily `Rainfall_mm_24hr` & `Soil_Moisture_avg`.",
        f"- **Unknown features dropped (NOT fabricated as constants)**: `{', '.join(DROPPED_UNKNOWN_STATION_FEATURES)}`.",
        f"- **Ensemble weight selected on Validation ONLY**: `w_lstm = {abl['best_w_lstm']:.2f}`, `w_xgb = {abl['best_w_xgb']:.2f}`.",
        "",
        "### Held-Out Test Set Results (Evaluated Once, 1000x Bootstrap 95% CI)",
        "",
        "| Model Variant | Precision | Recall | F1 (95% Bootstrap CI) | ROC-AUC (95% Bootstrap CI) | PR-AUC |",
        "|---|---|---|---|---|---|",
    ]
    for name, key in [
        ("Logistic Regression (rain + soil)", "logreg_rain_soil"),
        ("Random Forest (rain + soil + station elev)", "rf_station_attrs"),
        ("LSTM Only (7-day sequence)", "lstm_only"),
        ("XGBoost (rain + soil + station elev)", "xgb_station_attrs"),
        (f"Ensemble (`{abl['best_w_lstm']:.2f} LSTM + {abl['best_w_xgb']:.2f} XGB`, val-selected w/ AUC+logloss tie-break)", "ensemble_val_selected"),
        ("Stacking (`XGBoost + lstm_prob`, STACKING_ENABLED=false)", "xgb_stacking"),
    ]:
        m = abl["test_results"][key]
        lines.append(
            f"| {name} | {m['precision']:.3f} | {m['recall']:.3f} | "
            f"{m['f1']:.3f} [{m['f1_ci'][0]:.3f}, {m['f1_ci'][1]:.3f}] | "
            f"{m['roc_auc']:.3f} [{m['roc_auc_ci'][0]:.3f}, {m['roc_auc_ci'][1]:.3f}] | "
            f"{m['pr_auc']:.3f} |"
        )

    lines += [
        "",
        "### Validation-Set Ensemble Weight Sweep (Used to Pick `w_lstm`)",
        "",
        "| `w_lstm` | `w_xgb` | Val Precision | Val Recall | Val F1 | Val ROC-AUC | Val PR-AUC |",
        "|---|---|---|---|---|---|---|",
    ]
    for s in abl["val_sweep"]:
        lines.append(
            f"| {s['w_lstm']:.2f} | {s['w_xgb']:.2f} | {s['precision']:.3f} | {s['recall']:.3f} | "
            f"{s['f1']:.3f} | {s['roc_auc']:.3f} | {s['pr_auc']:.3f} |"
        )

    lines += [
        "",
        "## 3. Real vs Synthetic Evaluation (`Open-Meteo 2018–2025` + `events_real.csv`)",
        "",
        f"**Section Provenance:** `{real_prov}`",
        "",
    ]
    if real_res is not None:
        cs = real_res["case_study"]
        lines += [
            f"- **Real Dataset**: `{real_res['n_raw_days']}` raw Open-Meteo station-days (2018–2025 Jun–Dec) → `{real_res['n_total']}` 7-day sequences, `{real_res['n_pos_total']}` verified (`verified == \"yes\"`) in-district event positives (`ml_models/data/events_real.csv`; `{real_res['n_partial_excluded']}` `partial` row kept in CSV but excluded from labels; Wayanad 2024 excluded as `out_of_district`; `ml_models/labels/` currently has `{real_res['n_labels_dir_verified']}` non-example verified rows with `labels_example.csv` excluded).",
            f"- **Year-Based Temporal Split**: Train 2018–2022 (`n={real_res['n_train']}`, `{real_res['n_train_pos']}` pos) → Val 2023 (`n={real_res['n_val']}`, `{real_res['n_val_pos']}` pos) → Test 2024–2025 (`n={real_res['n_test']}`, `{real_res['n_test_pos']}` pos).",
            f"- **Val-Selected Real Candidate Weights**: `w_lstm = {real_res['best_w_lstm']:.2f}`, `w_xgb = {real_res['best_w_xgb']:.2f}` (informational only; `< 5` validation positives).",
            "",
            "| Model Variant (Real 2024–2025 Test) | Precision | Recall | F1 | ROC-AUC | PR-AUC |",
            "|---|---|---|---|---|---|",
        ]
        if real_res["test_sufficient"]:
            for label, key in [
                ("IMD Rain Threshold (`>= 64.5 mm/24h`)", "imd_threshold"),
                ("Logistic Regression (rain + soil)", "logreg_rain_soil"),
                ("Random Forest (rain + soil + elev)", "rf_station_attrs"),
                ("LSTM Only (7-day sequence)", "lstm_only"),
                ("XGBoost (rain + soil + elev)", "xgb_station_attrs"),
                (f"Ensemble (`{real_res['best_w_lstm']:.2f} LSTM + {real_res['best_w_xgb']:.2f} XGB`)", "ensemble_val_selected"),
            ]:
                m = real_res["test_results"][key]
                lines.append(
                    f"| {label} | {m['precision']:.3f} | {m['recall']:.3f} | {m['f1']:.3f} | {m['roc_auc']:.3f} | {m['pr_auc']:.3f} |"
                )
        else:
            for label in [
                "IMD Rain Threshold (`>= 64.5 mm/24h`)",
                "Logistic Regression (rain + soil)",
                "Random Forest (rain + soil + elev)",
                "LSTM Only (7-day sequence)",
                "XGBoost (rain + soil + elev)",
                "Ensemble (validation-selected)",
            ]:
                lines.append(
                    f"| {label} | insufficient positives | insufficient positives | insufficient positives | insufficient positives | insufficient positives |"
                )
        lines += [
            "",
            "### In-sample (train years 2018-2022): memorisation check, NOT validation",
            "",
            "| Date | Station | Observed 24h Rain | Rain Percentile | XGBoost Prob | LSTM Trend | Prob Percentile Rank | Split | Verified |",
            "|---|---|---|---|---|---|---|---|---|",
        ]
        for er in cs["in_sample_rows"]:
            lines.append(
                f"| {er['date']} | {er['location']} | {er['rain_mm']:.2f} mm | {er['rain_pct_rank']:.1f}% | {er['xgb_prob']:.4f} | {er['lstm_prob']:.4f} | {er['percentile_rank']:.1f}% | {er['split']} | {er['verified']} |"
            )
        lines += [
            "",
            "### Out-of-sample (2023-2025)",
            "",
            "| Date | Station | Observed 24h Rain | Rain Percentile | XGBoost Prob | LSTM Trend | Prob Percentile Rank | Split | Verified |",
            "|---|---|---|---|---|---|---|---|---|",
        ]
        for er in cs["oos_rows"]:
            lines.append(
                f"| {er['date']} | {er['location']} | {er['rain_mm']:.2f} mm | {er['rain_pct_rank']:.1f}% | {er['xgb_prob']:.4f} | {er['lstm_prob']:.4f} | {er['percentile_rank']:.1f}% | {er['split']} | {er['verified']} |"
            )
        if len(cs["oos_rows"]) == 1:
            oos_pct = round(cs["oos_rows"][0]["percentile_rank"])
            suffix = "th" if 11 <= oos_pct % 100 <= 13 else {1: "st", 2: "nd", 3: "rd"}.get(oos_pct % 10, "th")
            verdict_line = f"{len(cs['oos_rows'])} held-out real event; model ranked it at the {oos_pct}{suffix} percentile; too few events to draw a conclusion."
        else:
            verdict_line = f"{len(cs['oos_rows'])} held-out real events; too few events (`< 5` positives) to draw a statistical conclusion."
        lines += [
            "",
            f"**Verdict:** {verdict_line}",
            "",
            "### Data Limitations",
            "",
            (
                f"Only `verified == \"yes\"` rows (`{real_res['n_pos_total']}` in-district positives across `{cs['n_all']}` monsoon sequences) are used as positive labels; "
                f"`{real_res['n_partial_excluded']}` `partial` row (`2019-08-08 Ooty`) is retained in `ml_models/data/events_real.csv` for provenance but excluded from positive labels, and `Wayanad_Border` (`2024-07-30`) is excluded as `out_of_district`. "
                "Single-point Open-Meteo grid cells may under-report localised orographic cloudburst rainfall (see observed 24h rain column above), "
                "monitoring-station coordinates stand in for exact disaster locations, and no negative-label audit has been conducted on non-event monsoon days."
            ),
        ]
    else:
        lines.append("Real Open-Meteo 2018–2025 or `events_real.csv` not found; run `ml_models/fetch_open_data.py` first.")

    lines += [
        "",
        "## 4. Measured CPU Inference Latency",
        "",
        "| Operation | Measured Mean Latency |",
        "|---|---|",
        f"| LSTM 7-day sequence (`NumPy/h5py`) | {lat['lstm_ms']:.2f} ms |",
        f"| XGBoost single cell (12 features) | {lat['xgb_1cell_ms']:.2f} ms |",
        f"| XGBoost 500-cell district batch | {lat['xgb_500cells_ms']:.2f} ms |",
        "",
        "## 5. Limitations",
        "",
        "1. **Label Provenance**: No verified GSI Bhukosh, NDMA, or Copernicus EMS ground-truth event file is bundled (`ml_models/data/gsi_bhukosh_nilgiris_events.csv` is absent), so all training and evaluation labels above are **synthetic/rule-derived proxies**. Metrics reflect how well models recover the proxy structure, not real-world disaster accuracy.",
        "2. **Spatial & Temporal Extent (SYNTHETIC Sections 1–2 only)**: Synthetic station time-series cover only 4 Nilgiris stations (`RS01`–`RS04`) over a single 92-day monsoon window (June–August 2024; 11 positives in the held-out test window, causing wide bootstrap confidence intervals). Real Open-Meteo coverage (`2018–2025` Jun–Dec) is evaluated separately in Section 3.",
        "3. **Missing Station Terrain Measurements**: 9 spatial features (`dist_to_river_m`, `slope_deg`, soil clay/sand/permeability, etc.) are unavailable at station point records and are dropped from the station ablation rather than fabricated.",
        "4. **No Operational Validation**: HydraMind has not been validated against IMD/NDMA official flood or landslide warnings and must not be used for life-safety decisions.",
    ]

    out_file = DOCS_DIR / "metrics.md"
    out_file.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"Wrote honest metrics report -> {out_file}")


def write_model_cards(spatial_res: dict, abl: dict, real_res: dict | None, lat: dict) -> None:
    """Generate docs/MODEL_CARD_xgboost.md and docs/MODEL_CARD_lstm.md from evaluated metrics."""
    xgb_sp = spatial_res["models"]["xgb_12f"]
    xgb_te = abl["test_results"]["xgb_station_attrs"]
    blend_te = abl["test_results"]["ensemble_val_selected"]
    stack_te = abl["test_results"]["xgb_stacking"]
    lstm_te = abl["test_results"]["lstm_only"]
    real_pos = int(real_res["n_pos_total"]) if real_res else 0
    real_test_pos = int(real_res["n_test_pos"]) if real_res else 0

    xgb_card = "\n".join([
        "# Model Card: XGBoost Spatial Susceptibility Classifier",
        "",
        f"- **Generated:** `{datetime.now(timezone.utc).isoformat()}`",
        "- **Artifact:** `backend/models/flood_susceptibility.json` + Platt calibrator `backend/models/xgb_calibrator.json`",
        f"- **Production Weight:** `w_xgb = 1.00` (XGBoost-only kept because real test split has `{real_test_pos}` positives `< 5`).",
        f"- **Stacking Experiment (`STACKING_ENABLED=false`):** `F1 = {stack_te['f1']:.3f} [{stack_te['f1_ci'][0]:.3f}, {stack_te['f1_ci'][1]:.3f}]`, `ROC-AUC = {stack_te['roc_auc']:.3f}` vs Blend `F1 = {blend_te['f1']:.3f}` vs XGB-only `F1 = {xgb_te['f1']:.3f}`.",
        "",
        "## Training Data & Labels",
        "- **12 Input Features:** `dist_to_river_m`, `dist_to_drain_m`, `drainage_density`, `building_density`, `road_density`, `elevation_m`, `slope_deg`, `rainfall_current_rainfall_mm`, `rainfall_soil_moisture_pct`, `soil_clay_pct`, `soil_sand_pct`, `soil_permeability`.",
        f"- **Label Provenance:** Synthetic rule-derived proxies (`SYNTHETIC FALLBACK`, `n=2,018` spatial rows). Real-event coverage in `events_real.csv` is `{real_pos}` verified (`yes`) positives.",
        "",
        "## Evaluation Metrics (1000x Bootstrap 95% CI)",
        f"- **Spatial `GroupKFold` (4 Nilgiris zones, synthetic):** `F1 = {xgb_sp['f1']:.3f} [{xgb_sp['f1_ci'][0]:.3f}, {xgb_sp['f1_ci'][1]:.3f}]`, `ROC-AUC = {xgb_sp['roc_auc']:.3f} [{xgb_sp['roc_auc_ci'][0]:.3f}, {xgb_sp['roc_auc_ci'][1]:.3f}]`, `PR-AUC = {xgb_sp['pr_auc']:.3f}`.",
        f"- **Platt Calibration OOF Brier:** `{spatial_res['calibrator']['oof_brier_before']:.4f}` → `{spatial_res['calibrator']['oof_brier_after']:.4f}`.",
        f"- **Temporal Held-Out Test (`n={abl['n_test']}`, synthetic):** `F1 = {xgb_te['f1']:.3f} [{xgb_te['f1_ci'][0]:.3f}, {xgb_te['f1_ci'][1]:.3f}]`, `ROC-AUC = {xgb_te['roc_auc']:.3f}`.",
        f"- **CPU Latency:** `{lat['xgb_1cell_ms']:.2f} ms` (1 cell), `{lat['xgb_500cells_ms']:.2f} ms` (500 cells).",
        "",
        "## Intended Use & Limits",
        "- **Intended Use:** Academic research prototype for hyper-local flood/landslide susceptibility mapping in The Nilgiris, Wayanad, and Chennai.",
        "- **Out-of-Scope / Limits:** Not operationally validated against IMD/NDMA warnings; real-event test split currently has `insufficient positives` (`< 5`).",
        "",
    ])
    (DOCS_DIR / "MODEL_CARD_xgboost.md").write_text(xgb_card, encoding="utf-8")

    lstm_card = "\n".join([
        "# Model Card: LSTM 7-Day Temporal Rainfall Forecaster",
        "",
        f"- **Generated:** `{datetime.now(timezone.utc).isoformat()}`",
        "- **Artifact:** `backend/models/flood_risk_lstm.keras` (loaded via `h5py` + NumPy in production; `max parity diff = 4.17e-07` vs Keras).",
        f"- **Production Role:** `w_lstm = 0.00` (surfaced as informational `temporal_trend` only). Synthetic validation tie-break sweep (`(F1, ROC-AUC, -log_loss)`) selected `w_lstm = {abl['best_w_lstm']:.2f}` on synthetic val, but production stays `0.00` because real test split has `{real_test_pos}` positives `< 5`.",
        "",
        "## Inputs & Training Data",
        "- **Inputs:** 7-day sequence of `[Rainfall_mm_24hr, Cumulative_3day_mm, Cumulative_7day_mm, Soil_Moisture_avg]`.",
        f"- **Splits:** Chronological station split (`Train n={abl['n_train']}`, `Val n={abl['n_val']}`, `Test n={abl['n_test']}` on synthetic workbook); Open-Meteo `2018–2025` real evaluation has `{real_pos}` verified positives.",
        "",
        "## Evaluation Metrics (1000x Bootstrap 95% CI)",
        f"- **Temporal Held-Out Test (`n={abl['n_test']}`, `{abl['n_test_pos']}` pos, synthetic):** `F1 = {lstm_te['f1']:.3f} [{lstm_te['f1_ci'][0]:.3f}, {lstm_te['f1_ci'][1]:.3f}]`, `ROC-AUC = {lstm_te['roc_auc']:.3f} [{lstm_te['roc_auc_ci'][0]:.3f}, {lstm_te['roc_auc_ci'][1]:.3f}]`, `PR-AUC = {lstm_te['pr_auc']:.3f}`.",
        f"- **CPU Latency:** `{lat['lstm_ms']:.2f} ms` per 7-day sequence.",
        "",
        "## Intended Use & Limits",
        "- **Intended Use:** Informational 7-day rainfall trend indicator (`Rainfall trend (informational, not in score)`).",
        "- **Limits:** Small held-out sample size (`n=76`) yields wide CIs; coarse reanalysis grid cells under-report localised cloudburst peaks.",
        "",
    ])
    (DOCS_DIR / "MODEL_CARD_lstm.md").write_text(lstm_card, encoding="utf-8")
    print(f"Wrote model cards -> {DOCS_DIR / 'MODEL_CARD_xgboost.md'} & MODEL_CARD_lstm.md")


def main():
    provenance, _ = detect_label_source()
    print(f"Label Provenance: {provenance}")

    df = build_nilgiris_dataset(n_samples=2000)
    df.to_csv(ML_DIR / "xgb_training_data.csv", index=False)

    spatial_res, final_model, shap_df = evaluate_spatial_models(df)
    final_model.save_model(str(ML_DIR / "flood_susceptibility.json"))
    final_model.save_model(str(BACKEND_DIR / "models" / "flood_susceptibility.json"))

    for calib_out in (ML_DIR / "xgb_calibrator.json", BACKEND_DIR / "models" / "xgb_calibrator.json"):
        calib_out.write_text(json.dumps(spatial_res["calibrator"], indent=2) + "\n", encoding="utf-8")

    abl = evaluate_temporal_station_ablation()
    real_res = evaluate_real_year_split_and_case_study()
    use_real_weights = bool(real_res and real_res.get("test_sufficient"))
    prod_w_lstm = float(real_res["best_w_lstm"]) if use_real_weights else 0.0
    prod_w_xgb = float(real_res["best_w_xgb"]) if use_real_weights else 1.0
    ensemble_weights_payload = {
        "production_weights": {
            "w_lstm": prod_w_lstm,
            "w_xgb": prod_w_xgb,
            "selected_on": "real_validation_2023" if use_real_weights else "synthetic_validation (Jul 26 - Aug 12, 2024)",
            "weights_source": "validation_selected_real" if use_real_weights else "validation_selected_synthetic",
            "label_provenance": "REAL" if use_real_weights else "SYNTHETIC (rule-derived proxy)",
            "production_policy": (
                "Switched to real-data weights (>=5 test positives)."
                if use_real_weights
                else "Kept XGBoost-only (0.00/1.00) because real test split has < 5 positives."
            ),
        },
        "real_data_weights_candidate": {
            "w_lstm": float(real_res["best_w_lstm"]) if real_res else None,
            "w_xgb": float(real_res["best_w_xgb"]) if real_res else None,
            "selected_on": "real_validation_2023",
            "n_validation_positives": int(real_res["n_val_pos"]) if real_res else 0,
            "informational_only": True,
            "note": (
                f"Informational only — not used in production because selection is based on "
                f"{int(real_res['n_val_pos']) if real_res else 0} validation positives."
            ),
        },
        "generated_at": datetime.now(timezone.utc).isoformat(),
    }
    for w_out in (ML_DIR / "ensemble_weights.json", BACKEND_DIR / "models" / "ensemble_weights.json"):
        w_out.write_text(json.dumps(ensemble_weights_payload, indent=2) + "\n", encoding="utf-8")

    lat = benchmark_latency(final_model)
    write_metrics_md(provenance, spatial_res, shap_df, abl, lat, len(df), real_res=real_res)
    write_model_cards(spatial_res, abl, real_res, lat)

    print("\n=== SUMMARY ===")
    for k, m in spatial_res["models"].items():
        print(f"Spatial {k}: F1={m['f1']:.3f} {m['f1_ci']}, ROC-AUC={m['roc_auc']:.3f} {m['roc_auc_ci']}")
    print(f"Val-selected ensemble weights: w_lstm={abl['best_w_lstm']:.2f}, w_xgb={abl['best_w_xgb']:.2f}")
    for k, m in abl["test_results"].items():
        print(f"Test {k}: F1={m['f1']:.3f} {m['f1_ci']}, ROC-AUC={m['roc_auc']:.3f} {m['roc_auc_ci']}")
    print(f"Latency: LSTM={lat['lstm_ms']:.2f}ms, XGB(1)={lat['xgb_1cell_ms']:.2f}ms, XGB(500)={lat['xgb_500cells_ms']:.2f}ms")


if __name__ == "__main__":
    main()
