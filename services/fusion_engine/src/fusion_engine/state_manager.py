"""State manager for tracking pending fusion inputs.

Tracks AI scores, analyst scores, and biometric states
waiting to be fused.
"""

from collections import OrderedDict
from datetime import datetime, timedelta

from sid_common.logging import get_logger
from sid_schemas import AIScore, AnalystScore, BiometricState

logger = get_logger("state_manager")


class StateManager:
    """Manages state for pending fusion operations.

    Uses LRU-style eviction to prevent memory growth.
    """

    def __init__(
        self,
        max_pending: int = 10000,
        expiry_minutes: int = 30,
    ):
        """Initialize state manager.

        Args:
            max_pending: Maximum pending items per category
            expiry_minutes: Minutes before items expire
        """
        self.max_pending = max_pending
        self.expiry_minutes = expiry_minutes

        # Pending scores by data_point_id
        self._ai_scores: OrderedDict[str, tuple[AIScore, datetime]] = OrderedDict()
        self._analyst_scores: OrderedDict[str, tuple[AnalystScore, datetime]] = OrderedDict()

        # Latest biometric state by analyst_id
        self._biometric_states: dict[str, BiometricState] = {}

    def set_ai_score(self, data_point_id: str, score: AIScore) -> None:
        """Store AI score for a data point.

        Args:
            data_point_id: Data point identifier
            score: AI score to store
        """
        self._evict_if_needed(self._ai_scores)
        self._ai_scores[data_point_id] = (score, datetime.utcnow())
        self._ai_scores.move_to_end(data_point_id)

    def get_ai_score(self, data_point_id: str) -> AIScore | None:
        """Get AI score for a data point.

        Args:
            data_point_id: Data point identifier

        Returns:
            AI score or None if not found/expired
        """
        item = self._ai_scores.get(data_point_id)
        if item is None:
            return None

        score, timestamp = item
        if self._is_expired(timestamp):
            del self._ai_scores[data_point_id]
            return None

        return score

    def set_analyst_score(self, data_point_id: str, score: AnalystScore) -> None:
        """Store analyst score for a data point.

        Args:
            data_point_id: Data point identifier
            score: Analyst score to store
        """
        self._evict_if_needed(self._analyst_scores)
        self._analyst_scores[data_point_id] = (score, datetime.utcnow())
        self._analyst_scores.move_to_end(data_point_id)

    def get_analyst_score(self, data_point_id: str) -> AnalystScore | None:
        """Get analyst score for a data point.

        Args:
            data_point_id: Data point identifier

        Returns:
            Analyst score or None if not found/expired
        """
        item = self._analyst_scores.get(data_point_id)
        if item is None:
            return None

        score, timestamp = item
        if self._is_expired(timestamp):
            del self._analyst_scores[data_point_id]
            return None

        return score

    def set_biometric_state(self, analyst_id: str, state: BiometricState) -> None:
        """Store latest biometric state for an analyst.

        Args:
            analyst_id: Analyst identifier
            state: Biometric state to store
        """
        self._biometric_states[analyst_id] = state

    def get_biometric_state(self, analyst_id: str) -> BiometricState | None:
        """Get latest biometric state for an analyst.

        Args:
            analyst_id: Analyst identifier

        Returns:
            Biometric state or None if not found
        """
        return self._biometric_states.get(analyst_id)

    def clear_data_point(self, data_point_id: str) -> None:
        """Clear all state for a data point after fusion.

        Args:
            data_point_id: Data point identifier
        """
        self._ai_scores.pop(data_point_id, None)
        self._analyst_scores.pop(data_point_id, None)

    def _is_expired(self, timestamp: datetime) -> bool:
        """Check if a timestamp is expired.

        Args:
            timestamp: Timestamp to check

        Returns:
            True if expired
        """
        expiry = timestamp + timedelta(minutes=self.expiry_minutes)
        return datetime.utcnow() > expiry

    def _evict_if_needed(self, store: OrderedDict) -> None:
        """Evict oldest items if store is at capacity.

        Args:
            store: Store to check and evict from
        """
        while len(store) >= self.max_pending:
            oldest_key, _ = store.popitem(last=False)
            logger.debug("state_evicted", key=oldest_key)

    def get_stats(self) -> dict:
        """Get state manager statistics.

        Returns:
            Dict with counts
        """
        return {
            "pending_ai_scores": len(self._ai_scores),
            "pending_analyst_scores": len(self._analyst_scores),
            "active_biometric_sessions": len(self._biometric_states),
        }
