"""Corroboration scoring using Neo4j graph database.

v_corroboration: cross-reference count / max_refs
"""

from neo4j import AsyncGraphDatabase, AsyncDriver

from sid_common.config import DatabaseConfig
from sid_common.logging import get_logger
from sid_schemas import ProcessedDataPoint

logger = get_logger("corroboration")


class CorroborationEngine:
    """Cross-reference data points using Neo4j graph."""

    def __init__(self, config: DatabaseConfig | None = None):
        """Initialize corroboration engine.

        Args:
            config: Database configuration
        """
        self.config = config or DatabaseConfig()
        self.driver: AsyncDriver | None = None
        self.max_refs = 10  # Maximum references for normalization

    async def initialize(self) -> None:
        """Initialize Neo4j connection."""
        logger.info("connecting_to_neo4j", uri=self.config.neo4j_uri)

        try:
            self.driver = AsyncGraphDatabase.driver(
                self.config.neo4j_uri,
                auth=(self.config.neo4j_user, self.config.neo4j_password),
            )
            # Verify connection
            async with self.driver.session() as session:
                await session.run("RETURN 1")
            logger.info("neo4j_connected")
        except Exception as e:
            logger.warning("neo4j_connection_failed", error=str(e))
            self.driver = None

    async def close(self) -> None:
        """Close Neo4j connection."""
        if self.driver:
            await self.driver.close()

    async def score(self, data_point: ProcessedDataPoint) -> float:
        """Compute corroboration score based on shared entities.

        Args:
            data_point: Processed data point to score

        Returns:
            Corroboration score in [0, 1]
        """
        if not self.driver or not data_point.entities:
            return 0.5  # Neutral score if no graph or entities

        try:
            async with self.driver.session() as session:
                # Find data points that share entities with this one
                result = await session.run(
                    """
                    UNWIND $entities AS entity_name
                    MATCH (e:Entity {name: entity_name})<-[:MENTIONS]-(other:DataPoint)
                    WHERE other.id <> $data_point_id
                    WITH DISTINCT other
                    RETURN COUNT(other) as corroborating_count
                    """,
                    entities=data_point.entities,
                    data_point_id=data_point.id,
                )

                record = await result.single()
                corroborating_count = record["corroborating_count"] if record else 0

                # Normalize by max_refs
                score = min(1.0, corroborating_count / self.max_refs)

                logger.debug(
                    "corroboration_score_computed",
                    data_point_id=data_point.id,
                    corroborating_count=corroborating_count,
                    score=score,
                )

                return score

        except Exception as e:
            logger.error("corroboration_query_failed", error=str(e))
            return 0.5  # Neutral on error

    async def store_data_point(self, data_point: ProcessedDataPoint) -> None:
        """Store data point and its entities in the graph.

        Args:
            data_point: Processed data point to store
        """
        if not self.driver:
            return

        try:
            async with self.driver.session() as session:
                # Create data point node
                await session.run(
                    """
                    MERGE (d:DataPoint {id: $id})
                    ON CREATE SET
                        d.content_preview = $preview,
                        d.source = $source,
                        d.created_at = datetime($timestamp)
                    """,
                    id=data_point.id,
                    preview=data_point.normalized_content[:200],
                    source=data_point.source,
                    timestamp=data_point.timestamp.isoformat(),
                )

                # Create entity nodes and relationships
                for entity in data_point.entities:
                    # Determine entity type
                    entity_type = "UNKNOWN"
                    for etype, entities in data_point.entity_types.items():
                        if entity in entities:
                            entity_type = etype
                            break

                    await session.run(
                        """
                        MATCH (d:DataPoint {id: $data_point_id})
                        MERGE (e:Entity {name: $entity_name})
                        ON CREATE SET e.type = $entity_type
                        MERGE (d)-[:MENTIONS]->(e)
                        """,
                        data_point_id=data_point.id,
                        entity_name=entity,
                        entity_type=entity_type,
                    )

                logger.debug(
                    "data_point_stored_in_graph",
                    data_point_id=data_point.id,
                    entities_count=len(data_point.entities),
                )

        except Exception as e:
            logger.error("graph_storage_failed", error=str(e))

    async def find_related(
        self, data_point: ProcessedDataPoint, limit: int = 10
    ) -> list[dict]:
        """Find related data points by shared entities.

        Args:
            data_point: Data point to find relations for
            limit: Maximum number of related data points

        Returns:
            List of related data point summaries
        """
        if not self.driver or not data_point.entities:
            return []

        try:
            async with self.driver.session() as session:
                result = await session.run(
                    """
                    UNWIND $entities AS entity_name
                    MATCH (e:Entity {name: entity_name})<-[:MENTIONS]-(other:DataPoint)
                    WHERE other.id <> $data_point_id
                    WITH other, COUNT(DISTINCT e) as shared_entities
                    RETURN other.id as id, other.content_preview as preview,
                           other.source as source, shared_entities
                    ORDER BY shared_entities DESC
                    LIMIT $limit
                    """,
                    entities=data_point.entities,
                    data_point_id=data_point.id,
                    limit=limit,
                )

                records = await result.data()
                return records

        except Exception as e:
            logger.error("find_related_failed", error=str(e))
            return []
