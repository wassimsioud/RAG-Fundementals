import chromadb
from sentence_transformers import SentenceTransformer
from prepare import make_chunks

# 1. Get the passages from the previous step
chunks = make_chunks()

# 2. Turn each passage into numbers
model = SentenceTransformer("intfloat/multilingual-e5-small")
texts = ["passage: " + c["text"] for c in chunks]
vectors = model.encode(texts, normalize_embeddings=True, show_progress_bar=True)

# 3. Open the cabinet and empty it, so nothing is stored twice
client = chromadb.PersistentClient(path="chroma_db")
settings = {"metadata": {"hnsw:space": "cosine"}, "embedding_function": None}
client.get_or_create_collection("deliveries", **settings)
client.delete_collection("deliveries")
cabinet = client.create_collection("deliveries", **settings)

# 4. Store the passages, their numbers and their labels
cabinet.add(
    ids=[str(i) for i in range(len(chunks))],
    documents=[c["text"] for c in chunks],
    metadatas=[{"source": c["source"], "page": c["page"]} for c in chunks],
    embeddings=vectors.tolist(),
)

print("Passages stored:", cabinet.count())
print("Numbers per passage:", len(vectors[0]))