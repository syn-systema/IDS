"""Decision categorization.

Category := {
  HIGH_CONFIDENCE_ALIGNED    if fd.agreement > 0.8 AND NOT fd.requires_review,
  MODERATE_CONFIDENCE        if fd.agreement ∈ [0.5, 0.8] AND NOT fd.requires_review,
  DIVERGENT_NEEDS_REVIEW     if fd.requires_review,
  LOW_CONFIDENCE             if fd.agreement < 0.5
}
"""

from sid_common.math_utils import categorize_decision as _categorize
from sid_common.logging import get_logger
from sid_schemas import DecisionCategory, FusedDecision

logger = get_logger("categorizer")


class DecisionCategorizer:
    """Categorize fused decisions based on agreement and review status."""

    def __init__(
        self,
        high_threshold: float = 0.8,
        moderate_threshold: float = 0.5,
    ):
        """Initialize categorizer.

        Args:
            high_threshold: Threshold for high confidence aligned
            moderate_threshold: Threshold for moderate confidence
        """
        self.high_threshold = high_threshold
        self.moderate_threshold = moderate_threshold

        # Track category distribution
        self._category_counts: dict[DecisionCategory, int] = {
            cat: 0 for cat in DecisionCategory
        }

    def categorize(
        self,
        agreement: float,
        requires_review: bool,
    ) -> DecisionCategory:
        """Categorize a decision.

        Args:
            agreement: Agreement score [0, 1]
            requires_review: Whether review is required

        Returns:
            Decision category
        """
        category = _categorize(
            agreement_score=agreement,
            requires_review=requires_review,
            high_threshold=self.high_threshold,
            moderate_threshold=self.moderate_threshold,
        )

        self._category_counts[category] += 1
        return category

    def get_category_description(self, category: DecisionCategory) -> str:
        """Get human-readable description of a category.

        Args:
            category: Decision category

        Returns:
            Description string
        """
        descriptions = {
            DecisionCategory.HIGH_CONFIDENCE_ALIGNED: (
                "High confidence, AI and analyst agree strongly"
            ),
            DecisionCategory.MODERATE_CONFIDENCE: (
                "Moderate confidence, reasonable agreement"
            ),
            DecisionCategory.DIVERGENT_NEEDS_REVIEW: (
                "Requires review due to disagreement or error signal"
            ),
            DecisionCategory.LOW_CONFIDENCE: (
                "Low confidence, significant uncertainty"
            ),
        }
        return descriptions.get(category, "Unknown category")

    def get_recommended_action(self, category: DecisionCategory) -> str:
        """Get recommended action for a category.

        Args:
            category: Decision category

        Returns:
            Recommended action string
        """
        actions = {
            DecisionCategory.HIGH_CONFIDENCE_ALIGNED: "Proceed with decision",
            DecisionCategory.MODERATE_CONFIDENCE: "Consider additional validation",
            DecisionCategory.DIVERGENT_NEEDS_REVIEW: "Escalate for review",
            DecisionCategory.LOW_CONFIDENCE: "Gather more information",
        }
        return actions.get(category, "Review manually")

    def get_statistics(self) -> dict:
        """Get categorization statistics.

        Returns:
            Statistics about category distribution
        """
        total = sum(self._category_counts.values())
        if total == 0:
            return {"total": 0, "distribution": {}}

        distribution = {
            cat.value: {
                "count": count,
                "percentage": round(count / total * 100, 1),
            }
            for cat, count in self._category_counts.items()
        }

        return {
            "total": total,
            "distribution": distribution,
        }
