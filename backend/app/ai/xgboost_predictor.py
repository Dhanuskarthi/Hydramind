"""
XGBoost Flood Probability Predictor
=====================================
Loads the trained XGBoost classifier (ml_models/flood_susceptibility.json)
and scores each 150m grid cell with a flood probability (0–1).

Role in the pipeline
--------------------
  Inputs (one row per grid cell, matching `app.ai.features.FEATURE_COLUMNS` — 12 features):
    - dist_to_river_m              ← from OSMService
    - dist_to_drain_m              ← from OSMService
    - drainage_density             ← from OSMService
    - building_density             ← from OSMService
    - road_density                 ← from OSMService
    - elevation_m                  ← from DEMService
    - slope_deg                    ← from DEMService
    - rainfall_current_rainfall_mm ← from RainfallService (Open-Meteo)
    - rainfall_soil_moisture_pct   ← from RainfallService (Open-Meteo)
    - soil_clay_pct                ← from SoilService
    - soil_sand_pct                ← from SoilService
    - soil_permeability            ← from SoilService

  Output: flood_probability (0–1)  per cell

The model is trained by ml_models/train_susceptibility.py. If it is
absent, the predictor delegates to the existing rule-based RiskEngine
so the API stays functional during development.
"""
from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from app.ai.features import FEATURE_COLUMNS
from app.config import settings

logger = logging.getLogger(__name__)

MODEL_PATH = settings.MODEL_DIR / "flood_susceptibility.json"
CALIBRATOR_PATH = settings.MODEL_DIR / "xgb_calibrator.json"


class XGBoostPredictor:
    """Wraps the XGBoost flood susceptibility model for batch inference."""

    def __init__(
        self,
        model_path: str | Path = MODEL_PATH,
        calibrator_path: str | Path = CALIBRATOR_PATH,
    ):
        self.model_path = Path(model_path)
        self.calibrator_path = Path(calibrator_path)
        self._model = None
        self._calibrator: dict[str, Any] | None = None
        self._load()

    @property
    def is_loaded(self) -> bool:
        return self._model is not None

    @property
    def status(self) -> str:
        return "loaded" if self._model is not None else "fallback"

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    @property
    def is_calibrated(self) -> bool:
        return self._calibrator is not None

    def _prepare_df(self, features: dict[str, Any] | pd.DataFrame) -> pd.DataFrame:
        df = pd.DataFrame([features]) if isinstance(features, dict) else features.copy()
        for col in FEATURE_COLUMNS:
            if col not in df.columns:
                df[col] = 0.0
        return df[FEATURE_COLUMNS].fillna(0.0)

    def calibrate_proba(self, raw_proba: np.ndarray) -> np.ndarray:
        """Apply Platt logit calibration if xgb_calibrator.json is loaded."""
        if self._calibrator is None:
            return raw_proba
        eps = 1e-6
        clipped = np.clip(raw_proba, eps, 1.0 - eps)
        logits = np.log(clipped / (1.0 - clipped))
        z = self._calibrator["coef"] * logits + self._calibrator["intercept"]
        return np.clip(1.0 / (1.0 + np.exp(-np.clip(z, -60.0, 60.0))), 0.0, 1.0)

    def predict_proba(self, features: dict[str, Any] | pd.DataFrame, calibrated: bool = True) -> np.ndarray:
        """
        Score one or more grid cells.

        Parameters
        ----------
        features : dict or DataFrame
            Keys / columns must include FEATURE_COLUMNS.
        calibrated : bool
            Apply Platt calibration when calibrator artifact is present (default True).

        Returns
        -------
        np.ndarray of shape (n_cells,)
            Flood probability in [0, 1] for each cell.
        """
        df = self._prepare_df(features)

        if self._model is not None:
            raw = self._model.predict_proba(df)[:, 1]
            return self.calibrate_proba(raw) if calibrated else raw

        # Fallback: simple linear combination (mirrors RISK_WEIGHTS order-of-magnitude)
        logger.debug("XGBoost model absent – using linear fallback")
        score = (
            np.clip(df["rainfall_current_rainfall_mm"] / 50.0, 0, 1) * 0.30
            + np.clip(1 - df["elevation_m"] / 1000.0, 0, 1) * 0.15
            + np.clip(df["rainfall_soil_moisture_pct"] / 100.0, 0, 1) * 0.20
            + np.clip(1 - df["dist_to_river_m"] / 5000.0, 0, 1) * 0.25
            + np.clip(df["slope_deg"] / 45.0, 0, 1) * 0.10
        )
        return np.clip(score.values, 0.0, 1.0)

    def explain_top_features(
        self, features: dict[str, Any] | pd.DataFrame, top_k: int = 3
    ) -> list[list[dict[str, Any]]]:
        """Return per-cell top-k TreeSHAP feature contributions (exact XGBoost pred_contribs)."""
        df = self._prepare_df(features)
        if self._model is None or len(df) == 0:
            return [[] for _ in range(len(df))]

        import xgboost as xgb  # noqa: PLC0415

        contribs = self._model.get_booster().predict(xgb.DMatrix(df), pred_contribs=True)[:, :-1]
        explanations: list[list[dict[str, Any]]] = []
        for row_idx in range(len(df)):
            row_shap = contribs[row_idx]
            top_indices = np.argsort(np.abs(row_shap))[::-1][:top_k]
            explanations.append([
                {
                    "feature": FEATURE_COLUMNS[j],
                    "shap": round(float(row_shap[j]), 4),
                    "value": round(float(df.iloc[row_idx, j]), 2),
                    "direction": "increases" if row_shap[j] >= 0 else "decreases",
                }
                for j in top_indices
            ])
        return explanations

    @staticmethod
    def compute_confidence_tag(prob: float, data_complete: bool = True) -> str:
        """Classify prediction certainty from probability margin and data completeness."""
        margin = abs(float(prob) - 0.5)
        if not data_complete or margin < 0.10:
            return "LOW"
        if margin >= 0.25:
            return "HIGH"
        return "MEDIUM"

    # ------------------------------------------------------------------
    # Internals
    # ------------------------------------------------------------------

    def _load(self):
        if not self.model_path.exists():
            logger.info(
                "XGBoost model not found at %s – using linear fallback. "
                "Run data_processing/build_training_table.py then "
                "ml_models/train_susceptibility.py to generate it.",
                self.model_path,
            )
            return
        try:
            import xgboost as xgb  # noqa: PLC0415

            self._model = xgb.XGBClassifier()
            self._model.load_model(str(self.model_path))
            logger.info("XGBoost model loaded from %s", self.model_path)
            if self.calibrator_path.exists():
                self._calibrator = json.loads(self.calibrator_path.read_text(encoding="utf-8"))
                logger.info("XGBoost Platt calibrator loaded from %s", self.calibrator_path)
        except Exception as exc:  # noqa: BLE001
            logger.warning("Could not load XGBoost model: %s", exc)
