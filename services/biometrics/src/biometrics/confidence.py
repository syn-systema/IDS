"""Confidence calculation from biometric signals.

confidence_implicit = sigmoid(
  w₁ · normalize(p300_amplitude) +
  w₂ · normalize(alpha_power) -
  w₃ · normalize(theta_power) -
  w₄ · ern_detected
)
"""

from sid_common.math_utils import compute_implicit_confidence, sigmoid, normalize
from sid_common.logging import get_logger
from sid_schemas import BiometricCalibration

logger = get_logger("confidence")


class ConfidenceCalculator:
    """Calculate implicit confidence from biometric signals."""

    def __init__(
        self,
        calibration: BiometricCalibration | None = None,
    ):
        """Initialize confidence calculator.

        Args:
            calibration: Optional analyst-specific calibration
        """
        # Default weights
        self.weights = {
            "w1": 0.4,  # P300 (positive contributor)
            "w2": 0.3,  # Alpha (positive contributor)
            "w3": 0.2,  # Theta (negative contributor)
            "w4": 0.3,  # ERN (negative contributor)
        }

        # Default normalization parameters
        self.p300_baseline = 5.0
        self.p300_max = 20.0

        # Sigmoid parameters
        self.sigmoid_k = 4.0
        self.sigmoid_x0 = 0.3

        # Apply calibration if provided
        if calibration:
            self.apply_calibration(calibration)

    def apply_calibration(self, calibration: BiometricCalibration) -> None:
        """Apply analyst-specific calibration.

        Args:
            calibration: Calibration data for the analyst
        """
        self.weights = calibration.sigmoid_weights
        self.p300_baseline = calibration.p300_baseline
        self.sigmoid_k = calibration.sigmoid_k
        self.sigmoid_x0 = calibration.sigmoid_x0

        logger.info(
            "calibration_applied",
            analyst_id=calibration.analyst_id,
            p300_baseline=self.p300_baseline,
        )

    def calculate(
        self,
        p300_amplitude: float,
        alpha_power: float,
        theta_power: float,
        ern_detected: bool,
    ) -> float:
        """Calculate implicit confidence from biometric signals.

        Args:
            p300_amplitude: P300 amplitude in microvolts
            alpha_power: Normalized alpha band power [0, 1]
            theta_power: Normalized theta band power [0, 1]
            ern_detected: Whether ERN was detected

        Returns:
            Implicit confidence in [0, 1]
        """
        return compute_implicit_confidence(
            p300_amplitude=p300_amplitude,
            alpha_power=alpha_power,
            theta_power=theta_power,
            ern_detected=ern_detected,
            weights=self.weights,
            p300_baseline=self.p300_baseline,
            p300_max=self.p300_max,
        )

    def interpret_confidence(self, confidence: float) -> str:
        """Interpret confidence level.

        Args:
            confidence: Confidence value [0, 1]

        Returns:
            Human-readable interpretation
        """
        if confidence >= 0.7:
            return "high"
        elif confidence >= 0.4:
            return "moderate"
        else:
            return "low"
