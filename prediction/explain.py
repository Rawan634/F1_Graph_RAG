import numpy as np, pandas as pd, xgboost as xgb
from lime.lime_tabular import LimeTabularExplainer
from prediction.model import PIPELINE, BOOSTER, FEATURES, MEDIAN, EXPORT, META, to_frame

SEED = META.get("seed", 42)            # <- must equal SEED in the M1 notebook (run print(SEED) there)
_BG = np.load(EXPORT / "lime_background.npy")
_LIME = LimeTabularExplainer(_BG, feature_names=FEATURES, class_names=["no podium", "podium"],
                             mode="classification", discretize_continuous=True, random_state=SEED)
_sig = lambda z: 1 / (1 + np.exp(-z))

def shap_local(values):
    """SHAP contributions in log-odds for one row, sorted by size, with an approximate probability effect."""
    X = to_frame(values)
    contrib = BOOSTER.predict(xgb.DMatrix(X), pred_contribs=True)[0]
    margin = float(BOOSTER.predict(xgb.DMatrix(X), output_margin=True)[0])
    assert abs(contrib.sum() - margin) < 1e-3, "SHAP contributions do not add up"
    total = float(contrib.sum())
    rows = [{"feature": f, "value": (None if pd.isna(X.at[0, f]) else float(X.at[0, f])),
             "shap": float(c),
             "prob_effect": float(_sig(total) - _sig(total - c))}      # rough: probability with vs. without this contribution
            for f, c in zip(FEATURES, contrib[:-1])]
    rows.sort(key=lambda r: -abs(r["shap"]))
    return {"base_value": float(contrib[-1]), "probability": float(_sig(total)), "rows": rows}

def top_effects(shap_result, n=3):
    up = [r for r in shap_result["rows"] if r["shap"] > 0][:n]
    down = [r for r in shap_result["rows"] if r["shap"] < 0][:n]
    return {"up": up, "down": down}

def lime_local(values, num_features=10):
    """LIME needs a complete row, so missing values take the training median (as in the M1 background)."""
    row = np.array([MEDIAN[f] if values.get(f) is None or pd.isna(values.get(f)) else values[f] for f in FEATURES], float)
    def predict_proba(a):
        frame = pd.DataFrame(a, columns=FEATURES)
        if BOOSTER is not None:
            probability = BOOSTER.predict(xgb.DMatrix(frame, missing=float("nan")))
            return np.column_stack((1 - probability, probability))
        return PIPELINE.predict_proba(frame)

    exp = _LIME.explain_instance(row, predict_proba,
                                 num_features=num_features)
    return [{"condition": c, "effect": float(e)} for c, e in exp.as_list(label=1)]