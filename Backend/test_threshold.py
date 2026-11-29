from app.db import init_db
from app.ingest import register_book, get_book
from app.retrieval import retrieve

PDF = r"data\pdfs\Bailey and love 28th edition.pdf"
init_db()
book = get_book(register_book(PDF, "Bailey & Love 28th Edition", page_offset=21))

tests = {
    "Ch1 topic": "After major injury the body becomes catabolic, with raised cortisol, "
                 "catecholamines and glucagon breaking down muscle protein to supply "
                 "amino acids for gluconeogenesis.",
    "Ch2 topic": "Class III haemorrhagic shock causes tachycardia, hypotension and "
                 "reduced urine output, and needs fluid resuscitation and blood transfusion.",
    "Ch3 topic": "Vitamin C deficiency impairs collagen cross-linking, which delays "
                 "wound healing and weakens the scar.",
    "Off-topic": "Beta blockers decrease heart rate and myocardial contractility, "
                 "improving diastolic filling in hypertrophic cardiomyopathy.",
    "Ch3 scars": "Keloid scars grow beyond the margins of the original wound, "
                 "unlike hypertrophic scars which stay within it.",
}
ranges = [(1, 10), (11, 23), (24, 37)]

print(f"{'explanation':<12}" + "".join(f"{f'p.{a}-{b}':>10}" for a, b in ranges))
for name, text in tests.items():
    row = [retrieve(book, a, b, text)["top_score"] for a, b in ranges]
    print(f"{name:<12}" + "".join(f"{v:>10.3f}" for v in row))