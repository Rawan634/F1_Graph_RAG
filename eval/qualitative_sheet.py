import csv
import json
import time

from entities.extract import extract_entities
from retrieval.retrieve import retrieve
from prediction.lookup import find_race, build_prefill
from prediction.service import run_prediction
from llm.answer import answer_question, explain_prediction
from llm.models import MODELS

CONTEXTS_PATH = "eval/llm_contexts.json"
OUTPUT_PATH = "eval/qualitative_sheet.csv"

INTENT_QUESTIONS = {
    "driver_season_stats": [
        "How many podiums did Charles Leclerc get in 2022?",
        "How many career podiums does Lewis Hamilton have?",
        "How many points and wins did Max Verstappen have in 2021?",
        "How many wins did Piquet record across his career?",
    ],
    "driver_circuit_record": [
        "How many wins did Lewis Hamilton have at Silverstone before 2020?",
        "What is Fernando Alonso's average finishing position at Monza?",
        "How many times has Raikkonen stood on the podium at Spa?",
        "How many Grands Prix did Webber enter at Silverstone?",
    ],
    "constructor_performance": [
        "How many points did Ferrari score in 2018?",
        "How reliable was Williams between 2014 and 2021?",
        "How many wins did Red Bull have between 2010 and 2013?",
        "Which team collected the most podiums in 2009?",
    ],
    "head_to_head": [
        "Who finished ahead more often, Lando Norris or Daniel Ricciardo at McLaren?",
        "Perez or Albon at Red Bull: who was usually in front at the flag?",
        "Compare Sainz and Norris by who crossed the line first more often",
        "Which of Rosberg and Hamilton beat the other more at Mercedes?",
    ],
    "race_facts": [
        "Who won the 2019 German Grand Prix?",
        "Who was on the podium at the 2021 Monaco Grand Prix?",
        "Which Grands Prix were held at Suzuka?",
        "In which country is the Circuit de Monaco located?",
    ],
    "qualifying_grid": [
        "Who took pole position at the 2022 Japanese Grand Prix?",
        "Which driver gained the most places from the grid at Monza in 2021?",
        "How many pole positions did Lewis Hamilton have in 2018?",
        "How many drivers reached Q3 at the 2023 Spanish Grand Prix?",
    ],
    "pit_stops": [
        "What was the fastest pit stop at the 2023 Qatar Grand Prix?",
        "How many pit stops did Lewis Hamilton make at the 2021 British Grand Prix?",
        "What was the average number of stops per driver at the 2019 Italian Grand Prix?",
        "Who made the most pit stops at the 2018 Spanish Grand Prix?",
    ],
    "driver_transfers": [
        "Which drivers changed teams between 2020 and 2021?",
        "Did Ricciardo change teams between 2018 and 2019?",
        "Which drivers switched teams from 2017 to 2018?",
        "Was Kvyat still at Red Bull or did he join another team between 2015 and 2016?",
    ],
    "season_standings": [
        "Who scored the most points in the 2017 season?",
        "How many different drivers raced in the 2015 season?",
        "Who led the 2012 championship on points?",
        "How many drivers took part in the 2020 season?",
    ],
    "podium_prediction": [
        "Predict Lando Norris at the 2024 Miami Grand Prix",
        "Predict Max Verstappen at the 2023 Spanish Grand Prix",
        "Predict Charles Leclerc at the 2022 Spanish Grand Prix",
        "Predict Yuki Tsunoda at the 2023 Monaco Grand Prix",
    ],
    "out_of_scope": [
        "What is the weather in Cairo today?",
        "Who won the 2022 FIFA World Cup?",
        "Which tyre compound did Norris use at Monaco in 2022?",
        "Which driver led the most laps at Monza in 2019?",
    ],
}

def main():
    contexts = json.load(open(CONTEXTS_PATH, encoding="utf-8"))
    by_question = {c["question"]: c for c in contexts}
    rows = []
    item_number = 1

    for intent, questions in INTENT_QUESTIONS.items():
        for question in questions:
            pred_ctx = None
            if intent == "podium_prediction":
                ent = extract_entities(question)
                race = find_race(ent["race"]["name"], ent["race"]["year"])
                vals, _ = build_prefill(ent["driver"], race["raceId"], question)
                pred_ctx = run_prediction(vals, race["raceId"], ent["driver"])
            elif intent == "out_of_scope":
                context = {"question": question, "intent": "out_of_scope", "entities": {},
                           "template": None, "rows": [], "scope": "", "empty": True}
            else:
                context = by_question.get(question)
                if context is None:
                    ent = extract_entities(question)
                    res = retrieve(intent, ent, question)
                    context = {"question": question, "intent": intent, "entities": ent, **res}
                else:
                    context = {**context, "intent": intent}

            for model_name in MODELS.values():
                if intent == "podium_prediction":
                    result = explain_prediction(pred_ctx, model_name, prompt_version="v2")
                else:
                    result = answer_question(
                        context["question"],
                        context["intent"],
                        context["entities"],
                        {
                            "template": context.get("template"),
                            "rows": context.get("rows", []),
                            "empty": context.get("empty", False),
                            "scope": context.get("scope", ""),
                        },
                        model_name,
                        few_shot=False,
                        prompt_version="v2",
                        max_tokens=800,
                    )
                rows.append({
                    "item": item_number,
                    "intent": intent,
                    "question": question,
                    "model": model_name,
                    "answer": result["text"],
                    "fluency_rater1": "",
                    "fluency_rater2": "",
                    "causal_language_flag": "",
                })
                time.sleep(0.5)
            item_number += 1

    fields = ["item", "intent", "question", "model", "answer", "fluency_rater1", "fluency_rater2", "causal_language_flag"]
    with open(OUTPUT_PATH, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)
    print(f"Wrote {len(rows)} qualitative answer rows to {OUTPUT_PATH}")

if __name__ == "__main__":
    main()
