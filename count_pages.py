from pathlib import Path
from pypdf import PdfReader

total = 0
for file in sorted(Path("data").glob("*.pdf")):   # go through each PDF
    pages = PdfReader(file).pages                 # open it
    letters = sum(len(page.extract_text() or "") for page in pages)
    print(file.name, "-", len(pages), "pages -", letters, "characters")
    total += len(pages)

print("Total:", total, "pages")