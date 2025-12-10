"""Main entry point for the AI Scoring service."""

import asyncio
import signal
import sys
import uuid

from sid_common.config import KafkaConfig, get_settings
from sid_common.kafka_utils import KafkaConsumerClient, KafkaProducerClient
from sid_common.logging import setup_logging, get_logger
from sid_schemas import TruthValidated, AIScored, AIScore
from sid_schemas.events import parse_event

from ai_scoring.scorer import AIScorer

logger = get_logger("main")


class AIScoringService:
    """Main AI scoring service orchestrator."""

    def __init__(self):
        self.settings = get_settings()
        self.kafka_config = KafkaConfig()
        self.consumer: KafkaConsumerClient | None = None
        self.producer: KafkaProducerClient | None = None
        self.scorer: AIScorer | None = None
        self.running = False

    async def start(self) -> None:
        """Start the AI scoring service."""
        logger.info("starting_ai_scoring_service")

        # Initialize scorer
        self.scorer = AIScorer()
        await self.scorer.initialize()

        # Initialize Kafka consumer
        self.consumer = KafkaConsumerClient(
            topics=[self.kafka_config.topic_truth_validated],
            group_id="sid-ai-scoring",
            config=self.kafka_config,
        )
        await self.consumer.start()

        # Initialize Kafka producer
        self.producer = KafkaProducerClient(self.kafka_config)
        await self.producer.start()

        self.running = True
        logger.info("ai_scoring_service_started")

    async def stop(self) -> None:
        """Stop the AI scoring service."""
        logger.info("stopping_ai_scoring_service")
        self.running = False

        if self.consumer:
            await self.consumer.stop()
        if self.producer:
            await self.producer.stop()

        logger.info("ai_scoring_service_stopped")

    async def process_message(self, message: dict) -> None:
        """Process a single message from Kafka.

        Args:
            message: Raw message from Kafka
        """
        try:
            # Parse the event
            event = parse_event(message)

            if not isinstance(event, TruthValidated):
                logger.warning("unexpected_event_type", event_type=event.event_type)
                return

            data_point_id = event.data_point_id
            truth_score = event.truth_score

            # Only score if truth validation passed
            if not truth_score.passes_threshold:
                logger.info(
                    "skipping_ai_scoring",
                    data_point_id=data_point_id,
                    reason="truth_threshold_not_met",
                    truth_score=truth_score.score,
                )
                return

            # Run AI scoring
            # Note: In a full implementation, we'd fetch the processed data point
            # For now, we use a default hypothesis
            ai_score = await self.scorer.score(
                data_point_id=data_point_id,
                content="",  # Would be fetched from storage
                hypothesis=None,  # Default hypothesis
            )

            # Create AI scored event
            scored_event = AIScored(
                event_id=str(uuid.uuid4()),
                source_service="ai_scoring",
                correlation_id=event.correlation_id,
                ai_score=ai_score,
            )

            # Publish to Kafka
            await self.producer.send(
                topic=self.kafka_config.topic_ai_scored,
                value=scored_event,
                key=data_point_id,
            )

            logger.info(
                "ai_score_computed",
                data_point_id=data_point_id,
                score=ai_score.score,
                confidence=ai_score.confidence,
            )

        except Exception as e:
            logger.exception("message_processing_error", error=str(e))

    async def run(self) -> None:
        """Run the AI scoring service main loop."""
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
    setup_logging(service_name="ai_scoring", level="INFO", json_format=True)
    logger.info("initializing_ai_scoring_service")

    service = AIScoringService()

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
        logger.exception("ai_scoring_service_error", error=str(e))
        sys.exit(1)


if __name__ == "__main__":
    asyncio.run(main())
