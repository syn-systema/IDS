"""Main entry point for the Ingestion service."""

import asyncio
import signal
import sys
from datetime import datetime
from typing import NoReturn
import uuid

from sid_common.config import KafkaConfig, get_settings
from sid_common.kafka_utils import KafkaProducerClient
from sid_common.logging import setup_logging, get_logger
from sid_schemas import DataPoint, DataPointIngested, Metadata, CollectionMethod

from ingestion.adapters.file import FileAdapter
from ingestion.adapters.api import APIAdapter

logger = get_logger("main")


class IngestionService:
    """Main ingestion service orchestrator."""

    def __init__(self):
        self.settings = get_settings()
        self.kafka_config = KafkaConfig()
        self.producer: KafkaProducerClient | None = None
        self.running = False
        self.adapters = []

    async def start(self) -> None:
        """Start the ingestion service."""
        logger.info("starting_ingestion_service")

        # Initialize Kafka producer
        self.producer = KafkaProducerClient(self.kafka_config)
        await self.producer.start()

        # Initialize adapters
        self.adapters = [
            FileAdapter(watch_dir="/data/ingest"),
            APIAdapter(port=8080),
        ]

        self.running = True
        logger.info("ingestion_service_started")

    async def stop(self) -> None:
        """Stop the ingestion service."""
        logger.info("stopping_ingestion_service")
        self.running = False

        # Stop adapters
        for adapter in self.adapters:
            await adapter.stop()

        # Stop producer
        if self.producer:
            await self.producer.stop()

        logger.info("ingestion_service_stopped")

    async def ingest(self, data_point: DataPoint) -> None:
        """Ingest a data point into the system.

        Args:
            data_point: The data point to ingest
        """
        if not self.producer:
            raise RuntimeError("Producer not initialized")

        # Create ingestion event
        event = DataPointIngested(
            event_id=str(uuid.uuid4()),
            source_service="ingestion",
            correlation_id=data_point.id,
            data_point=data_point,
        )

        # Publish to Kafka
        await self.producer.send(
            topic=self.kafka_config.topic_data_ingested,
            value=event,
            key=data_point.id,
        )

        logger.info(
            "data_point_ingested",
            data_point_id=data_point.id,
            source=data_point.source,
        )

    async def run(self) -> NoReturn:
        """Run the ingestion service main loop."""
        await self.start()

        try:
            # Start all adapters
            adapter_tasks = []
            for adapter in self.adapters:
                task = asyncio.create_task(
                    adapter.run(callback=self.ingest)
                )
                adapter_tasks.append(task)

            # Wait for shutdown signal
            while self.running:
                await asyncio.sleep(1)

        except asyncio.CancelledError:
            logger.info("received_cancellation")
        finally:
            # Cancel adapter tasks
            for task in adapter_tasks:
                task.cancel()

            await self.stop()


async def main() -> None:
    """Main entry point."""
    # Setup logging
    setup_logging(service_name="ingestion", level="INFO", json_format=True)
    logger.info("initializing_ingestion_service")

    service = IngestionService()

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
        logger.exception("ingestion_service_error", error=str(e))
        sys.exit(1)


if __name__ == "__main__":
    asyncio.run(main())
