import pandas as pd
from prediction.model import FEATURES, EXPORT, predict_row
from prediction.explain import shap_local, lime_local, top_effects

par = pd.read_csv(EXPORT / "parity_rows.csv")
row = {f: (None if pd.isna(v) else float(v)) for f, v in par.iloc[0][FEATURES].items()}
print("prediction:", predict_row(row))
s = shap_local(row)
print("SHAP prob:", round(s["probability"], 4), "| notebook prob:", round(par.iloc[0]["proba"], 4))
assert abs(s["probability"] - par.iloc[0]["proba"]) < 1e-3
for r in s["rows"][:5]: print(f"  {r['feature']:28} value={r['value']}  shap={r['shap']:+.3f}  ~{r['prob_effect']*100:+.1f} pts")
print("top effects:", [(r["feature"], round(r["shap"], 2)) for r in top_effects(s)["up"]], [(r["feature"], round(r["shap"], 2)) for r in top_effects(s)["down"]])
print("LIME:", lime_local(row)[:4])
print("PASS")