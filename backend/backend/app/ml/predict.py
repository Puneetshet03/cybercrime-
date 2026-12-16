from __future__ import annotations

from pathlib import Path
from threading import Lock
from typing import Any
import joblib
import numpy as np
import pandas as pd

_MODEL_CACHE: dict[str, tuple[int, dict[str, Any]]] = {}
_MODEL_LOCK = Lock()


def load_saved_model(model_path: Path) -> dict[str, Any]:
    if not model_path.exists():
        raise FileNotFoundError(f"Trained model not found at {model_path}")
    resolved = str(model_path.resolve())
    mtime_ns = model_path.stat().st_mtime_ns
    with _MODEL_LOCK:
        cached = _MODEL_CACHE.get(resolved)
        if cached is not None and cached[0] == mtime_ns:
            return cached[1]
    artifact = joblib.load(model_path)
    # Single-row predictions are faster without multi-process/thread pool startup overhead
    try:
        model_step = artifact.get("pipeline", {}).named_steps.get("model")
        if hasattr(model_step, "n_jobs"):
            model_step.n_jobs = 1
    except Exception:
        pass
    with _MODEL_LOCK:
        if len(_MODEL_CACHE) >= 8:
            _MODEL_CACHE.clear()
        _MODEL_CACHE[resolved] = (mtime_ns, artifact)
    return artifact


def generate_model_forecast(
    artifact: dict[str, Any],
    state: str,
    category: str,
    horizon_steps: int,
    frequency: str,
    start_year: int,
    start_month: int,
    recent_cases: list[float] | None = None,
) -> list[dict[str, Any]]:
    pipeline = artifact["pipeline"]
    min_year = artifact["min_year"]

    history = list(recent_cases) if recent_cases else [0.0, 0.0]
    curr_year = start_year
    curr_month = start_month
    results: list[dict[str, Any]] = []

    for step in range(1, horizon_steps + 1):
        if frequency == "yearly":
            curr_year = start_year + step
            curr_month = 1
            label = str(curr_year)
        else:
            curr_month += 1
            if curr_month > 12:
                curr_month = 1
                curr_year += 1
            label = f"{curr_year}-{str(curr_month).zfill(2)}"

        lag_1 = float(history[-1]) if len(history) >= 1 else 0.0
        lag_2 = float(history[-2]) if len(history) >= 2 else lag_1
        rolling_mean_2 = float(np.mean([lag_1, lag_2]))

        X_step = pd.DataFrame(
            [
                {
                    "state": state,
                    "category": category,
                    "year": curr_year,
                    "month": curr_month,
                    "quarter": (curr_month - 1) // 3 + 1,
                    "day_of_week": 0,
                    "time_index": (curr_year - min_year) * 12 + curr_month,
                    "lag_1": lag_1,
                    "lag_2": lag_2,
                    "rolling_mean_2": rolling_mean_2,
                }
            ]
        )
        pred = float(np.clip(pipeline.predict(X_step)[0], 0, None))
        history.append(pred)
        results.append({"period": label, "predicted_cases": int(round(pred))})

    return results
