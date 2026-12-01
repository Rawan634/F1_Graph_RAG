import unicodedata

def norm(s):
    """lowercase, strip accents and punctuation, collapse spaces"""
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode()
    return " ".join("".join(c if c.isalnum() else " " for c in s.lower()).split())