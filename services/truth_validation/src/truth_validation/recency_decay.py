"""Recency scoring with exponential decay.

v_recency: decay(now - timestamp, half_life)
"""

from datetime import datetime

from sid_common.config import ThresholdConfig
from sid_common.math_utils import decay
from sid_common.logging import get_logger

logger = get_logger("recency_scorer")


class RecencyScorer:
    """Score data points based on recency with exponential decay."""

    def __init__(self, config: ThresholdConfig | None = None):
        """Initialize recency scorer.

        Args:
            config: Threshold configuration
        """
        self.config = config or ThresholdConfig()
        self.half_life_seconds = self.config.recency_half_life_hours * 3600

    def score(self, timestamp: datetime) -> float:
        """Compute recency score using exponential decay.

        Args:
            timestamp: When the data was collected/created

        Returns:
            Recency score in [0, 1], where 1 is most recent
        """
        now = datetime.utcnow()

        # Handle timezone-aware timestamps
        if timestamp.tzinfo is not None:
            timestamp = timestamp.replace(tzinfo=None)

        # Calculate time delta in seconds
        time_delta = (now - timestamp).total_seconds()

        # Handle future timestamps (shouldn't happen, but be safe)
        if time_delta < 0:
            logger.warning(
                "future_timestamp_detected",
                timestamp=timestamp.isoformat(),
                now=now.isoformat(),
            )
            return 1.0

        # Apply exponential decay
        score = decay(time_delta, self.half_life_seconds)

        logger.debug(
            "recency_score_computed",
            timestamp=timestamp.isoformat(),
            age_hours=time_delta / 3600,
            score=score,
        )

        return score

    def set_half_life_hours(self, hours: float) -> None:
        """Update the half-life parameter.

        Args:
            hours: New half-life in hours
        """
        self.half_life_seconds = hours * 3600
