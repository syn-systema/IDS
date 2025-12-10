"""Kafka utilities for S(ID) system.

Provides async Kafka producer and consumer helpers.
"""

import asyncio
import json
from typing import Any, AsyncIterator, Callable, TypeVar

from aiokafka import AIOKafkaConsumer, AIOKafkaProducer
from pydantic import BaseModel

from sid_common.config import KafkaConfig
from sid_common.logging import get_logger

logger = get_logger("kafka")

T = TypeVar("T", bound=BaseModel)


class KafkaProducerClient:
    """Async Kafka producer wrapper."""

    def __init__(self, config: KafkaConfig | None = None):
        self.config = config or KafkaConfig()
        self._producer: AIOKafkaProducer | None = None

    async def start(self) -> None:
        """Start the Kafka producer."""
        self._producer = AIOKafkaProducer(
            bootstrap_servers=self.config.kafka_bootstrap_servers,
            value_serializer=lambda v: json.dumps(v).encode("utf-8"),
            key_serializer=lambda k: k.encode("utf-8") if k else None,
        )
        await self._producer.start()
        logger.info("kafka_producer_started", servers=self.config.kafka_bootstrap_servers)

    async def stop(self) -> None:
        """Stop the Kafka producer."""
        if self._producer:
            await self._producer.stop()
            logger.info("kafka_producer_stopped")

    async def send(
        self,
        topic: str,
        value: dict[str, Any] | BaseModel,
        key: str | None = None,
    ) -> None:
        """Send a message to a Kafka topic.

        Args:
            topic: Topic name
            value: Message value (dict or Pydantic model)
            key: Optional message key for partitioning
        """
        if self._producer is None:
            raise RuntimeError("Producer not started. Call start() first.")

        if isinstance(value, BaseModel):
            value = value.model_dump(mode="json")

        await self._producer.send_and_wait(topic, value=value, key=key)
        logger.debug("kafka_message_sent", topic=topic, key=key)

    async def __aenter__(self) -> "KafkaProducerClient":
        await self.start()
        return self

    async def __aexit__(self, *args: Any) -> None:
        await self.stop()


class KafkaConsumerClient:
    """Async Kafka consumer wrapper."""

    def __init__(
        self,
        topics: list[str],
        group_id: str,
        config: KafkaConfig | None = None,
    ):
        self.topics = topics
        self.group_id = group_id
        self.config = config or KafkaConfig()
        self._consumer: AIOKafkaConsumer | None = None

    async def start(self) -> None:
        """Start the Kafka consumer."""
        self._consumer = AIOKafkaConsumer(
            *self.topics,
            bootstrap_servers=self.config.kafka_bootstrap_servers,
            group_id=self.group_id,
            value_deserializer=lambda v: json.loads(v.decode("utf-8")),
            auto_offset_reset="earliest",
            enable_auto_commit=True,
        )
        await self._consumer.start()
        logger.info(
            "kafka_consumer_started",
            topics=self.topics,
            group_id=self.group_id,
        )

    async def stop(self) -> None:
        """Stop the Kafka consumer."""
        if self._consumer:
            await self._consumer.stop()
            logger.info("kafka_consumer_stopped")

    async def consume(self) -> AsyncIterator[dict[str, Any]]:
        """Consume messages from subscribed topics.

        Yields:
            Deserialized message values
        """
        if self._consumer is None:
            raise RuntimeError("Consumer not started. Call start() first.")

        async for msg in self._consumer:
            logger.debug(
                "kafka_message_received",
                topic=msg.topic,
                partition=msg.partition,
                offset=msg.offset,
            )
            yield msg.value

    async def consume_with_handler(
        self,
        handler: Callable[[dict[str, Any]], Any],
        parse_model: type[T] | None = None,
    ) -> None:
        """Consume messages and process with a handler.

        Args:
            handler: Async or sync function to handle each message
            parse_model: Optional Pydantic model to parse messages
        """
        async for message in self.consume():
            try:
                if parse_model:
                    parsed = parse_model.model_validate(message)
                    result = handler(parsed)
                else:
                    result = handler(message)

                if asyncio.iscoroutine(result):
                    await result

            except Exception as e:
                logger.error(
                    "kafka_message_handler_error",
                    error=str(e),
                    message_preview=str(message)[:200],
                )

    async def __aenter__(self) -> "KafkaConsumerClient":
        await self.start()
        return self

    async def __aexit__(self, *args: Any) -> None:
        await self.stop()


async def create_producer(config: KafkaConfig | None = None) -> KafkaProducerClient:
    """Create and start a Kafka producer.

    Args:
        config: Optional Kafka configuration

    Returns:
        Started KafkaProducerClient
    """
    producer = KafkaProducerClient(config)
    await producer.start()
    return producer


async def create_consumer(
    topics: list[str],
    group_id: str,
    config: KafkaConfig | None = None,
) -> KafkaConsumerClient:
    """Create and start a Kafka consumer.

    Args:
        topics: List of topics to subscribe to
        group_id: Consumer group ID
        config: Optional Kafka configuration

    Returns:
        Started KafkaConsumerClient
    """
    consumer = KafkaConsumerClient(topics, group_id, config)
    await consumer.start()
    return consumer
