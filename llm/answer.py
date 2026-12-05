from llm.client import call_llm, ERROR_TEXT
from llm.prompts import build_messages, build_explain_messages
from llm.prompts_v2 import build_messages_v2
from llm.fallback import fallback_from_rows, fallback_explanation, has_complete_season_driver_list

NO_DATA = "The knowledge graph has no data for that question."

# 1. Changed defaults: prompt_version="v2" and max_tokens=800
def answer_question(question, intent, ent, res, model, few_shot=False,
                    prompt_version="v2", previous_question=None, max_tokens=800):
    base = {"model": model, "few_shot": few_shot, "error": None, "fallback": False,
            "latency": 0.0, "input_tokens": 0, "output_tokens": 0, "prompt": None}
    if res.get("empty") and intent != "out_of_scope":       # never ask the LLM to fill an in-scope gap
        return {**base, "text": NO_DATA, "model": "none (empty result)"}
    
    if prompt_version == "v2":
        system, user = build_messages_v2(question, intent, ent, res, few_shot, previous_question)
    else:
        system, user = build_messages(question, intent, ent, res, few_shot)
        
    out = call_llm(model, system, user, max_tokens=max_tokens)
    base.update(prompt=system + "\n\n" + user, latency=out["latency"],
                input_tokens=out["input_tokens"], output_tokens=out["output_tokens"])
    if out["error"] or not out["text"]:
        return {**base, "error": ERROR_TEXT, "fallback": True, "text": fallback_from_rows(res)}
    if not has_complete_season_driver_list(out["text"], res):
        return {**base, "fallback": True, "answer_source": "knowledge_graph",
                "text": fallback_from_rows(res)}
    return {**base, "text": out["text"]}

# 2. Give GPT-OSS room for reasoning and the complete explanation.
def explain_prediction(ctx, model, max_tokens=800, prompt_version="v1"):
    base = {"model": model, "error": None, "fallback": False,
            "latency": 0.0, "input_tokens": 0, "output_tokens": 0, "prompt": None}
    if prompt_version == "v2":
        from llm.explain_prompts_v2 import build_explain_messages_v2
        system, user = build_explain_messages_v2(ctx)
    else:
        system, user = build_explain_messages(ctx)
    is_gpt_oss = model.startswith("openai/gpt-oss")
    token_budget = max(max_tokens, 1600) if is_gpt_oss else max_tokens
    out = call_llm(model, system, user, max_tokens=token_budget,
                   reasoning_effort="low" if is_gpt_oss else None)
    base.update(prompt=system + "\n\n" + user, latency=out["latency"],
                input_tokens=out["input_tokens"], output_tokens=out["output_tokens"])
    if out["error"] or not out["text"]:
        return {**base, "error": ERROR_TEXT, "fallback": True, "text": fallback_explanation(ctx)}
    return {**base, "text": out["text"]}
