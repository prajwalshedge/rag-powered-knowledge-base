from abc import ABC, abstractmethod
import numpy as np


class VectorStoreBase(ABC):

    @abstractmethod
    def add(self, vectors: list[list[float]], metadata: list[dict]) -> list[int]:
        """Add vectors and return their assigned indices."""
        ...

    @abstractmethod
    def search(self, query_vector: list[float], top_k: int = 5) -> list[dict]:
        """Return top_k results as list of {index, score, metadata}."""
        ...

    @abstractmethod
    def delete_by_doc_id(self, doc_id: str) -> None:
        """Remove all vectors belonging to a document."""
        ...

    @abstractmethod
    def save(self) -> None:
        """Persist index to disk."""
        ...

    @abstractmethod
    def load(self) -> None:
        """Load index from disk."""
        ...
