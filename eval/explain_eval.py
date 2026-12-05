# Usage: python -m eval.explain_eval
# Evaluates the same v2 explanation prompt used by the prediction UI.
import csv
import re
import time
import unicodedata

from entities.extract import extract_entities
from prediction.lookup import find_race, build_prefill
from prediction.service import run_prediction
from prediction.form_rules import RULES
from llm.answer import explain_prediction
from llm.models import MODELS

OUTPUT_PATH = "eval/explain_scored_v2.csv"
CASES = ["Predict Max Verstappen at the 2023 Spanish Grand Prix", "Predict Max Verstappen at the 2023 Miami Grand Prix",
         "Predict Charles Leclerc at the 2022 Spanish Grand Prix", "Predict Lando Norris at the 2024 Miami Grand Prix",
         "Predict Yuki Tsunoda at the 2023 Monaco Grand Prix", "Predict Lance Stroll at the 2023 Hungarian Grand Prix"]
CAUSAL = re.compile(r"\b(caus(e|es|ed|ing)|because of|due to|led to|leads to|results? in|resulted in|made him|guarantee)", re.I)


FEATURE_ALIASES = {
    "grid_position": ("starting position", "starting slot", "grid slot", "position on the grid"),
    "grid_front_row": ("front row start", "front-row start", "starting on the front row"),
    "grid_pitlane_start": ("pit lane start", "pit-lane start", "starting from the pit lane"),
    "quali_position": ("qualifying place", "qualifying for first place", "qualified on pole",
                       "qualifying position", "pole position in qualifying"),
    "quali_q1_gap_pct": ("gap to fastest q1", "q1 gap", "q1 time gap", "qualifying gap to the fastest"),
    "quali_grid_penalty": ("grid penalty", "starting penalty", "penalty places"),
    "drv_podium_rate_last10": ("driver podium rate", "driver podium share", "driver's podium rate",
                               "driver podium rate in the last ten races"),
    "drv_avg_finish_last10": ("driver average finish", "driver average finishing position",
                              "average driver finish in the last ten races"),
    "drv_dnf_rate_last10": ("driver dnf rate", "driver non-finish rate", "driver retirement rate"),
    "con_podium_rate_last10": ("team podium rate", "constructor podium rate", "team podium share"),
    "con_avg_finish_last10": ("team average finish", "constructor average finish",
                              "team average finishing position"),
    "con_dnf_rate_last10": ("team dnf rate", "constructor dnf rate", "team non-finish rate",
                            "constructor retirement rate"),
    "stand_driver_points_before": ("driver championship points", "driver points before the race",
                                   "driver's points before the race"),
    "stand_driver_rank_before": ("driver championship rank", "driver standing", "driver rank before the race"),
    "stand_con_points_before": ("constructor championship points", "team championship points",
                                "team points before the race"),
    "stand_con_rank_before": ("constructor championship rank", "team championship rank",
                              "team rank before the race"),
    "ctx_home_race": ("home race", "home-country race", "racing at home", "home advantage"),
    "ctx_field_size": ("number of starters", "size of the field", "starting field"),
    "ctx_driver_age": ("age on race day", "age of the driver"),
    "ctx_driver_races_before": ("previous race starts", "prior race starts", "career starts before this race",
                                "number of earlier starts"),
}


def _normalise(text):
    text = unicodedata.normalize("NFKD", str(text)).encode("ascii", "ignore").decode().lower()
    return " ".join(re.findall(r"[a-z0-9]+", text.replace("_", " ").replace("-", " ")))


def _has_phrase(text, phrase):
    return f" {_normalise(phrase)} " in f" {_normalise(text)} "


def named_features(text):
    out = set()
    for f, r in RULES.items():
        phrases = (f, r["label"], *FEATURE_ALIASES.get(f, ()))
        if any(_has_phrase(text, phrase) for phrase in phrases):
            out.add(f)
    for token in re.findall(
        r"\b(?:grid|quali|drv|con|stand|ctx|driver|constructor|team)_[a-z0-9_]+\b",
        str(text).lower(),
    ):
        if token not in RULES:
            out.add(f"unknown:{token}")
    return out


def feature_fidelity(named, top_up, top_down):
    top_up, top_down = list(top_up)[:3], list(top_down)[:3]
    named, up_set, down_set = set(named), set(top_up), set(top_down)
    return {
        "top3_up_recall": round(len(named & up_set) / len(up_set), 2) if up_set else "",
        "top3_down_recall": round(len(named & down_set) / len(down_set), 2) if down_set else "",
        "named_not_top_count": len(named - up_set - down_set),
        "precision_of_named": round(len(named & (up_set | down_set)) / len(named), 2) if named else "",
    }


def evaluate():
    rows = []
    for msg in CASES:
        ent = extract_entities(msg)
        race = find_race(ent["race"]["name"], ent["race"]["year"])
        if race is None:
            raise RuntimeError(f"Prediction case race was not found: {msg}")
        vals, sources = build_prefill(ent["driver"], race["raceId"], msg)
        ctx = run_prediction(vals, race["raceId"], ent["driver"], feature_sources=sources)
        top_up = [r["feature"] for r in ctx["shap_top"]["up"][:3]]
        top_down = [r["feature"] for r in ctx["shap_top"]["down"][:3]]

        for model in MODELS.values():
            result = explain_prediction(ctx, model, max_tokens=800, prompt_version="v2")
            time.sleep(0.5)
            succeeded = not result["error"] and not result["fallback"]
            named = named_features(result["text"] or "") if succeeded else set()
            fidelity = feature_fidelity(named, top_up, top_down) if succeeded else {
                "top3_up_recall": "", "top3_down_recall": "", "named_not_top_count": "",
                "precision_of_named": "",
            }
            rows.append({
                "case": msg,
                "model": model,
                "prompt_version": "v2",
                "explanation": result["text"],
                "top_up_features": "|".join(top_up),
                "top_down_features": "|".join(top_down),
                "named_features": "|".join(sorted(named)),
                **fidelity,
                "causal_language": bool(CAUSAL.search(result["text"] or "")) if succeeded else "",
                "latency": result["latency"],
                "input_tokens": result["input_tokens"],
                "output_tokens": result["output_tokens"],
                "fallback": result["fallback"],
                "error": result["error"] or "",
            })

    fields = list(rows[0])
    with open(OUTPUT_PATH, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)
    print(f"Wrote {len(rows)} v2 explanation rows to {OUTPUT_PATH}")
    return rows


def main():
    rows = evaluate()
    for model in MODELS.values():
        successful = [r for r in rows if r["model"] == model and not r["error"] and not r["fallback"]]
        if not successful:
            print(f"{model}: no successful v2 explanations; see error/fallback columns")
            continue
        up = [r["top3_up_recall"] for r in successful if r["top3_up_recall"] != ""]
        down = [r["top3_down_recall"] for r in successful if r["top3_down_recall"] != ""]
        extras = sum(int(r["named_not_top_count"]) for r in successful)
        causal = sum(r["causal_language"] is True for r in successful)
        print(f"{model} | top-3 up recall {sum(up) / len(up):.2f} | "
              f"top-3 down recall {sum(down) / len(down):.2f} | "
              f"named features outside top contributions {extras} | causal {causal}/{len(successful)}")


if __name__ == "__main__":
    main()