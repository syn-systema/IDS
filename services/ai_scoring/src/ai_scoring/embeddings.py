"""Embedding-based similarity scoring.

Uses sentence-transformers for semantic similarity.
"""

import numpy as np

from sid_common.logging import get_logger

logger = get_logger("embeddings")


class EmbeddingService:
    """Embedding-based similarity service using sentence-transformers."""

    def __init__(self, model_name: str = "all-MiniLM-L6-v2"):
        """Initialize embedding service.

        Args:
            model_name: Sentence transformer model to use
        """
        self.model_name = model_name
        self.model = None

    async def initialize(self) -> None:
        """Load the embedding model."""
        logger.info("loading_embedding_model", model=self.model_name)

        try:
            from sentence_transformers import SentenceTransformer

            self.model = SentenceTransformer(self.model_name)
            logger.info("embedding_model_loaded")
        except Exception as e:
            logger.warning("embedding_model_load_failed", error=str(e))
            self.model = None

    def embed(self, text: str) -> np.ndarray | None:
        """Generate embedding for text.

        Args:
            text: Text to embed

        Returns:
            Embedding vector or None if model unavailable
        """
        if self.model is None:
            return None

        return self.model.encode(text, convert_to_numpy=True)

    def embed_batch(self, texts: list[str]) -> np.ndarray | None:
        """Generate embeddings for multiple texts.

        Args:
            texts: List of texts to embed

        Returns:
            Array of embedding vectors or None
        """
        if self.model is None:
            return None

        return self.model.encode(texts, convert_to_numpy=True)

    async def similarity_score(self, text1: str, text2: str) -> float:
        """Compute cosine similarity between two texts.

        Args:
            text1: First text
            text2: Second text

        Returns:
            Similarity score in [0, 1]
        """
        if self.model is None:
            return 0.5  # Neutral if model unavailable

        # Get embeddings
        embeddings = self.model.encode([text1, text2], convert_to_numpy=True)

        # Compute cosine similarity
        similarity = self._cosine_similarity(embeddings[0], embeddings[1])

        # Convert from [-1, 1] to [0, 1]
        normalized = (similarity + 1) / 2

        logger.debug(
            "similarity_computed",
            raw_similarity=similarity,
            normalized=normalized,
        )

        return float(normalized)

    def _cosine_similarity(self, a: np.ndarray, b: np.ndarray) -> float:
        """Compute cosine similarity between two vectors.

        Args:
            a: First vector
            b: Second vector

        Returns:
            Cosine similarity in [-1, 1]
        """
        dot_product = np.dot(a, b)
        norm_a = np.linalg.norm(a)
        norm_b = np.linalg.norm(b)

        if norm_a == 0 or norm_b == 0:
            return 0.0

        return dot_product / (norm_a * norm_b)

    async def find_similar(
        self,
        query: str,
        candidates: list[str],
        top_k: int = 5,
    ) -> list[tuple[int, float]]:
        """Find most similar texts from candidates.

        Args:
            query: Query text
            candidates: List of candidate texts
            top_k: Number of results to return

        Returns:
            List of (index, similarity) tuples
        """
        if self.model is None or not candidates:
            return []

        # Embed query and candidates
        query_embedding = self.model.encode(query, convert_to_numpy=True)
        candidate_embeddings = self.model.encode(candidates, convert_to_numpy=True)

        # Compute similarities
        similarities = []
        for i, emb in enumerate(candidate_embeddings):
            sim = self._cosine_similarity(query_embedding, emb)
            similarities.append((i, (sim + 1) / 2))  # Normalize to [0, 1]

        # Sort by similarity descending
        similarities.sort(key=lambda x: x[1], reverse=True)

        return similarities[:top_k]
