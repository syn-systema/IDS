"""AI scoring orchestrator.

S(AI): D' → (Score × Confidence)

Uses ensemble of:
- Claude API for reasoning
- Embeddings for similarity
- Classification head
"""

from datetime import datetime

from sid_common.config import get_settings
from sid_common.logging import get_logger
from sid_schemas import AIScore

from ai_scoring.claude_client import ClaudeClient
from ai_scoring.embeddings import EmbeddingService
from ai_scoring.ensemble import EnsembleScorer

logger = get_logger("scorer")


class AIScorer:
    """Main AI scoring service using ensemble approach."""

    def __init__(self):
        self.settings = get_settings()
        self.claude_client: ClaudeClient | None = None
        self.embedding_service: EmbeddingService | None = None
        self.ensemble: EnsembleScorer | None = None

    async def initialize(self) -> None:
        """Initialize AI scoring components."""
        logger.info("initializing_ai_scorer")

        # Initialize Claude client
        api_key = self.settings.anthropic_api_key
        if api_key:
            self.claude_client = ClaudeClient(api_key)
        else:
            logger.warning("no_anthropic_api_key", message="Claude scoring disabled")

        # Initialize embedding service
        self.embedding_service = EmbeddingService()
        await self.embedding_service.initialize()

        # Initialize ensemble scorer
        self.ensemble = EnsembleScorer(
            claude_weight=0.5,
            embedding_weight=0.3,
            classification_weight=0.2,
        )

        logger.info("ai_scorer_initialized")

    async def score(
        self,
        data_point_id: str,
        content: str,
        hypothesis: str | None = None,
    ) -> AIScore:
        """Score a data point using AI ensemble.

        Args:
            data_point_id: ID of the data point
            content: Text content to score
            hypothesis: Optional hypothesis to evaluate against

        Returns:
            AIScore with score, confidence, and reasoning
        """
        scores = []
        confidences = []
        reasoning_parts = []

        # Default hypothesis if none provided
        if not hypothesis:
            hypothesis = "This information is relevant and accurate."

        # Get Claude assessment if available
        if self.claude_client and content:
            try:
                claude_result = await self.claude_client.assess(content, hypothesis)
                scores.append(("claude", claude_result["score"], 0.5))
                confidences.append(claude_result["confidence"])
                reasoning_parts.append(claude_result.get("reasoning", ""))
            except Exception as e:
                logger.error("claude_assessment_failed", error=str(e))

        # Get embedding similarity if available
        if self.embedding_service and content:
            try:
                similarity = await self.embedding_service.similarity_score(
                    content, hypothesis
                )
                # Convert similarity to score scale
                embedding_score = (similarity * 2) - 1  # [0,1] -> [-1,1]
                scores.append(("embedding", embedding_score, 0.3))
                confidences.append(0.7)  # Default confidence for embeddings
            except Exception as e:
                logger.error("embedding_scoring_failed", error=str(e))

        # Ensemble the scores
        if scores and self.ensemble:
            final_score, final_confidence = self.ensemble.combine(scores, confidences)
        else:
            # Fallback if no scoring methods available
            final_score = 0.0
            final_confidence = 0.5
            reasoning_parts.append("No AI scoring methods available")

        # Combine reasoning
        reasoning = " ".join(filter(None, reasoning_parts)) or None

        return AIScore(
            data_point_id=data_point_id,
            score=round(final_score, 3),
            confidence=round(final_confidence, 3),
            reasoning=reasoning,
            embedding_similarity=scores[1][1] if len(scores) > 1 else None,
            model_used="ensemble",
            hypothesis=hypothesis,
            created_at=datetime.utcnow(),
        )
