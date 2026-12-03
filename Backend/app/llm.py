import ollama

MODEL = "qwen3.5:4b"

SYSTEM = (
    "You are a study assistant. You will receive a student's explanation and "
    "passages from a textbook, each tagged with its printed page numbers.\n"
    "Rules:\n"
    "1. Use ONLY the information in the passages. Never add medical facts "
    "from your own knowledge.\n"
    "2. Organize the material under clear headings, with bullet points.\n"
    "3. After each point, cite the page like (p. 27).\n"
    "4. The passages come from a PDF with errors: letters 'fi' and 'fl' are "
    "missing (e.g. 'fbrosis' means 'fibrosis'). Fix these silently.\n"
    "5. Ignore figure labels, axis text and table fragments.\n"
    "6. If the passages do not support the student's explanation, say so "
    "plainly. Do not invent support.\n"
    "7. Repeat the passages in full. Summarise and organise them.\n"
)


def build_prompt(explanation, results):
    parts = [f"STUDENT EXPLANATION:\n{explanation}\n"]
    for r in results:
        a, b = r["range"]
        parts.append(f"\n=== Printed pages {a}-{b} (match: {r['status']}) ===")
        if not r["sections"]:
            parts.append("(no passages)")
        for s in r["sections"]:
            parts.append(f"[pages {s['from_page']}-{s['to_page']}]\n{s['text']}")
    return "\n".join(parts)


def generate_study_notes(explanation, results):
    resp = ollama.chat(
        model=MODEL,
        messages=[
            {"role": "system", "content": SYSTEM},
            {"role": "user", "content": build_prompt(explanation, results)},
        ],
        think=False,                       # skip Qwen3's long reasoning phase
        options={"num_ctx": 8192, "temperature": 0.2},
    )
    return resp["message"]["content"]

MAX_PROMPT_WORDS = 4500       # about 6,500 tokens of passages

SYSTEM_WIDE = SYSTEM + (
    "\nAlso: the passages come from several textbooks, each tagged with its title. "
    "Cite the textbook and page, like (Bailey & Love, p. 27). When textbooks "
    "add different details or disagree, say so instead of merging them."
)


def _select(results):
    """Best-scoring sections first, until the word budget is used."""
    items = sorted(((s.get("score", 0), i, j)
                    for i, r in enumerate(results)
                    for j, s in enumerate(r["sections"])), reverse=True)
    used, keep = 0, set()
    for _, i, j in items:
        n = len(results[i]["sections"][j]["text"].split())
        if not keep or used + n <= MAX_PROMPT_WORDS:
            keep.add((i, j))
            used += n
    return keep, len(items) - len(keep)


def build_prompt_wide(explanation, results, keep):
    parts = [f"STUDENT EXPLANATION:\n{explanation}\n"]
    for i, r in enumerate(results):
        secs = [s for j, s in enumerate(r["sections"]) if (i, j) in keep]
        if not secs:
            continue
        a, b = r["range"]
        parts.append(f"\n=== {r['book_title']}, printed pages {a}-{b} ===")
        for s in secs:
            parts.append(f"[pages {s['from_page']}-{s['to_page']}]\n{s['text']}")
    return "\n".join(parts)


def generate_wide_notes(explanation, results):
    keep, dropped = _select(results)
    resp = ollama.chat(
        model=MODEL,
        messages=[
            {"role": "system", "content": SYSTEM_WIDE},
            {"role": "user", "content": build_prompt_wide(explanation, results, keep)},
        ],
        think=False,
        options={"num_ctx": 12288, "temperature": 0.2},
    )
    notes = resp["message"]["content"]
    if dropped:
        notes += (f"\n\n_{dropped} lower-scoring passage(s) were left out of these notes "
                  "to fit the model's limit. All matched pages are listed below._")
    return notes