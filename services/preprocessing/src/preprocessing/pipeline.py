"""Preprocessing pipeline orchestrator.

P: D → D'
P(dᵢ) = (normalize ∘ deduplicate ∘ validate_schema ∘ extract_entities)(dᵢ)
D' = {d'₁, d'₂, ..., d'ₘ} where m ≤ n
"""

from datetime import datetime

from sid_common.logging import get_logger
from sid_schemas import DataPoint, ProcessedDataPoint, ProvenanceEntry

from preprocessing.entity_extractor import EntityExtractor
from preprocessing.normalizer import TextNormalizer
from preprocessing.deduplicator import Deduplicator

logger = get_logger("pipeline")


class PreprocessingPipeline:
    """Orchestrates the preprocessing steps."""

    def __init__(self):
        self.entity_extractor: EntityExtractor | None = None
        self.normalizer: TextNormalizer | None = None
        self.deduplicator: Deduplicator | None = None
        self.initialized = False

    async def initialize(self) -> None:
        """Initialize all preprocessing components."""
        logger.info("initializing_pipeline")

        self.entity_extractor = EntityExtractor()
        await self.entity_extractor.initialize()

        self.normalizer = TextNormalizer()
        self.deduplicator = Deduplicator()

        self.initialized = True
        logger.info("pipeline_initialized")

    async def process(self, data_point: DataPoint) -> ProcessedDataPoint | None:
        """Process a data point through the full pipeline.

        Args:
            data_point: Raw data point to process

        Returns:
            Processed data point, or None if filtered out (duplicate)
        """
        if not self.initialized:
            raise RuntimeError("Pipeline not initialized. Call initialize() first.")

        # Get text content
        content = self._extract_text_content(data_point.content)

        if not content:
            logger.warning("empty_content", data_point_id=data_point.id)
            return None

        # Step 1: Normalize text
        normalized_content = self.normalizer.normalize(content)

        # Step 2: Check for duplicates
        dedup_hash = self.deduplicator.compute_hash(normalized_content)

        if self.deduplicator.is_duplicate(dedup_hash):
            logger.debug("duplicate_detected", data_point_id=data_point.id, hash=dedup_hash)
            return None

        # Mark as seen
        self.deduplicator.mark_seen(dedup_hash)

        # Step 3: Extract entities
        entities, entity_types = await self.entity_extractor.extract(content)

        # Step 4: Detect language and count words
        language = self.normalizer.detect_language(content)
        word_count = len(normalized_content.split())

        # Create provenance entry
        provenance_entry = ProvenanceEntry(
            timestamp=datetime.utcnow(),
            source="preprocessing",
            action="processed",
            details={
                "entities_found": len(entities),
                "language": language,
                "original_length": len(content),
                "normalized_length": len(normalized_content),
            },
        )

        # Update metadata provenance
        new_provenance = list(data_point.metadata.provenance) + [provenance_entry]

        # Create processed data point
        processed = ProcessedDataPoint(
            id=data_point.id,
            content=data_point.content,
            metadata=data_point.metadata.model_copy(
                update={"provenance": new_provenance}
            ),
            timestamp=data_point.timestamp,
            source=data_point.source,
            entities=entities,
            entity_types=entity_types,
            normalized_content=normalized_content,
            dedup_hash=dedup_hash,
            language=language,
            word_count=word_count,
        )

        return processed

    def _extract_text_content(self, content) -> str:
        """Extract text from various content types.

        Args:
            content: Content which may be string, dict, or other

        Returns:
            Extracted text content
        """
        if isinstance(content, str):
            return content

        if isinstance(content, dict):
            # Try common keys
            for key in ["text", "content", "body", "message", "description"]:
                if key in content and isinstance(content[key], str):
                    return content[key]

            # Fallback: convert to string
            return str(content)

        return str(content)
