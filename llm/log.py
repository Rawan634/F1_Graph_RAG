import json, time
from pathlib import Path

LOG = Path("logs/turns.jsonl"); LOG.parent.mkdir(exist_ok=True)

def log_turn(message, intent, entities, res, answer):
    rec = {"ts": time.strftime("%Y-%m-%d %H:%M:%S"), "message": message, "intent": intent, "entities": entities,
           "template": res.get("template"), "cypher": res.get("cypher"), "params": res.get("params"),
           "rows": res.get("rows"), "prompt": answer.get("prompt"), "answer": answer.get("text"),
           "model": answer.get("model"), "few_shot": answer.get("few_shot"), "latency_s": round(answer.get("latency", 0), 3),
           "input_tokens": answer.get("input_tokens"), "output_tokens": answer.get("output_tokens"), "error": answer.get("error")}
    with LOG.open("a", encoding="utf-8") as f:
        f.write(json.dumps(rec, ensure_ascii=False, default=str) + "\n")