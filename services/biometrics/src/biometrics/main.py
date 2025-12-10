"""Main entry point for the Biometrics service."""

import asyncio
import signal
import sys
import uuid

from sid_common.config import KafkaConfig, OpenBCIConfig, get_settings
from sid_common.kafka_utils import KafkaProducerClient
from sid_common.logging import setup_logging, get_logger
from sid_schemas import BiometricUpdated

from biometrics.mock_provider import MockBiometricProvider, MockScenario
from biometrics.confidence import ConfidenceCalculator

logger = get_logger("main")


class BiometricsService:
    """Main biometrics service orchestrator."""

    def __init__(self):
        self.settings = get_settings()
        self.kafka_config = KafkaConfig()
        self.openbci_config = OpenBCIConfig()
        self.producer: KafkaProducerClient | None = None
        self.provider = None
        self.confidence_calculator = ConfidenceCalculator()
        self.running = False
        self.update_interval = 1.0  # seconds

    async def start(self) -> None:
        """Start the biometrics service."""
        logger.info(
            "starting_biometrics_service",
            mode=self.openbci_config.biometrics_mode,
        )

        # Initialize provider based on mode
        if self.openbci_config.biometrics_mode == "mock":
            scenario = MockScenario(self.openbci_config.biometrics_mock_scenario)
            self.provider = MockBiometricProvider(scenario=scenario)
            logger.info("using_mock_biometric_provider", scenario=scenario.value)
        else:
            # OpenBCI mode would be initialized here
            # from biometrics.stream import OpenBCIStream
            # self.provider = OpenBCIStream(self.openbci_config)
            logger.warning("openbci_mode_not_implemented", fallback="mock")
            self.provider = MockBiometricProvider()

        # Initialize Kafka producer
        self.producer = KafkaProducerClient(self.kafka_config)
        await self.producer.start()

        self.running = True
        logger.info("biometrics_service_started")

    async def stop(self) -> None:
        """Stop the biometrics service."""
        logger.info("stopping_biometrics_service")
        self.running = False

        if self.producer:
            await self.producer.stop()

        logger.info("biometrics_service_stopped")

    async def publish_state(self, analyst_id: str = "default-analyst") -> None:
        """Get current biometric state and publish to Kafka.

        Args:
            analyst_id: ID of the analyst being monitored
        """
        if not self.provider or not self.producer:
            return

        # Get current state from provider
        state = self.provider.get_current_state(analyst_id)

        # Create event
        event = BiometricUpdated(
            event_id=str(uuid.uuid4()),
            source_service="biometrics",
            biometric_state=state,
        )

        # Publish to Kafka
        await self.producer.send(
            topic=self.kafka_config.topic_biometric_updated,
            value=event,
            key=analyst_id,
        )

        logger.debug(
            "biometric_state_published",
            analyst_id=analyst_id,
            confidence_implicit=state.confidence_implicit,
            ern_detected=state.ern_detected,
        )

    async def run(self) -> None:
        """Run the biometrics service main loop."""
        await self.start()

        try:
            while self.running:
                # Publish current biometric state
                await self.publish_state()
                await asyncio.sleep(self.update_interval)

        except asyncio.CancelledError:
            logger.info("received_cancellation")
        finally:
            await self.stop()


async def main() -> None:
    """Main entry point."""
    # Setup logging
    setup_logging(service_name="biometrics", level="INFO", json_format=True)
    logger.info("initializing_biometrics_service")

    service = BiometricsService()

    # Handle shutdown signals
    loop = asyncio.get_event_loop()

    def shutdown_handler():
        logger.info("shutdown_signal_received")
        service.running = False

    for sig in (signal.SIGTERM, signal.SIGINT):
        loop.add_signal_handler(sig, shutdown_handler)

    try:
        await service.run()
    except Exception as e:
        logger.exception("biometrics_service_error", error=str(e))
        sys.exit(1)


if __name__ == "__main__":
    asyncio.run(main())
