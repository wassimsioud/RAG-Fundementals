"""Runs the five tests of the answer sheet and saves the results in tests.txt."""
import time

from answer import ask

TESTS = {
    "T1": "How long do I have to make a claim for a damaged parcel?",
    "T2": "Can DHL open and inspect my shipment without telling me?",
    "T3": "How long do I have to make a claim with DHL, and can a seller "
          "give a voucher instead of a refund under the FTC rule?",
    "T4": "My package arrived broken. How much time do I have to complain to DHL?",
    "T5": "How much does DHL charge to send a 5 kg parcel to Paris?",
}

lines = []
for number, (name, question) in enumerate(TESTS.items()):
    if number:
        time.sleep(10)  # avoid sending requests to Groq too fast
    print("Running", name, "...")
    try:
        answer, sources, passages = ask(question)
    except Exception as error:
        lines.append(f"{name}: {question}\nERROR: {error}\n")
        continue
    lines.append(f"{name}: {question}")
    lines.append(f"ANSWER: {answer}")
    lines.append(f"SOURCES: {' ; '.join(sources) or 'none'}")
    for i, p in enumerate(passages, start=1):
        lines.append(f"  [{i}] {p['score']:.3f} | {p['source']}, page {p['page']} | {p['text'][:150]}")
    lines.append("")

report = "\n".join(lines)
with open("tests.txt", "w", encoding="utf-8") as f:
    f.write(report)
print("\n" + report)
print("Saved in tests.txt")