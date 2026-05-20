import requests
import chromadb
from chromadb.api.types import EmbeddingFunction, Embeddings
from config import CHROMA_PERSIST_DIR, OLLAMA_BASE_URL, OLLAMA_EMBEDDING_MODEL


class OllamaEmbeddingFunction(EmbeddingFunction):
    def __call__(self, texts):
        embeddings = []
        for text in texts:
            try:
                resp = requests.post(
                    f"{OLLAMA_BASE_URL}/api/embeddings",
                    json={"model": OLLAMA_EMBEDDING_MODEL, "prompt": text},
                    timeout=60,
                )
                resp.raise_for_status()
                embeddings.append(resp.json()["embedding"])
            except Exception:
                # fallback: return zero vector of typical size (768 for nomic)
                embeddings.append([0.0] * 768)
        return embeddings


_ef = None


def _get_ef():
    global _ef
    if _ef is None:
        _ef = OllamaEmbeddingFunction()
    return _ef


def get_collection():
    client = chromadb.PersistentClient(path=CHROMA_PERSIST_DIR)
    return client.get_or_create_collection(
        name="rag_docs",
        embedding_function=_get_ef(),
    )


def count_documents():
    """Return the number of documents currently indexed."""
    try:
        col = get_collection()
        return col.count()
    except Exception:
        return 0


def auto_index(documents):
    """Index documents only if the collection is empty (used on startup)."""
    if count_documents() > 0:
        return 0
    return _do_index(documents)


def _do_index(documents):
    """Internal: delete existing collection and reindex from scratch."""
    client = chromadb.PersistentClient(path=CHROMA_PERSIST_DIR)
    try:
        client.delete_collection("rag_docs")
    except Exception:
        pass
    collection = client.get_or_create_collection(
        name="rag_docs",
        embedding_function=_get_ef(),
    )

    if not documents:
        return 0

    ids = []
    docs = []
    metadatas = []
    for doc in documents:
        for i, chunk in enumerate(doc["chunks"]):
            ids.append(f"{doc['filename']}_{i}")
            docs.append(chunk)
            metadatas.append({"filename": doc["filename"], "chunk_index": i})

    if ids:
        collection.add(ids=ids, documents=docs, metadatas=metadatas)

    return len(ids)


def index_documents(documents):
    """Index document chunks into ChromaDB. Replaces existing collection."""
    return _do_index(documents)
    """Index document chunks into ChromaDB. Replaces existing collection."""
    client = chromadb.PersistentClient(path=CHROMA_PERSIST_DIR)
    try:
        client.delete_collection("rag_docs")
    except Exception:
        pass
    collection = client.get_or_create_collection(
        name="rag_docs",
        embedding_function=_get_ef(),
    )

    if not documents:
        return 0

    ids = []
    docs = []
    metadatas = []
    for doc in documents:
        for i, chunk in enumerate(doc["chunks"]):
            ids.append(f"{doc['filename']}_{i}")
            docs.append(chunk)
            metadatas.append({"filename": doc["filename"], "chunk_index": i})

    if ids:
        collection.add(ids=ids, documents=docs, metadatas=metadatas)

    return len(ids)
