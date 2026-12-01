import pandas as pd

from intent.embed import classify_embed, classify_hybrid
from intent.rules import classify_rules


DEV_PATH = "eval/intent_dev.csv"
NOTES_PATH = "eval/baseline/tuning_notes.txt"
MIN_SCORES = (0.35, 0.40, 0.45, 0.50, 0.55)
MARGINS = (0.01, 0.02, 0.04, 0.06, 0.08)


def evaluate(rows, min_score, margin):
    correct = 0
    rephrases = 0
    wrong = 0

    for row in rows:
        result = classify_embed(row["question"], min_score=min_score, margin=margin)
        predicted = result["intent"]
        if predicted is None:
            rephrases += 1
        elif predicted == row["label"]:
            correct += 1
        else:
            wrong += 1

    total = len(rows)
    return {
        "accuracy": correct / total,
        "rephrase_rate": rephrases / total,
        "wrong_rate": wrong / total,
    }


df = pd.read_csv(DEV_PATH)
rows = [{"question": str(row.question), "label": str(row.label)} for row in df.itertuples(index=False)]

def classifier_metrics(classifier):
    correct = 0
    rephrases = 0
    wrong = 0
    for row in rows:
        output = classifier(row["question"])
        predicted = output["intent"] if isinstance(output, dict) else output
        if predicted is None:
            rephrases += 1
        elif predicted == row["label"]:
            correct += 1
        else:
            wrong += 1
    total = len(rows)
    return correct / total, rephrases / total, wrong / total

rule_accuracy, rule_rephrases, rule_wrong = classifier_metrics(classify_rules)
hybrid_accuracy, hybrid_rephrases, hybrid_wrong = classifier_metrics(classify_hybrid)

results = []
for min_score in MIN_SCORES:
    for margin in MARGINS:
        metrics = evaluate(rows, min_score, margin)
        results.append({
            "MIN_SCORE": min_score,
            "MARGIN": margin,
            **metrics,
        })

balanced = [row for row in results if row["wrong_rate"] <= 0.08]
best = max(
    balanced,
    key=lambda row: (
        row["accuracy"],
        -row["rephrase_rate"],
        -row["wrong_rate"],
    ),
) if balanced else max(results, key=lambda row: row["accuracy"])

print(
    f"Rule accuracy={rule_accuracy:.3f}, rephrase_rate={rule_rephrases:.3f}, wrong_rate={rule_wrong:.3f}"
)
print(
    f"Hybrid accuracy={hybrid_accuracy:.3f}, rephrase_rate={hybrid_rephrases:.3f}, wrong_rate={hybrid_wrong:.3f}"
)
print("\nMIN_SCORE MARGIN accuracy rephrase_rate wrong_rate")
for row in sorted(results, key=lambda item: (-item["accuracy"], item["wrong_rate"], item["rephrase_rate"], item["MIN_SCORE"], item["MARGIN"])):
    print(
        f"{row['MIN_SCORE']:>9.2f} {row['MARGIN']:>6.2f} "
        f"{row['accuracy']:>8.3f} {row['rephrase_rate']:>13.3f} "
        f"{row['wrong_rate']:>10.3f}"
    )

with open(NOTES_PATH, "w", encoding="utf-8") as output:
    output.write("Embedding threshold tuning (intent_dev.csv, 28 rows)\n")
    output.write(
        f"Rule-based accuracy={rule_accuracy:.3f}, rephrase_rate={rule_rephrases:.3f}, wrong_rate={rule_wrong:.3f}\n"
    )
    output.write(
        f"Hybrid accuracy={hybrid_accuracy:.3f}, rephrase_rate={hybrid_rephrases:.3f}, wrong_rate={hybrid_wrong:.3f}\n"
    )
    output.write("MIN_SCORE MARGIN accuracy rephrase_rate wrong_rate\n")
    for row in sorted(results, key=lambda item: (-item["accuracy"], item["wrong_rate"], item["rephrase_rate"], item["MIN_SCORE"], item["MARGIN"])):
        output.write(
            f"{row['MIN_SCORE']:.2f} {row['MARGIN']:.2f} "
            f"{row['accuracy']:.3f} {row['rephrase_rate']:.3f} "
            f"{row['wrong_rate']:.3f}\n"
        )
    output.write(
        "\nSelected balanced row (wrong_rate <= 0.08, highest accuracy): "
        f"MIN_SCORE={best['MIN_SCORE']:.2f}, MARGIN={best['MARGIN']:.2f}, "
        f"accuracy={best['accuracy']:.3f}, "
        f"rephrase_rate={best['rephrase_rate']:.3f}, "
        f"wrong_rate={best['wrong_rate']:.3f}\n"
    )

print(
    f"\nSelected balanced row: MIN_SCORE={best['MIN_SCORE']:.2f}, "
    f"MARGIN={best['MARGIN']:.2f}, accuracy={best['accuracy']:.3f}, "
    f"rephrase_rate={best['rephrase_rate']:.3f}, wrong_rate={best['wrong_rate']:.3f}"
)
