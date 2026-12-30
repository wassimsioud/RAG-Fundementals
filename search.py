import chromadb
from sentence_transformers import SentenceTransformer

model = SentenceTransformer("intfloat/multilingual-e5-small")
client = chromadb.PersistentClient(path="chroma_db")
cabinet = client.get_collection("deliveries", embedding_function=None)


def search(question, k=5):
    # Turn the question into numbers
    vector = model.encode("query: " + question, normalize_embeddings=True)
    # Ask for the k closest passages
    found = cabinet.query(query_embeddings=[vector.tolist()], n_results=k)
    results = []
    for text, label, distance in zip(
        found["documents"][0], found["metadatas"][0], found["distances"][0]
    ):
        results.append({
            "text": text,
            "source": label["source"],
            "page": label["page"],
            "score": 1 - distance,   # closer to 1 = closer in meaning
        })
    return results


if __name__ == "__main__":
    question = input("Your question: ")
    for r in search(question):
        print(f"\n{r['score']:.3f} | {r['source']}, page {r['page']}")
        print(r["text"][:300])