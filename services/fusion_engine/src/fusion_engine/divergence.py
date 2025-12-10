"""Divergence detection utilities.

Detects when AI and analyst assessments significantly disagree.
"""

from sid_common.math_utils import compute_divergence
from sid_common.logging import get_logger
from sid_schemas import FusedDecision

logger = get_logger("divergence")


class DivergenceDetector:
    """Detect and analyze divergence between AI and analyst scores."""

    def __init__(self, threshold: float = 0.3):
        """Initialize divergence detector.

        Args:
            threshold: Divergence threshold for flagging
        """
        self.threshold = threshold

        # Track divergence patterns
        self._divergence_history: list[tuple[str, float]] = []
        self._max_history = 1000

    def is_divergent(self, ai_score: float, analyst_score: float) -> bool:
        """Check if scores are divergent.

        Args:
            ai_score: AI assessment score [-1, 1]
            analyst_score: Analyst assessment score [-1, 1]

        Returns:
            True if divergence exceeds threshold
        """
        divergence = compute_divergence(ai_score, analyst_score)
        return divergence > self.threshold

    def analyze_divergence(
        self,
        ai_score: float,
        analyst_score: float,
    ) -> dict:
        """Analyze the nature of divergence.

        Args:
            ai_score: AI assessment score
            analyst_score: Analyst assessment score

        Returns:
            Analysis dict with divergence details
        """
        divergence = compute_divergence(ai_score, analyst_score)

        analysis = {
            "divergence": divergence,
            "is_divergent": divergence > self.threshold,
            "threshold": self.threshold,
        }

        # Determine divergence type
        if ai_score > 0 and analyst_score < 0:
            analysis["type"] = "ai_positive_analyst_negative"
            analysis["description"] = "AI supports, analyst refutes"
        elif ai_score < 0 and analyst_score > 0:
            analysis["type"] = "ai_negative_analyst_positive"
            analysis["description"] = "AI refutes, analyst supports"
        elif abs(ai_score) > abs(analyst_score):
            analysis["type"] = "ai_stronger"
            analysis["description"] = "AI has stronger conviction"
        elif abs(analyst_score) > abs(ai_score):
            analysis["type"] = "analyst_stronger"
            analysis["description"] = "Analyst has stronger conviction"
        else:
            analysis["type"] = "magnitude_difference"
            analysis["description"] = "Difference in magnitude"

        return analysis

    def record_divergence(self, data_point_id: str, divergence: float) -> None:
        """Record divergence for pattern analysis.

        Args:
            data_point_id: Data point identifier
            divergence: Divergence value
        """
        self._divergence_history.append((data_point_id, divergence))

        # Trim history if needed
        if len(self._divergence_history) > self._max_history:
            self._divergence_history = self._divergence_history[-self._max_history:]

    def get_divergence_stats(self) -> dict:
        """Get divergence statistics.

        Returns:
            Statistics about recent divergences
        """
        if not self._divergence_history:
            return {
                "count": 0,
                "divergent_count": 0,
                "divergent_rate": 0.0,
            }

        divergences = [d for _, d in self._divergence_history]
        divergent_count = sum(1 for d in divergences if d > self.threshold)

        import statistics

        return {
            "count": len(divergences),
            "divergent_count": divergent_count,
            "divergent_rate": divergent_count / len(divergences),
            "mean_divergence": statistics.mean(divergences),
            "median_divergence": statistics.median(divergences),
            "max_divergence": max(divergences),
        }
