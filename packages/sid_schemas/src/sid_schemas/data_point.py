"""Data Point schemas for S(ID) system.

DataPoint := (content: Any, metadata: M, timestamp: T, source: S)
M := {source_reliability: [0,1], collection_method: String, provenance: Chain}
"""

from datetime import datetime
from enum import Enum
from typing import Any

from pydantic import BaseModel, Field


class CollectionMethod(str, Enum):
    """Method used to collect the data point."""

    OSINT = "osint"
    API = "api"
    FILE = "file"
    MANUAL = "manual"


class ProvenanceEntry(BaseModel):
    """Single entry in the provenance chain."""

    timestamp: datetime
    source: str
    action: str
    details: dict[str, Any] | None = None


class Metadata(BaseModel):
    """Metadata associated with a data point.

    source_reliability: [0,1] - reliability score of the source
    collection_method: how the data was collected
    provenance: chain of custody/processing history
    """

    source_reliability: float = Field(ge=0.0, le=1.0, description="Source reliability score")
    collection_method: CollectionMethod
    provenance: list[ProvenanceEntry] = Field(default_factory=list)
    tags: list[str] = Field(default_factory=list)
    custom: dict[str, Any] = Field(default_factory=dict)


class DataPoint(BaseModel):
    """Raw data point entering the system.

    D = {d₁, d₂, ..., dₙ} where dᵢ ∈ DataPoint
    """

    id: str = Field(description="Unique identifier for the data point")
    content: Any = Field(description="The actual content/payload")
    metadata: Metadata
    timestamp: datetime = Field(description="When the data was collected/created")
    source: str = Field(description="Source identifier")

    class Config:
        json_schema_extra = {
            "example": {
                "id": "dp-12345",
                "content": "Intelligence report indicates activity at location X",
                "metadata": {
                    "source_reliability": 0.85,
                    "collection_method": "osint",
                    "provenance": [],
                    "tags": ["location", "activity"],
                },
                "timestamp": "2024-01-15T10:30:00Z",
                "source": "osint-feed-alpha",
            }
        }


class ProcessedDataPoint(DataPoint):
    """Data point after preprocessing pipeline.

    D' = {d'₁, d'₂, ..., d'ₘ} where m ≤ n
    P(dᵢ) = (normalize ∘ deduplicate ∘ validate_schema ∘ extract_entities)(dᵢ)
    """

    entities: list[str] = Field(
        default_factory=list, description="Extracted named entities"
    )
    entity_types: dict[str, list[str]] = Field(
        default_factory=dict, description="Entities grouped by type (PERSON, ORG, GPE, etc.)"
    )
    normalized_content: str = Field(default="", description="Normalized text content")
    dedup_hash: str = Field(default="", description="Hash for deduplication")
    language: str = Field(default="en", description="Detected language")
    word_count: int = Field(default=0, description="Word count after normalization")

    class Config:
        json_schema_extra = {
            "example": {
                "id": "dp-12345",
                "content": "Intelligence report indicates activity at location X",
                "metadata": {
                    "source_reliability": 0.85,
                    "collection_method": "osint",
                    "provenance": [
                        {
                            "timestamp": "2024-01-15T10:35:00Z",
                            "source": "preprocessing",
                            "action": "entity_extraction",
                        }
                    ],
                    "tags": ["location", "activity"],
                },
                "timestamp": "2024-01-15T10:30:00Z",
                "source": "osint-feed-alpha",
                "entities": ["location X"],
                "entity_types": {"GPE": ["location X"]},
                "normalized_content": "intelligence report indicates activity location x",
                "dedup_hash": "a1b2c3d4e5f6",
                "language": "en",
                "word_count": 6,
            }
        }
