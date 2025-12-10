"""Decision schemas for S(ID) system.

FusedDecision := {
  score: fused_score,
  agreement: agreement(aᵢ, nᵢ),
  divergence: divergence,
  requires_review: divergence_flag OR bᵢ.ern_detected,
  ai_contribution: cᵢ_ai / (cᵢ_ai + adjusted_confidence),
  analyst_contribution: adjusted_confidence / (cᵢ_ai + adjusted_confidence),
  biometric_override: bᵢ.ern_detected
}
"""

from datetime import datetime
from enum import Enum
from typing import TYPE_CHECKING

from pydantic import BaseModel, Field

if TYPE_CHECKING:
    from sid_schemas.biometrics import BiometricState
    from sid_schemas.scores import AIScore, AnalystScore, TruthScore


class DecisionCategory(str, Enum):
    """Decision category based on agreement and review requirements.

    categorize(fd: FusedDecision) → Category
    """

    HIGH_CONFIDENCE_ALIGNED = "high_confidence_aligned"
    MODERATE_CONFIDENCE = "moderate_confidence"
    DIVERGENT_NEEDS_REVIEW = "divergent_needs_review"
    LOW_CONFIDENCE = "low_confidence"


class FusedDecision(BaseModel):
    """Final fused decision output.

    F: (AIScore, AnalystScore, BiometricState) → FusedDecision

    # Confidence-weighted fusion
    fused_score = (cᵢ_ai · aᵢ + adjusted_confidence · nᵢ) / (cᵢ_ai + adjusted_confidence)
      where adjusted_confidence = cᵢ_an · (0.5 + 0.5 · bᵢ.confidence_implicit)

    # Direction-aware agreement
    agreement(aᵢ, nᵢ) = 1 - |aᵢ - nᵢ| / 2

    # Divergence detection
    divergence = |aᵢ - nᵢ|
    divergence_flag = divergence > δ where δ = 0.3
    """

    id: str = Field(description="Unique decision identifier")
    data_point_id: str = Field(description="Associated data point ID")

    # Fused scores
    score: float = Field(
        ge=-1.0, le=1.0, description="Final fused score (-1 to +1)"
    )
    agreement: float = Field(
        ge=0.0, le=1.0, description="Direction-aware agreement between AI and analyst"
    )
    divergence: float = Field(
        ge=0.0, le=2.0, description="Absolute difference between AI and analyst scores"
    )

    # Review flags
    requires_review: bool = Field(
        description="True if divergence > threshold OR ERN detected"
    )
    biometric_override: bool = Field(
        description="True if ERN (error signal) was detected"
    )

    # Contribution breakdown
    ai_contribution: float = Field(
        ge=0.0, le=1.0, description="Weight given to AI score in fusion"
    )
    analyst_contribution: float = Field(
        ge=0.0, le=1.0, description="Weight given to analyst score in fusion"
    )

    # Category
    category: DecisionCategory

    # Input references
    ai_score_id: str | None = Field(default=None)
    analyst_score_id: str | None = Field(default=None)
    biometric_state_id: str | None = Field(default=None)
    truth_score_id: str | None = Field(default=None)

    # Timestamps
    created_at: datetime = Field(default_factory=datetime.utcnow)

    class Config:
        json_schema_extra = {
            "example": {
                "id": "decision-001",
                "data_point_id": "dp-12345",
                "score": 0.68,
                "agreement": 0.85,
                "divergence": 0.15,
                "requires_review": False,
                "biometric_override": False,
                "ai_contribution": 0.48,
                "analyst_contribution": 0.52,
                "category": "high_confidence_aligned",
                "ai_score_id": "ai-score-001",
                "analyst_score_id": "analyst-score-001",
                "biometric_state_id": "bio-state-001",
                "truth_score_id": "truth-001",
                "created_at": "2024-01-15T11:00:00Z",
            }
        }


class DecisionTrace(BaseModel):
    """Full audit trace for a decision.

    Contains all inputs and intermediate values for complete traceability.
    """

    decision: "FusedDecision"
    truth_score: "TruthScore | None" = None
    ai_score: "AIScore | None" = None
    analyst_score: "AnalystScore | None" = None
    biometric_state: "BiometricState | None" = None

    # Computation details
    adjusted_analyst_confidence: float | None = Field(
        default=None, description="Analyst confidence after biometric adjustment"
    )
    raw_ai_score: float | None = Field(default=None)
    raw_analyst_score: float | None = Field(default=None)
    raw_ai_confidence: float | None = Field(default=None)
    raw_analyst_confidence: float | None = Field(default=None)
    implicit_confidence: float | None = Field(default=None)

    # Thresholds used
    divergence_threshold: float = Field(default=0.3)
    truth_threshold: float = Field(default=0.70)

    # Audit metadata
    trace_id: str | None = Field(default=None)
    created_at: datetime = Field(default_factory=datetime.utcnow)


# Forward references for type hints
DecisionTrace.model_rebuild()
