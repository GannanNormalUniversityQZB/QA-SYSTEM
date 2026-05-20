from src.rag.embedder import get_collection
from config import RAG_TOP_K


def retrieve(query, top_k=None):
    """Retrieve the top-k most relevant chunks for a query."""
    top_k = top_k or RAG_TOP_K
    collection = get_collection()
    results = collection.query(query_texts=[query], n_results=top_k)
    sources = []
    if results["documents"] and results["documents"][0]:
        for doc, meta, dist in zip(
            results["documents"][0],
            results["metadatas"][0] if results["metadatas"] else [],
            results["distances"][0] if results["distances"] else [],
        ):
            if meta is None:
                meta = {}
            sources.append(
                {
                    "document": meta.get("filename", "unknown"),
                    "snippet": doc[:300],
                    "score": round(1 - dist, 4) if dist else 0,
                }
            )
    return sources
