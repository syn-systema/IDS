"""Text normalization utilities.

Prepares text for consistent processing and comparison.
"""

import re
import unicodedata

from sid_common.logging import get_logger

logger = get_logger("normalizer")


class TextNormalizer:
    """Normalize text for consistent processing."""

    def __init__(self):
        # Common patterns
        self.url_pattern = re.compile(
            r"http[s]?://(?:[a-zA-Z]|[0-9]|[$-_@.&+]|[!*\\(\\),]|"
            r"(?:%[0-9a-fA-F][0-9a-fA-F]))+"
        )
        self.email_pattern = re.compile(r"[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}")
        self.whitespace_pattern = re.compile(r"\s+")
        self.special_chars_pattern = re.compile(r"[^\w\s.,!?;:'\"-]")

    def normalize(self, text: str) -> str:
        """Normalize text for processing.

        Steps:
        1. Unicode normalization (NFKC)
        2. Lowercase
        3. Replace URLs with placeholder
        4. Replace emails with placeholder
        5. Collapse whitespace
        6. Strip leading/trailing whitespace

        Args:
            text: Input text

        Returns:
            Normalized text
        """
        if not text:
            return ""

        # Unicode normalization
        text = unicodedata.normalize("NFKC", text)

        # Lowercase
        text = text.lower()

        # Replace URLs
        text = self.url_pattern.sub("[URL]", text)

        # Replace emails
        text = self.email_pattern.sub("[EMAIL]", text)

        # Collapse whitespace
        text = self.whitespace_pattern.sub(" ", text)

        # Strip
        text = text.strip()

        return text

    def normalize_for_comparison(self, text: str) -> str:
        """More aggressive normalization for deduplication.

        Additional steps:
        - Remove all special characters
        - Remove common stop words
        - Sort words alphabetically

        Args:
            text: Input text

        Returns:
            Normalized text suitable for comparison
        """
        # Start with basic normalization
        text = self.normalize(text)

        # Remove special characters (keep only alphanumeric and spaces)
        text = re.sub(r"[^\w\s]", "", text)

        # Remove common stop words
        stop_words = {
            "the", "a", "an", "is", "are", "was", "were", "be", "been",
            "being", "have", "has", "had", "do", "does", "did", "will",
            "would", "could", "should", "may", "might", "must", "shall",
            "can", "need", "dare", "ought", "used", "to", "of", "in",
            "for", "on", "with", "at", "by", "from", "as", "into",
            "through", "during", "before", "after", "above", "below",
            "between", "under", "again", "further", "then", "once",
            "and", "but", "or", "nor", "so", "yet", "both", "either",
            "neither", "not", "only", "own", "same", "than", "too",
            "very", "just", "also", "now", "here", "there", "when",
            "where", "why", "how", "all", "each", "every", "both",
            "few", "more", "most", "other", "some", "such", "no",
            "any", "this", "that", "these", "those", "it", "its",
        }

        words = [w for w in text.split() if w not in stop_words]

        # Collapse whitespace
        text = " ".join(words)

        return text

    def detect_language(self, text: str) -> str:
        """Detect the language of text.

        Simple heuristic-based detection. For production, consider
        using langdetect or similar library.

        Args:
            text: Input text

        Returns:
            ISO 639-1 language code (e.g., "en", "es", "fr")
        """
        # Simple heuristic: check for common word patterns
        text_lower = text.lower()

        # English indicators
        english_words = {"the", "is", "are", "was", "were", "have", "has", "and", "or", "but"}
        english_count = sum(1 for w in english_words if f" {w} " in f" {text_lower} ")

        # Spanish indicators
        spanish_words = {"el", "la", "los", "las", "es", "son", "tiene", "y", "o", "pero"}
        spanish_count = sum(1 for w in spanish_words if f" {w} " in f" {text_lower} ")

        # French indicators
        french_words = {"le", "la", "les", "est", "sont", "a", "et", "ou", "mais", "avec"}
        french_count = sum(1 for w in french_words if f" {w} " in f" {text_lower} ")

        # German indicators
        german_words = {"der", "die", "das", "ist", "sind", "hat", "und", "oder", "aber"}
        german_count = sum(1 for w in german_words if f" {w} " in f" {text_lower} ")

        # Find max
        scores = {
            "en": english_count,
            "es": spanish_count,
            "fr": french_count,
            "de": german_count,
        }

        best_lang = max(scores, key=scores.get)

        # Only return if we have some confidence
        if scores[best_lang] >= 2:
            return best_lang

        # Default to English
        return "en"
