"""Main entry point for the Preprocessing service."""

import asyncio
import signal
import sys
import uuid

from sid_common.config import KafkaConfig, get_settings
from sid_common.kafka_utils import KafkaConsumerClient, KafkaProducerClient
from sid_common.logging import setup_logging, get_logger
from sid_schemas import DataPoint, DataPointIngested, DataPointProcessed, ProcessedDataPoint
from sid_schemas.events import parse_event

from preprocessing.pipeline import PreprocessingPipeline

logger = get_logger("main")


class PreprocessingService:
    """Main preprocessing service orchestrator."""

    def __init__(self):
        self.settings = get_settings()
        self.kafka_config = KafkaConfig()
        self.consumer: KafkaConsumerClient | None = None
        self.producer: KafkaProducerClient | None = None
        self.pipeline: PreprocessingPipeline | None = None
        self.running = False

    async def start(self) -> None:
        """Start the preprocessing service."""
        logger.info("starting_preprocessing_service")

        # Initialize pipeline
        self.pipeline = PreprocessingPipeline()
        await self.pipeline.initialize()

        # Initialize Kafka consumer
        self.consumer = KafkaConsumerClient(
            topics=[self.kafka_config.topic_data_ingested],
            group_id="sid-preprocessing",
            config=self.kafka_config,
        )
        await self.consumer.start()

        # Initialize Kafka producer
        self.producer = KafkaProducerClient(self.kafka_config)
        await self.producer.start()

        self.running = True
        logger.info("preprocessing_service_started")

    async def stop(self) -> None:
        """Stop the preprocessing service."""
        logger.info("stopping_preprocessing_service")
        self.running = False

        if self.consumer:
            await self.consumer.stop()
        if self.producer:
            await self.producer.stop()

        logger.info("preprocessing_service_stopped")

    async def process_message(self, message: dict) -> None:
        """Process a single message from Kafka.

        Args:
            message: Raw message from Kafka
        """
        try:
            # Parse the event
            event = parse_event(message)

            if not isinstance(event, DataPointIngested):
                logger.warning("unexpected_event_type", event_type=event.event_type)
                return

            data_point = event.data_point

            # Run preprocessing pipeline
            processed = await self.pipeline.process(data_point)

            if processed is None:
                logger.info(
                    "data_point_filtered",
                    data_point_id=data_point.id,
                    reason="duplicate_or_invalid",
                )
                return

            # Create processed event
            processed_event = DataPointProcessed(
                event_id=str(uuid.uuid4()),
                source_service="preprocessing",
                correlation_id=event.correlation_id,
                processed_data_point=processed,
            )

            # Publish to Kafka
            await self.producer.send(
                topic=self.kafka_config.topic_data_processed,
                value=processed_event,
                key=processed.id,
            )

            logger.info(
                "data_point_processed",
                data_point_id=processed.id,
                entities_count=len(processed.entities),
                word_count=processed.word_count,
            )

        except Exception as e:
            logger.exception("message_processing_error", error=str(e))

    async def run(self) -> None:
        """Run the preprocessing service main loop."""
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
    setup_logging(service_name="preprocessing", level="INFO", json_format=True)
    logger.info("initializing_preprocessing_service")

    service = PreprocessingService()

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
        logger.exception("preprocessing_service_error", error=str(e))
        sys.exit(1)


if __name__ == "__main__":
    asyncio.run(main())
