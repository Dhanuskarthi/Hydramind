"""
Parity tests for the lightweight NumPy/h5py LSTMForecaster against the real Keras model.

- Always verifies NumPy/h5py inference against committed Keras fixture outputs
  (20 random + 5 edge inputs, tolerance 1e-4) so CI runs without TensorFlow.
- When TensorFlow is installed locally, also runs live comparison against
  `tf.keras.models.load_model` on the same 25 inputs.
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest

from app.ai.lstm_forecaster import LSTMForecaster

FIXTURE_PATH = Path(__file__).resolve().parent / "fixtures" / "lstm_parity_fixture.npz"


def test_lstm_numpy_matches_committed_keras_fixture():
    assert FIXTURE_PATH.exists(), f"Missing LSTM parity fixture at {FIXTURE_PATH}"
    data = np.load(FIXTURE_PATH)
    inputs = data["inputs"]
    expected_keras = data["keras_outputs"]

    assert inputs.shape == (25, 7, 4)
    assert expected_keras.shape == (25,)

    forecaster = LSTMForecaster()
    assert forecaster._weights is not None, "Expected lightweight NumPy/h5py weights to be loaded"

    actual_numpy = np.array([forecaster.predict(x) for x in inputs], dtype=np.float32)
    max_diff = float(np.max(np.abs(actual_numpy - expected_keras)))
    assert max_diff < 1e-4, f"Max parity diff {max_diff:.6e} exceeded 1e-4"


def test_lstm_numpy_matches_live_keras_if_tf_installed():
    tf = pytest.importorskip("tensorflow")
    import joblib

    forecaster = LSTMForecaster()
    assert forecaster._weights is not None
    assert forecaster.model_path.exists()

    keras_model = tf.keras.models.load_model(str(forecaster.model_path))
    scaler = joblib.load(str(forecaster.scaler_path))

    data = np.load(FIXTURE_PATH)
    inputs = data["inputs"]

    scaled = scaler.transform(inputs.reshape(-1, 4)).reshape(inputs.shape)
    live_keras = np.clip(keras_model.predict(scaled, verbose=0).ravel(), 0.0, 1.0).astype(np.float32)
    actual_numpy = np.array([forecaster.predict(x) for x in inputs], dtype=np.float32)

    max_diff = float(np.max(np.abs(actual_numpy - live_keras)))
    assert max_diff < 1e-4, f"Live Keras parity diff {max_diff:.6e} exceeded 1e-4"
