import os
import json
import numpy as np
import faiss
from app.rag.vector_store.base import VectorStoreBase
from app.rag.embedder import EMBEDDING_DIM

INDEX_PATH = "faiss_index/index.bin"
META_PATH = "faiss_index/metadata.json"


class FAISSVectorStore(VectorStoreBase):
    """
    Flat L2 FAISS index with a parallel metadata list.
    metadata[i] corresponds to the vector at FAISS index i.
    """

    def __init__(self):
        os.makedirs("faiss_index", exist_ok=True)
        self.index = faiss.IndexFlatL2(EMBEDDING_DIM)
        self.metadata: list[dict] = []  # [{doc_id, chunk_id, chunk_text}, ...]

    def add(self, vectors: list[list[float]], metadata: list[dict]) -> list[int]:
        arr = np.array(vectors, dtype="float32")
        start_idx = self.index.ntotal
        self.index.add(arr)
        self.metadata.extend(metadata)
        assigned = list(range(start_idx, self.index.ntotal))
        self.save()
        return assigned

    def search(self, query_vector: list[float], top_k: int = 5) -> list[dict]:
        if self.index.ntotal == 0:
            return []
        arr = np.array([query_vector], dtype="float32")
        distances, indices = self.index.search(arr, min(top_k, self.index.ntotal))
        results = []
        for dist, idx in zip(distances[0], indices[0]):
            if idx == -1:
                continue
            results.append({"faiss_index": int(idx), "score": float(dist), **self.metadata[idx]})
        return results

    def delete_by_doc_id(self, doc_id: str) -> None:
        # FAISS FlatIndex doesn't support deletion — rebuild without the doc
        keep_indices = [i for i, m in enumerate(self.metadata) if m.get("doc_id") != doc_id]
        if not keep_indices:
            self.index = faiss.IndexFlatL2(EMBEDDING_DIM)
            self.metadata = []
        else:
            kept_vectors = faiss.rev_swig_ptr(self.index.get_xb(), self.index.ntotal * EMBEDDING_DIM)
            kept_vectors = kept_vectors.reshape(self.index.ntotal, EMBEDDING_DIM)[keep_indices]
            self.index = faiss.IndexFlatL2(EMBEDDING_DIM)
            self.index.add(kept_vectors)
            self.metadata = [self.metadata[i] for i in keep_indices]
        self.save()

    def save(self) -> None:
        faiss.write_index(self.index, INDEX_PATH)
        with open(META_PATH, "w") as f:
            json.dump(self.metadata, f)

    def load(self) -> None:
        if os.path.exists(INDEX_PATH) and os.path.exists(META_PATH):
            self.index = faiss.read_index(INDEX_PATH)
            with open(META_PATH) as f:
                self.metadata = json.load(f)


# Singleton instance shared across the app
vector_store = FAISSVectorStore()
vector_store.load()
