import json, joblib, pandas as pd
import xgboost as xgb
from pathlib import Path

EXPORT = Path(__file__).resolve().parent.parent / "data" / "m3_export"
META = json.loads((EXPORT / "meta.json").read_text(encoding="utf-8"))
FEATURES, THRESHOLD = META["features"], META["threshold"]
MODEL_JSON = EXPORT / "podium_model.json"
JOBLIB_MODEL = EXPORT / "podium_pipeline.joblib"

if MODEL_JSON.exists():
    BOOSTER = xgb.Booster()
    BOOSTER.load_model(str(MODEL_JSON))
    PIPELINE = None
else:
    BOOSTER = None
    PIPELINE = joblib.load(JOBLIB_MODEL)      # fallback for older exports
MEDIAN = {f: META["ranges"][f]["median"] for f in FEATURES}    # training medians (used as defaults)

def to_frame(values):
    """values: {feature: number or None}. Missing -> NaN, which the saved pipeline handles."""
    return pd.DataFrame([{f: values.get(f) for f in FEATURES}], columns=FEATURES).astype(float)

def predict_row(values):
    if BOOSTER is not None:
        p = float(BOOSTER.predict(xgb.DMatrix(to_frame(values), missing=float("nan")))[0])
    else:
        p = float(PIPELINE.predict_proba(to_frame(values))[0, 1])
    return {"probability": p, "podium": p >= THRESHOLD, "threshold": THRESHOLD}

def predict_proba(frame):
    """Return the two-column probabilities for JSON and joblib model paths."""
    frame = frame[FEATURES].astype(float)
    if BOOSTER is not None:
        podium = BOOSTER.predict(xgb.DMatrix(frame, missing=float("nan")))
        return pd.DataFrame({"no_podium": 1 - podium, "podium": podium}).values
    return PIPELINE.predict_proba(frame)