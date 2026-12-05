import re
from entities.extract import extract_entities

def _any(patterns, t):
    return any(re.search(p, t) for p in patterns)

# 1. questions the graph cannot answer (checked first)
OOS = [r"\bweather\b", r"\b(tyre|tire)s?\b", r"\bcompounds?\b", r"\blap times?\b",
       r"\bfastest (qualifying |race |single )?laps?\b", r"\bmost laps\b|\blaps? led\b|\bled the most\b",
       r"\blaps?\b.*\b(led|lead)\b|\b(led|lead)\b.*\blaps?\b",
       r"\bworld cup\b|\bfootball\b|\bsoccer\b|\bnba\b|\btennis\b|\bolympic",
       r"\bstandings?\b", r"\bsprint\b", r"\bsafety cars?\b", r"\bsalary\b|\brecipe\b|\bstock\b",
       r"\brecommend\b.*\brestaurant\b", r"\btranslate\b", r"\bearn(s|ed)? per year\b",
       r"\bcurrent drivers?'? standings?\b"]
# 2. strong keyword intents, in priority order
KEYWORDS = [
    ("podium_prediction", [r"\bpredict", r"\bchances?\b", r"\bprobabilit", r"\bforecast\b",
                           r"\bwill\b.*\b(podium|win|finish)\b", r"\bif (he|she|they) (starts?|qualif)",
                           r"\bqualified (p|in )\d+", r"\bcan\b.*\bfinish on the podium\b",
                           r"\bhow likely\b", r"\blikelihood\b", r"\bodds\b", r"\bestimate\b",
                           r"\brun the model\b",
                           r"\b(will|would|likely|chances?|odds|predict|estimate|forecast|if)\b.*"
                           r"\bfrom (pole|p\d+|\d+(st|nd|rd|th))\b"]),
    ("head_to_head", [r"\bahead\b", r"\bhead[- ]to[- ]head\b", r"\bbeat\b", r"\bteammates?\b",
                      r"\bvs\.?\b", r"\bversus\b", r"\bout(perform|qualif)",
                      r"\bin front\b", r"\bcame out on top\b", r"\bcrossed the line first\b",
                      r"\bfinish(ed)? ahead\b", r"\bbeat the other\b",
                      r"\bbetter finishing record\b", r"\bshared races?\b"]),
    ("pit_stops", [r"\bpit[- ]?stops?\b", r"\bpit(ted)?\b", r"\bstops? per driver\b",
                   r"\bquickest stop\b", r"\bcome in to pit\b", r"\bpit lane\b",
                   r"\bpit visit\b", r"\bpitted the most\b"]),
    ("qualifying_grid", [r"\bpole\b", r"\bgrid\b", r"\bq[123]\b", r"\bqualif", r"\bgained\b",
                         r"\b(gained|made up)\b.*\bplaces\b", r"\bimproved the most\b",
                         r"\bstarting (position|sheet|opportunity)\b",
                         r"\bfront row\b.*\b(grid|qualif|starting|position)\b"]),
    ("driver_transfers", [r"\bchang(?:e|ed|ing)\b.*\bteams?\b",
                          r"\bswitch(?:ed|es)?\b.*\b(teams?|constructors?)\b",
                          r"\bmov(?:e|ed|ing)\b.*\bteams?\b",
                          r"\b(join(?:ed)?|remain(?:ed)?)\b.*\bteams?\b",
                          r"\brecruit(?:ed)?\b",
                          r"\btransfer(?:red|s)?\b"]),
    ("season_standings", [r"\b(different|distinct|number of|how many)\s+drivers?\b",
                          r"\bdrivers?\s+(took part|raced|competed|started|entered|participated)\b",
                          r"\b(championship|champion)\b",
                          r"\bmost points\b|\bpoints leader\b|\b(led|leader)\b.*\bpoints\b",
                          r"\bseason roster\b"]),
    ("constructor_performance", [r"\breliab", r"\bconstructors?\b", r"\bfinishing rate\b",
                                 r"\bretire(ment)?s?\b", r"\bdnfs?\b"]),
    ("race_facts", [r"\bwho won\b", r"\bwinner\b", r"\bwho was on the podium\b", r"\bpodium at the\b",
                    r"\bwhich grands? prix\b", r"\bheld at\b", r"\bhosted\b", r"\bwhere is\b",
                    r"\blocated\b", r"\blocation\b", r"\bwhich country\b", r"\bin which (country|city)\b"]),
]
F1_WORDS = r"\b(f1|formula|grand prix|gp|race|races|driver|drivers|team|constructor|podium|"\
           r"points|wins?|pole|grid|pit|season|circuit|lap|championship)\b"

def keyword_intent(message):
    """Intent from keywords only. Returns None when no keyword matches."""
    t = message.lower()
    if _any(OOS, t):
        return "out_of_scope"
    for intent, pats in KEYWORDS:
        if _any(pats, t):
            return intent
    return None

def classify_rules(message, ent=None):
    """Return an intent label, or None if the rules cannot decide."""
    k = keyword_intent(message)
    if k:
        return k
    ent = ent or extract_entities(message)
    t = message.lower()
    has_entity = any(ent[s] for s in ("driver", "driver2", "constructor", "circuit", "race")) or ent["ambiguous"]
    if ent["driver"] and ent["driver2"]:
        if re.search(r"\b(better finishing record|shared races?|finished? ahead|beat the other|ahead more often)\b", t):
            return "head_to_head"
    if ent["driver"] and ent["circuit"]:
        return "driver_circuit_record"
    if ent["driver"] and re.search(r"\bcareer\b", t):
        return "driver_season_stats"
    if ent["driver"] and re.search(r"\b(top three|podium(s)?|wins?)\b", t):
        return "driver_season_stats"
    if ent["constructor"] and not ent["driver"]:
        return "constructor_performance"
    if (ent["driver"] or ent["ambiguous"]) and re.search(r"\b(podiums?|points?|wins?|won|races?|finish)", t):
        return "driver_season_stats"
    if ent["circuit"] and re.search(r"\b(average|avg|started|starts?|wins?|podiums?)\b", t):
        return "driver_circuit_record"
    if not has_entity and not re.search(F1_WORDS, t):
        return "out_of_scope"          # no F1 vocabulary or entity at all
    return None