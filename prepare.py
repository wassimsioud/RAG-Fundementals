import re
from pathlib import Path
from pypdf import PdfReader
from langchain_text_splitters import RecursiveCharacterTextSplitter


def clean(text):
    text = re.sub(r"(\w)-\n([a-z])", r"\1\2", text)  # rejoin words cut in two
    return re.sub(r"\s+", " ", text).strip()         # remove extra spaces


def make_chunks():
    cutter = RecursiveCharacterTextSplitter(
        chunk_size=1000,      # each passage: 1000 characters at most
        chunk_overlap=150,    # neighbours can share up to 150 characters
        separators=[". ", " ", ""],  # prefer to cut at the end of a sentence
        keep_separator="end",
    )
    chunks = []
    for file in sorted(Path("data").glob("*.pdf")):
        for number, page in enumerate(PdfReader(file).pages, start=1):
            text = clean(page.extract_text() or "")
            for piece in cutter.split_text(text):
                chunks.append({"text": piece, "source": file.name, "page": number})
    return chunks


if __name__ == "__main__":
    chunks = make_chunks()
    print("Number of chunks:", len(chunks))
    print("Example:", chunks[5])