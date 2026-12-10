import difflib
import re

KNOWN_TAGS = [
    "AIIMS", "Numbers", "TheCommons", "Problems", "ImageBased", "RecentUpdates",
    "Controversial", "recentNEET", "Investigation_ofChoice", "Eponyms", "Drug_OfChoice",
    "Criteria", "Instruments", "Slides", "Clinical", "GIFBased",
]


def _key(s):
    return re.sub(r"[^a-z0-9]", "", str(s).lower())


_LOOKUP = {_key(t): t for t in KNOWN_TAGS}


def match_tags(found):
    """Map raw text like '#Eponyms' or '#eponym5' to known tags (no duplicates)."""
    out = []
    for raw in found:
        k = _key(raw)
        if not k:
            continue
        tag = _LOOKUP.get(k)
        if tag is None:
            close = difflib.get_close_matches(k, list(_LOOKUP), n=1, cutoff=0.8)
            tag = _LOOKUP[close[0]] if close else None
        if tag and tag not in out:
            out.append(tag)
    return out