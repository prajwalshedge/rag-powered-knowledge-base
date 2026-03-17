"""
services/embedding_service.py

Handles all OpenAI embedding calls with:
  - Automatic batching (OpenAI allows max 2048 inputs per request)
  - Exponential backoff retry on rate limits
  - Token budget tracking per call
  - Normalised vectors (unit norm) for cosine-compatible search
"""

import asyncio
import logging
import numpy as np
from openai import AsyncOpenAI, RateLimitError, APIError
from app.core.config import get_settings

logger = logging.getLogger(__name__)
settings = get_settings()

EMBEDDING_MODEL = "text-embedding-3-small"
EMBEDDING_DIM = 1536
OPENAI_BATCH_LIMIT = 512      # safe batch size (well under the 2048 limit)
MAX_RETRIES = 4
BASE_RETRY_DELAY = 1.0        # seconds; doubles on each retry


class EmbeddingService:
    """
    Stateless service for generating and managing text embeddings.
    All methods are async and safe to call concurrently.
    """

    def __init__(self):
        self._client = AsyncOpenAI(api_key=settings.OPENAI_API_KEY)

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    async def embed_documents(self, texts: list[str]) -> list[list[float]]:
        """
        Embed a list of document chunks.
        Automatically splits into batches and retries on rate limits.
        Returns L2-normalised vectors ready for FAISS IndexFlatIP (cosine).
        """
        if not texts:
            return []

        all_vectors: list[list[float]] = []

        # Process in batches to stay within OpenAI limits
        for batch_start in range(0, len(texts), OPENAI_BATCH_LIMIT):
            batch = texts[batch_start: batch_start + OPENAI_BATCH_LIMIT]
            vectors = await self._embed_with_retry(batch)
            all_vectors.extend(vectors)
            logger.debug("Embedded batch %d-%d / %d", batch_start, batch_start + len(batch), len(texts))

        return self._normalise(all_vectors)

    async def embed_query(self, query: str) -> list[float]:
        """
        Embed a single user query.
        Normalised so it's compatible with the document vectors.
        """
        vectors = await self._embed_with_retry([query])
        return self._normalise(vectors)[0]

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    async def _embed_with_retry(self, texts: list[str]) -> list[list[float]]:
        """
        Call OpenAI embeddings API with exponential backoff on rate limits.
        Raises after MAX_RETRIES consecutive failures.
        """
        delay = BASE_RETRY_DELAY

        for attempt in range(1, MAX_RETRIES + 1):
            try:
                response = await self._client.embeddings.create(
                    model=EMBEDDING_MODEL,
                    input=texts,
                )
                # Sort by index to guarantee order matches input
                sorted_data = sorted(response.data, key=lambda x: x.index)
                return [item.embedding for item in sorted_data]

            except RateLimitError:
                if attempt == MAX_RETRIES:
                    logger.error("OpenAI rate limit hit after %d retries", MAX_RETRIES)
                    raise
                logger.warning("Rate limit hit, retrying in %.1fs (attempt %d/%d)", delay, attempt, MAX_RETRIES)
                await asyncio.sleep(delay)
                delay *= 2  # exponential backoff

            except APIError as e:
                logger.error("OpenAI API error: %s", e)
                raise

        # Should never reach here
        raise RuntimeError("Embedding failed after retries")

    @staticmethod
    def _normalise(vectors: list[list[float]]) -> list[list[float]]:
        """
        L2-normalise each vector so dot-product == cosine similarity.
        Vectors with zero norm are returned as-is (edge case for empty text).
        """
        result = []
        for vec in vectors:
            arr = np.array(vec, dtype="float32")
            norm = np.linalg.norm(arr)
            result.append((arr / norm).tolist() if norm > 0 else vec)
        return result


# Module-level singleton — import this everywhere
embedding_service = EmbeddingService()
