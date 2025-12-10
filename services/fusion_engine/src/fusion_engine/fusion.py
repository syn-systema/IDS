"""Core fusion algorithm implementation.

F: (AIScore, AnalystScore, BiometricState) → FusedDecision

From claude.md (corrected):
  # Agreement metric (direction-aware)
  agreement(aᵢ, nᵢ) = 1 - |aᵢ - nᵢ| / 2

  # Confidence-weighted fusion
  fused_score = (cᵢ_ai · aᵢ + adjusted_confidence · nᵢ) / (cᵢ_ai + adjusted_confidence)
    where adjusted_confidence = cᵢ_an · (0.5 + 0.5 · bᵢ.confidence_implicit)

  # Divergence detection
  divergence = |aᵢ - nᵢ|
  divergence_flag = divergence > δ where δ = 0.3
"""

import uuid
from datetime import datetime

from sid_common.math_utils import (
    agreement,
    fused_score,
    compute_divergence,
    should_require_review,
    categorize_decision,
)
from sid_common.logging import get_logger
from sid_schemas import (
    AIScore,
    AnalystScore,
    BiometricState,
    FusedDecision,
    DecisionTrace,
    DecisionCategory,
)

logger = get_logger("fusion")


class FusionEngine:
    """Core fusion engine implementing the S(ID) fusion algorithm."""

    def __init__(
        self,
        divergence_threshold: float = 0.3,
        high_agreement_threshold: float = 0.8,
        moderate_agreement_threshold: float = 0.5,
    ):
        """Initialize fusion engine.

        Args:
            divergence_threshold: Threshold for flagging divergence
            high_agreement_threshold: Threshold for high confidence aligned
            moderate_agreement_threshold: Threshold for moderate confidence
        """
        self.divergence_threshold = divergence_threshold
        self.high_agreement_threshold = high_agreement_threshold
        self.moderate_agreement_threshold = moderate_agreement_threshold

    def fuse(
        self,
        ai_score: AIScore,
        analyst_score: AnalystScore,
        biometric_state: BiometricState,
    ) -> tuple[FusedDecision, DecisionTrace]:
        """Fuse AI and analyst scores with biometric modulation.

        Args:
            ai_score: AI assessment score
            analyst_score: Analyst assessment score
            biometric_state: Current biometric state

        Returns:
            Tuple of (FusedDecision, DecisionTrace)
        """
        # Extract raw values
        ai_s = ai_score.score
        ai_conf = ai_score.confidence
        analyst_s = analyst_score.score
        analyst_conf = analyst_score.confidence
        bio_conf = biometric_state.confidence_implicit
        ern_detected = biometric_state.ern_detected

        # Compute fused score
        score, ai_contribution, analyst_contribution = fused_score(
            ai_score=ai_s,
            ai_confidence=ai_conf,
            analyst_score=analyst_s,
            analyst_confidence=analyst_conf,
            biometric_confidence=bio_conf,
        )

        # Compute agreement (direction-aware)
        agree = agreement(ai_s, analyst_s)

        # Compute divergence
        divergence = compute_divergence(ai_s, analyst_s)

        # Determine if review required
        requires_review = should_require_review(
            divergence=divergence,
            ern_detected=ern_detected,
            divergence_threshold=self.divergence_threshold,
        )

        # Categorize decision
        category = categorize_decision(
            agreement_score=agree,
            requires_review=requires_review,
            high_threshold=self.high_agreement_threshold,
            moderate_threshold=self.moderate_agreement_threshold,
        )

        # Compute adjusted analyst confidence for trace
        adjusted_analyst_conf = analyst_conf * (0.5 + 0.5 * bio_conf)

        # Create decision
        decision_id = f"decision-{uuid.uuid4().hex[:12]}"
        decision = FusedDecision(
            id=decision_id,
            data_point_id=ai_score.data_point_id,
            score=round(score, 3),
            agreement=round(agree, 3),
            divergence=round(divergence, 3),
            requires_review=requires_review,
            biometric_override=ern_detected,
            ai_contribution=round(ai_contribution, 3),
            analyst_contribution=round(analyst_contribution, 3),
            category=category,
            created_at=datetime.utcnow(),
        )

        # Create trace for audit
        trace = DecisionTrace(
            decision=decision,
            ai_score=ai_score,
            analyst_score=analyst_score,
            biometric_state=biometric_state,
            adjusted_analyst_confidence=round(adjusted_analyst_conf, 3),
            raw_ai_score=ai_s,
            raw_analyst_score=analyst_s,
            raw_ai_confidence=ai_conf,
            raw_analyst_confidence=analyst_conf,
            implicit_confidence=bio_conf,
            divergence_threshold=self.divergence_threshold,
            trace_id=f"trace-{uuid.uuid4().hex[:12]}",
            created_at=datetime.utcnow(),
        )

        logger.debug(
            "fusion_computed",
            decision_id=decision_id,
            ai_score=ai_s,
            analyst_score=analyst_s,
            fused_score=score,
            agreement=agree,
            divergence=divergence,
            category=category.value,
        )

        return decision, trace

    def fuse_without_biometrics(
        self,
        ai_score: AIScore,
        analyst_score: AnalystScore,
    ) -> tuple[FusedDecision, DecisionTrace]:
        """Fuse scores without biometric input.

        Uses neutral biometric state (confidence_implicit = 0.7).

        Args:
            ai_score: AI assessment score
            analyst_score: Analyst assessment score

        Returns:
            Tuple of (FusedDecision, DecisionTrace)
        """
        default_biometric = BiometricState(
            session_id="none",
            analyst_id=analyst_score.analyst_id,
            timestamp=datetime.utcnow(),
            p300_amplitude=5.0,
            alpha_power=0.5,
            theta_power=0.4,
            ern_detected=False,
            confidence_implicit=0.7,
        )

        return self.fuse(ai_score, analyst_score, default_biometric)
