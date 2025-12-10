"""Content deduplication using hash-based comparison.

D' = {d'₁, d'₂, ..., d'ₘ} where m ≤ n
"""

import hashlib
from collections import OrderedDict

from sid_common.logging import get_logger

logger = get_logger("deduplicator")


class Deduplicator:
    """Hash-based deduplication with LRU cache."""

    def __init__(self, max_cache_size: int = 10000):
        """Initialize the deduplicator.

        Args:
            max_cache_size: Maximum number of hashes to keep in memory
        """
        self.max_cache_size = max_cache_size
        self._seen_hashes: OrderedDict[str, bool] = OrderedDict()

    def compute_hash(self, content: str) -> str:
        """Compute a hash for content.

        Uses SHA-256 for collision resistance.

        Args:
            content: Normalized content to hash

        Returns:
            Hex digest of the hash
        """
        return hashlib.sha256(content.encode("utf-8")).hexdigest()[:16]

    def is_duplicate(self, content_hash: str) -> bool:
        """Check if content has been seen before.

        Args:
            content_hash: Hash of the content

        Returns:
            True if duplicate
        """
        return content_hash in self._seen_hashes

    def mark_seen(self, content_hash: str) -> None:
        """Mark content as seen.

        Args:
            content_hash: Hash of the content
        """
        # Remove oldest if at capacity
        if len(self._seen_hashes) >= self.max_cache_size:
            self._seen_hashes.popitem(last=False)

        self._seen_hashes[content_hash] = True

        # Move to end (most recently seen)
        self._seen_hashes.move_to_end(content_hash)

    def clear(self) -> None:
        """Clear all seen hashes."""
        self._seen_hashes.clear()

    @property
    def cache_size(self) -> int:
        """Get current cache size."""
        return len(self._seen_hashes)


class FuzzyDeduplicator:
    """Fuzzy deduplication using SimHash for near-duplicate detection.

    More sophisticated than exact hash matching, can detect
    similar but not identical content.
    """

    def __init__(self, similarity_threshold: float = 0.9, max_cache_size: int = 10000):
        """Initialize fuzzy deduplicator.

        Args:
            similarity_threshold: Threshold for considering content duplicate (0-1)
            max_cache_size: Maximum number of hashes to keep
        """
        self.similarity_threshold = similarity_threshold
        self.max_cache_size = max_cache_size
        self._simhashes: OrderedDict[int, str] = OrderedDict()

    def compute_simhash(self, text: str, hash_bits: int = 64) -> int:
        """Compute SimHash for text.

        Args:
            text: Text to hash
            hash_bits: Number of bits in the hash

        Returns:
            SimHash as integer
        """
        # Tokenize into shingles (n-grams)
        shingles = self._get_shingles(text, n=3)

        if not shingles:
            return 0

        # Initialize bit counts
        v = [0] * hash_bits

        for shingle in shingles:
            # Hash each shingle
            h = int(hashlib.md5(shingle.encode("utf-8")).hexdigest(), 16)

            # Update bit counts
            for i in range(hash_bits):
                if h & (1 << i):
                    v[i] += 1
                else:
                    v[i] -= 1

        # Build final hash
        fingerprint = 0
        for i in range(hash_bits):
            if v[i] > 0:
                fingerprint |= 1 << i

        return fingerprint

    def _get_shingles(self, text: str, n: int = 3) -> set[str]:
        """Get n-gram shingles from text.

        Args:
            text: Input text
            n: N-gram size

        Returns:
            Set of shingles
        """
        words = text.split()
        if len(words) < n:
            return {text}

        return {" ".join(words[i : i + n]) for i in range(len(words) - n + 1)}

    def hamming_distance(self, hash1: int, hash2: int, bits: int = 64) -> int:
        """Compute Hamming distance between two hashes.

        Args:
            hash1: First hash
            hash2: Second hash
            bits: Number of bits

        Returns:
            Number of differing bits
        """
        xor = hash1 ^ hash2
        return bin(xor).count("1")

    def similarity(self, hash1: int, hash2: int, bits: int = 64) -> float:
        """Compute similarity between two hashes.

        Args:
            hash1: First hash
            hash2: Second hash
            bits: Number of bits

        Returns:
            Similarity score (0-1)
        """
        distance = self.hamming_distance(hash1, hash2, bits)
        return 1.0 - (distance / bits)

    def is_near_duplicate(self, text: str) -> tuple[bool, str | None]:
        """Check if text is a near-duplicate of seen content.

        Args:
            text: Text to check

        Returns:
            Tuple of (is_duplicate, original_id if duplicate)
        """
        simhash = self.compute_simhash(text)

        for stored_hash, doc_id in self._simhashes.items():
            sim = self.similarity(simhash, stored_hash)
            if sim >= self.similarity_threshold:
                return True, doc_id

        return False, None

    def mark_seen(self, text: str, doc_id: str) -> None:
        """Mark text as seen.

        Args:
            text: Text content
            doc_id: Document identifier
        """
        simhash = self.compute_simhash(text)

        # Remove oldest if at capacity
        if len(self._simhashes) >= self.max_cache_size:
            self._simhashes.popitem(last=False)

        self._simhashes[simhash] = doc_id
