"""Mathematical utilities for S(ID) system.

Implements the corrected mathematical foundations from claude.md.
"""

import math
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from sid_schemas.decisions import DecisionCategory


def decay(time_delta_seconds: float, half_life_seconds: float) -> float:
    """Exponential decay function for recency scoring.

    v_recency: decay(now - timestamp, half_life)

    Args:
        time_delta_seconds: Time since the data point was created
        half_life_seconds: Time for the score to decay to 0.5

    Returns:
        Decay factor in [0, 1], where 1 is most recent
    """
    if half_life_seconds <= 0:
        raise ValueError("half_life_seconds must be positive")
    if time_delta_seconds < 0:
        return 1.0
    return 0.5 ** (time_delta_seconds / half_life_seconds)


def sigmoid(x: float, k: float = 1.0, x0: float = 0.0) -> float:
    """Sigmoid function for confidence mapping.

    confidence_implicit = sigmoid(weighted_sum)

    Args:
        x: Input value
        k: Steepness parameter (default 1.0)
        x0: Midpoint of the sigmoid (default 0.0)

    Returns:
        Output in (0, 1)
    """
    return 1.0 / (1.0 + math.exp(-k * (x - x0)))


def normalize(value: float, min_val: float, max_val: float) -> float:
    """Min-max normalization to [0, 1].

    Used for normalizing EEG band power and other metrics.

    Args:
        value: Value to normalize
        min_val: Minimum of the range
        max_val: Maximum of the range

    Returns:
        Normalized value in [0, 1]
    """
    if max_val == min_val:
        return 0.5
    return max(0.0, min(1.0, (value - min_val) / (max_val - min_val)))


def agreement(ai_score: float, analyst_score: float) -> float:
    """Direction-aware agreement metric.

    The original used `min(aᵢ, nᵢ) ≥ τs` which fails to detect *directional* disagreement.

    Corrected:
        agreement(aᵢ, nᵢ) = 1 - |aᵢ - nᵢ| / 2

    Args:
        ai_score: AI assessment score in [-1, 1]
        analyst_score: Analyst assessment score in [-1, 1]

    Returns:
        Agreement score in [0, 1], where 1 is perfect agreement
    """
    return 1.0 - abs(ai_score - analyst_score) / 2.0


def fused_score(
    ai_score: float,
    ai_confidence: float,
    analyst_score: float,
    analyst_confidence: float,
    biometric_confidence: float = 1.0,
) -> tuple[float, float, float]:
    """Confidence-weighted score fusion with biometric adjustment.

    From claude.md (corrected):
        adjusted_confidence = cᵢ_an · (0.5 + 0.5 · bᵢ.confidence_implicit)
        fused_score = (cᵢ_ai · aᵢ + adjusted_confidence · nᵢ) / (cᵢ_ai + adjusted_confidence)

    Args:
        ai_score: AI assessment score in [-1, 1]
        ai_confidence: AI model confidence in [0, 1]
        analyst_score: Analyst assessment score in [-1, 1]
        analyst_confidence: Analyst explicit confidence in [0, 1]
        biometric_confidence: Implicit confidence from biometrics in [0, 1]

    Returns:
        Tuple of (fused_score, ai_contribution, analyst_contribution)
    """
    # Adjust analyst confidence based on biometric implicit confidence
    adjusted_analyst_confidence = analyst_confidence * (0.5 + 0.5 * biometric_confidence)

    total_confidence = ai_confidence + adjusted_analyst_confidence

    if total_confidence == 0:
        # Edge case: no confidence from either source
        return 0.0, 0.5, 0.5

    # Weighted average
    score = (ai_confidence * ai_score + adjusted_analyst_confidence * analyst_score) / total_confidence

    # Contribution ratios
    ai_contribution = ai_confidence / total_confidence
    analyst_contribution = adjusted_analyst_confidence / total_confidence

    return score, ai_contribution, analyst_contribution


def compute_implicit_confidence(
    p300_amplitude: float,
    alpha_power: float,
    theta_power: float,
    ern_detected: bool,
    weights: dict[str, float] | None = None,
    p300_baseline: float = 5.0,
    p300_max: float = 20.0,
) -> float:
    """Compute implicit confidence from biometric signals.

    confidence_implicit = sigmoid(
      w₁ · normalize(p300_amplitude) +
      w₂ · normalize(alpha_power) -
      w₃ · normalize(theta_power) -
      w₄ · ern_detected
    )

    Args:
        p300_amplitude: P300 amplitude in microvolts
        alpha_power: Normalized alpha band power [0, 1]
        theta_power: Normalized theta band power [0, 1]
        ern_detected: Whether error-related negativity was detected
        weights: Optional custom weights dict with keys w1, w2, w3, w4
        p300_baseline: Baseline P300 amplitude for normalization
        p300_max: Maximum P300 amplitude for normalization

    Returns:
        Implicit confidence in [0, 1]
    """
    if weights is None:
        weights = {"w1": 0.4, "w2": 0.3, "w3": 0.2, "w4": 0.3}

    # Normalize P300 amplitude
    normalized_p300 = normalize(p300_amplitude, p300_baseline, p300_max)

    # Compute weighted sum
    weighted_sum = (
        weights["w1"] * normalized_p300
        + weights["w2"] * alpha_power
        - weights["w3"] * theta_power
        - weights["w4"] * (1.0 if ern_detected else 0.0)
    )

    # Apply sigmoid
    return sigmoid(weighted_sum, k=4.0, x0=0.3)


def categorize_decision(
    agreement_score: float,
    requires_review: bool,
    high_threshold: float = 0.8,
    moderate_threshold: float = 0.5,
) -> "DecisionCategory":
    """Categorize a fused decision based on agreement and review status.

    Category := {
      HIGH_CONFIDENCE_ALIGNED    if fd.agreement > 0.8 AND NOT fd.requires_review,
      MODERATE_CONFIDENCE        if fd.agreement ∈ [0.5, 0.8] AND NOT fd.requires_review,
      DIVERGENT_NEEDS_REVIEW     if fd.requires_review,
      LOW_CONFIDENCE             if fd.agreement < 0.5
    }

    Args:
        agreement_score: Agreement between AI and analyst [0, 1]
        requires_review: Whether review is required (divergence or ERN)
        high_threshold: Threshold for high confidence (default 0.8)
        moderate_threshold: Threshold for moderate confidence (default 0.5)

    Returns:
        DecisionCategory enum value
    """
    # Import here to avoid circular dependency
    from sid_schemas.decisions import DecisionCategory

    if requires_review:
        return DecisionCategory.DIVERGENT_NEEDS_REVIEW

    if agreement_score > high_threshold:
        return DecisionCategory.HIGH_CONFIDENCE_ALIGNED

    if agreement_score >= moderate_threshold:
        return DecisionCategory.MODERATE_CONFIDENCE

    return DecisionCategory.LOW_CONFIDENCE


def compute_divergence(ai_score: float, analyst_score: float) -> float:
    """Compute divergence between AI and analyst scores.

    divergence = |aᵢ - nᵢ|

    Args:
        ai_score: AI assessment score in [-1, 1]
        analyst_score: Analyst assessment score in [-1, 1]

    Returns:
        Divergence in [0, 2]
    """
    return abs(ai_score - analyst_score)


def should_require_review(
    divergence: float,
    ern_detected: bool,
    divergence_threshold: float = 0.3,
) -> bool:
    """Determine if a decision requires review.

    requires_review = divergence > δ OR ern_detected
    where δ = 0.3 (default)

    Args:
        divergence: Divergence between AI and analyst scores
        ern_detected: Whether ERN (error signal) was detected
        divergence_threshold: Threshold for flagging divergence

    Returns:
        True if review is required
    """
    return divergence > divergence_threshold or ern_detected
