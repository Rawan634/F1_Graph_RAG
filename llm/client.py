import os, re, time
from dotenv import load_dotenv
load_dotenv()

ERROR_TEXT = "API connection error"      # the ONLY error text the interface may show

def call_llm(model, system, user, temperature=0.0, max_tokens=400, retries=1, reasoning_effort=None):
    """Returns {text, latency, input_tokens, output_tokens, error}. Never raises."""
    key = os.getenv("GROQ_API_KEY")
    if not key:
        return {"text": None, "latency": 0.0, "input_tokens": 0, "output_tokens": 0, "error": ERROR_TEXT}
    try:
        from groq import Groq
        client = Groq(api_key=key, timeout=30)
    except Exception:
        return {"text": None, "latency": 0.0, "input_tokens": 0, "output_tokens": 0, "error": ERROR_TEXT}
    for attempt in range(retries + 1):
        t0 = time.perf_counter()
        try:
            kwargs = dict(model=model, temperature=temperature,
                          messages=[{"role": "system", "content": system}, {"role": "user", "content": user}])
            token_limit = "max_completion_tokens" if model.startswith("openai/gpt-oss") else "max_tokens"
            kwargs[token_limit] = max_tokens
            if reasoning_effort and model.startswith("openai/gpt-oss"):
                kwargs["reasoning_effort"] = reasoning_effort
            try:
                r = client.chat.completions.create(**kwargs)
            except Exception:
                if "reasoning_effort" not in kwargs:
                    raise
                kwargs.pop("reasoning_effort")
                r = client.chat.completions.create(**kwargs)
            text = re.sub(r"<think>.*?</think>", "", r.choices[0].message.content or "", flags=re.S).strip()
            return {"text": text, "latency": time.perf_counter() - t0,
                    "input_tokens": r.usage.prompt_tokens, "output_tokens": r.usage.completion_tokens, "error": None}
        except Exception:
            time.sleep(2 * (attempt + 1))        # covers rate-limit (429) as well as network errors
    return {"text": None, "latency": time.perf_counter() - t0, "input_tokens": 0, "output_tokens": 0, "error": ERROR_TEXT}