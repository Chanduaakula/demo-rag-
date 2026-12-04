import os
from pinecone import Pinecone
from services.embeddings import get_embedding, get_image_embedding, get_audio_embedding

def _index():
    pc = Pinecone(api_key=os.getenv("PINECONE_API_KEY"))
    return pc.Index(os.getenv("PINECONE_INDEX_NAME", "rag-demo"))

def upsert_chunks(chunks: list[dict], filename: str):
    index = _index()
    vectors = []
    for chunk in chunks:
        embedding = get_embedding(chunk["text"])
        vectors.append({
            "id": f"{filename}__{chunk['index']}",
            "values": embedding,
            "metadata": {"type": "text", "text": chunk["text"], "source": filename},
        })
    # Pinecone recommends batches of 100
    for i in range(0, len(vectors), 100):
        index.upsert(vectors=vectors[i : i + 100])

def upsert_image(image_bytes: bytes, mime_type: str, filename: str, url: str | None = None, embedding: list | None = None):
    embedding = embedding or get_image_embedding(image_bytes, mime_type)
    _index().upsert(vectors=[{
        "id": f"image__{filename}",
        "values": embedding,
        "metadata": {"type": "image", "source": filename, "image_url": url or f"/images/{filename}"},
    }])

def upsert_audio(audio_bytes: bytes, mime_type: str, filename: str, url: str | None = None, embedding: list | None = None):
    embedding = embedding or get_audio_embedding(audio_bytes, mime_type)
    _index().upsert(vectors=[{
        "id": f"audio__{filename}",
        "values": embedding,
        "metadata": {"type": "audio", "source": filename, "audio_url": url or f"/audio/{filename}"},
    }])

def search_chunks(embedding: list[float], top_k: int = 10) -> list[dict]:
    results = _index().query(vector=embedding, top_k=top_k, include_metadata=True)
    return [
        {
            "type": m.metadata.get("type", "text"),
            "text": m.metadata.get("text", ""),
            "image_url": m.metadata.get("image_url"),
            "audio_url": m.metadata.get("audio_url"),
            "source": m.metadata["source"],
            # Pinecone returns raw cosine (-1..1); Atlas returns (1+cos)/2. Use Atlas's
            # scale so the thresholds in routes/query.py behave the same for both stores.
            "score": round((1 + m.score) / 2, 4),
        }
        for m in results.matches
    ]


def list_documents() -> list[dict]:
    """Every indexed file once. Ids are '<filename>__<n>' (text) or 'image__<filename>'."""
    docs: dict[tuple, dict] = {}
    for ids in _index().list():
        for vid in ids:
            if vid.startswith("audio__"):
                name = vid[len("audio__"):]
                docs[(name, "audio")] = {"name": name, "type": "audio", "image_url": None, "audio_url": f"/audio/{name}"}
            elif vid.startswith("image__"):
                name = vid[len("image__"):]
                docs[(name, "image")] = {"name": name, "type": "image", "image_url": f"/images/{name}"}
            else:
                name = vid.rsplit("__", 1)[0]
                docs[(name, "text")] = {"name": name, "type": "text", "image_url": None}
    return sorted(docs.values(), key=lambda d: d["name"].lower())
