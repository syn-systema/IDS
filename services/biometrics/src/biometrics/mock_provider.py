"""Mock biometric provider for development/testing.

Generates synthetic biometric states based on configurable scenarios.
"""

import random
import uuid
from datetime import datetime
from enum import Enum

from sid_common.math_utils import compute_implicit_confidence
from sid_common.logging import get_logger
from sid_schemas import BiometricState

logger = get_logger("mock_provider")


class MockScenario(str, Enum):
    """Predefined mock scenarios for testing."""

    RANDOM = "random"
    HIGH_CONFIDENCE = "high_confidence"
    LOW_CONFIDENCE = "low_confidence"
    ERROR_DETECTED = "error_detected"
    FLUCTUATING = "fluctuating"


class MockBiometricProvider:
    """Mock provider that generates synthetic biometric data.

    Supports different scenarios for testing various system behaviors.
    """

    def __init__(
        self,
        scenario: MockScenario = MockScenario.RANDOM,
        session_id: str | None = None,
    ):
        """Initialize mock provider.

        Args:
            scenario: Scenario to use for generating data
            session_id: Optional fixed session ID
        """
        self.scenario = scenario
        self.session_id = session_id or str(uuid.uuid4())
        self.tick = 0

        logger.info("mock_provider_initialized", scenario=scenario.value)

    def get_current_state(self, analyst_id: str) -> BiometricState:
        """Get current biometric state.

        Args:
            analyst_id: Analyst identifier

        Returns:
            BiometricState with mock data
        """
        self.tick += 1

        if self.scenario == MockScenario.HIGH_CONFIDENCE:
            return self._high_confidence_state(analyst_id)
        elif self.scenario == MockScenario.LOW_CONFIDENCE:
            return self._low_confidence_state(analyst_id)
        elif self.scenario == MockScenario.ERROR_DETECTED:
            return self._error_detected_state(analyst_id)
        elif self.scenario == MockScenario.FLUCTUATING:
            return self._fluctuating_state(analyst_id)
        else:
            return self._random_state(analyst_id)

    def _high_confidence_state(self, analyst_id: str) -> BiometricState:
        """Generate high-confidence biometric state."""
        p300 = random.gauss(12.0, 1.0)
        alpha = random.gauss(0.7, 0.05)
        theta = random.gauss(0.2, 0.03)

        return BiometricState(
            session_id=self.session_id,
            analyst_id=analyst_id,
            timestamp=datetime.utcnow(),
            p300_amplitude=round(p300, 2),
            alpha_power=round(max(0, min(1, alpha)), 3),
            theta_power=round(max(0, min(1, theta)), 3),
            ern_detected=False,
            confidence_implicit=round(
                compute_implicit_confidence(p300, alpha, theta, False), 3
            ),
            signal_quality=random.uniform(0.9, 1.0),
            artifact_ratio=random.uniform(0.0, 0.05),
        )

    def _low_confidence_state(self, analyst_id: str) -> BiometricState:
        """Generate low-confidence biometric state."""
        p300 = random.gauss(4.0, 1.0)
        alpha = random.gauss(0.3, 0.05)
        theta = random.gauss(0.6, 0.05)

        return BiometricState(
            session_id=self.session_id,
            analyst_id=analyst_id,
            timestamp=datetime.utcnow(),
            p300_amplitude=round(max(0, p300), 2),
            alpha_power=round(max(0, min(1, alpha)), 3),
            theta_power=round(max(0, min(1, theta)), 3),
            ern_detected=False,
            confidence_implicit=round(
                compute_implicit_confidence(p300, alpha, theta, False), 3
            ),
            signal_quality=random.uniform(0.7, 0.9),
            artifact_ratio=random.uniform(0.1, 0.2),
        )

    def _error_detected_state(self, analyst_id: str) -> BiometricState:
        """Generate state with ERN (error) detected."""
        p300 = random.gauss(5.0, 1.5)
        alpha = random.gauss(0.35, 0.05)
        theta = random.gauss(0.55, 0.05)

        return BiometricState(
            session_id=self.session_id,
            analyst_id=analyst_id,
            timestamp=datetime.utcnow(),
            p300_amplitude=round(max(0, p300), 2),
            alpha_power=round(max(0, min(1, alpha)), 3),
            theta_power=round(max(0, min(1, theta)), 3),
            ern_detected=True,
            confidence_implicit=round(
                compute_implicit_confidence(p300, alpha, theta, True), 3
            ),
            signal_quality=random.uniform(0.8, 0.95),
            artifact_ratio=random.uniform(0.05, 0.1),
        )

    def _fluctuating_state(self, analyst_id: str) -> BiometricState:
        """Generate fluctuating state that varies over time."""
        import math

        # Use tick to create sinusoidal variations
        phase = self.tick * 0.1

        p300 = 8.0 + 4.0 * math.sin(phase)
        alpha = 0.5 + 0.2 * math.sin(phase * 0.7)
        theta = 0.4 - 0.15 * math.sin(phase * 0.5)

        # Occasionally detect ERN
        ern = random.random() < 0.1

        return BiometricState(
            session_id=self.session_id,
            analyst_id=analyst_id,
            timestamp=datetime.utcnow(),
            p300_amplitude=round(max(0, p300), 2),
            alpha_power=round(max(0, min(1, alpha)), 3),
            theta_power=round(max(0, min(1, theta)), 3),
            ern_detected=ern,
            confidence_implicit=round(
                compute_implicit_confidence(p300, alpha, theta, ern), 3
            ),
            signal_quality=random.uniform(0.85, 0.98),
            artifact_ratio=random.uniform(0.02, 0.08),
        )

    def _random_state(self, analyst_id: str) -> BiometricState:
        """Generate random biometric state."""
        p300 = random.uniform(3.0, 15.0)
        alpha = random.uniform(0.2, 0.8)
        theta = random.uniform(0.1, 0.6)
        ern = random.random() < 0.1  # 10% chance

        return BiometricState(
            session_id=self.session_id,
            analyst_id=analyst_id,
            timestamp=datetime.utcnow(),
            p300_amplitude=round(p300, 2),
            alpha_power=round(alpha, 3),
            theta_power=round(theta, 3),
            ern_detected=ern,
            confidence_implicit=round(
                compute_implicit_confidence(p300, alpha, theta, ern), 3
            ),
            signal_quality=random.uniform(0.7, 1.0),
            artifact_ratio=random.uniform(0.0, 0.15),
        )

    def set_scenario(self, scenario: MockScenario) -> None:
        """Change the mock scenario.

        Args:
            scenario: New scenario to use
        """
        self.scenario = scenario
        logger.info("mock_scenario_changed", scenario=scenario.value)
