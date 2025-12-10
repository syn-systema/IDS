"""Source reliability scoring.

v_source: source reliability score
"""

from sid_common.logging import get_logger
from sid_schemas import ProcessedDataPoint

logger = get_logger("source_scorer")


class SourceScorer:
    """Score data points based on source reliability."""

    def __init__(self):
        # Known source reliability overrides
        # In production, this would come from a database
        self.known_sources: dict[str, float] = {
            "official": 0.95,
            "verified": 0.90,
            "trusted": 0.85,
            "osint": 0.60,
            "social_media": 0.40,
            "anonymous": 0.30,
            "unknown": 0.50,
        }

    def score(self, data_point: ProcessedDataPoint) -> float:
        """Compute source reliability score.

        Args:
            data_point: Processed data point

        Returns:
            Source reliability score in [0, 1]
        """
        # Primary: use metadata source_reliability if available
        source_reliability = data_point.metadata.source_reliability

        # Adjust based on known source patterns
        source_lower = data_point.source.lower()

        for pattern, override_score in self.known_sources.items():
            if pattern in source_lower:
                # Blend with metadata score (70% metadata, 30% pattern)
                source_reliability = 0.7 * source_reliability + 0.3 * override_score
                break

        # Adjust based on collection method
        method_adjustments = {
            "osint": -0.05,
            "api": 0.0,
            "file": 0.0,
            "manual": 0.05,  # Human-verified entry
        }

        method = data_point.metadata.collection_method.value
        adjustment = method_adjustments.get(method, 0.0)
        source_reliability = max(0.0, min(1.0, source_reliability + adjustment))

        logger.debug(
            "source_score_computed",
            data_point_id=data_point.id,
            source=data_point.source,
            score=source_reliability,
        )

        return source_reliability

    def update_known_source(self, source_pattern: str, reliability: float) -> None:
        """Update or add a known source pattern.

        Args:
            source_pattern: Pattern to match in source names
            reliability: Reliability score for this pattern
        """
        self.known_sources[source_pattern] = max(0.0, min(1.0, reliability))
