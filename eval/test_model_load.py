import numpy as np, pandas as pd, sklearn, xgboost
from prediction.model import predict_proba, FEATURES, THRESHOLD, META, EXPORT

print("export versions:", META["versions"])
print("installed      :", {"sklearn": sklearn.__version__, "xgboost": xgboost.__version__})
par = pd.read_csv(EXPORT / "parity_rows.csv")
proba = predict_proba(par[FEATURES])[:, 1]
diff = np.abs(proba - par["proba"].to_numpy()).max()
print(f"max |difference| vs notebook probabilities: {diff:.2e}")
assert diff < 1e-6, "loaded model does not reproduce the notebook"
print("same class at threshold:", ((proba >= THRESHOLD) == (par["proba"] >= THRESHOLD)).all())
print("model:", META["model_name"], "| threshold:", THRESHOLD, "| features:", len(FEATURES))
print("PASS")