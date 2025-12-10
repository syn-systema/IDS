"""Main entry point for the Truth Validation service."""

import asyncio
import signal
import sys
import uuid

from sid_common.config import KafkaConfig, get_settings
from sid_common.kafka_utils import KafkaConsumerClient, KafkaProducerClient
from sid_common.logging import setup_logging, get_logger
from sid_schemas import ProcessedDataPoint, DataPointProcessed, TruthValidated, TruthScore
from sid_schemas.events import parse_event

from truth_validation.validator import TruthValidator

logger = get_logger("main")


class TruthValidationService:
    """Main truth validation service orchestrator."""

    def __init__(self):
        self.settings = get_settings()
        self.kafka_config = KafkaConfig()
        self.consumer: KafkaConsumerClient | None = None
        self.producer: KafkaProducerClient | None = None
        self.validator: TruthValidator | None = None
        self.running = False

    async def start(self) -> None:
        """Start the truth validation service."""
        logger.info("starting_truth_validation_service")

        # Initialize validator
        self.validator = TruthValidator()
        await self.validator.initialize()

        # Initialize Kafka consumer
        self.consumer = KafkaConsumerClient(
            topics=[self.kafka_config.topic_data_processed],
            group_id="sid-truth-validation",
            config=self.kafka_config,
        )
        await self.consumer.start()

        # Initialize Kafka producer
        self.producer = KafkaProducerClient(self.kafka_config)
        await self.producer.start()

        self.running = True
        logger.info("truth_validation_service_started")

    async def stop(self) -> None:
        """Stop the truth validation service."""
        logger.info("stopping_truth_validation_service")
        self.running = False

        if self.validator:
            await self.validator.close()
        if self.consumer:
            await self.consumer.stop()
        if self.producer:
            await self.producer.stop()

        logger.info("truth_validation_service_stopped")

    async def process_message(self, message: dict) -> None:
        """Process a single message from Kafka.

        Args:
            message: Raw message from Kafka
        """
        try:
            # Parse the event
            event = parse_event(message)

            if not isinstance(event, DataPointProcessed):
                logger.warning("unexpected_event_type", event_type=event.event_type)
                return

            processed_dp = event.processed_data_point

            # Run truth validation
            truth_score = await self.validator.validate(processed_dp)

            # Create truth validated event
            validated_event = TruthValidated(
                event_id=str(uuid.uuid4()),
                source_service="truth_validation",
                correlation_id=event.correlation_id,
                truth_score=truth_score,
                data_point_id=processed_dp.id,
            )

            # Publish to Kafka
            await self.producer.send(
                topic=self.kafka_config.topic_truth_validated,
                value=validated_event,
                key=processed_dp.id,
            )

            logger.info(
                "truth_score_computed",
                data_point_id=processed_dp.id,
                score=truth_score.score,
                passes_threshold=truth_score.passes_threshold,
            )

        except Exception as e:
            logger.exception("message_processing_error", error=str(e))

    async def run(self) -> None:
        """Run the truth validation service main loop."""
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
    setup_logging(service_name="truth_validation", level="INFO", json_format=True)
    logger.info("initializing_truth_validation_service")

    service = TruthValidationService()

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
        logger.exception("truth_validation_service_error", error=str(e))
        sys.exit(1)


if __name__ == "__main__":
    asyncio.run(main())
