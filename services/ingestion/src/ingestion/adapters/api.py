"""REST API adapter for data ingestion.

Provides HTTP endpoints for programmatic data submission.
"""

import asyncio
from datetime import datetime
from typing import Callable, Awaitable, Any
import uuid

from aiohttp import web

from sid_common.logging import get_logger
from sid_schemas import DataPoint, Metadata, CollectionMethod

from ingestion.adapters.base import BaseAdapter

logger = get_logger("api_adapter")


class APIAdapter(BaseAdapter):
    """HTTP API adapter for receiving data points."""

    def __init__(self, host: str = "0.0.0.0", port: int = 8080):
        """Initialize the API adapter.

        Args:
            host: Host to bind to
            port: Port to listen on
        """
        self.host = host
        self.port = port
        self.app: web.Application | None = None
        self.runner: web.AppRunner | None = None
        self.site: web.TCPSite | None = None
        self.callback: Callable[[DataPoint], Awaitable[None]] | None = None

    async def run(self, callback: Callable[[DataPoint], Awaitable[None]]) -> None:
        """Start the HTTP server.

        Args:
            callback: Async function to call with each DataPoint
        """
        self.callback = callback

        # Create application
        self.app = web.Application()
        self.app.router.add_post("/ingest", self._handle_ingest)
        self.app.router.add_post("/ingest/batch", self._handle_batch_ingest)
        self.app.router.add_get("/health", self._handle_health)

        # Start server
        self.runner = web.AppRunner(self.app)
        await self.runner.setup()
        self.site = web.TCPSite(self.runner, self.host, self.port)
        await self.site.start()

        logger.info("api_adapter_started", host=self.host, port=self.port)

        # Keep running until stopped
        while self.site:
            await asyncio.sleep(1)

    async def stop(self) -> None:
        """Stop the HTTP server."""
        if self.site:
            await self.site.stop()
            self.site = None
        if self.runner:
            await self.runner.cleanup()
            self.runner = None

        logger.info("api_adapter_stopped")

    async def _handle_health(self, request: web.Request) -> web.Response:
        """Health check endpoint."""
        return web.json_response({"status": "healthy", "service": "ingestion"})

    async def _handle_ingest(self, request: web.Request) -> web.Response:
        """Handle single data point ingestion.

        POST /ingest
        Body: {
            "content": "...",
            "source": "...",
            "source_reliability": 0.8,
            "timestamp": "2024-01-15T10:30:00Z",  // optional
            "metadata": {...}  // optional
        }
        """
        if not self.callback:
            return web.json_response(
                {"error": "Service not ready"},
                status=503,
            )

        try:
            data = await request.json()
        except Exception as e:
            return web.json_response(
                {"error": f"Invalid JSON: {e}"},
                status=400,
            )

        try:
            data_point = self._create_data_point(data)
            await self.callback(data_point)

            logger.info(
                "api_data_point_received",
                data_point_id=data_point.id,
                source=data_point.source,
            )

            return web.json_response({
                "status": "accepted",
                "data_point_id": data_point.id,
            })

        except Exception as e:
            logger.error("api_ingest_error", error=str(e))
            return web.json_response(
                {"error": str(e)},
                status=400,
            )

    async def _handle_batch_ingest(self, request: web.Request) -> web.Response:
        """Handle batch data point ingestion.

        POST /ingest/batch
        Body: {
            "data_points": [
                {"content": "...", "source": "...", ...},
                ...
            ]
        }
        """
        if not self.callback:
            return web.json_response(
                {"error": "Service not ready"},
                status=503,
            )

        try:
            data = await request.json()
        except Exception as e:
            return web.json_response(
                {"error": f"Invalid JSON: {e}"},
                status=400,
            )

        if "data_points" not in data or not isinstance(data["data_points"], list):
            return web.json_response(
                {"error": "Expected 'data_points' array"},
                status=400,
            )

        results = []
        for item in data["data_points"]:
            try:
                data_point = self._create_data_point(item)
                await self.callback(data_point)
                results.append({
                    "status": "accepted",
                    "data_point_id": data_point.id,
                })
            except Exception as e:
                results.append({
                    "status": "error",
                    "error": str(e),
                })

        accepted = sum(1 for r in results if r["status"] == "accepted")
        logger.info("api_batch_received", total=len(results), accepted=accepted)

        return web.json_response({
            "total": len(results),
            "accepted": accepted,
            "results": results,
        })

    def _create_data_point(self, data: dict[str, Any]) -> DataPoint:
        """Create a DataPoint from API request data.

        Args:
            data: Request body data

        Returns:
            Validated DataPoint

        Raises:
            ValueError: If required fields are missing
        """
        # Check if it's already a full DataPoint format
        if "id" in data and "metadata" in data and isinstance(data["metadata"], dict):
            return DataPoint.model_validate(data)

        # Construct from raw data
        if "content" not in data:
            raise ValueError("'content' field is required")

        metadata_raw = data.get("metadata", {})

        return DataPoint(
            id=data.get("id", f"api-{uuid.uuid4()}"),
            content=data["content"],
            metadata=Metadata(
                source_reliability=data.get(
                    "source_reliability",
                    metadata_raw.get("source_reliability", 0.5),
                ),
                collection_method=CollectionMethod.API,
                tags=data.get("tags", metadata_raw.get("tags", [])),
                custom=metadata_raw.get("custom", {}),
            ),
            timestamp=datetime.fromisoformat(data["timestamp"])
            if "timestamp" in data
            else datetime.utcnow(),
            source=data.get("source", "api"),
        )
