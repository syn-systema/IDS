"""Base adapter interface for data ingestion."""

from abc import ABC, abstractmethod
from typing import Callable, Awaitable

from sid_schemas import DataPoint


class BaseAdapter(ABC):
    """Abstract base class for ingestion adapters.

    All adapters must implement:
    - run(): Main loop that produces data points
    - stop(): Graceful shutdown
    """

    @abstractmethod
    async def run(self, callback: Callable[[DataPoint], Awaitable[None]]) -> None:
        """Run the adapter's main loop.

        Args:
            callback: Async function to call with each ingested DataPoint
        """
        pass

    @abstractmethod
    async def stop(self) -> None:
        """Stop the adapter gracefully."""
        pass
