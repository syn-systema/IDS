"""Claude API client for AI assessment.

Uses Claude to evaluate data points against hypotheses.
"""

import anthropic

from sid_common.logging import get_logger

logger = get_logger("claude_client")


class ClaudeClient:
    """Client for Claude API assessments."""

    def __init__(self, api_key: str, model: str = "claude-3-sonnet-20240229"):
        """Initialize Claude client.

        Args:
            api_key: Anthropic API key
            model: Model to use for assessments
        """
        self.client = anthropic.AsyncAnthropic(api_key=api_key)
        self.model = model

    async def assess(
        self,
        content: str,
        hypothesis: str,
    ) -> dict:
        """Assess content against a hypothesis using Claude.

        Args:
            content: Text content to assess
            hypothesis: Hypothesis to evaluate

        Returns:
            Dict with score, confidence, and reasoning
        """
        prompt = f"""You are an intelligence analyst evaluating information.

HYPOTHESIS: {hypothesis}

CONTENT TO EVALUATE:
{content}

Assess how strongly this content supports or refutes the hypothesis.

Respond in the following JSON format only:
{{
    "score": <float from -1.0 to 1.0, where -1.0 = strongly refutes, 0 = neutral, 1.0 = strongly supports>,
    "confidence": <float from 0.0 to 1.0, your confidence in this assessment>,
    "reasoning": "<brief explanation of your assessment>"
}}"""

        try:
            response = await self.client.messages.create(
                model=self.model,
                max_tokens=500,
                messages=[{"role": "user", "content": prompt}],
            )

            # Parse response
            response_text = response.content[0].text

            # Extract JSON from response
            import json
            import re

            # Try to find JSON in the response
            json_match = re.search(r"\{[^}]+\}", response_text, re.DOTALL)
            if json_match:
                result = json.loads(json_match.group())
            else:
                # Fallback parsing
                result = {
                    "score": 0.0,
                    "confidence": 0.5,
                    "reasoning": response_text,
                }

            # Validate and clamp values
            result["score"] = max(-1.0, min(1.0, float(result.get("score", 0))))
            result["confidence"] = max(0.0, min(1.0, float(result.get("confidence", 0.5))))

            logger.debug(
                "claude_assessment_complete",
                score=result["score"],
                confidence=result["confidence"],
            )

            return result

        except Exception as e:
            logger.error("claude_api_error", error=str(e))
            raise

    async def classify(
        self,
        content: str,
        categories: list[str],
    ) -> dict:
        """Classify content into categories.

        Args:
            content: Text content to classify
            categories: List of possible categories

        Returns:
            Dict with category and confidence
        """
        categories_str = ", ".join(categories)
        prompt = f"""Classify the following content into one of these categories: {categories_str}

CONTENT:
{content}

Respond with JSON:
{{
    "category": "<selected category>",
    "confidence": <float 0-1>
}}"""

        try:
            response = await self.client.messages.create(
                model=self.model,
                max_tokens=200,
                messages=[{"role": "user", "content": prompt}],
            )

            response_text = response.content[0].text

            import json
            import re

            json_match = re.search(r"\{[^}]+\}", response_text)
            if json_match:
                result = json.loads(json_match.group())
            else:
                result = {"category": categories[0], "confidence": 0.5}

            return result

        except Exception as e:
            logger.error("claude_classify_error", error=str(e))
            raise
