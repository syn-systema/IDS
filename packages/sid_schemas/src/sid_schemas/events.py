"""Kafka event schemas for S(ID) system.

Defines all event types that flow through the Kafka message bus.
"""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

from sid_schemas.biometrics import BiometricState
from sid_schemas.data_point import DataPoint, ProcessedDataPoint
from sid_schemas.decisions import DecisionTrace, FusedDecision
from sid_schemas.scores import AIScore, AnalystScore, TruthScore


class BaseEvent(BaseModel):
    """Base class for all Kafka events."""

    event_id: str = Field(description="Unique event identifier")
    event_type: str = Field(description="Event type discriminator")
    timestamp: datetime = Field(default_factory=datetime.utcnow)
    source_service: str = Field(description="Service that produced this event")
    correlation_id: str | None = Field(
        default=None, description="ID for tracing related events"
    )


class DataPointIngested(BaseEvent):
    """Event emitted when a new data point is ingested.

    Topic: sid.data.ingested
    Producer: ingestion
    Consumer: preprocessing
    """

    event_type: Literal["data_point.ingested"] = "data_point.ingested"
    data_point: DataPoint


class DataPointProcessed(BaseEvent):
    """Event emitted when a data point has been preprocessed.

    Topic: sid.data.processed
    Producer: preprocessing
    Consumer: truth_validation
    """

    event_type: Literal["data_point.processed"] = "data_point.processed"
    processed_data_point: ProcessedDataPoint


class TruthValidated(BaseEvent):
    """Event emitted when truth validation is complete.

    Topic: sid.truth.validated
    Producer: truth_validation
    Consumer: ai_scoring, fusion_engine
    """

    event_type: Literal["truth.validated"] = "truth.validated"
    truth_score: TruthScore
    data_point_id: str


class AIScored(BaseEvent):
    """Event emitted when AI scoring is complete.

    Topic: sid.ai.scored
    Producer: ai_scoring
    Consumer: fusion_engine
    """

    event_type: Literal["ai.scored"] = "ai.scored"
    ai_score: AIScore


class AnalystScored(BaseEvent):
    """Event emitted when analyst submits a score.

    Topic: sid.analyst.scored
    Producer: analyst_interface
    Consumer: fusion_engine
    """

    event_type: Literal["analyst.scored"] = "analyst.scored"
    analyst_score: AnalystScore


class BiometricUpdated(BaseEvent):
    """Event emitted when biometric state is updated.

    Topic: sid.biometric.updated
    Producer: biometrics
    Consumer: fusion_engine
    """

    event_type: Literal["biometric.updated"] = "biometric.updated"
    biometric_state: BiometricState


class DecisionFused(BaseEvent):
    """Event emitted when a final decision is fused.

    Topic: sid.decision.fused
    Producer: fusion_engine
    Consumer: (storage, alerting, dashboard)
    """

    event_type: Literal["decision.fused"] = "decision.fused"
    decision: FusedDecision
    trace: DecisionTrace | None = None


# Event type union for parsing
EventType = (
    DataPointIngested
    | DataPointProcessed
    | TruthValidated
    | AIScored
    | AnalystScored
    | BiometricUpdated
    | DecisionFused
)


def parse_event(event_data: dict) -> EventType:
    """Parse a raw event dict into the appropriate event type."""
    event_type = event_data.get("event_type")

    type_map = {
        "data_point.ingested": DataPointIngested,
        "data_point.processed": DataPointProcessed,
        "truth.validated": TruthValidated,
        "ai.scored": AIScored,
        "analyst.scored": AnalystScored,
        "biometric.updated": BiometricUpdated,
        "decision.fused": DecisionFused,
    }

    event_class = type_map.get(event_type)
    if event_class is None:
        raise ValueError(f"Unknown event type: {event_type}")

    return event_class.model_validate(event_data)
