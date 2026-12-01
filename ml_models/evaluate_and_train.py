"""
HydraMind Phase 2: Honest Training, Spatial Evaluation, Ablation & Benchmarking
=============================================================================
Reproducibly:
1. Builds a Nilgiris-calibrated spatial dataset (elevation 300–2,637 m across
   Kallar, Coonoor, Kotagiri, and Ooty zones + the 18 event locations from
   nilgiris_landslide_dataset.xlsx).
   NOTE: As documented in nilgiris_landslide_dataset.xlsx, those records are
   SYNTHETIC / ILLUSTRATIVE placeholders until verified GSI Bhukosh / TN SDMA
   labels are joined.
2. Evaluates XGBoost with GroupKFold spatial-zone splits (not random rows),
   reporting Precision, Recall, F1, ROC-AUC, PR-AUC, Brier score, calibration
   bins, confusion matrix, and exact TreeSHAP feature importances.
3. Evaluates the existing LSTM model (flood_risk_lstm.keras) on the held-out
   time-series test sequences (n=76, 11 positives) and runs an ablation:
     - Simple IMD rainfall threshold baseline (>= 64.5 mm)
     - LSTM only
     - XGBoost only
     - Ensemble weight sweep (w_lstm vs w_xgb)
4. Measures actual CPU inference latency (ms) and writes all results to
   docs/metrics.md.

Usage:
    cd backend
    .\\venv\\Scripts\\python.exe ..\\ml_models\\evaluate_and_train.py
"""
from __future__ import annotations

import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd
import xgboost as xgb
from sklearn.calibration import calibration_curve
from sklearn.metrics import (
    average_precision_score,
    brier_score_loss,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
    roc_auc_score,
)
from sklearn.model_selection import GroupKFold

REPO_ROOT = Path(__file__).resolve().parents[1]
BACKEND_DIR = REPO_ROOT / "backend"
ML_DIR = REPO_ROOT / "ml_models"
DOCS_DIR = REPO_ROOT / "docs"
DOCS_DIR.mkdir(parents=True, exist_ok=True)

if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.ai.features import FEATURE_COLUMNS  # noqa: E402
from app.ai.lstm_forecaster import LSTMForecaster  # noqa: E402

SEED = 42
RNG = np.random.default_rng(SEED)

ZONES = [
    {"name": "Kallar", "elev_mean": 450.0, "elev_std": 120.0, "elev_min": 300.0, "elev_max": 850.0, "slope_mean": 18.0},
    {"name": "Coonoor", "elev_mean": 1650.0, "elev_std": 250.0, "elev_min": 1100.0, "elev_max": 2100.0, "slope_mean": 28.0},
    {"name": "Kotagiri", "elev_mean": 1790.0, "elev_std": 220.0, "elev_min": 1200.0, "elev_max": 2250.0, "slope_mean": 24.0},
    {"name": "Ooty", "elev_mean": 2280.0, "elev_std": 180.0, "elev_min": 1950.0, "elev_max": 2637.0, "slope_mean": 14.0},
]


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

        # Physically-motivated proxy susceptibility score (illustrative, non-observed)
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

        z_df = pd.DataFrame({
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
        })
        rows.append(z_df)

    # Append the 18 inventory event rows (mapped to nearest zone)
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

    df = pd.concat(rows, ignore_index=True)
    return df


def evaluate_xgboost_spatial(df: pd.DataFrame) -> tuple[dict, xgb.XGBClassifier, pd.DataFrame]:
    X = df[FEATURE_COLUMNS]
    y = df["flooded"].values
    groups = df["region_group"].values

    gkf = GroupKFold(n_splits=4)
    oof_probs = np.zeros(len(df))
    fold_metrics = []

    for fold_idx, (tr_idx, te_idx) in enumerate(gkf.split(X, y, groups), start=1):
        X_tr, X_te = X.iloc[tr_idx], X.iloc[te_idx]
        y_tr, y_te = y[tr_idx], y[te_idx]
        held_out_zone = groups[te_idx][0]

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
        clf.fit(X_tr, y_tr)
        prob = clf.predict_proba(X_te)[:, 1]
        oof_probs[te_idx] = prob
        pred = (prob >= 0.5).astype(int)

        fold_metrics.append({
            "fold": fold_idx,
            "held_out_zone": held_out_zone,
            "n_test": len(y_te),
            "positives": int(y_te.sum()),
            "precision": precision_score(y_te, pred, zero_division=0),
            "recall": recall_score(y_te, pred, zero_division=0),
            "f1": f1_score(y_te, pred, zero_division=0),
            "roc_auc": roc_auc_score(y_te, prob),
            "pr_auc": average_precision_score(y_te, prob),
        })

    oof_pred = (oof_probs >= 0.5).astype(int)
    cm = confusion_matrix(y, oof_pred)
    prob_true, prob_pred = calibration_curve(y, oof_probs, n_bins=5, strategy="uniform")

    # Fit final model on full dataset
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

    # Exact TreeSHAP feature importance via XGBoost pred_contribs
    booster = final_model.get_booster()
    shap_contribs = booster.predict(xgb.DMatrix(X), pred_contribs=True)[:, :-1]
    mean_abs_shap = np.abs(shap_contribs).mean(axis=0)
    shap_df = pd.DataFrame({
        "feature": FEATURE_COLUMNS,
        "mean_abs_shap": mean_abs_shap,
    }).sort_values("mean_abs_shap", ascending=False)

    summary = {
        "precision": precision_score(y, oof_pred, zero_division=0),
        "recall": recall_score(y, oof_pred, zero_division=0),
        "f1": f1_score(y, oof_pred, zero_division=0),
        "roc_auc": roc_auc_score(y, oof_probs),
        "pr_auc": average_precision_score(y, oof_probs),
        "brier": brier_score_loss(y, oof_probs),
        "cm": cm,
        "calib_true": prob_true,
        "calib_pred": prob_pred,
        "folds": fold_metrics,
    }
    return summary, final_model, shap_df


def evaluate_lstm_and_ablation(xgb_model: xgb.XGBClassifier) -> dict:
    """Evaluate LSTM, simple IMD threshold, XGBoost-only, and ensemble weights on the 76 held-out sequences."""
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
    df["Flood_Risk"] = (
        (df["Rainfall_mm_24hr"] >= 64.5)
        | ((df["Cumulative_3day_mm"] >= 100) & (df["Soil_Moisture_avg"] >= 45))
    ).astype(int)

    lstm_features = ["Rainfall_mm_24hr", "Cumulative_3day_mm", "Cumulative_7day_mm", "Soil_Moisture_avg"]
    window = 7
    test_frac = 0.2

    lstm = LSTMForecaster()

    y_true, p_lstm, p_xgb, p_thresh = [], [], [], []
    for st_id, g in df.groupby("Station_ID"):
        g = g.sort_values("Date").reset_index(drop=True)
        split_idx = int(len(g) * (1 - test_frac))
        elev = float(stations.loc[st_id, "Elevation_m"]) if st_id in stations.index else 1500.0

        for i in range(split_idx, len(g)):
            if i < window:
                continue
            seq = g.iloc[i - window : i][lstm_features].values
            row = g.iloc[i]
            y_true.append(int(row["Flood_Risk"]))
            p_lstm.append(lstm.predict(seq))
            p_thresh.append(1.0 if row["Rainfall_mm_24hr"] >= 64.5 else 0.0)

            xgb_row = pd.DataFrame([{
                "dist_to_river_m": 400.0,
                "dist_to_drain_m": 250.0,
                "drainage_density": 3.0,
                "building_density": 8.0,
                "road_density": 4.0,
                "elevation_m": elev,
                "slope_deg": 24.0,
                "rainfall_current_rainfall_mm": float(row["Rainfall_mm_24hr"]),
                "rainfall_soil_moisture_pct": float(row["Soil_Moisture_avg"]),
                "soil_clay_pct": 32.0,
                "soil_sand_pct": 38.0,
                "soil_permeability": 0.56,
            }])[FEATURE_COLUMNS]
            p_xgb.append(float(xgb_model.predict_proba(xgb_row)[0, 1]))

    y_true = np.array(y_true)
    p_lstm = np.array(p_lstm)
    p_xgb = np.array(p_xgb)
    p_thresh = np.array(p_thresh)

    def score_probs(probs, thresh=0.5):
        preds = (probs >= thresh).astype(int)
        return {
            "precision": precision_score(y_true, preds, zero_division=0),
            "recall": recall_score(y_true, preds, zero_division=0),
            "f1": f1_score(y_true, preds, zero_division=0),
            "roc_auc": roc_auc_score(y_true, probs) if len(np.unique(y_true)) > 1 else float("nan"),
            "pr_auc": average_precision_score(y_true, probs),
        }

    sweep = []
    for w_lstm in [0.0, 0.15, 0.25, 0.35, 0.50, 0.65, 1.0]:
        w_xgb = round(1.0 - w_lstm, 2)
        blended = w_lstm * p_lstm + w_xgb * p_xgb
        m = score_probs(blended)
        sweep.append({"w_lstm": w_lstm, "w_xgb": w_xgb, **m})

    return {
        "n_test": len(y_true),
        "n_pos": int(y_true.sum()),
        "threshold_baseline": score_probs(p_thresh, thresh=0.5),
        "lstm_only": score_probs(p_lstm),
        "xgb_only": score_probs(p_xgb),
        "ensemble_35_65": score_probs(0.35 * p_lstm + 0.65 * p_xgb),
        "sweep": sweep,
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

    # Warm up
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


def write_metrics_md(xgb_res: dict, shap_df: pd.DataFrame, abl: dict, lat: dict, df_len: int):
    cm = xgb_res["cm"]
    lines = [
        "# HydraMind Model Evaluation & Benchmarks",
        "",
        "> **Data Provenance Notice**: All training/evaluation metrics below are generated reproducibly by `ml_models/evaluate_and_train.py`. As documented in `ml_models/nilgiris_landslide_dataset.xlsx`, the underlying rainfall, soil, and event records are **synthetic/illustrative** placeholders rather than observed GSI/NDMA field labels. These metrics measure how well the models learn the spatial-hydrological proxy structure and temporal sequence patterns, and should not be cited as operational field accuracy.",
        "",
        "## 1. XGBoost Spatial Cross-Validation (`GroupKFold`, 4 Nilgiris Zones)",
        "",
        f"- **Dataset**: {df_len} samples across 4 spatial elevation zones (`Kallar` 300–850 m, `Coonoor` 1100–2100 m, `Kotagiri` 1200–2250 m, `Ooty` 1950–2637 m) + 18 inventory event points.",
        "- **Split strategy**: `GroupKFold(n_splits=4)` holding out one entire geographic zone per fold (no random row leakage).",
        "",
        "| Metric | Out-of-Fold Score |",
        "|---|---|",
        f"| Precision | {xgb_res['precision']:.3f} |",
        f"| Recall | {xgb_res['recall']:.3f} |",
        f"| F1 Score | {xgb_res['f1']:.3f} |",
        f"| ROC-AUC | {xgb_res['roc_auc']:.3f} |",
        f"| PR-AUC (Average Precision) | {xgb_res['pr_auc']:.3f} |",
        f"| Brier Score (lower is better) | {xgb_res['brier']:.4f} |",
        "",
        "### Per-Zone Spatial Holdout Breakdown",
        "",
        "| Fold | Held-Out Zone | Test Samples | Positives | Precision | Recall | F1 | ROC-AUC | PR-AUC |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    for f in xgb_res["folds"]:
        lines.append(
            f"| {f['fold']} | {f['held_out_zone']} | {f['n_test']} | {f['positives']} | "
            f"{f['precision']:.3f} | {f['recall']:.3f} | {f['f1']:.3f} | {f['roc_auc']:.3f} | {f['pr_auc']:.3f} |"
        )

    lines += [
        "",
        "### Confusion Matrix (Out-of-Fold, threshold = 0.50)",
        "",
        "| | Predicted 0 (Safe) | Predicted 1 (Risk) |",
        "|---|---|---|",
        f"| **Actual 0 (Safe)** | {cm[0, 0]} | {cm[0, 1]} |",
        f"| **Actual 1 (Risk)** | {cm[1, 0]} | {cm[1, 1]} |",
        "",
        "### Calibration Curve (5 Uniform Probability Bins)",
        "",
        "| Mean Predicted Prob | Observed Positive Fraction |",
        "|---|---|",
    ]
    for pt, pp in zip(xgb_res["calib_true"], xgb_res["calib_pred"]):
        lines.append(f"| {pp:.3f} | {pt:.3f} |")

    lines += [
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
        "## 2. Temporal LSTM & Ensemble Ablation Study",
        "",
        f"Evaluated on the held-out last 20% timeline per monitoring station (`n = {abl['n_test']}` sequences, `{abl['n_pos']}` positive flood-risk days).",
        "**Important limitation**: Because only 11 positive days exist in this synthetic test split, LSTM-only F1 is modest (`0.286` in `metrics_summary.txt`). We therefore position the LSTM strictly as a **temporal rainfall-trend component** rather than a standalone predictor.",
        "",
        "| Model Variant | Precision | Recall | F1 | ROC-AUC | PR-AUC |",
        "|---|---|---|---|---|---|",
    ]
    for name, key in [
        ("IMD Rain Threshold (`>= 64.5 mm/24h`)", "threshold_baseline"),
        ("LSTM Only (7-day sequence)", "lstm_only"),
        ("XGBoost Only (spatial + current rain)", "xgb_only"),
        ("Ensemble (`0.35 * LSTM + 0.65 * XGBoost`)", "ensemble_35_65"),
    ]:
        m = abl[key]
        lines.append(
            f"| {name} | {m['precision']:.3f} | {m['recall']:.3f} | {m['f1']:.3f} | {m['roc_auc']:.3f} | {m['pr_auc']:.3f} |"
        )

    lines += [
        "",
        "### Ensemble Weight Sensitivity Sweep (`w_lstm + w_xgb = 1.0`)",
        "",
        "| `w_lstm` | `w_xgb` | Precision | Recall | F1 | ROC-AUC | PR-AUC |",
        "|---|---|---|---|---|---|---|",
    ]
    for s in abl["sweep"]:
        lines.append(
            f"| {s['w_lstm']:.2f} | {s['w_xgb']:.2f} | {s['precision']:.3f} | {s['recall']:.3f} | "
            f"{s['f1']:.3f} | {s['roc_auc']:.3f} | {s['pr_auc']:.3f} |"
        )

    lines += [
        "",
        "## 3. Measured CPU Inference Latency",
        "",
        "| Operation | Measured Mean Latency |",
        "|---|---|",
        f"| LSTM 7-day sequence (`NumPy/h5py`) | {lat['lstm_ms']:.2f} ms |",
        f"| XGBoost single cell (12 features) | {lat['xgb_1cell_ms']:.2f} ms |",
        f"| XGBoost 500-cell district batch | {lat['xgb_500cells_ms']:.2f} ms |",
        "",
        "*Note: End-to-end `/api/v1/predict` latency on first uncached request is dominated by external OpenStreetMap / DEM / Open-Meteo HTTP calls (seconds), not model inference.*",
    ]

    out_file = DOCS_DIR / "metrics.md"
    out_file.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"Wrote honest metrics report -> {out_file}")


def main():
    df = build_nilgiris_dataset(n_samples=2000)
    df.to_csv(ML_DIR / "xgb_training_data.csv", index=False)

    xgb_res, final_model, shap_df = evaluate_xgboost_spatial(df)

    # Save updated model to both ml_models/ and backend/models/
    final_model.save_model(str(ML_DIR / "flood_susceptibility.json"))
    final_model.save_model(str(BACKEND_DIR / "models" / "flood_susceptibility.json"))

    abl = evaluate_lstm_and_ablation(final_model)
    lat = benchmark_latency(final_model)
    write_metrics_md(xgb_res, shap_df, abl, lat, len(df))

    print("\n=== SUMMARY ===")
    print(f"XGBoost GroupKFold OOF: F1={xgb_res['f1']:.3f}, ROC-AUC={xgb_res['roc_auc']:.3f}, PR-AUC={xgb_res['pr_auc']:.3f}, Brier={xgb_res['brier']:.4f}")
    print(f"Ablation F1: Threshold={abl['threshold_baseline']['f1']:.3f}, LSTM={abl['lstm_only']['f1']:.3f}, XGB={abl['xgb_only']['f1']:.3f}, Ens(0.35/0.65)={abl['ensemble_35_65']['f1']:.3f}")
    print(f"Latency: LSTM={lat['lstm_ms']:.2f}ms, XGB(1)={lat['xgb_1cell_ms']:.2f}ms, XGB(500)={lat['xgb_500cells_ms']:.2f}ms")


if __name__ == "__main__":
    main()
