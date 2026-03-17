"""
services/vector_store_service.py

Clean service layer over the raw FAISSVectorStore.

Responsibilities:
  - Typed inputs/outputs (no raw dicts leaking into business logic)
  - Document-scoped search (filter results to specific doc IDs)
  - Score thresholding (drop low-relevance results)
  - Bulk ingestion with chunk-to-FAISS index mapping
"""

import logging
from dataclasses import dataclass
import uuid
from app.rag.vector_store.faiss_store import vector_store as _faiss

logger = logging.getLogger(__name__)

# Discard results with L2 distance above this threshold.
# Lower = stricter. Tune based on your embedding model and data.
# For normalised vectors (cosine), L2 distance of 2 = cosine similarity of 0.
SCORE_THRESHOLD = 1.5


@dataclass
class SearchResult:
    """A single vector search hit with its source metadata."""
    faiss_index: int
    doc_id: str
    chunk_index: int
    score: float          # L2 distance — lower is more similar


class VectorStoreService:
    """
    Typed wrapper around FAISSVectorStore.
    All public methods work with typed objects, not raw dicts.
    """

    # ------------------------------------------------------------------
    # Ingestion
    # ------------------------------------------------------------------

    def add_chunks(
        self,
        doc_id: uuid.UUID,
        vectors: list[list[float]],
        chunk_indices: list[int],
    ) -> list[int]:
        """
        Add a document's chunk vectors to FAISS.

        Args:
            doc_id:        UUID of the parent document
            vectors:       Embedding vectors (one per chunk)
            chunk_indices: Logical chunk index within the document

        Returns:
            List of FAISS integer indices assigned to each vector.
        """
        if len(vectors) != len(chunk_indices):
            raise ValueError("vectors and chunk_indices must have the same length")

        metadata = [
            {"doc_id": str(doc_id), "chunk_index": idx}
            for idx in chunk_indices
        ]

        faiss_indices = _faiss.add(vectors, metadata)
        logger.info("Added %d vectors for doc %s (FAISS indices %d–%d)",
                    len(vectors), doc_id, faiss_indices[0], faiss_indices[-1])
        return faiss_indices

    # ------------------------------------------------------------------
    # Search
    # ------------------------------------------------------------------

    def search(
        self,
        query_vector: list[float],
        top_k: int = 5,
        doc_ids: list[uuid.UUID] | None = None,
    ) -> list[SearchResult]:
        """
        Semantic similarity search.

        Args:
            query_vector: Embedded query (must be normalised).
            top_k:        Max results to return after filtering.
            doc_ids:      If provided, restrict results to these documents.

        Returns:
            List of SearchResult sorted by ascending L2 distance (best first).
        """
        # Fetch more candidates than needed so filtering doesn't starve results
        fetch_k = top_k * 3 if doc_ids else top_k
        raw = _faiss.search(query_vector, top_k=fetch_k)

        results: list[SearchResult] = []
        allowed_ids = {str(d) for d in doc_ids} if doc_ids else None

        for hit in raw:
            # Drop low-relevance hits
            if hit["score"] > SCORE_THRESHOLD:
                continue

            # Apply document scope filter
            if allowed_ids and hit.get("doc_id") not in allowed_ids:
                continue

            results.append(SearchResult(
                faiss_index=hit["faiss_index"],
                doc_id=hit["doc_id"],
                chunk_index=hit["chunk_index"],
                score=hit["score"],
            ))

            if len(results) >= top_k:
                break

        logger.debug("Vector search returned %d results (top_k=%d)", len(results), top_k)
        return results

    # ------------------------------------------------------------------
    # Deletion
    # ------------------------------------------------------------------

    def delete_document(self, doc_id: uuid.UUID) -> None:
        """Remove all vectors belonging to a document from FAISS."""
        _faiss.delete_by_doc_id(str(doc_id))
        logger.info("Deleted vectors for doc %s from FAISS", doc_id)

    # ------------------------------------------------------------------
    # Stats
    # ------------------------------------------------------------------

    @property
    def total_vectors(self) -> int:
        return _faiss.index.ntotal


# Module-level singleton
vector_store_service = VectorStoreService()
