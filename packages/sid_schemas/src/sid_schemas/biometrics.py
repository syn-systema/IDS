"""Biometric schemas for S(ID) system.

S(BIO): EEGStream → BiometricState
BiometricState := {
  p300_amplitude: Float,      # Decision confidence proxy
  alpha_power: Float,         # Attention/engagement
  theta_power: Float,         # Cognitive load
  ern_detected: Boolean,      # Error awareness signal
  confidence_implicit: [0,1]  # Computed from above
}
"""

from datetime import datetime

from pydantic import BaseModel, Field


class BiometricState(BaseModel):
    """Real-time biometric state derived from EEG signals.

    confidence_implicit = sigmoid(
      w₁ · normalize(p300_amplitude) +
      w₂ · normalize(alpha_power) -
      w₃ · normalize(theta_power) -
      w₄ · ern_detected
    )
    """

    session_id: str = Field(description="Biometric recording session ID")
    analyst_id: str = Field(description="Analyst being monitored")
    timestamp: datetime = Field(default_factory=datetime.utcnow)

    # EEG-derived metrics
    p300_amplitude: float = Field(
        description="P300 amplitude in microvolts (decision confidence proxy)"
    )
    alpha_power: float = Field(
        ge=0.0, le=1.0, description="Normalized alpha band power (8-12 Hz, attention)"
    )
    theta_power: float = Field(
        ge=0.0, le=1.0, description="Normalized theta band power (4-8 Hz, cognitive load)"
    )
    ern_detected: bool = Field(
        description="Error-Related Negativity detected (error awareness signal)"
    )

    # Computed metrics
    confidence_implicit: float = Field(
        ge=0.0, le=1.0, description="Computed implicit confidence from biometrics"
    )

    # Quality metrics
    signal_quality: float = Field(
        default=1.0, ge=0.0, le=1.0, description="Overall signal quality"
    )
    artifact_ratio: float = Field(
        default=0.0, ge=0.0, le=1.0, description="Ratio of artifacted samples"
    )

    # Reference for audit
    raw_data_reference: str | None = Field(
        default=None, description="Reference to raw EEG data for audit"
    )

    class Config:
        json_schema_extra = {
            "example": {
                "session_id": "bio-session-789",
                "analyst_id": "analyst-001",
                "timestamp": "2024-01-15T10:50:00Z",
                "p300_amplitude": 8.5,
                "alpha_power": 0.65,
                "theta_power": 0.30,
                "ern_detected": False,
                "confidence_implicit": 0.78,
                "signal_quality": 0.92,
                "artifact_ratio": 0.05,
                "raw_data_reference": "s3://sid-eeg-data/session-789/chunk-42",
            }
        }


class BiometricCalibration(BaseModel):
    """Calibration data for an individual analyst.

    Before operational use, each analyst must complete calibration:
    1. Baseline Recording (5 minutes)
    2. P300 Calibration (10 minutes)
    3. ERN Calibration (10 minutes)
    4. Confidence Mapping (15 minutes)
    """

    analyst_id: str
    calibrated_at: datetime

    # Baseline measurements
    p300_baseline: float = Field(description="Baseline P300 amplitude (microvolts)")
    p300_std: float = Field(description="P300 amplitude standard deviation")
    alpha_baseline: float = Field(description="Baseline alpha power (normalized)")
    theta_baseline: float = Field(description="Baseline theta power (normalized)")

    # Thresholds
    ern_threshold: float = Field(
        description="ERN detection threshold (microvolts, typically -5 to -15)"
    )
    confidence_threshold_low: float = Field(
        default=0.3, description="Below this = low confidence"
    )
    confidence_threshold_high: float = Field(
        default=0.7, description="Above this = high confidence"
    )

    # Sigmoid mapping parameters for confidence calculation
    sigmoid_weights: dict[str, float] = Field(
        description="Weights for confidence calculation: w1 (p300), w2 (alpha), w3 (theta), w4 (ern)"
    )
    sigmoid_k: float = Field(default=1.0, description="Sigmoid steepness parameter")
    sigmoid_x0: float = Field(default=0.0, description="Sigmoid midpoint")

    # Calibration quality
    calibration_quality: float = Field(
        ge=0.0, le=1.0, description="Quality score of calibration session"
    )
    needs_recalibration: bool = Field(
        default=False, description="Whether recalibration is recommended"
    )

    class Config:
        json_schema_extra = {
            "example": {
                "analyst_id": "analyst-001",
                "calibrated_at": "2024-01-10T09:00:00Z",
                "p300_baseline": 5.0,
                "p300_std": 2.0,
                "alpha_baseline": 0.5,
                "theta_baseline": 0.3,
                "ern_threshold": -8.0,
                "confidence_threshold_low": 0.3,
                "confidence_threshold_high": 0.7,
                "sigmoid_weights": {"w1": 0.4, "w2": 0.3, "w3": 0.2, "w4": 0.1},
                "sigmoid_k": 1.2,
                "sigmoid_x0": 0.0,
                "calibration_quality": 0.88,
                "needs_recalibration": False,
            }
        }
