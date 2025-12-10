# S(ID) - Intuitive Decision System v2.0

A hybrid AI-human decision fusion framework for intelligence analysis. This system combines machine learning confidence scoring, human analyst input, and neurophysiological signals to produce validated, traceable decisions.

## Overview

S(ID) implements a rigorous mathematical framework that fuses:
- **AI Scoring**: Claude API + embedding ensemble methods
- **Human Analyst Input**: Explicit confidence ratings and assessments
- **Neurophysiological Signals**: OpenBCI EEG integration for implicit confidence measurement
- **Truth Validation**: Graph-based corroboration and consistency checking

The system addresses flaws in the original theoretical S(ID) framework by providing formally specified functions, buildable containerized architecture, and comprehensive audit trails.

## Architecture

```
[Raw Data] → Ingestion → Kafka (sid.data.ingested)
                ↓
[Preprocessing] → NER, Normalization, Dedup → Kafka (sid.data.processed)
                ↓
[Truth Validation] → Source score, Corroboration, Recency → Kafka (sid.truth.validated)
                ↓
[AI Scoring] ← Claude API, Embeddings → Kafka (sid.ai.scored)
[Biometrics] ← OpenBCI/Mock EEG → Kafka (sid.biometric.updated)
[Analyst Input] → Scoring UI → Kafka (sid.analyst.scored)
                ↓
[Fusion Engine] → Weighted consensus, Divergence detection → Kafka (sid.decision.fused)
                ↓
[PostgreSQL + TimescaleDB] → Persistent decision storage
```

## Project Structure

```
├── packages/                    # Shared dependencies
│   ├── sid_schemas/            # Pydantic data models
│   └── sid_common/             # Utilities, math, Kafka helpers
│
├── services/                    # Microservices
│   ├── ingestion/              # Data source adapters
│   ├── preprocessing/          # NLP/entity extraction pipeline
│   ├── truth_validation/       # Graph-based fact checking
│   ├── ai_scoring/             # Claude + embedding ensemble
│   ├── biometrics/             # EEG signal processing
│   └── fusion_engine/          # Decision fusion & categorization
│
├── infrastructure/              # External service configs
│   ├── kafka/                  # Topic definitions
│   ├── postgres/               # Database migrations
│   └── neo4j/                  # Graph database config
│
├── docker-compose.yml          # Full stack orchestration
├── pyproject.toml              # Monorepo configuration
└── claude.md                   # Complete specification
```

## Technology Stack

| Component | Technology |
|-----------|-----------|
| Language | Python 3.11+ |
| Message Queue | Apache Kafka |
| Databases | PostgreSQL (TimescaleDB), Neo4j |
| Cache | Redis |
| AI/ML | Claude API, sentence-transformers |
| Biometrics | BrainFlow/OpenBCI |
| Containers | Docker Compose |
| Validation | Pydantic v2 |

## Key Features

### Truth Validation (S(TV))
Four-component weighted validation:
- **Source Scoring**: Reliability assessment of data sources
- **Corroboration Engine**: Cross-reference detection via Neo4j
- **Recency Decay**: Exponential freshness weighting
- **Consistency Checker**: Contradiction detection

### AI Scoring (S(AI))
Ensemble approach combining:
- Claude API for LLM-based reasoning
- Sentence-transformer embeddings for similarity
- Neural classification head
- Score range: [-1, 1] (supports/refutes hypothesis)

### Biometric Integration (S(BIO))
EEG-based implicit confidence via:
- **P300 Detection**: Decision confidence proxy
- **Alpha Band Power**: Attention/engagement indicator
- **Theta Band Power**: Cognitive load measurement
- **Error-Related Negativity (ERN)**: Error awareness detection

### Fusion Engine
Direction-aware fusion with divergence detection:
```python
agreement(aᵢ, nᵢ) = 1 - |aᵢ - nᵢ| / 2
divergence_flag = divergence > 0.3 OR ern_detected
```

### Decision Categories
- **HIGH_CONFIDENCE_ALIGNED**: Agreement > 0.8, no review needed
- **MODERATE_CONFIDENCE**: 0.5 ≤ agreement ≤ 0.8
- **DIVERGENT_NEEDS_REVIEW**: Divergence > 0.3 or ERN detected
- **LOW_CONFIDENCE**: Agreement < 0.5

## Getting Started

### Prerequisites
- Docker & Docker Compose
- Python 3.11+
- (Optional) OpenBCI Cyton board for real EEG

### Installation

1. Clone the repository:
```bash
git clone https://github.com/syn-systema/IDS.git
cd IDS
```

2. Copy environment template:
```bash
cp .env.example .env
```

3. Start all services:
```bash
make up
```

4. Create Kafka topics:
```bash
make kafka-topics
```

### Development Commands

```bash
make up              # Start all services
make down            # Stop all services
make test            # Run all tests
make lint            # Code quality checks
make build           # Build Docker images
make logs            # Follow logs
```

## Configuration

Key environment variables (see `.env.example`):

```bash
# Thresholds
TRUTH_THRESHOLD=0.70              # Min truth score to proceed
DIVERGENCE_THRESHOLD=0.30         # AI-analyst disagreement limit
ERN_THRESHOLD=-8.0                # Error signal detection (µV)
RECENCY_HALF_LIFE_HOURS=168       # Data freshness decay (7 days)

# Truth score weights (must sum to 1.0)
WEIGHT_SOURCE=0.25
WEIGHT_CORROBORATION=0.30
WEIGHT_RECENCY=0.20
WEIGHT_CONSISTENCY=0.25

# Biometrics mode
BIOMETRICS_MODE=mock              # mock or openbci
```

## Kafka Topics

| Topic | Purpose | Retention |
|-------|---------|-----------|
| `sid.data.ingested` | Raw ingested data | 7 days |
| `sid.data.processed` | Preprocessed data | 7 days |
| `sid.truth.validated` | Truth scores | 7 days |
| `sid.ai.scored` | AI assessments | 7 days |
| `sid.analyst.scored` | Human analyst scores | 7 days |
| `sid.biometric.updated` | Real-time EEG | 1 day |
| `sid.decision.fused` | Final decisions | 30 days |

## Infrastructure Services

The Docker Compose stack includes:
- **Zookeeper**: Kafka coordination
- **Kafka**: Event streaming backbone
- **PostgreSQL 15 + TimescaleDB**: Relational + time-series storage
- **Neo4j 5.15**: Graph database for corroboration
- **Redis 7**: Caching and state management

## Mathematical Foundations

The system implements formally specified functions:

1. **Preprocessing**: `P: D → D'` (normalization, dedup, validation, NER)
2. **Truth Validation**: `S(TV)(d'ᵢ) = (d'ᵢ, tᵢ)` where `tᵢ = Σⱼ wⱼ · vⱼ(d'ᵢ)`
3. **AI Scoring**: `S(AI)(d'ᵢ) = (aᵢ, cᵢ_ai)` with ensemble methods
4. **Fusion**: `F: (AIScore, AnalystScore, BiometricState) → FusedDecision`

See `claude.md` for the complete mathematical specification.

## License

[Add your license here]

## Contributing

[Add contribution guidelines here]
