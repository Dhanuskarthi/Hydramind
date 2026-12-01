"""
LSTM Flood Risk Forecaster
===========================
Loads the pre-trained Keras LSTM model (ml_models/flood_risk_lstm.keras)
and the StandardScaler (ml_models/feature_scaler.joblib) to predict
flood risk probability from a 7-day sliding window of 4 features.

Trained features (per day):
  - Rainfall_mm_24hr
  - Cumulative_3day_mm
  - Cumulative_7day_mm
  - Soil_Moisture_avg

Role in the pipeline
--------------------
  Open-Meteo (past 7 days hourly data)
        ↓
  Build daily feature table (rainfall, cumulative, soil moisture)
        ↓
  StandardScaler.transform()
        ↓
  LSTMForecaster.predict(features_7d)
        ↓
  flood_risk_probability (0–1)   <── ensembled with XGBoost output

If the model file is absent the forecaster falls back to a simple
heuristic so the rest of the pipeline keeps working during development.
"""
from __future__ import annotations

import io
import logging
import zipfile
from pathlib import Path
from typing import Sequence

import numpy as np

from app.config import settings

logger = logging.getLogger(__name__)

MODEL_PATH = settings.MODEL_DIR / "flood_risk_lstm.keras"
SCALER_PATH = settings.MODEL_DIR / "feature_scaler.joblib"

# Must match training configuration in ml_models/train_flood_lstm.py
SEQUENCE_LENGTH = 7   # 7-day window
NUM_FEATURES = 4      # Rainfall_mm_24hr, Cumulative_3day_mm, Cumulative_7day_mm, Soil_Moisture_avg
FEATURE_NAMES = [
    "Rainfall_mm_24hr",
    "Cumulative_3day_mm",
    "Cumulative_7day_mm",
    "Soil_Moisture_avg",
]


class LSTMForecaster:
    """Wraps the Keras LSTM model for flood risk inference."""

    def __init__(
        self,
        model_path: str | Path = MODEL_PATH,
        scaler_path: str | Path = SCALER_PATH,
    ):
        self.model_path = Path(model_path)
        self.scaler_path = Path(scaler_path)
        self._model = None
        self._weights: dict[str, np.ndarray] | None = None
        self._scaler = None
        self._load()

    @property
    def is_loaded(self) -> bool:
        return self._weights is not None or self._model is not None

    @property
    def status(self) -> str:
        return "loaded" if self.is_loaded else "fallback"

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def predict(self, daily_features: list[dict] | np.ndarray) -> float:
        """
        Predict flood risk probability from a 7-day feature window.

        Parameters
        ----------
        daily_features : list[dict] or np.ndarray
            7 days of feature values. Each dict must contain keys
            matching FEATURE_NAMES, or an ndarray of shape (7, 4).

            Example:
            [
                {"Rainfall_mm_24hr": 12, "Cumulative_3day_mm": 30,
                 "Cumulative_7day_mm": 80, "Soil_Moisture_avg": 42},
                ...  # 6 more days
            ]

        Returns
        -------
        float
            Flood risk probability in [0, 1]. ≥ 0.5 = flood risk.
        """
        if isinstance(daily_features, list):
            arr = np.array(
                [[d.get(f, 0.0) for f in FEATURE_NAMES] for d in daily_features],
                dtype=np.float32,
            )
        else:
            arr = np.array(daily_features, dtype=np.float32)

        # Pad or truncate to SEQUENCE_LENGTH
        if len(arr) < SEQUENCE_LENGTH:
            pad = np.zeros((SEQUENCE_LENGTH - len(arr), NUM_FEATURES), dtype=np.float32)
            arr = np.concatenate([pad, arr], axis=0)
        arr = arr[-SEQUENCE_LENGTH:]  # take last 7 days

        if self._weights is not None:
            return self._infer_numpy(arr)
        if self._model is not None:
            return self._infer_keras(arr)
        return self._fallback_heuristic(arr)

    def predict_simple(self, rainfall_sequence: Sequence[float], soil_moisture: float = 50.0) -> float:
        """
        Convenience method: build features from a simple rainfall series.
        Used when full daily feature data is not yet available.

        Parameters
        ----------
        rainfall_sequence : list[float]
            Daily rainfall values (mm) for the past 7 days.
        soil_moisture : float
            Average soil moisture percentage.

        Returns
        -------
        float
            Flood risk probability in [0, 1].
        """
        seq = list(rainfall_sequence)
        # Pad to 7 days
        while len(seq) < SEQUENCE_LENGTH:
            seq.insert(0, 0.0)
        seq = seq[-SEQUENCE_LENGTH:]

        daily_features = []
        for i, rain_24hr in enumerate(seq):
            cum_3d = sum(seq[max(0, i - 2):i + 1])
            cum_7d = sum(seq[:i + 1])
            daily_features.append({
                "Rainfall_mm_24hr": rain_24hr,
                "Cumulative_3day_mm": cum_3d,
                "Cumulative_7day_mm": cum_7d,
                "Soil_Moisture_avg": soil_moisture,
            })
        return self.predict(daily_features)

    # ------------------------------------------------------------------
    # Internals
    # ------------------------------------------------------------------

    def _load(self):
        """Attempt to load the Keras model weights (lightweight h5py+NumPy) and scaler."""
        if not self.model_path.exists():
            logger.info(
                "LSTM model not found at %s – using heuristic fallback. "
                "Train with ml_models/train_flood_lstm.py.",
                self.model_path,
            )
            return

        # Load scaler first
        if self.scaler_path.exists():
            try:
                import joblib  # noqa: PLC0415
                self._scaler = joblib.load(str(self.scaler_path))
                logger.info("Feature scaler loaded from %s", self.scaler_path)
            except Exception as exc:  # noqa: BLE001
                logger.warning("Could not load scaler: %s", exc)

        # Lightweight load: extract trained weights from .keras archive via h5py + NumPy
        # Avoids importing ~450MB TensorFlow runtime on 512MB Render free-tier instances.
        try:
            import h5py  # noqa: PLC0415

            with zipfile.ZipFile(str(self.model_path), "r") as zf:
                h5_bytes = zf.read("model.weights.h5")
            with h5py.File(io.BytesIO(h5_bytes), "r") as hf:
                self._weights = {
                    "lstm_k": np.array(hf["layers/lstm/cell/vars/0"], dtype=np.float32),
                    "lstm_rk": np.array(hf["layers/lstm/cell/vars/1"], dtype=np.float32),
                    "lstm_b": np.array(hf["layers/lstm/cell/vars/2"], dtype=np.float32),
                    "lstm1_k": np.array(hf["layers/lstm_1/cell/vars/0"], dtype=np.float32),
                    "lstm1_rk": np.array(hf["layers/lstm_1/cell/vars/1"], dtype=np.float32),
                    "lstm1_b": np.array(hf["layers/lstm_1/cell/vars/2"], dtype=np.float32),
                    "dense_w": np.array(hf["layers/dense/vars/0"], dtype=np.float32),
                    "dense_b": np.array(hf["layers/dense/vars/1"], dtype=np.float32),
                    "out_w": np.array(hf["layers/dense_1/vars/0"], dtype=np.float32),
                    "out_b": np.array(hf["layers/dense_1/vars/1"], dtype=np.float32),
                }
            logger.info("LSTM weights loaded (lightweight NumPy/h5py) from %s", self.model_path)
            return
        except Exception as exc:  # noqa: BLE001
            logger.warning("Lightweight .keras weight load failed (%s), trying TensorFlow...", exc)

        # Optional TensorFlow fallback if installed
        try:
            import tensorflow as tf  # noqa: PLC0415
            tf.get_logger().setLevel("ERROR")
            self._model = tf.keras.models.load_model(str(self.model_path))
            logger.info("LSTM Keras model loaded via TensorFlow from %s", self.model_path)
        except Exception as exc:  # noqa: BLE001
            logger.warning("Could not load LSTM Keras model: %s", exc)

    @staticmethod
    def _sigmoid(x: np.ndarray) -> np.ndarray:
        return 1.0 / (1.0 + np.exp(-np.clip(x, -60.0, 60.0)))

    def _run_lstm_layer(
        self, x_seq: np.ndarray, k: np.ndarray, rk: np.ndarray, b: np.ndarray, return_sequences: bool
    ) -> np.ndarray:
        units = rk.shape[0]
        h = np.zeros(units, dtype=np.float32)
        c = np.zeros(units, dtype=np.float32)
        outputs = []
        for x_t in x_seq:
            z = x_t @ k + h @ rk + b
            i = self._sigmoid(z[:units])
            f = self._sigmoid(z[units : 2 * units])
            c_bar = np.tanh(z[2 * units : 3 * units])
            o = self._sigmoid(z[3 * units :])
            c = f * c + i * c_bar
            h = o * np.tanh(c)
            if return_sequences:
                outputs.append(h.copy())
        return np.stack(outputs, axis=0) if return_sequences else h

    def _infer_numpy(self, arr: np.ndarray) -> float:
        """Run exact Keras LSTM+Dense inference in pure NumPy."""
        w = self._weights
        if self._scaler is not None:
            x = self._scaler.transform(arr.reshape(-1, NUM_FEATURES)).astype(np.float32)
        else:
            x = arr.astype(np.float32)

        h_seq = self._run_lstm_layer(x, w["lstm_k"], w["lstm_rk"], w["lstm_b"], return_sequences=True)
        h_last = self._run_lstm_layer(h_seq, w["lstm1_k"], w["lstm1_rk"], w["lstm1_b"], return_sequences=False)
        d1 = np.maximum(0.0, h_last @ w["dense_w"] + w["dense_b"])
        logit = d1 @ w["out_w"] + w["out_b"]
        prob = float(self._sigmoid(logit).ravel()[0])
        return max(0.0, min(1.0, prob))

    def _infer_keras(self, arr: np.ndarray) -> float:
        """Run inference through the real Keras model."""
        # Scale features the same way training did
        if self._scaler is not None:
            arr_flat = arr.reshape(-1, NUM_FEATURES)
            arr_scaled = self._scaler.transform(arr_flat).reshape(1, SEQUENCE_LENGTH, NUM_FEATURES)
        else:
            arr_scaled = arr.reshape(1, SEQUENCE_LENGTH, NUM_FEATURES)

        prediction = self._model.predict(arr_scaled, verbose=0)
        prob = float(prediction.ravel()[0])
        return max(0.0, min(1.0, prob))

    @staticmethod
    def _fallback_heuristic(arr: np.ndarray) -> float:
        """
        Rule-based fallback that mirrors the training label logic:
          flood_risk = (rainfall_24hr >= 64.5) OR
                       (cumulative_3day >= 100 AND soil_moisture >= 45)
        """
        logger.debug("LSTM model absent – using heuristic fallback")
        last_day = arr[-1]
        rainfall_24hr = last_day[0]
        cum_3day = last_day[1]
        soil_moisture = last_day[3]

        if rainfall_24hr >= 64.5:
            return min(0.6 + (rainfall_24hr - 64.5) / 100.0, 1.0)
        if cum_3day >= 100 and soil_moisture >= 45:
            return min(0.5 + (cum_3day - 100) / 200.0, 1.0)

        # Graduated risk
        risk = (
            min(rainfall_24hr / 64.5, 1.0) * 0.4
            + min(cum_3day / 100.0, 1.0) * 0.35
            + min(soil_moisture / 100.0, 1.0) * 0.25
        )
        return max(0.0, min(risk, 1.0))
