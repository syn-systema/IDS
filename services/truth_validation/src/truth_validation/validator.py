"""Truth validation orchestrator.

S(TV): D' → (D' × [0,1])
S(TV)(d'ᵢ) = (d'ᵢ, tᵢ) where tᵢ = Σⱼ wⱼ · vⱼ(d'ᵢ)
"""

from datetime import datetime

from sid_common.config import ThresholdConfig, get_settings
from sid_common.logging import get_logger
from sid_schemas import ProcessedDataPoint, TruthScore

from truth_validation.source_scorer import SourceScorer
from truth_validation.recency_decay import RecencyScorer
from truth_validation.corroboration import CorroborationEngine
from truth_validation.consistency import ConsistencyChecker

logger = get_logger("validator")


class TruthValidator:
    """Orchestrates truth validation across all validators."""

    def __init__(self):
        self.settings = get_settings()
        self.thresholds = ThresholdConfig()

        # Validators
        self.source_scorer = SourceScorer()
        self.recency_scorer = RecencyScorer(self.thresholds)
        self.corroboration_engine: CorroborationEngine | None = None
        self.consistency_checker: ConsistencyChecker | None = None

        # Weights (must sum to 1.0)
        self.weights = {
            "source": self.thresholds.weight_source,
            "corroboration": self.thresholds.weight_corroboration,
            "recency": self.thresholds.weight_recency,
            "consistency": self.thresholds.weight_consistency,
        }

    async def initialize(self) -> None:
        """Initialize validators that require async setup."""
        logger.info("initializing_truth_validator")

        # Initialize corroboration engine (Neo4j)
        self.corroboration_engine = CorroborationEngine()
        await self.corroboration_engine.initialize()

        # Initialize consistency checker
        self.consistency_checker = ConsistencyChecker()
        await self.consistency_checker.initialize()

        logger.info("truth_validator_initialized")

    async def close(self) -> None:
        """Close connections."""
        if self.corroboration_engine:
            await self.corroboration_engine.close()

    async def validate(self, data_point: ProcessedDataPoint) -> TruthScore:
        """Validate a processed data point and compute truth score.

        Args:
            data_point: Processed data point to validate

        Returns:
            TruthScore with all component scores
        """
        # Compute individual scores
        source_score = self.source_scorer.score(data_point)
        recency_score = self.recency_scorer.score(data_point.timestamp)

        # Corroboration requires entities
        if self.corroboration_engine and data_point.entities:
            corroboration_score = await self.corroboration_engine.score(data_point)
            # Also store data point in graph for future corroboration
            await self.corroboration_engine.store_data_point(data_point)
        else:
            corroboration_score = 0.5  # Neutral if no entities

        # Consistency check
        if self.consistency_checker:
            consistency_score = await self.consistency_checker.score(data_point)
        else:
            consistency_score = 1.0  # Assume consistent if checker unavailable

        # Compute weighted sum
        total_score = (
            self.weights["source"] * source_score
            + self.weights["corroboration"] * corroboration_score
            + self.weights["recency"] * recency_score
            + self.weights["consistency"] * consistency_score
        )

        # Check threshold
        passes_threshold = total_score >= self.thresholds.truth_threshold

        logger.debug(
            "truth_score_computed",
            data_point_id=data_point.id,
            source=source_score,
            corroboration=corroboration_score,
            recency=recency_score,
            consistency=consistency_score,
            total=total_score,
            passes=passes_threshold,
        )

        return TruthScore(
            data_point_id=data_point.id,
            score=round(total_score, 3),
            source_score=round(source_score, 3),
            corroboration_score=round(corroboration_score, 3),
            recency_score=round(recency_score, 3),
            consistency_score=round(consistency_score, 3),
            weights_used=self.weights,
            passes_threshold=passes_threshold,
            created_at=datetime.utcnow(),
        )
