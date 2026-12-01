import pandas as pd, matplotlib.pyplot as plt, seaborn as sns
import sys
from pathlib import Path
from sklearn.metrics import accuracy_score, confusion_matrix, classification_report
from intent.examples import INTENTS
from intent.rules import classify_rules
from intent.embed import classify_embed, classify_hybrid

TAG = sys.argv[1] if len(sys.argv) > 1 else "run"
OUT = Path("eval") / TAG
OUT.mkdir(parents=True, exist_ok=True)

df = pd.read_csv("eval/intent_test.csv")
LABELS = INTENTS + ["rephrase"]            # "rephrase" = the classifier refused to guess

preds = {
    "rule-based": [classify_rules(q) or "rephrase" for q in df.question],
    "embedding":  [classify_embed(q)["intent"] or "rephrase" for q in df.question],
    "hybrid":     [classify_hybrid(q)["intent"] or "rephrase" for q in df.question],
}
for name, p in preds.items():
    print(f"\n=== {name}: accuracy = {accuracy_score(df.label, p):.3f}")
    print(classification_report(df.label, p, labels=LABELS, zero_division=0))
    cm = confusion_matrix(df.label, p, labels=LABELS)
    plt.figure(figsize=(9, 7))
    sns.heatmap(cm, annot=True, fmt="d", cmap="Blues", xticklabels=LABELS, yticklabels=LABELS)
    plt.title(f"Intent confusion matrix: {name}")
    plt.xlabel("predicted"); plt.ylabel("true"); plt.tight_layout()
    plt.savefig(OUT / f"confusion_{name}_{TAG}.png", dpi=150)
    df[f"pred_{name}"] = p
df.to_csv(OUT / f"intent_predictions_{TAG}.csv", index=False)   # keep for the error analysis