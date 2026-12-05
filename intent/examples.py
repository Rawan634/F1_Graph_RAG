import json, re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
INTENTS = ["driver_season_stats", "driver_circuit_record", "constructor_performance",
           "head_to_head", "race_facts", "qualifying_grid", "pit_stops",
           "driver_transfers", "season_standings", "podium_prediction", "out_of_scope"]

def load_examples():
    text = (ROOT / "intents.md").read_text(encoding="utf-8")
    section = text.split("## Example questions")[1].split("## Template coverage")[0]
    ex, cur = {}, None
    for line in section.splitlines():
        m = re.match(r"###\s*\d+\.\s*(\w+)", line)
        if m:
            cur = m.group(1); ex[cur] = []; continue
        m = re.match(r"\d+\.\s*(.+)", line)
        if m and cur:
            ex[cur].append(re.sub(r"\s*\(.*?\)\s*$", "", m.group(1)).strip())
    extra = json.loads((ROOT / "intent" / "examples_extra.json").read_text(encoding="utf-8"))
    for k, v in extra.items():
        ex[k] += v
    return ex