"""Score schemas for S(ID) system.

Defines TruthScore, AIScore, and AnalystScore structures.
"""

from datetime import datetime

from pydantic import BaseModel, Field


class TruthScore(BaseModel):
    """Truth validation score for a data point.

    S(TV): D' → (D' × [0,1])
    S(TV)(d'ᵢ) = (d'ᵢ, tᵢ) where tᵢ = Σⱼ wⱼ · vⱼ(d'ᵢ)

    Validators:
      - v_source: source reliability score
      - v_corroboration: cross-reference count / max_refs
      - v_recency: decay(now - timestamp, half_life)
      - v_consistency: 1 - contradiction_count / related_count
    """

    data_point_id: str
    score: float = Field(ge=0.0, le=1.0, description="Combined truth score")
    source_score: float = Field(ge=0.0, le=1.0, description="Source reliability component")
    corroboration_score: float = Field(
        ge=0.0, le=1.0, description="Cross-reference/corroboration component"
    )
    recency_score: float = Field(ge=0.0, le=1.0, description="Time decay component")
    consistency_score: float = Field(
        ge=0.0, le=1.0, description="Contradiction-free component"
    )
    weights_used: dict[str, float] = Field(
        description="Weights applied to each validator"
    )
    passes_threshold: bool = Field(
        description="Whether score meets truth threshold (default 0.70)"
    )
    created_at: datetime = Field(default_factory=datetime.utcnow)

    class Config:
        json_schema_extra = {
            "example": {
                "data_point_id": "dp-12345",
                "score": 0.78,
                "source_score": 0.85,
                "corroboration_score": 0.70,
                "recency_score": 0.90,
                "consistency_score": 0.75,
                "weights_used": {
                    "source": 0.25,
                    "corroboration": 0.30,
                    "recency": 0.20,
                    "consistency": 0.25,
                },
                "passes_threshold": True,
                "created_at": "2024-01-15T10:40:00Z",
            }
        }


class AIScore(BaseModel):
    """AI-generated assessment score for a data point.

    S(AI): D' → (Score × Confidence)
    S(AI)(d'ᵢ) = (aᵢ, cᵢ_ai) where
      aᵢ ∈ [-1, 1]  (supports/refutes hypothesis scale)
      cᵢ_ai ∈ [0, 1] (model confidence)

    Implementation: Ensemble of {
      embedding_similarity,
      classification_head,
      reasoning_chain_validator
    }
    """

    data_point_id: str
    score: float = Field(
        ge=-1.0,
        le=1.0,
        description="Assessment score: -1 (refutes) to +1 (supports)",
    )
    confidence: float = Field(ge=0.0, le=1.0, description="Model confidence in the score")
    reasoning: str | None = Field(default=None, description="Explanation of the assessment")
    embedding_similarity: float | None = Field(
        default=None, description="Similarity score from embedding comparison"
    )
    classification_label: str | None = Field(
        default=None, description="Classification result (if applicable)"
    )
    model_used: str = Field(default="claude-3-sonnet", description="Model identifier")
    hypothesis: str | None = Field(
        default=None, description="The hypothesis being evaluated"
    )
    created_at: datetime = Field(default_factory=datetime.utcnow)

    class Config:
        json_schema_extra = {
            "example": {
                "data_point_id": "dp-12345",
                "score": 0.65,
                "confidence": 0.82,
                "reasoning": "The data point provides moderate support for the hypothesis based on...",
                "embedding_similarity": 0.78,
                "classification_label": "supports",
                "model_used": "claude-3-sonnet",
                "hypothesis": "Activity at location X indicates preparation for event Y",
                "created_at": "2024-01-15T10:45:00Z",
            }
        }


class AnalystScore(BaseModel):
    """Human analyst assessment score for a data point.

    S(AN): D' → (Score × Confidence × BiometricState)
    S(AN)(d'ᵢ) = (nᵢ, cᵢ_an, bᵢ) where
      nᵢ ∈ [-1, 1]  (analyst assessment)
      cᵢ_an ∈ [0, 1] (explicit confidence)
      bᵢ = S(BIO) output (implicit confidence from EEG)
    """

    data_point_id: str
    analyst_id: str = Field(description="Identifier of the analyst")
    score: float = Field(
        ge=-1.0,
        le=1.0,
        description="Analyst assessment: -1 (refutes) to +1 (supports)",
    )
    confidence: float = Field(
        ge=0.0, le=1.0, description="Analyst's explicit confidence in their assessment"
    )
    notes: str | None = Field(default=None, description="Analyst notes/reasoning")
    time_spent_seconds: int | None = Field(
        default=None, description="Time spent reviewing the data point"
    )
    biometric_session_id: str | None = Field(
        default=None, description="Associated biometric session ID"
    )
    timestamp: datetime = Field(
        default_factory=datetime.utcnow, description="When the score was submitted"
    )

    class Config:
        json_schema_extra = {
            "example": {
                "data_point_id": "dp-12345",
                "analyst_id": "analyst-001",
                "score": 0.70,
                "confidence": 0.85,
                "notes": "Cross-referenced with previous reports; consistent pattern",
                "time_spent_seconds": 120,
                "biometric_session_id": "bio-session-789",
                "timestamp": "2024-01-15T10:50:00Z",
            }
        }
