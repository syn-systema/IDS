"""OpenBCI stream interface using BrainFlow.

Provides abstraction over BrainFlow for EEG data acquisition.
Ready for integration with real OpenBCI hardware.
"""

import numpy as np
from datetime import datetime
from typing import Iterator
import uuid

from sid_common.config import OpenBCIConfig
from sid_common.logging import get_logger
from sid_schemas import BiometricState

from biometrics.confidence import ConfidenceCalculator

logger = get_logger("stream")

# BrainFlow board IDs
SYNTHETIC_BOARD = -1
CYTON_BOARD = 0
CYTON_DAISY_BOARD = 2
PLAYBACK_BOARD = -3


class OpenBCIStream:
    """OpenBCI EEG stream using BrainFlow.

    Supports:
    - SYNTHETIC_BOARD for development/testing
    - CYTON_BOARD for real hardware
    - CYTON_DAISY_BOARD for 16-channel hardware
    """

    def __init__(self, config: OpenBCIConfig):
        """Initialize OpenBCI stream.

        Args:
            config: OpenBCI configuration
        """
        self.config = config
        self.board = None
        self.session_id = str(uuid.uuid4())
        self.confidence_calculator = ConfidenceCalculator()
        self.running = False

        # Channel indices (will be set based on board type)
        self.eeg_channels = []
        self.sampling_rate = config.openbci_sampling_rate

    async def initialize(self) -> None:
        """Initialize BrainFlow board."""
        try:
            from brainflow.board_shim import BoardShim, BrainFlowInputParams

            # Configure board parameters
            params = BrainFlowInputParams()

            if self.config.openbci_serial_port:
                params.serial_port = self.config.openbci_serial_port

            board_id = self.config.brainflow_board_id

            # Create board
            self.board = BoardShim(board_id, params)
            self.board.prepare_session()

            # Get channel info
            self.eeg_channels = BoardShim.get_eeg_channels(board_id)
            self.sampling_rate = BoardShim.get_sampling_rate(board_id)

            logger.info(
                "brainflow_initialized",
                board_id=board_id,
                channels=len(self.eeg_channels),
                sampling_rate=self.sampling_rate,
            )

        except ImportError:
            logger.error("brainflow_not_installed")
            raise RuntimeError("BrainFlow not installed. Install with: pip install brainflow")
        except Exception as e:
            logger.error("brainflow_init_failed", error=str(e))
            raise

    async def start_stream(self) -> None:
        """Start data streaming from the board."""
        if self.board is None:
            raise RuntimeError("Board not initialized")

        self.board.start_stream()
        self.running = True
        logger.info("eeg_stream_started")

    async def stop_stream(self) -> None:
        """Stop data streaming."""
        self.running = False
        if self.board:
            self.board.stop_stream()
            self.board.release_session()
        logger.info("eeg_stream_stopped")

    def get_current_data(self, samples: int = 250) -> np.ndarray | None:
        """Get current EEG data buffer.

        Args:
            samples: Number of samples to retrieve

        Returns:
            EEG data array (channels x samples) or None
        """
        if self.board is None or not self.running:
            return None

        data = self.board.get_board_data(samples)
        if data.size == 0:
            return None

        # Extract EEG channels only
        eeg_data = data[self.eeg_channels, :]
        return eeg_data

    def get_current_state(self, analyst_id: str) -> BiometricState:
        """Get current biometric state from EEG data.

        Args:
            analyst_id: Analyst identifier

        Returns:
            BiometricState computed from current EEG
        """
        # Get recent data (1 second)
        data = self.get_current_data(self.sampling_rate)

        if data is None or data.size == 0:
            # Return neutral state if no data
            return BiometricState(
                session_id=self.session_id,
                analyst_id=analyst_id,
                timestamp=datetime.utcnow(),
                p300_amplitude=5.0,
                alpha_power=0.5,
                theta_power=0.4,
                ern_detected=False,
                confidence_implicit=0.5,
                signal_quality=0.0,
            )

        # Compute metrics from EEG data
        p300 = self._compute_p300_amplitude(data)
        alpha = self._compute_band_power(data, 8, 12)  # Alpha: 8-12 Hz
        theta = self._compute_band_power(data, 4, 8)  # Theta: 4-8 Hz
        ern = self._detect_ern(data)
        quality = self._compute_signal_quality(data)

        # Compute implicit confidence
        confidence = self.confidence_calculator.calculate(p300, alpha, theta, ern)

        return BiometricState(
            session_id=self.session_id,
            analyst_id=analyst_id,
            timestamp=datetime.utcnow(),
            p300_amplitude=round(p300, 2),
            alpha_power=round(alpha, 3),
            theta_power=round(theta, 3),
            ern_detected=ern,
            confidence_implicit=round(confidence, 3),
            signal_quality=round(quality, 3),
        )

    def _compute_p300_amplitude(self, data: np.ndarray) -> float:
        """Compute P300 amplitude from Pz channel.

        Simplified version - production would use proper P300 detection
        with stimulus-locked averaging.
        """
        # Use channel closest to Pz (typically channel 4 or 5)
        pz_idx = min(4, len(self.eeg_channels) - 1)
        pz_data = data[pz_idx, :]

        # Look for positive peak in P300 window (200-400ms)
        # Without stimulus timing, use max of recent data
        return float(np.max(np.abs(pz_data)))

    def _compute_band_power(
        self,
        data: np.ndarray,
        low_freq: float,
        high_freq: float,
    ) -> float:
        """Compute normalized power in frequency band.

        Args:
            data: EEG data
            low_freq: Lower frequency bound
            high_freq: Upper frequency bound

        Returns:
            Normalized band power [0, 1]
        """
        from scipy import signal

        # Average across channels
        avg_data = np.mean(data, axis=0)

        # Compute power spectral density
        freqs, psd = signal.welch(avg_data, fs=self.sampling_rate, nperseg=128)

        # Find band indices
        band_mask = (freqs >= low_freq) & (freqs <= high_freq)
        total_mask = (freqs >= 1) & (freqs <= 50)

        # Compute relative power
        band_power = np.sum(psd[band_mask])
        total_power = np.sum(psd[total_mask])

        if total_power == 0:
            return 0.5

        return float(band_power / total_power)

    def _detect_ern(self, data: np.ndarray) -> bool:
        """Detect Error-Related Negativity.

        Simplified version - production would use response-locked averaging.
        """
        # Use frontal channel (FCz area)
        fcz_idx = min(1, len(self.eeg_channels) - 1)
        fcz_data = data[fcz_idx, :]

        # Look for negative deflection
        min_val = np.min(fcz_data)

        # ERN threshold (simplified)
        return min_val < -10.0  # microvolts

    def _compute_signal_quality(self, data: np.ndarray) -> float:
        """Compute overall signal quality metric."""
        # Check for flatline or excessive noise
        std = np.std(data)
        mean_abs = np.mean(np.abs(data))

        # Good signal: moderate variance, not flatline, not clipped
        if std < 1.0:  # Flatline
            return 0.2
        if std > 100:  # Excessive noise
            return 0.3
        if mean_abs > 500:  # Possibly clipped
            return 0.4

        return min(1.0, std / 20.0)
