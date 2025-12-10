"""Named Entity Recognition using spaCy.

Extracts entities from text content for corroboration and analysis.
"""

import spacy
from spacy.language import Language

from sid_common.logging import get_logger

logger = get_logger("entity_extractor")


class EntityExtractor:
    """Extract named entities using spaCy NER."""

    def __init__(self, model_name: str = "en_core_web_sm"):
        """Initialize the entity extractor.

        Args:
            model_name: spaCy model to use
        """
        self.model_name = model_name
        self.nlp: Language | None = None

    async def initialize(self) -> None:
        """Load the spaCy model."""
        logger.info("loading_spacy_model", model=self.model_name)
        try:
            self.nlp = spacy.load(self.model_name)
            logger.info("spacy_model_loaded", model=self.model_name)
        except OSError:
            logger.warning(
                "spacy_model_not_found",
                model=self.model_name,
                fallback="blank_en",
            )
            self.nlp = spacy.blank("en")

    async def extract(self, text: str) -> tuple[list[str], dict[str, list[str]]]:
        """Extract named entities from text.

        Args:
            text: Input text

        Returns:
            Tuple of (list of all entities, dict of entities by type)
        """
        if self.nlp is None:
            raise RuntimeError("EntityExtractor not initialized")

        # Process text
        doc = self.nlp(text)

        # Extract entities
        entities: list[str] = []
        entity_types: dict[str, list[str]] = {}

        for ent in doc.ents:
            entity_text = ent.text.strip()
            entity_label = ent.label_

            if not entity_text:
                continue

            # Add to flat list
            if entity_text not in entities:
                entities.append(entity_text)

            # Add to typed dict
            if entity_label not in entity_types:
                entity_types[entity_label] = []

            if entity_text not in entity_types[entity_label]:
                entity_types[entity_label].append(entity_text)

        logger.debug(
            "entities_extracted",
            total=len(entities),
            types=list(entity_types.keys()),
        )

        return entities, entity_types

    def get_entity_labels(self) -> list[str]:
        """Get list of supported entity labels.

        Common spaCy entity types:
        - PERSON: People, including fictional
        - NORP: Nationalities, religious/political groups
        - ORG: Organizations
        - GPE: Geopolitical entities (countries, cities, states)
        - LOC: Non-GPE locations
        - EVENT: Named events
        - DATE: Dates and periods
        - TIME: Times
        - MONEY: Monetary values
        - QUANTITY: Measurements
        """
        return [
            "PERSON",
            "NORP",
            "ORG",
            "GPE",
            "LOC",
            "EVENT",
            "DATE",
            "TIME",
            "MONEY",
            "QUANTITY",
            "WORK_OF_ART",
            "LAW",
            "LANGUAGE",
            "FAC",  # Facilities
            "PRODUCT",
        ]
