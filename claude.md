# S(ID) - Intuitive Decision System v2.0

## Project Overview

This project implements a corrected and enhanced version of the Intuitive Decision System (S(ID)), a hybrid AI-human decision fusion framework for intelligence analysis. The system combines machine learning confidence scoring with human analyst input, validated through neurophysiological signals via OpenBCI integration.

**Key Correction**: The original formalization contained mathematical inconsistencies (circular definitions, undefined algebraic structures, flawed synchronization logic). This implementation provides a rigorous, buildable architecture.

---

## Architecture Summary

```
┌─────────────────────────────────────────────────────────────────────────┐
│                        S(ID) - Intuitive Decision System                │
├─────────────────────────────────────────────────────────────────────────┤
│                                                                         │
│  ┌──────────────┐    ┌──────────────┐    ┌──────────────┐              │
│  │   Ingestion  │───▶│ Preprocessing │───▶│    Truth     │              │
│  │   S(ING)     │    │    P(x)       │    │  Validation  │              │
│  │              │    │               │    │   S(TV)      │              │
│  └──────────────┘    └──────────────┘    └──────┬───────┘              │
│                                                  │                      │
│                                    ┌─────────────┴─────────────┐       │
│                                    ▼                           ▼       │
│                           ┌──────────────┐            ┌──────────────┐ │
│                           │  AI Scoring  │            │   Analyst    │ │
│                           │   S(AI)      │            │   Scoring    │ │
│                           │              │            │   S(AN)      │ │
│                           └──────┬───────┘            └──────┬───────┘ │
│                                  │                           │         │
│                                  │    ┌──────────────┐       │         │
│                                  │    │   OpenBCI    │       │         │
│                                  │    │  Biometrics  │◀──────┤         │
│                                  │    │   S(BIO)     │       │         │
│                                  │    └──────┬───────┘       │         │
│                                  │           │               │         │
│                                  ▼           ▼               ▼         │
│                           ┌─────────────────────────────────────┐      │
│                           │        Fusion Engine F(x)           │      │
│                           │  (Weighted Consensus + Divergence)  │      │
│                           └──────────────────┬──────────────────┘      │
│                                              │                         │
│                                              ▼                         │
│                           ┌─────────────────────────────────────┐      │
│                           │      Decision Output D(x)           │      │
│                           │  {score, confidence, divergence,    │      │
│                           │   recommendation, trace}            │      │
│                           └─────────────────────────────────────┘      │
│                                                                         │
└─────────────────────────────────────────────────────────────────────────┘
```

---

## Mathematical Foundation (Corrected)

### 1. Data Structures

```
D = {d₁, d₂, ..., dₙ} where dᵢ ∈ DataPoint
DataPoint := (content: Any, metadata: M, timestamp: T, source: S)
M := {source_reliability: [0,1], collection_method: String, provenance: Chain}
```

### 2. Preprocessing Function

```
P: D → D'
P(dᵢ) = (normalize ∘ deduplicate ∘ validate_schema ∘ extract_entities)(dᵢ)
D' = {d'₁, d'₂, ..., d'ₘ} where m ≤ n
```

### 3. Truth Validation (Corrected - No Longer a Black Box)

```
S(TV): D' → (D' × [0,1])
S(TV)(d'ᵢ) = (d'ᵢ, tᵢ) where tᵢ = Σⱼ wⱼ · vⱼ(d'ᵢ)

Validators vⱼ ∈ {
  v_source: source reliability score,
  v_corroboration: cross-reference count / max_refs,
  v_recency: decay(now - timestamp, half_life),
  v_consistency: 1 - contradiction_count / related_count
}

Weights: Σⱼ wⱼ = 1
Truth threshold: τ_truth = 0.70 (configurable)
```

### 4. AI Scoring Function

```
S(AI): D' → (Score × Confidence)
S(AI)(d'ᵢ) = (aᵢ, cᵢ_ai) where
  aᵢ ∈ [-1, 1]  (supports/refutes hypothesis scale)
  cᵢ_ai ∈ [0, 1] (model confidence)

Implementation: Ensemble of {
  embedding_similarity,
  classification_head,
  reasoning_chain_validator
}
```

### 5. Analyst Scoring Function

```
S(AN): D' → (Score × Confidence × BiometricState)
S(AN)(d'ᵢ) = (nᵢ, cᵢ_an, bᵢ) where
  nᵢ ∈ [-1, 1]  (analyst assessment)
  cᵢ_an ∈ [0, 1] (explicit confidence)
  bᵢ = S(BIO) output (implicit confidence from EEG)
```

### 6. Biometric Scoring (OpenBCI Integration)

```
S(BIO): EEGStream → BiometricState
BiometricState := {
  p300_amplitude: Float,      # Decision confidence proxy
  alpha_power: Float,         # Attention/engagement
  theta_power: Float,         # Cognitive load
  ern_detected: Boolean,      # Error awareness signal
  confidence_implicit: [0,1]  # Computed from above
}

confidence_implicit = sigmoid(
  w₁ · normalize(p300_amplitude) +
  w₂ · normalize(alpha_power) -
  w₃ · normalize(theta_power) -
  w₄ · ern_detected
)
```

### 7. Fusion Function (Corrected Synchronization)

The original used `min(aᵢ, nᵢ) ≥ τs` which fails to detect *directional* disagreement.

**Corrected:**

```
F: (AIScore, AnalystScore, BiometricState) → FusedDecision

# Agreement metric (direction-aware)
agreement(aᵢ, nᵢ) = 1 - |aᵢ - nᵢ| / 2

# Confidence-weighted fusion
fused_score = (cᵢ_ai · aᵢ + adjusted_confidence · nᵢ) / (cᵢ_ai + adjusted_confidence)
  where adjusted_confidence = cᵢ_an · (0.5 + 0.5 · bᵢ.confidence_implicit)

# Divergence detection
divergence = |aᵢ - nᵢ|
divergence_flag = divergence > δ where δ = 0.3

# Final output
FusedDecision := {
  score: fused_score,
  agreement: agreement(aᵢ, nᵢ),
  divergence: divergence,
  requires_review: divergence_flag OR bᵢ.ern_detected,
  ai_contribution: cᵢ_ai / (cᵢ_ai + adjusted_confidence),
  analyst_contribution: adjusted_confidence / (cᵢ_ai + adjusted_confidence),
  biometric_override: bᵢ.ern_detected
}
```

### 8. Decision Categories

```
categorize(fd: FusedDecision) → Category

Category := {
  HIGH_CONFIDENCE_ALIGNED    if fd.agreement > 0.8 AND NOT fd.requires_review,
  MODERATE_CONFIDENCE        if fd.agreement ∈ [0.5, 0.8] AND NOT fd.requires_review,
  DIVERGENT_NEEDS_REVIEW     if fd.requires_review,
  LOW_CONFIDENCE             if fd.agreement < 0.5
}
```

---

## Technical Stack

### Core Components

| Component | Technology | Purpose |
|-----------|------------|---------|
| Data Ingestion | Python + Apache Kafka | Real-time data streaming |
| Preprocessing | spaCy + custom NER | Entity extraction, normalization |
| Truth Validation | Neo4j + custom graph algorithms | Cross-reference, contradiction detection |
| AI Scoring | Claude API + local embeddings | LLM-based assessment |
| Analyst Interface | React + WebSocket | Real-time scoring UI |
| OpenBCI Integration | BrainFlow + Python | EEG signal processing |
| Fusion Engine | Python + NumPy | Score combination logic |
| Storage | PostgreSQL + TimescaleDB | Decisions + time-series biometrics |
| Message Queue | Redis Streams | Component communication |

### OpenBCI Hardware Requirements

- OpenBCI Cyton Board (8 channels) or Cyton + Daisy (16 channels)
- Ultracortex IV headset OR cEEGrid around-ear electrodes
- WiFi Shield for wireless streaming
- Sampling rate: 250 SPS minimum (default Cyton)

### Key Electrode Positions

For decision confidence monitoring:
- Pz, P3, P4 (P300 - decision confidence)
- Fz, FCz (ERN - error detection)
- O1, O2 (Alpha - attention)
- F3, F4 (Theta - cognitive load)

---

## Project Structure

```
sid-system/
├── claude.md                    # This file
├── docker-compose.yml           # Container orchestration
├── .env.example                  # Environment template
│
├── services/
│   ├── ingestion/
│   │   ├── Dockerfile
│   │   ├── requirements.txt
│   │   ├── src/
│   │   │   ├── __init__.py
│   │   │   ├── kafka_consumer.py
│   │   │   ├── source_adapters/
│   │   │   │   ├── osint_adapter.py
│   │   │   │   ├── file_adapter.py
│   │   │   │   └── api_adapter.py
│   │   │   └── schema.py
│   │   └── tests/
│   │
│   ├── preprocessing/
│   │   ├── Dockerfile
│   │   ├── requirements.txt
│   │   ├── src/
│   │   │   ├── __init__.py
│   │   │   ├── preprocessor.py
│   │   │   ├── entity_extractor.py
│   │   │   ├── normalizer.py
│   │   │   └── deduplicator.py
│   │   └── tests/
│   │
│   ├── truth_validation/
│   │   ├── Dockerfile
│   │   ├── requirements.txt
│   │   ├── src/
│   │   │   ├── __init__.py
│   │   │   ├── validator.py
│   │   │   ├── source_scorer.py
│   │   │   ├── corroboration_engine.py
│   │   │   ├── recency_decay.py
│   │   │   └── consistency_checker.py
│   │   └── tests/
│   │
│   ├── ai_scoring/
│   │   ├── Dockerfile
│   │   ├── requirements.txt
│   │   ├── src/
│   │   │   ├── __init__.py
│   │   │   ├── scorer.py
│   │   │   ├── embedding_service.py
│   │   │   ├── claude_integration.py
│   │   │   └── ensemble.py
│   │   └── tests/
│   │
│   ├── analyst_interface/
│   │   ├── Dockerfile
│   │   ├── package.json
│   │   ├── src/
│   │   │   ├── App.tsx
│   │   │   ├── components/
│   │   │   │   ├── DataPointCard.tsx
│   │   │   │   ├── ScoringPanel.tsx
│   │   │   │   ├── BiometricDisplay.tsx
│   │   │   │   └── DecisionHistory.tsx
│   │   │   ├── hooks/
│   │   │   │   ├── useWebSocket.ts
│   │   │   │   └── useBiometrics.ts
│   │   │   └── api/
│   │   └── tests/
│   │
│   ├── biometrics/
│   │   ├── Dockerfile
│   │   ├── requirements.txt
│   │   ├── src/
│   │   │   ├── __init__.py
│   │   │   ├── openbci_stream.py
│   │   │   ├── signal_processor.py
│   │   │   ├── p300_detector.py
│   │   │   ├── ern_detector.py
│   │   │   ├── band_power.py
│   │   │   └── confidence_calculator.py
│   │   ├── calibration/
│   │   │   ├── baseline_recorder.py
│   │   │   └── threshold_tuner.py
│   │   └── tests/
│   │
│   └── fusion_engine/
│       ├── Dockerfile
│       ├── requirements.txt
│       ├── src/
│       │   ├── __init__.py
│       │   ├── fusion.py
│       │   ├── divergence_detector.py
│       │   ├── decision_categorizer.py
│       │   └── audit_logger.py
│       └── tests/
│
├── shared/
│   ├── schemas/
│   │   ├── data_point.py
│   │   ├── scores.py
│   │   ├── biometrics.py
│   │   └── decisions.py
│   └── utils/
│       ├── logging.py
│       ├── metrics.py
│       └── config.py
│
├── infrastructure/
│   ├── kafka/
│   ├── neo4j/
│   ├── postgres/
│   └── redis/
│
└── docs/
    ├── ARCHITECTURE.md
    ├── CALIBRATION_GUIDE.md
    ├── API_REFERENCE.md
    └── MATHEMATICAL_FOUNDATION.md
```

---

## Implementation Priorities

### Phase 1: Core Pipeline (Week 1-2)
1. Data ingestion service with basic adapters
2. Preprocessing pipeline (normalization, entity extraction)
3. Basic truth validation (source scoring, recency)
4. PostgreSQL schema and storage layer
5. Redis message queue setup

### Phase 2: AI Scoring (Week 3)
1. Claude API integration for hypothesis assessment
2. Local embedding service (sentence-transformers)
3. Ensemble scoring logic
4. Confidence calibration

### Phase 3: Analyst Interface (Week 4)
1. React frontend with WebSocket connection
2. Scoring panel with confidence slider
3. Decision history view
4. Basic authentication

### Phase 4: OpenBCI Integration (Week 5-6)
1. BrainFlow setup and stream connection
2. Signal preprocessing (bandpass, artifact removal)
3. P300 amplitude extraction (250-500ms window, Pz electrode)
4. Alpha/Theta band power calculation
5. ERN detection (50-150ms window, FCz electrode)
6. Confidence calculator integration
7. Calibration workflow for individual users

### Phase 5: Fusion and Polish (Week 7-8)
1. Fusion engine with corrected synchronization logic
2. Divergence detection and alerting
3. Audit logging and decision traceability
4. Dashboard and analytics
5. Testing and validation

---

## Key Algorithms

### P300 Detection (OpenBCI)

```python
# Pseudocode for P300 amplitude extraction
def extract_p300(eeg_segment, stimulus_onset_ms, sampling_rate=250):
    """
    Extract P300 amplitude from Pz electrode.
    
    Args:
        eeg_segment: numpy array of EEG data (channels x samples)
        stimulus_onset_ms: timestamp of decision stimulus
        sampling_rate: samples per second
    
    Returns:
        p300_amplitude: peak positive amplitude in 250-500ms window
    """
    pz_channel = eeg_segment[PZ_CHANNEL_INDEX]
    
    # Bandpass filter 0.1-30 Hz
    filtered = bandpass_filter(pz_channel, low=0.1, high=30, fs=sampling_rate)
    
    # Extract 250-500ms window after stimulus
    start_sample = int(stimulus_onset_ms * sampling_rate / 1000) + int(0.25 * sampling_rate)
    end_sample = start_sample + int(0.25 * sampling_rate)
    
    window = filtered[start_sample:end_sample]
    
    # Baseline correction (-200ms to 0ms)
    baseline_start = int(stimulus_onset_ms * sampling_rate / 1000) - int(0.2 * sampling_rate)
    baseline_end = int(stimulus_onset_ms * sampling_rate / 1000)
    baseline = np.mean(filtered[baseline_start:baseline_end])
    
    p300_amplitude = np.max(window) - baseline
    return p300_amplitude
```

### ERN Detection

```python
def detect_ern(eeg_segment, response_onset_ms, sampling_rate=250):
    """
    Detect Error-Related Negativity from FCz electrode.
    
    Returns:
        ern_detected: boolean
        ern_amplitude: negative peak amplitude
    """
    fcz_channel = eeg_segment[FCZ_CHANNEL_INDEX]
    
    # Bandpass filter 1-12 Hz (ERN-specific)
    filtered = bandpass_filter(fcz_channel, low=1, high=12, fs=sampling_rate)
    
    # Extract 0-100ms window after response
    start_sample = int(response_onset_ms * sampling_rate / 1000)
    end_sample = start_sample + int(0.1 * sampling_rate)
    
    window = filtered[start_sample:end_sample]
    
    # ERN is a negative deflection
    ern_amplitude = np.min(window)
    
    # Threshold based on calibration (typically -5 to -15 µV)
    ern_detected = ern_amplitude < ERN_THRESHOLD
    
    return ern_detected, ern_amplitude
```

### Fusion with Biometric Override

```python
def fuse_scores(ai_score, ai_confidence, analyst_score, analyst_confidence, biometric_state):
    """
    Fuse AI and analyst scores with biometric modulation.
    """
    # Adjust analyst confidence based on implicit biometric confidence
    implicit_conf = biometric_state['confidence_implicit']
    adjusted_analyst_conf = analyst_confidence * (0.5 + 0.5 * implicit_conf)
    
    # Weighted average
    total_conf = ai_confidence + adjusted_analyst_conf
    fused_score = (ai_confidence * ai_score + adjusted_analyst_conf * analyst_score) / total_conf
    
    # Direction-aware agreement
    agreement = 1 - abs(ai_score - analyst_score) / 2
    
    # Divergence flag
    divergence = abs(ai_score - analyst_score)
    requires_review = divergence > 0.3 or biometric_state['ern_detected']
    
    return {
        'score': fused_score,
        'agreement': agreement,
        'divergence': divergence,
        'requires_review': requires_review,
        'biometric_override': biometric_state['ern_detected'],
        'contributions': {
            'ai': ai_confidence / total_conf,
            'analyst': adjusted_analyst_conf / total_conf
        }
    }
```

---

## Configuration

### Environment Variables

```bash
# API Keys
ANTHROPIC_API_KEY=sk-ant-...

# Database
POSTGRES_HOST=localhost
POSTGRES_PORT=5432
POSTGRES_DB=sid_system
POSTGRES_USER=sid
POSTGRES_PASSWORD=...

# Neo4j
NEO4J_URI=bolt://localhost:7687
NEO4J_USER=neo4j
NEO4J_PASSWORD=...

# Redis
REDIS_URL=redis://localhost:6379

# Kafka
KAFKA_BOOTSTRAP_SERVERS=localhost:9092

# OpenBCI
OPENBCI_BOARD_TYPE=cyton  # or cyton_daisy
OPENBCI_SERIAL_PORT=/dev/ttyUSB0  # or COM3 on Windows
OPENBCI_SAMPLING_RATE=250

# Thresholds
TRUTH_THRESHOLD=0.70
DIVERGENCE_THRESHOLD=0.30
ERN_THRESHOLD=-8.0  # microvolts, calibrate per user
P300_BASELINE=5.0   # microvolts, calibrate per user
```

---

## Testing Strategy

### Unit Tests
- Each service has isolated unit tests
- Mock external dependencies (Kafka, databases, OpenBCI)
- Test mathematical functions with known inputs/outputs

### Integration Tests
- Docker Compose test environment
- End-to-end data flow tests
- Simulated EEG data for biometric tests

### Validation Tests
- Compare system decisions against ground truth dataset
- Measure calibration of confidence scores
- Test divergence detection accuracy

---

## OpenBCI Calibration Protocol

Before operational use, each analyst must complete calibration:

1. **Baseline Recording** (5 minutes)
   - Eyes open resting state
   - Eyes closed resting state
   - Record baseline alpha power

2. **P300 Calibration** (10 minutes)
   - Oddball paradigm with known targets
   - Establish individual P300 amplitude baseline
   - Calculate confidence threshold

3. **ERN Calibration** (10 minutes)
   - Flanker task with induced errors
   - Establish ERN amplitude threshold
   - Validate error detection accuracy

4. **Confidence Mapping** (15 minutes)
   - Decision task with explicit confidence ratings
   - Correlate P300 amplitude with stated confidence
   - Build personalized sigmoid mapping

---

## Operational Notes

### When to Trust Biometric Override

The system flags for review when ERN is detected, indicating the analyst's brain registered an error. This is valuable but not infallible:

- **Trust**: ERN with high divergence (AI and analyst disagree, analyst brain signals uncertainty)
- **Investigate**: ERN without divergence (possible motor error, not decision error)
- **Override with caution**: Biometric confidence alone should not veto explicit analyst judgment

### Handling Divergence

When AI and analyst significantly disagree:
1. Present both perspectives to analyst
2. Request explicit reasoning for analyst position
3. Log divergence for pattern analysis
4. Escalate if divergence persists across multiple data points

---

## Future Enhancements

- **Multi-analyst consensus**: Extend fusion to multiple human analysts
- **Temporal modeling**: LSTM/Transformer for decision sequences
- **Active learning**: Use divergence cases to improve AI scoring
- **Attention heatmaps**: Track where analyst attention focuses during review
- **Stress detection**: Incorporate HRV from OpenBCI auxiliary inputs

---

## References

- OpenBCI Documentation: https://docs.openbci.com/
- BrainFlow: https://brainflow.org/
- P300 in decision-making: Polich, J. (2007). Updating P300: An integrative theory of P3a and P3b.
- ERN: Gehring, W.J. et al. (1993). A neural system for error detection and compensation.
