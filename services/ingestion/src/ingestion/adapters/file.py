"""File-based ingestion adapter.

Watches a directory for new files and ingests them as data points.
Supports JSON and plain text files.
"""

import asyncio
import json
import os
from datetime import datetime
from pathlib import Path
from typing import Callable, Awaitable
import uuid

import aiofiles

from sid_common.logging import get_logger
from sid_schemas import DataPoint, Metadata, CollectionMethod

from ingestion.adapters.base import BaseAdapter

logger = get_logger("file_adapter")


class FileAdapter(BaseAdapter):
    """Adapter for ingesting files from a watched directory."""

    def __init__(
        self,
        watch_dir: str,
        poll_interval: float = 5.0,
        processed_dir: str | None = None,
    ):
        """Initialize the file adapter.

        Args:
            watch_dir: Directory to watch for new files
            poll_interval: Seconds between directory scans
            processed_dir: Optional directory to move processed files
        """
        self.watch_dir = Path(watch_dir)
        self.poll_interval = poll_interval
        self.processed_dir = Path(processed_dir) if processed_dir else None
        self.running = False
        self.processed_files: set[str] = set()

    async def run(self, callback: Callable[[DataPoint], Awaitable[None]]) -> None:
        """Watch directory and ingest new files.

        Args:
            callback: Async function to call with each DataPoint
        """
        self.running = True
        logger.info("file_adapter_started", watch_dir=str(self.watch_dir))

        # Create watch directory if it doesn't exist
        self.watch_dir.mkdir(parents=True, exist_ok=True)

        if self.processed_dir:
            self.processed_dir.mkdir(parents=True, exist_ok=True)

        while self.running:
            try:
                await self._scan_directory(callback)
            except Exception as e:
                logger.error("file_scan_error", error=str(e))

            await asyncio.sleep(self.poll_interval)

    async def stop(self) -> None:
        """Stop the file adapter."""
        self.running = False
        logger.info("file_adapter_stopped")

    async def _scan_directory(
        self,
        callback: Callable[[DataPoint], Awaitable[None]],
    ) -> None:
        """Scan directory for new files and process them."""
        if not self.watch_dir.exists():
            return

        for file_path in self.watch_dir.iterdir():
            if not file_path.is_file():
                continue

            if str(file_path) in self.processed_files:
                continue

            # Skip hidden files and temp files
            if file_path.name.startswith(".") or file_path.name.endswith(".tmp"):
                continue

            try:
                data_point = await self._process_file(file_path)
                if data_point:
                    await callback(data_point)
                    self.processed_files.add(str(file_path))

                    # Move to processed directory if configured
                    if self.processed_dir:
                        dest = self.processed_dir / file_path.name
                        file_path.rename(dest)
                        logger.debug("file_moved", src=str(file_path), dest=str(dest))

            except Exception as e:
                logger.error(
                    "file_processing_error",
                    file=str(file_path),
                    error=str(e),
                )

    async def _process_file(self, file_path: Path) -> DataPoint | None:
        """Process a single file and create a DataPoint.

        Args:
            file_path: Path to the file

        Returns:
            DataPoint or None if file couldn't be processed
        """
        suffix = file_path.suffix.lower()

        async with aiofiles.open(file_path, mode="r", encoding="utf-8") as f:
            content = await f.read()

        if suffix == ".json":
            return await self._process_json(file_path, content)
        else:
            return await self._process_text(file_path, content)

    async def _process_json(self, file_path: Path, content: str) -> DataPoint | None:
        """Process a JSON file.

        Expected format:
        {
            "content": "...",
            "source": "...",
            "source_reliability": 0.8,
            "metadata": {...}
        }
        """
        try:
            data = json.loads(content)
        except json.JSONDecodeError as e:
            logger.warning("invalid_json", file=str(file_path), error=str(e))
            return None

        # Check if it's a pre-formatted DataPoint
        if "id" in data and "metadata" in data:
            try:
                return DataPoint.model_validate(data)
            except Exception as e:
                logger.warning("invalid_datapoint_format", error=str(e))

        # Otherwise, construct from raw data
        return DataPoint(
            id=data.get("id", f"file-{uuid.uuid4()}"),
            content=data.get("content", data),
            metadata=Metadata(
                source_reliability=data.get("source_reliability", 0.5),
                collection_method=CollectionMethod.FILE,
                tags=data.get("tags", []),
            ),
            timestamp=datetime.fromisoformat(data["timestamp"])
            if "timestamp" in data
            else datetime.utcnow(),
            source=data.get("source", f"file:{file_path.name}"),
        )

    async def _process_text(self, file_path: Path, content: str) -> DataPoint:
        """Process a plain text file."""
        # Get file stats for timestamp
        stat = file_path.stat()
        file_time = datetime.fromtimestamp(stat.st_mtime)

        return DataPoint(
            id=f"file-{uuid.uuid4()}",
            content=content.strip(),
            metadata=Metadata(
                source_reliability=0.5,  # Default for unknown sources
                collection_method=CollectionMethod.FILE,
                tags=[],
            ),
            timestamp=file_time,
            source=f"file:{file_path.name}",
        )
