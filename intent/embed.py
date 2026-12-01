import numpy as np
import re
from sentence_transformers import SentenceTransformer
from intent.examples import load_examples, INTENTS
from entities.extract import extract_entities, INFO, LOOKUP

MODEL = SentenceTransformer("all-MiniLM-L6-v2")      # downloads once, needs internet
_EX = load_examples()
_LABELS = [i for i in INTENTS for _ in _EX[i]]


def mask_entities(message):
    ent = extract_entities(message)
    reps = []

    def add_keys(kind, entity_id, placeholder):
        for key, ids in LOOKUP[kind].items():
            if entity_id in ids and len(key) >= 3:
                reps.append((key, placeholder))

    for slot in ("driver", "driver2"):
        if ent[slot]:
            add_keys("drivers", ent[slot], "<DRIVER>")
    if ent["constructor"]:
        add_keys("constructors", ent["constructor"], "<CONSTRUCTOR>")
    if ent["circuit"]:
        add_keys("circuits", ent["circuit"], "<CIRCUIT>")
    if ent["race"] and ent["race"].get("name"):
        reps.append((ent["race"]["name"], "<RACE>"))

    for ambiguous in ent["ambiguous"]:
        reps.append((ambiguous["text"], "<DRIVER>"))

    masked = message
    for text, ph in sorted(reps, key=lambda r: -len(r[0])):
        masked = re.sub(rf"\b{re.escape(text)}\b", ph, masked, flags=re.I)
    return re.sub(r"\b(?:19|20)\d{2}\b", "<YEAR>", masked)


MASKED_EXAMPLES = [
    mask_entities(t)
    for i in INTENTS
    for t in _EX[i]
]
_EMB = MODEL.encode(MASKED_EXAMPLES, normalize_embeddings=True)

MIN_SCORE = 0.35     # tuned after lookup-key masking
MARGIN = 0.01

def classify_embed(message, min_score=MIN_SCORE, margin=MARGIN):
    from intent.rules import keyword_intent

    q = MODEL.encode([mask_entities(message)], normalize_embeddings=True)[0]
    sims = _EMB @ q                                   # cosine similarity (vectors are normalised)
    best = {i: max(s for s, l in zip(sims, _LABELS) if l == i) for i in INTENTS}
    ranked = sorted(best.items(), key=lambda kv: -kv[1])
    (i1, s1), (i2, s2) = ranked[0], ranked[1]
    if i1 == "out_of_scope" and keyword_intent(message) != "out_of_scope":
        return {"intent": None, "score": float(s1), "second": float(s2), "status": "rephrase"}
    if s1 < min_score or (s1 - s2) < margin:
        return {"intent": None, "score": float(s1), "second": float(s2), "status": "rephrase"}
    return {"intent": i1, "score": float(s1), "second": float(s2), "status": "ok"}


def classify_hybrid(message, min_score=MIN_SCORE, margin=MARGIN):
    from intent.rules import classify_rules, keyword_intent

    strong_intent = keyword_intent(message)
    if strong_intent:
        return {"intent": strong_intent, "score": None, "second": None, "status": "rules_override"}
    result = classify_embed(message, min_score=min_score, margin=margin)
    if result["intent"]:
        return result
    intent = classify_rules(message)
    if intent:
        return {"intent": intent, "score": None, "second": None, "status": "rules_fallback"}
    return result