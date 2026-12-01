#"""Corrected LLM evaluator. Usage:  python -m eval.llm_eval_v2 baseline   |   python -m eval.llm_eval_v2 improved
#Reads eval/llm_runs[_<tag>].csv + eval/llm_contexts.json, writes eval/llm_scored_<tag>.csv (per answer) and
#eval/llm_metrics_<tag>.csv (per model x prompt style)."""

import csv, json, re, sys, unicodedata
from collections import defaultdict

TAG = sys.argv[1] if len(sys.argv) > 1 else "baseline"
RUNS = "eval/llm_runs.csv" if TAG == "baseline" else f"eval/llm_runs_{TAG}.csv"
CONTEXTS = "eval/llm_contexts.json"
MAX_TOKENS = 400 if TAG == "baseline" else 800      # budget used by that run (to detect truncation)

# follow-up question -> the earlier question it refers to (taken from eval/qa_test_set.py)
PREVIOUS = {
    "And in 2021?": "How many podiums did Charles Leclerc get in 2022?",
    "What about McLaren?": "How many points did Ferrari score in 2018?",
    "What about Lando Norris?": "How many podiums did Charles Leclerc get in 2022?",
    "2021?": "How many points did Charles Leclerc score in 2022?",
    "And in 2020?": "How many podiums did Charles Leclerc get in 2022?",
}
EXACT_REFUSAL = "the knowledge graph does not contain enough information to answer that"
NO_DATA = "no data for that question"

def norm(s):
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", " ", s.lower()).strip()

NUM = re.compile(r"\d+(?:\.\d+)?")
WORDS = {w: i for i, w in enumerate("zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen "
                                    "sixteen seventeen eighteen nineteen twenty".split())}
def numbers(text):
    text = re.sub(r"formula\s*(1|one)\b", "formula", str(text), flags=re.I)
    out = [float(x) for x in NUM.findall(text)]
    out += [float(WORDS[w]) for w in re.findall(r"\b[A-Za-z]+\b", text.lower()) if w in WORDS and w not in ("one", "zero")]
    return out
def same(a, b): return abs(a - b) < 1e-6
def has_number(ans_nums, v): return any(same(a, v) for a in ans_nums)

def flatten(obj):
    if isinstance(obj, dict):
        for v in obj.values(): yield from flatten(v)
    elif isinstance(obj, (list, tuple)):
        for v in obj: yield from flatten(v)
    else:
        yield obj

def question_of(c): return c.get("previous_question") or PREVIOUS.get(c["question"], "")

# ---------------- correctness (question-aware) ----------------
def metric_cols(q, table):
    q = norm(q); cols = []
    for pat, col in table:
        if re.search(pat, q) and col not in cols: cols.append(col)
    return cols

DT = [(r"points finish", "points_finishes"), (r"podium", "podiums"), (r"\bpoints?\b", "points"),
      (r"\bwins?\b|\bwon\b", "wins"), (r"\braces?\b", "races")]
CR = [(r"average|avg", "avg_finish"), (r"\bwins?\b|\bwon\b", "wins"), (r"podium", "podiums"), (r"start", "starts")]

def expected_facts(c):
    t, rows = c["template"], c["rows"] or []
    if not rows: return []
    q = f'{question_of(c)} {c["question"]}'; r0 = rows[0]; F = []
    asks_who = bool(re.match(r"\s*(who|which)\b", c["question"].lower()))
    asks_howmany = bool(re.search(r"how many|how often|how much", norm(q)))
    num = lambda col: F.append(("num", r0[col]))
    name = lambda v: F.append(("name", str(v)))
    if t in ("driver_totals", "constructor_totals"):
        for col in (metric_cols(q, DT) or ["points"]): num(col)
    elif t == "constructor_reliability": F.append(("rel", r0["reliability"]))
    elif t == "driver_circuit_record":
        for col in (metric_cols(q, CR) or ["wins"]): num(col)
    elif t == "head_to_head":
        name(r0["driver_a"] if r0["driver_a_ahead"] >= r0["driver_b_ahead"] else r0["driver_b"])
        if not asks_who: num("driver_a_ahead"); num("driver_b_ahead")
    elif t == "race_podium":
        if re.search(r"\bwon\b|winner|win\b", norm(q)): name(r0["driver"])
        else:
            for r in rows: name(r["driver"])
    elif t == "circuit_races":
        name(r0["race_name"])
        if asks_howmany: num("times_held")
    elif t == "circuit_location": name(r0["country"])
    elif t == "race_pole": name(r0["driver"])
    elif t == "driver_poles": num("poles")
    elif t == "grid_gains":
        name(r0["driver"])
        if not asks_who: num("places_gained")
    elif t == "q3_count": num("q3_drivers")
    elif t == "pit_fastest":
        if asks_who: name(r0["driver"])
        else: F.append(("num", float(r0["duration"])))
    elif t == "pit_counts": num("stops")
    elif t == "team_changes":
        if asks_howmany: num("drivers_changed")
        for ch in r0["changes"]: name(ch.split(":")[0])
    elif t == "season_leader":
        name(r0["driver"])
        if not asks_who: num("points")
    elif t == "drivers_in_season": num("drivers")
    return F

def correct(c, answer):
    if c["status"] == "empty": return NO_DATA in answer.lower()
    facts = expected_facts(c)
    if not facts: return None
    a, an = numbers(answer), norm(answer)
    for kind, v in facts:
        if kind == "num" and not has_number(a, float(v)): return False
        if kind == "rel" and not (has_number(a, v) or has_number(a, v * 100)): return False
        if kind == "name" and norm(v.split()[-1]) not in an: return False
    return True

# ---------------- faithfulness (no invented numbers or names) ----------------
MONTHS = "january february march april may june july august september october november december".split()
ALWAYS = set(MONTHS) | {"formula", "f1", "one", "grand", "prix", "gp"}

def allowed_context(c):
    parts = [c["question"], question_of(c), c.get("scope", "")]
    parts += [str(x) for x in flatten(c.get("entities", {}))] + [str(x) for x in flatten(c["rows"] or [])]
    text = " ".join(parts)
    nums = set(numbers(text))
    for r in c["rows"] or []:                                    # 0.83125 may be written as 83.125%
        for v in r.values():
            if isinstance(v, float) and 0 < v < 1: nums.add(v * 100)
    return nums, {w for w in norm(text).split()} | ALWAYS

def faithful(c, answer):
    nums, vocab = allowed_context(c)
    bad_num = any(not any(same(x, n) for n in nums) for x in numbers(answer))
    bad_name = False
    for sent in re.split(r"(?<=[.!?])\s+", answer):
        toks = [re.sub(r"['’]s$", "", t) for t in re.findall(r"[^\W\d_][\w'’]*", sent)]
        for w in toks[1:]:                                       # first word of a sentence may be capitalised
            if w[0].isupper() and norm(w) and norm(w) not in vocab: bad_name = True
    return not (bad_num or bad_name)

ATTR = [(r"points[- ]finish(?:es)?", "points_finishes"), (r"podiums?", "podiums"), (r"wins?", "wins"),
        (r"points?", "points"), (r"races?", "races"), (r"entries", "entries"), (r"stops?", "stops"), (r"poles?", "poles")]
def misattributed(c, answer):
    rows = c["rows"] or []
    if len(rows) != 1: return False
    for pat, col in ATTR:
        for m in re.finditer(rf"(\d+(?:\.\d+)?)\s*(?:times\s+(?:on the\s+)?)?{pat}", answer.lower()):
            if col in rows[0] and not same(float(m.group(1)), float(rows[0][col])): return True
    return False

# ---------------- out-of-scope behaviour ----------------
REFUSE = (r"does not contain (enough )?information", r"not enough information", r"no data", r"cannot (answer|provide)",
          r"can't (answer|provide)", r"don't have", r"do not have", r"not (included|covered|available)", r"outside")
def refuses(a): return any(re.search(p, a.lower()) for p in REFUSE)
def exact_refusal(a): return EXACT_REFUSAL in a.lower()
def truncated(a, out_tokens): return out_tokens >= MAX_TOKENS or not a.strip().endswith((".", "!", "?", ")", '"', "”"))

def main():
    ctx = {c["question"]: c for c in json.load(open(CONTEXTS, encoding="utf-8"))}
    runs = list(csv.DictReader(open(RUNS, encoding="utf-8")))
    groups, scored = defaultdict(list), []
    for r in runs:
        c, ans = ctx[r["question"]], r["answer"]
        row = {"model": r["model"], "prompt_style": r["prompt_style"], "question": r["question"], "status": c["status"],
               "template": c["template"] or "", "answer": ans, "correct": "", "faithful": "", "misattributed": "",
               "refuses": "", "exact_refusal": "", "truncated": ""}
        if c["status"] == "out_of_scope":
            row["refuses"], row["exact_refusal"] = refuses(ans), exact_refusal(ans)
        elif c["status"] == "answer":
            row["correct"], row["faithful"] = correct(c, ans), faithful(c, ans)
            row["misattributed"], row["truncated"] = misattributed(c, ans), truncated(ans, int(r["output_tokens"]))
        r_all = {**row, "latency": float(r["latency"]), "in": int(r["input_tokens"]), "out": int(r["output_tokens"])}
        groups[(r["model"], r["prompt_style"])].append(r_all); scored.append(row)
    rate = lambda xs: round(sum(xs) / len(xs), 3) if xs else ""
    out = []
    for (m, s), items in sorted(groups.items()):
        ans = [x for x in items if x["status"] == "answer"]
        oos = [x for x in items if x["status"] == "out_of_scope"]
        emp = [x for x in items if x["status"] == "empty"]
        called = [x for x in items if x["in"] > 0]
        out.append({"model": m, "prompt_style": s, "n_answer": len(ans), "n_oos": len(oos),
                    "answer_correctness": rate([x["correct"] for x in ans if x["correct"] is not None]),
                    "faithfulness": rate([x["faithful"] for x in ans]),
                    "misattribution_rate": rate([x["misattributed"] for x in ans]),
                    "truncated_rate": rate([x["truncated"] for x in ans]),
                    "oos_refusal": rate([x["refuses"] for x in oos]),
                    "oos_exact_format": rate([x["exact_refusal"] for x in oos]),
                    "empty_result_ok": rate([NO_DATA in x["answer"].lower() for x in emp]),
                    "mean_latency_s": round(sum(x["latency"] for x in called) / len(called), 2),
                    "mean_input_tokens": round(sum(x["in"] for x in called) / len(called), 1),
                    "mean_output_tokens": round(sum(x["out"] for x in called) / len(called), 1)})
    for path, rows in ((f"eval/llm_scored_{TAG}.csv", scored), (f"eval/llm_metrics_{TAG}.csv", out)):
        with open(path, "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=rows[0].keys()); w.writeheader(); w.writerows(rows)
    for row in out: print(row)

if __name__ == "__main__":
    main()