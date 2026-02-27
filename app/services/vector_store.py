import chromadb

_client = None
_collection = None


def get_collection():
    global _client, _collection
    if _collection is None:
        from app.core.config import get_settings
        s = get_settings()
        _client = chromadb.PersistentClient(path=s.chroma_persist_dir)
        _collection = _client.get_or_create_collection(
            name=s.chroma_collection_name,
            metadata={"hnsw:space": "cosine"},
        )
    return _collection
