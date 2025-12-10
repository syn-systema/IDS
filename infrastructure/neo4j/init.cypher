// S(ID) Intuitive Decision System - Neo4j Schema Initialization
// Graph database for corroboration and consistency checking

// =============================================================================
// Constraints and Indexes
// =============================================================================

// Unique constraints for node IDs
CREATE CONSTRAINT datapoint_id IF NOT EXISTS FOR (d:DataPoint) REQUIRE d.id IS UNIQUE;
CREATE CONSTRAINT entity_id IF NOT EXISTS FOR (e:Entity) REQUIRE e.id IS UNIQUE;
CREATE CONSTRAINT source_id IF NOT EXISTS FOR (s:Source) REQUIRE s.id IS UNIQUE;
CREATE CONSTRAINT claim_id IF NOT EXISTS FOR (c:Claim) REQUIRE c.id IS UNIQUE;

// Indexes for common queries
CREATE INDEX datapoint_created IF NOT EXISTS FOR (d:DataPoint) ON (d.created_at);
CREATE INDEX entity_name IF NOT EXISTS FOR (e:Entity) ON (e.name);
CREATE INDEX entity_type IF NOT EXISTS FOR (e:Entity) ON (e.type);
CREATE INDEX claim_content_hash IF NOT EXISTS FOR (c:Claim) ON (c.content_hash);

// =============================================================================
// Node Types
// =============================================================================

// DataPoint: Represents a data point in the graph
// Properties: id, content_preview, created_at, source_reliability

// Entity: Named entities extracted from data points
// Properties: id, name, type (PERSON, ORG, GPE, EVENT, etc.), normalized_name

// Source: Data sources
// Properties: id, name, type, reliability

// Claim: Extracted claims/assertions from data points
// Properties: id, content, content_hash, sentiment, confidence

// =============================================================================
// Relationship Types
// =============================================================================

// (:DataPoint)-[:MENTIONS]->(:Entity)
// Properties: count, context

// (:DataPoint)-[:FROM_SOURCE]->(:Source)
// Properties: collected_at

// (:DataPoint)-[:CONTAINS_CLAIM]->(:Claim)
// Properties: confidence

// (:DataPoint)-[:CORROBORATES]->(:DataPoint)
// Properties: similarity_score, shared_entities, created_at

// (:DataPoint)-[:CONTRADICTS]->(:DataPoint)
// Properties: contradiction_type, confidence, created_at

// (:Claim)-[:SUPPORTS]->(:Claim)
// Properties: confidence

// (:Claim)-[:CONTRADICTS]->(:Claim)
// Properties: confidence

// (:Entity)-[:RELATED_TO]->(:Entity)
// Properties: relationship_type, weight

// =============================================================================
// Sample Queries for Corroboration
// =============================================================================

// Find corroborating data points (share entities)
// MATCH (d1:DataPoint {id: $dataPointId})-[:MENTIONS]->(e:Entity)<-[:MENTIONS]-(d2:DataPoint)
// WHERE d1.id <> d2.id
// WITH d2, COUNT(DISTINCT e) as shared_entities
// RETURN d2, shared_entities
// ORDER BY shared_entities DESC
// LIMIT 10

// Find contradicting data points
// MATCH (d1:DataPoint {id: $dataPointId})-[:CONTRADICTS]->(d2:DataPoint)
// RETURN d2, d1.contradiction_type as type

// Calculate corroboration score
// MATCH (d:DataPoint {id: $dataPointId})-[:MENTIONS]->(e:Entity)<-[:MENTIONS]-(other:DataPoint)
// WHERE d.id <> other.id
// WITH COUNT(DISTINCT other) as corroborating_count
// MATCH (all:DataPoint)
// WITH corroborating_count, COUNT(all) as total
// RETURN toFloat(corroborating_count) / toFloat(total) as corroboration_score

// =============================================================================
// Procedures for Common Operations
// =============================================================================

// Note: These would be implemented as custom procedures in production
// For now, we document the intended queries

// Procedure: Add data point with entities
// 1. CREATE (d:DataPoint {id: $id, content_preview: $preview, created_at: datetime()})
// 2. For each entity:
//    MERGE (e:Entity {id: $entityId})
//    ON CREATE SET e.name = $name, e.type = $type
//    CREATE (d)-[:MENTIONS {count: $count, context: $context}]->(e)

// Procedure: Find potential contradictions
// MATCH (d1:DataPoint)-[:CONTAINS_CLAIM]->(c1:Claim)
// MATCH (d2:DataPoint)-[:CONTAINS_CLAIM]->(c2:Claim)
// WHERE d1.id <> d2.id
// AND c1.content_hash <> c2.content_hash
// AND (c1.sentiment * c2.sentiment < 0)  // Opposite sentiment
// AND EXISTS {
//   MATCH (d1)-[:MENTIONS]->(e:Entity)<-[:MENTIONS]-(d2)
// }
// RETURN d1, d2, c1, c2

// =============================================================================
// Initial Data
// =============================================================================

// Create default source for manual entries
MERGE (s:Source {id: 'manual'})
ON CREATE SET s.name = 'Manual Entry', s.type = 'manual', s.reliability = 0.5;

// Create default source for OSINT
MERGE (s:Source {id: 'osint-default'})
ON CREATE SET s.name = 'OSINT Default', s.type = 'osint', s.reliability = 0.6;

// =============================================================================
// Graph Algorithms Configuration (for future use)
// =============================================================================

// Community detection for entity clusters
// CALL gds.louvain.stream('entity-graph', {
//   nodeLabels: ['Entity'],
//   relationshipTypes: ['RELATED_TO'],
//   relationshipWeightProperty: 'weight'
// })

// PageRank for entity importance
// CALL gds.pageRank.stream('entity-graph', {
//   nodeLabels: ['Entity'],
//   relationshipTypes: ['MENTIONED_WITH']
// })
