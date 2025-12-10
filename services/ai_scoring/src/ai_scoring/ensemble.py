"""Ensemble scoring for combining multiple AI assessments.

Combines Claude, embedding, and classification scores.
"""

from sid_common.logging import get_logger

logger = get_logger("ensemble")


class EnsembleScorer:
    """Combine multiple scoring methods into ensemble score."""

    def __init__(
        self,
        claude_weight: float = 0.5,
        embedding_weight: float = 0.3,
        classification_weight: float = 0.2,
    ):
        """Initialize ensemble scorer.

        Args:
            claude_weight: Weight for Claude assessments
            embedding_weight: Weight for embedding similarity
            classification_weight: Weight for classification
        """
        self.weights = {
            "claude": claude_weight,
            "embedding": embedding_weight,
            "classification": classification_weight,
        }

        # Normalize weights
        total = sum(self.weights.values())
        self.weights = {k: v / total for k, v in self.weights.items()}

    def combine(
        self,
        scores: list[tuple[str, float, float]],
        confidences: list[float],
    ) -> tuple[float, float]:
        """Combine multiple scores into ensemble result.

        Args:
            scores: List of (source_name, score, weight) tuples
            confidences: List of confidence values for each score

        Returns:
            Tuple of (combined_score, combined_confidence)
        """
        if not scores:
            return 0.0, 0.0

        # Weighted combination
        total_weight = 0.0
        weighted_sum = 0.0
        weighted_confidence = 0.0

        for (source, score, weight), confidence in zip(scores, confidences):
            # Apply source-specific weight from ensemble config
            effective_weight = weight * self.weights.get(source, 1.0)

            weighted_sum += score * effective_weight * confidence
            weighted_confidence += confidence * effective_weight
            total_weight += effective_weight

        if total_weight == 0:
            return 0.0, 0.0

        # Final score
        final_score = weighted_sum / (weighted_confidence if weighted_confidence > 0 else 1.0)
        final_confidence = weighted_confidence / total_weight

        # Clamp to valid ranges
        final_score = max(-1.0, min(1.0, final_score))
        final_confidence = max(0.0, min(1.0, final_confidence))

        logger.debug(
            "ensemble_combined",
            num_sources=len(scores),
            final_score=final_score,
            final_confidence=final_confidence,
        )

        return final_score, final_confidence

    def update_weights(self, **kwargs: float) -> None:
        """Update ensemble weights.

        Args:
            **kwargs: Weight updates (e.g., claude=0.6, embedding=0.4)
        """
        for key, value in kwargs.items():
            if key in self.weights:
                self.weights[key] = value

        # Normalize
        total = sum(self.weights.values())
        self.weights = {k: v / total for k, v in self.weights.items()}
