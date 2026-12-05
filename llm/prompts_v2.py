# Put in llm/prompts_v2.py  (v1 in llm/prompts.py stays untouched so the baseline remains reproducible)
import json
try:
    from llm.prompts import entity_names          # turns ids into names (used by the live app)
except Exception:
    entity_names = None

PERSONA_V2 = ("You are a Formula 1 statistics desk analyst. You answer only from the knowledge-graph extract "
              "you are given, in a friendly and precise tone, and you never use outside knowledge.")

TASK_V2 = """Answer the user's question in 1-2 sentences using ONLY the CONTEXT.
Rules:
1. Answer ONLY what was asked. Report only the figures the question asks about. Do not add other statistics from the rows (for example no races, points or entries unless they were asked for).
2. If PREVIOUS_QUESTION is present, the current question is a follow-up: report the same kind of figure as PREVIOUS_QUESTION, for the entities listed in the context.
3. When several rows are listed, the first row is the best result. For "who won", "fastest" or "most", answer with the first row.
4. Copy numbers and names exactly as they appear in the rows. Write plain text: no bold, no quotation marks around values.
5. Mention the scope in one short clause taken from the scope line. Do not add any other date or number.
6. If rows is empty, or the question asks for something the rows do not contain, reply with exactly this sentence and nothing else: "The knowledge graph does not contain enough information to answer that."
7. Never add a count, name or fact that is not in the context. Never use outside knowledge."""

def _entities(ent):
    ent = ent or {}
    if entity_names and any(isinstance(ent.get(s), int) for s in ("driver", "driver2", "constructor", "circuit")):
        return entity_names(ent)
    return {k: v for k, v in ent.items() if v}       # already names (as stored in llm_contexts.json)

def build_context_v2(question, intent, ent, res, previous_question=None, max_rows=40):
    ctx = {"question": question}
    if previous_question:
        ctx["previous_question"] = previous_question
    rows = res.get("rows") or []
    ctx.update({"intent": intent, "entities": _entities(ent), "template": res.get("template"),
                "rows": rows[:max_rows], "scope": res.get("scope", "")})
    if len(rows) > max_rows:                              # never let a cut-off list look complete
        ctx["note"] = f"Only the first {max_rows} of {len(rows)} rows are shown."
    return json.dumps(ctx, ensure_ascii=False, default=str, indent=1)

def load_fewshot_v2(path="llm/fewshot_examples_v2.json"):
    try:
        return json.load(open(path, encoding="utf-8"))
    except FileNotFoundError:
        return []

def build_messages_v2(question, intent, ent, res, few_shot=False, previous_question=None):
    parts = []
    if few_shot:
        for ex in load_fewshot_v2():
            parts.append(f"CONTEXT:\n{ex['context']}\nANSWER: {ex['answer']}\n")
        parts.append("Now answer the real question.\n")
    parts.append(f"CONTEXT:\n{build_context_v2(question, intent, ent, res, previous_question)}\nANSWER:")
    return PERSONA_V2 + "\n\n" + TASK_V2, "\n".join(parts)