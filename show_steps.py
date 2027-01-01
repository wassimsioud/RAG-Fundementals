"""Shows each step of the pipeline, for the screenshots of the answer sheet."""
from pathlib import Path

import chromadb
from pypdf import PdfReader

from prepare import clean, make_chunks

print("\n=== 1. DOCUMENTS LOADED ===")
files = sorted(Path("data").glob("*.pdf"))
for file in files:
    print(f"{file.name} - {len(PdfReader(file).pages)} pages")

print("\n=== 2. TEXT AFTER EXTRACTION AND CLEANING ===")
raw = PdfReader(files[0]).pages[0].extract_text()
print("BEFORE:", repr(raw[:400]))
print("\nAFTER:", repr(clean(raw)[:400]))

print("\n=== 3. TWO CHUNKS WITH THEIR METADATA ===")
chunks = make_chunks()
print("Total chunks:", len(chunks))
for i in (5, 60):
    c = chunks[i]
    print(f"\nid={i} | source={c['source']} | page={c['page']}\n{c['text']}")

print("\n=== 4. VECTOR STORE ===")
client = chromadb.PersistentClient(path="chroma_db")
cabinet = client.get_collection("deliveries", embedding_function=None)
one = cabinet.get(limit=1, include=["embeddings"])
print("Vectors stored:", cabinet.count())
print("Dimension:", len(one["embeddings"][0]))