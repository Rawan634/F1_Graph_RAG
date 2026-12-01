# alias -> constructor_name exactly as stored in the graph
CONSTRUCTOR_ALIASES = {
    "redbull": "Red Bull",
    "red bull racing": "Red Bull",
    "oracle red bull racing": "Red Bull",
    "rbr": "Red Bull",
    "mercedes amg": "Mercedes",
    "mercedes benz": "Mercedes",
    "mercedes amg petronas": "Mercedes",
    "merc": "Mercedes",
    "scuderia ferrari": "Ferrari",
    "mclaren racing": "McLaren",
    "williams racing": "Williams",
    "haas": "Haas F1 Team",
    "haas f1": "Haas F1 Team",
    "alpine": "Alpine F1 Team",
    "alpine f1": "Alpine F1 Team",
    "alpha tauri": "AlphaTauri",
    "scuderia alphatauri": "AlphaTauri",
    "torro rosso": "Toro Rosso",
    "racing bulls": "RB F1 Team",
    "vcarb": "RB F1 Team",
    "visa cash app rb": "RB F1 Team",
    "kick sauber": "Sauber",
    "alfa": "Alfa Romeo",
    "alfa romeo racing": "Alfa Romeo",
    "renault f1": "Renault",
    "sahara force india": "Force India",
    "brawn gp": "Brawn",
    "manor": "Manor Marussia",
    "virgin racing": "Virgin",
}

# alias -> normalised circuit_name OR circuit_loc that exists in the graph.
# Verify with:  MATCH (c:Circuit) RETURN c.circuit_name, c.circuit_loc ORDER BY 1
# build_lookup.py prints a WARNING for every target it cannot find, so fix those.
CIRCUIT_ALIASES = {
    "monaco": "monte carlo",
    "singapore": "marina bay",
    "interlagos": "sao paulo",
    "cota": "austin",
    "barcelona": "montmelo",
    "catalunya": "montmelo",
    "yas marina": "abu dhabi",
    "mexico": "mexico city",
    "baku": "baku",
}

# Single-word names that are also ordinary words or surnames.
# They are only accepted when written with a capital letter in the message.
COMMON_WORDS = {
    "march", "life", "hall", "fry", "moore", "turner", "token", "wolf",
    "spirit", "eagle", "shadow", "martini", "amon", "elder", "dunn",
    "adams", "rae", "boro", "alta", "simca", "lola", "ram", "lec", "rial",
    "enb", "jbw", "brp", "bar", "hill", "brown", "clark", "will", "young",
    "wilson", "ross", "mass", "stuck", "driver",
}