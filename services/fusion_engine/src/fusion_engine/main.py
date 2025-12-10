"""Main entry point for the Fusion Engine service."""

import asyncio
import signal
import sys
import uuid
from datetime import datetime

from sid_common.config import KafkaConfig, ThresholdConfig, get_settings
from sid_common.kafka_utils import KafkaConsumerClient, KafkaProducerClient
from sid_common.logging import setup_logging, get_logger
from sid_schemas import (
    AIScored, AnalystScored, BiometricUpdated, DecisionFused,
    AIScore, AnalystScore, BiometricState, FusedDecision, DecisionTrace
)
from sid_schemas.events import parse_event

from fusion_engine.fusion import FusionEngine
from fusion_engine.state_manager import StateManager

logger = get_logger("main")


class FusionEngineService:
    """Main fusion engine service orchestrator.

    Consumes AI scores, analyst scores, and biometric updates
    to produce fused decisions.
    """

    def __init__(self):
        self.settings = get_settings()
        self.kafka_config = KafkaConfig()
        self.thresholds = ThresholdConfig()
        self.consumer: KafkaConsumerClient | None = None
        self.producer: KafkaProducerClient | None = None
        self.fusion_engine: FusionEngine | None = None
        self.state_manager: StateManager | None = None
        self.running = False

    async def start(self) -> None:
        """Start the fusion engine service."""
        logger.info("starting_fusion_engine_service")

        # Initialize fusion engine
        self.fusion_engine = FusionEngine(
            divergence_threshold=self.thresholds.divergence_threshold,
            high_agreement_threshold=self.thresholds.high_agreement_threshold,
            moderate_agreement_threshold=self.thresholds.moderate_agreement_threshold,
        )

        # Initialize state manager
        self.state_manager = StateManager()

        # Initialize Kafka consumer for multiple topics
        topics = [
            self.kafka_config.topic_ai_scored,
            self.kafka_config.topic_analyst_scored,
            self.kafka_config.topic_biometric_updated,
        ]
        self.consumer = KafkaConsumerClient(
            topics=topics,
            group_id="sid-fusion-engine",
            config=self.kafka_config,
        )
        await self.consumer.start()

        # Initialize Kafka producer
        self.producer = KafkaProducerClient(self.kafka_config)
        await self.producer.start()

        self.running = True
        logger.info("fusion_engine_service_started", topics=topics)

    async def stop(self) -> None:
        """Stop the fusion engine service."""
        logger.info("stopping_fusion_engine_service")
        self.running = False

        if self.consumer:
            await self.consumer.stop()
        if self.producer:
            await self.producer.stop()

        logger.info("fusion_engine_service_stopped")

    async def process_message(self, message: dict) -> None:
        """Process a single message from Kafka.

        Args:
            message: Raw message from Kafka
        """
        try:
            event = parse_event(message)

            if isinstance(event, AIScored):
                await self._handle_ai_score(event.ai_score)
            elif isinstance(event, AnalystScored):
                await self._handle_analyst_score(event.analyst_score)
            elif isinstance(event, BiometricUpdated):
                await self._handle_biometric_update(event.biometric_state)
            else:
                logger.warning("unexpected_event_type", event_type=event.event_type)

        except Exception as e:
            logger.exception("message_processing_error", error=str(e))

    async def _handle_ai_score(self, ai_score: AIScore) -> None:
        """Handle incoming AI score.

        Args:
            ai_score: AI score to process
        """
        data_point_id = ai_score.data_point_id

        # Store AI score
        self.state_manager.set_ai_score(data_point_id, ai_score)

        logger.debug("ai_score_received", data_point_id=data_point_id)

        # Try to fuse if we have all components
        await self._try_fuse(data_point_id)

    async def _handle_analyst_score(self, analyst_score: AnalystScore) -> None:
        """Handle incoming analyst score.

        Args:
            analyst_score: Analyst score to process
        """
        data_point_id = analyst_score.data_point_id

        # Store analyst score
        self.state_manager.set_analyst_score(data_point_id, analyst_score)

        logger.debug(
            "analyst_score_received",
            data_point_id=data_point_id,
            analyst_id=analyst_score.analyst_id,
        )

        # Try to fuse if we have all components
        await self._try_fuse(data_point_id)

    async def _handle_biometric_update(self, biometric_state: BiometricState) -> None:
        """Handle incoming biometric update.

        Args:
            biometric_state: Biometric state to process
        """
        analyst_id = biometric_state.analyst_id

        # Store latest biometric state for this analyst
        self.state_manager.set_biometric_state(analyst_id, biometric_state)

        logger.debug(
            "biometric_state_updated",
            analyst_id=analyst_id,
            confidence_implicit=biometric_state.confidence_implicit,
            ern_detected=biometric_state.ern_detected,
        )

    async def _try_fuse(self, data_point_id: str) -> None:
        """Attempt to fuse scores for a data point.

        Fusion requires:
        - AI score
        - Analyst score
        - Biometric state (optional, uses default if not available)

        Args:
            data_point_id: ID of the data point to fuse
        """
        # Get components
        ai_score = self.state_manager.get_ai_score(data_point_id)
        analyst_score = self.state_manager.get_analyst_score(data_point_id)

        if ai_score is None or analyst_score is None:
            # Not ready to fuse yet
            return

        # Get biometric state for the analyst
        biometric_state = self.state_manager.get_biometric_state(analyst_score.analyst_id)

        # If no biometric state, use default
        if biometric_state is None:
            biometric_state = BiometricState(
                session_id="default",
                analyst_id=analyst_score.analyst_id,
                timestamp=datetime.utcnow(),
                p300_amplitude=5.0,
                alpha_power=0.5,
                theta_power=0.4,
                ern_detected=False,
                confidence_implicit=0.7,  # Neutral default
            )

        # Perform fusion
        decision, trace = self.fusion_engine.fuse(
            ai_score=ai_score,
            analyst_score=analyst_score,
            biometric_state=biometric_state,
        )

        # Publish fused decision
        event = DecisionFused(
            event_id=str(uuid.uuid4()),
            source_service="fusion_engine",
            correlation_id=data_point_id,
            decision=decision,
            trace=trace,
        )

        await self.producer.send(
            topic=self.kafka_config.topic_decision_fused,
            value=event,
            key=data_point_id,
        )

        # Clean up state
        self.state_manager.clear_data_point(data_point_id)

        logger.info(
            "decision_fused",
            data_point_id=data_point_id,
            score=decision.score,
            category=decision.category.value,
            requires_review=decision.requires_review,
            divergence=decision.divergence,
        )

    async def run(self) -> None:
        """Run the fusion engine service main loop."""
        await self.start()

        try:
            async for message in self.consumer.consume():
                if not self.running:
                    break
                await self.process_message(message)

        except asyncio.CancelledError:
            logger.info("received_cancellation")
        finally:
            await self.stop()


async def main() -> None:
    """Main entry point."""
    # Setup logging
    setup_logging(service_name="fusion_engine", level="INFO", json_format=True)
    logger.info("initializing_fusion_engine_service")

    service = FusionEngineService()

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
        logger.exception("fusion_engine_service_error", error=str(e))
        sys.exit(1)


if __name__ == "__main__":
    asyncio.run(main())
