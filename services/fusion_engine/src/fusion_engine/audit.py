"""Audit logging for decision traceability.

Provides complete traceability for all fused decisions.
"""

from datetime import datetime
from typing import Any

from sid_common.logging import get_logger
from sid_schemas import FusedDecision, DecisionTrace

logger = get_logger("audit")


class AuditLogger:
    """Log decisions for audit and traceability."""

    def __init__(self):
        """Initialize audit logger."""
        # In production, this would write to database
        self._audit_log: list[dict] = []
        self._max_log_size = 10000

    def log_decision(
        self,
        decision: FusedDecision,
        trace: DecisionTrace,
    ) -> str:
        """Log a fused decision with full trace.

        Args:
            decision: The fused decision
            trace: Complete trace of inputs

        Returns:
            Audit log entry ID
        """
        entry = {
            "audit_id": f"audit-{datetime.utcnow().strftime('%Y%m%d%H%M%S')}-{decision.id}",
            "timestamp": datetime.utcnow().isoformat(),
            "decision_id": decision.id,
            "data_point_id": decision.data_point_id,
            "category": decision.category.value,
            "fused_score": decision.score,
            "agreement": decision.agreement,
            "divergence": decision.divergence,
            "requires_review": decision.requires_review,
            "biometric_override": decision.biometric_override,
            "ai_contribution": decision.ai_contribution,
            "analyst_contribution": decision.analyst_contribution,
            "trace": {
                "ai_score": trace.raw_ai_score,
                "ai_confidence": trace.raw_ai_confidence,
                "analyst_score": trace.raw_analyst_score,
                "analyst_confidence": trace.raw_analyst_confidence,
                "adjusted_analyst_confidence": trace.adjusted_analyst_confidence,
                "implicit_confidence": trace.implicit_confidence,
                "divergence_threshold": trace.divergence_threshold,
            },
        }

        self._audit_log.append(entry)

        # Trim log if needed
        if len(self._audit_log) > self._max_log_size:
            self._audit_log = self._audit_log[-self._max_log_size:]

        logger.info(
            "decision_audited",
            audit_id=entry["audit_id"],
            decision_id=decision.id,
            category=decision.category.value,
        )

        return entry["audit_id"]

    def get_audit_entry(self, audit_id: str) -> dict | None:
        """Retrieve an audit entry by ID.

        Args:
            audit_id: Audit entry ID

        Returns:
            Audit entry or None if not found
        """
        for entry in self._audit_log:
            if entry["audit_id"] == audit_id:
                return entry
        return None

    def get_entries_for_data_point(self, data_point_id: str) -> list[dict]:
        """Get all audit entries for a data point.

        Args:
            data_point_id: Data point identifier

        Returns:
            List of audit entries
        """
        return [
            entry for entry in self._audit_log
            if entry["data_point_id"] == data_point_id
        ]

    def get_review_queue(self) -> list[dict]:
        """Get all decisions requiring review.

        Returns:
            List of audit entries for decisions needing review
        """
        return [
            entry for entry in self._audit_log
            if entry["requires_review"]
        ]

    def get_statistics(self) -> dict:
        """Get audit statistics.

        Returns:
            Statistics about logged decisions
        """
        if not self._audit_log:
            return {"total": 0}

        total = len(self._audit_log)
        review_count = sum(1 for e in self._audit_log if e["requires_review"])
        override_count = sum(1 for e in self._audit_log if e["biometric_override"])

        categories = {}
        for entry in self._audit_log:
            cat = entry["category"]
            categories[cat] = categories.get(cat, 0) + 1

        return {
            "total": total,
            "requiring_review": review_count,
            "biometric_overrides": override_count,
            "review_rate": round(review_count / total * 100, 1),
            "category_distribution": categories,
        }
