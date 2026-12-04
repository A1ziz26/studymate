import hashlib
import re
import unicodedata

TAG = re.compile(r"\[\s*\d+\s*%?\s*\]")
NONWORD = re.compile(r"[^\w\s]", re.UNICODE)
SIMILAR = 0.9          # word overlap needed to call two questions near-duplicates


def norm(s):
    s = unicodedata.normalize("NFKC", s or "").lower()
    s = TAG.sub(" ", s)
    s = NONWORD.sub(" ", s)
    return " ".join(s.split())


def canonical(stem, options):
    """One lowercase string: the question, then the options in sorted order."""
    return norm(stem) + " | " + " | ".join(sorted(norm(v) for v in options.values()))


def fingerprint(canon):
    return hashlib.sha256(canon.encode()).hexdigest()


def tokens(canon):
    return set(canon.replace("|", " ").split())


def find_duplicate(conn, fp, canon):
    row = conn.execute("SELECT id, text FROM questions WHERE fingerprint = ?",
                       (fp,)).fetchone()
    if row:
        return {"kind": "exact", "id": row["id"], "text": row["text"][:160],
                "message": f"This question is already in the bank (#{row['id']})."}

    mine = tokens(canon)
    best, best_row = 0.0, None
    for r in conn.execute("SELECT id, text, norm FROM questions WHERE norm IS NOT NULL"):
        theirs = tokens(r["norm"])
        small, big = sorted((len(mine), len(theirs)))
        if not big or small / big < SIMILAR:          # overlap cannot reach the cutoff
            continue
        score = len(mine & theirs) / len(mine | theirs)
        if score > best:
            best, best_row = score, r
    if best >= SIMILAR:
        return {"kind": "similar", "id": best_row["id"], "text": best_row["text"][:160],
                "message": f"A very similar question is already in the bank "
                           f"(#{best_row['id']}, {round(best * 100)}% match)."}
    return None